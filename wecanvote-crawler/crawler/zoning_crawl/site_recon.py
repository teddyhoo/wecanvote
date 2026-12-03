"""Site reconnaissance — discover zoning department and code hosting URLs."""
from __future__ import annotations

import logging
import re
import urllib.parse
from typing import Optional

from crawler.analysis.html_extract import (
    extract_links,
    extract_title,
    extract_visible_text,
)
from crawler.analysis.platform_detect import detect_third_party
from crawler.data.entity import EntityTarget
from crawler.fetching.http_client import TieredHttpClient

from .schemas import OrdinanceInfo, SiteReconResult

log = logging.getLogger(__name__)

# ── Link text patterns indicating zoning/planning pages ──────────────────

_ZONING_LINK_TEXT = re.compile(
    r"(?:planning|zoning|community\s*development|land\s*use|"
    r"development\s*services|code\s*of\s*ordinances|municipal\s*code|"
    r"building\s*&?\s*zoning|planning\s*&?\s*zoning|"
    r"comprehensive\s*plan|zoning\s*ordinance|"
    r"planning\s*commission|board\s*of\s*zoning|"
    r"zoning\s*board|planning\s*department|"
    r"planning\s*and\s*development|"
    r"code\s*enforcement|"
    r"land\s*development)",
    re.IGNORECASE,
)

# ── URL path patterns indicating zoning/planning pages ───────────────────

_ZONING_URL_PATHS = re.compile(
    r"/(?:planning|zoning|community-?development|land-?use|"
    r"development-?services|departments/planning|"
    r"departments/zoning|departments/community|"
    r"government/departments/planning|"
    r"code-of-ordinances|municipal-code|"
    # CivicPlus numeric paths: /1058/Planning, /1088/Zoning, etc.
    r"\d+/(?:planning|zoning|community-?development|land-?use|"
    r"department-of-(?:city-)?planning))",
    re.IGNORECASE,
)

# ── URLs to EXCLUDE from zoning department results ───────────────────────
# Calendar events, news alerts, and similar non-department pages that
# match zoning keywords in their link text but aren't department pages.

_EXCLUDE_URL_PATTERNS = re.compile(
    r"(?:Calendar\.aspx|CivicAlerts\.aspx|AgendaCenter|"
    r"/news/|/newsflash/|/Archive\.aspx|"
    r"EventItemID=|MeetingID=)",
    re.IGNORECASE,
)

# ── Code hosting platform URL patterns ───────────────────────────────────

_CODE_HOSTING_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("Municode", re.compile(r"https?://library\.municode\.com/[^\s\"'<>]+", re.I)),
    ("AMLegal", re.compile(r"https?://(?:www\.)?amlegal\.com/[^\s\"'<>]+", re.I)),
    ("eCode360", re.compile(r"https?://(?:www\.)?ecode360\.com/[^\s\"'<>]+", re.I)),
    ("Sterling", re.compile(r"https?://(?:www\.)?sterlingcodifiers\.com/[^\s\"'<>]+", re.I)),
    ("QCode", re.compile(r"https?://(?:www\.)?qcode\.us/[^\s\"'<>]+", re.I)),
    ("GeneralCode", re.compile(r"https?://(?:www\.)?generalcode\.com/[^\s\"'<>]+", re.I)),
]

# ── Known domain overrides for stale/migrated hostnames ──────────────────

_DOMAIN_OVERRIDES: dict[str, str] = {
    "ci.la.ca.us": "lacity.gov",
    "www.ci.la.ca.us": "lacity.gov",
    "ci.detroit.mi.us": "detroitmi.gov",
    "www.ci.detroit.mi.us": "detroitmi.gov",
    "ci.cambridge.ma.us": "cambridgema.gov",
    "www.ci.cambridge.ma.us": "cambridgema.gov",
    "jeffconline.org": "jeffco.us",
    "www.jeffconline.org": "jeffco.us",
}

# ── Common department path probes ────────────────────────────────────────

_COMMON_DEPT_PATHS = [
    "/planning",
    "/zoning",
    "/departments/planning",
    "/departments/zoning",
    "/departments/community-development",
    "/community-development",
    "/development-services",
    "/government/departments/planning",
    "/planning-and-zoning",
    "/planning-zoning",
    # Additional paths for broader coverage
    "/dept/planning",
    "/dept/zoning",
    "/government/planning",
    "/government/zoning",
    "/residents/planning",
    "/residents/zoning",
    "/services/planning",
    "/city-services/planning",
    "/building-and-zoning",
    "/planning-and-development",
    "/land-use",
    "/code-enforcement",
    "/planning-department",
    "/zoning-department",
    "/planning-division",
]


def run_site_recon(
    entity: EntityTarget,
    http: TieredHttpClient,
    *,
    probe_common_paths: bool = True,
    check_sitemap: bool = True,
) -> SiteReconResult:
    """Perform site reconnaissance for a single entity.

    1. Fetch homepage, detect platforms, extract nav links
    2. If blocked (403/503/exception), retry with Playwright
    3. Filter for zoning-related links (text + URL patterns)
    4. Detect code hosting URLs (Municode, AMLegal, etc.)
    5. Optionally probe common department paths (using Playwright if needed)
    6. Optionally check sitemap.xml

    Returns:
        SiteReconResult with discovered URLs and platform info.
    """
    result = SiteReconResult(
        entity_name=entity.name,
        homepage_url=entity.web_address or "",
    )

    if not entity.web_address:
        result.error = "no web address"
        return result

    homepage_url = entity.web_address
    if not homepage_url.startswith("http"):
        homepage_url = f"https://{homepage_url}"

    # 1. Fetch homepage (tier 1 first)
    html = ""
    homepage_blocked = False
    playwright_works = False   # True when Playwright bypasses what tier 1 can't
    dns_failed = False

    try:
        resp = http.get(homepage_url, timeout=30)
        result.homepage_status = resp.status_code
        if resp.status_code >= 400:
            homepage_blocked = True
            log.debug("%s: homepage returned %d, will try Playwright",
                       entity.name, resp.status_code)
        elif resp.status_code >= 300:
            # Redirect wasn't followed (unusual) — treat as blocked
            homepage_blocked = True
            log.debug("%s: homepage returned redirect %d, will try Playwright",
                       entity.name, resp.status_code)
        else:
            html = resp.text
    except Exception as exc:
        exc_str = str(exc)
        if "ERR_NAME_NOT_RESOLVED" in exc_str or "Name or service not known" in exc_str:
            dns_failed = True
        else:
            homepage_blocked = True
            log.debug("%s: homepage fetch failed (%s), will try Playwright",
                       entity.name, exc_str[:80])

    # DNS fallback — try domain variations
    if dns_failed:
        alt_url = _try_domain_fallbacks(homepage_url, http,
                                        state_code=entity.state_code)
        if alt_url:
            homepage_url = alt_url
            result.homepage_url = alt_url
            dns_failed = False
            homepage_blocked = False
            try:
                resp = http.get(alt_url, timeout=30)
                result.homepage_status = resp.status_code
                if resp.status_code >= 400:
                    homepage_blocked = True
                else:
                    html = resp.text
            except Exception:
                homepage_blocked = True
        else:
            result.error = "DNS resolution failed and no domain fallback found"
            log.warning("%s: %s", entity.name, result.error)
            return result

    # Playwright fallback for blocked homepage
    if homepage_blocked and http.max_tier >= 3:
        log.info("%s: homepage blocked (status %d), retrying with Playwright",
                 entity.name, result.homepage_status or 0)
        pw_status, pw_html = _playwright_fetch(homepage_url, http)
        if pw_status and pw_status < 400 and pw_html:
            result.homepage_status = pw_status
            html = pw_html
            homepage_blocked = False
            playwright_works = True
            result.playwright_required = True
            result.error = ""
            log.info("%s: Playwright succeeded (status %d)", entity.name, pw_status)
        else:
            # Both tier 1 and Playwright blocked — try domain migration fallback
            log.info("%s: Playwright also blocked, trying domain variations",
                     entity.name)
            alt_url = _try_domain_fallbacks(homepage_url, http,
                                            state_code=entity.state_code)
            if alt_url:
                homepage_url = alt_url
                result.homepage_url = alt_url
                homepage_blocked = False
                log.info("%s: domain fallback found %s", entity.name, alt_url)
                # Fetch from the new domain
                pw_status2, pw_html2 = _playwright_fetch(alt_url, http)
                if pw_status2 and pw_status2 < 400 and pw_html2:
                    result.homepage_status = pw_status2
                    html = pw_html2
                    playwright_works = True
                    result.playwright_required = True
                    result.error = ""
                else:
                    # Try tier 1 on the new domain (might not need Playwright)
                    try:
                        resp2 = http.get(alt_url, timeout=30)
                        if resp2.status_code < 400:
                            result.homepage_status = resp2.status_code
                            html = resp2.text
                            result.error = ""
                        else:
                            homepage_blocked = True
                    except Exception:
                        homepage_blocked = True
            if not html:
                result.error = (
                    f"homepage blocked (status {result.homepage_status}), "
                    f"Playwright also blocked (status {pw_status or 'N/A'})"
                )
                log.warning("%s: %s", entity.name, result.error)
                # Don't return — still try common paths and sitemap

    if not html and not result.error:
        result.error = "no homepage content"

    # 2. Process HTML if we have it
    if html:
        result.platforms_detected = detect_third_party(html)
        _detect_code_hosting(html, result)
        all_links = extract_links(html, homepage_url)
        _extract_zoning_links(all_links, html, homepage_url, result)

    # If no zoning links found, HTML may be JS-rendered — retry with Playwright
    if not result.zoning_department_urls and html and http.max_tier >= 3:
        visible = extract_visible_text(html[:10000])
        link_count = len(extract_links(html, homepage_url))
        if link_count < 10 or len(visible) < 500:
            log.info("%s: sparse HTML (%d links, %d chars), retrying with Playwright",
                     entity.name, link_count, len(visible))
            pw_status, pw_html = _playwright_fetch(homepage_url, http)
            if pw_status and pw_status < 400 and pw_html:
                html = pw_html
                result.homepage_status = pw_status
                playwright_works = True
                result.playwright_required = True
                result.platforms_detected = detect_third_party(html)
                _detect_code_hosting(html, result)
                all_links = extract_links(html, homepage_url)
                _extract_zoning_links(all_links, html, homepage_url, result)

    # 5. Probe common department paths if we didn't find enough
    #    Use Playwright if tier 1 is blocked for this site
    if probe_common_paths and len(result.zoning_department_urls) < 2:
        use_pw = playwright_works or (homepage_blocked and http.max_tier >= 3)
        _probe_common_paths(homepage_url, http, result, use_playwright=use_pw)

    # 6. Check sitemap for zoning-related URLs
    if check_sitemap and len(result.zoning_department_urls) < 2:
        use_pw = playwright_works or (homepage_blocked and http.max_tier >= 3)
        _check_sitemap(homepage_url, http, result, use_playwright=use_pw)

    log.info(
        "%s: recon found %d dept URLs, %d code hosting, platforms=%s",
        entity.name,
        len(result.zoning_department_urls),
        len(result.code_hosting_urls),
        result.platforms_detected or "none",
    )

    return result


def _detect_code_hosting(html: str, result: SiteReconResult) -> None:
    """Detect code hosting platform URLs in HTML."""
    for platform, pattern in _CODE_HOSTING_PATTERNS:
        match = pattern.search(html)
        if match:
            url = match.group(0).rstrip(".,;)")
            # Avoid duplicates
            if not any(c.url == url for c in result.code_hosting_urls):
                result.code_hosting_urls.append(OrdinanceInfo(
                    platform=platform,
                    url=url,
                    codified=True,
                    searchable=True,
                ))


def _extract_zoning_links(
    all_links: list[str],
    html: str,
    base_url: str,
    result: SiteReconResult,
) -> None:
    """Filter links for zoning-related ones by text and URL path."""
    seen: set[str] = set()

    # Match by link text — scan <a> tags with their text
    for m in re.finditer(
        r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>',
        html,
        re.IGNORECASE | re.DOTALL,
    ):
        href = m.group(1)
        link_text = re.sub(r"<[^>]+>", "", m.group(2)).strip()

        if _ZONING_LINK_TEXT.search(link_text):
            full_url = urllib.parse.urljoin(base_url, href)
            # Skip calendar events, news alerts, and similar non-department pages
            if _EXCLUDE_URL_PATTERNS.search(full_url):
                continue
            if full_url not in seen:
                seen.add(full_url)
                result.zoning_department_urls.append(full_url)

    # Match by URL path
    for link in all_links:
        if link not in seen and _ZONING_URL_PATHS.search(link):
            if _EXCLUDE_URL_PATTERNS.search(link):
                continue
            seen.add(link)
            result.zoning_department_urls.append(link)


def _probe_common_paths(
    homepage_url: str,
    http: TieredHttpClient,
    result: SiteReconResult,
    *,
    use_playwright: bool = False,
) -> None:
    """Probe common department URL paths directly.

    When use_playwright is True, fetches pages via Playwright (tier 3)
    instead of tier 1, which bypasses bot protection that blocks simple
    HTTP requests with 403.
    """
    parsed = urllib.parse.urlparse(homepage_url)
    base = f"{parsed.scheme}://{parsed.netloc}"

    for path in _COMMON_DEPT_PATHS:
        url = base + path
        if url in result.zoning_department_urls:
            continue
        try:
            if use_playwright:
                status, page_html = _playwright_fetch(url, http)
                if not status or status >= 400 or not page_html:
                    continue
            else:
                resp = http.get(url, timeout=15)
                if resp.status_code >= 400:
                    continue
                page_html = resp.text

            # Verify the page looks like a department page
            text = extract_visible_text(page_html[:5000])
            if _ZONING_LINK_TEXT.search(text):
                result.zoning_department_urls.append(url)
                log.debug("%s: found dept page at %s", result.entity_name, path)
                # Also check this page for code hosting links
                _detect_code_hosting(page_html, result)
        except Exception:
            continue


def _check_sitemap(
    homepage_url: str,
    http: TieredHttpClient,
    result: SiteReconResult,
    *,
    use_playwright: bool = False,
) -> None:
    """Check sitemap.xml for zoning-related URLs."""
    parsed = urllib.parse.urlparse(homepage_url)
    sitemap_url = f"{parsed.scheme}://{parsed.netloc}/sitemap.xml"

    try:
        if use_playwright:
            status, xml_text = _playwright_fetch(sitemap_url, http)
            if not status or status >= 400 or not xml_text:
                return
        else:
            resp = http.get(sitemap_url, timeout=15)
            if resp.status_code >= 400:
                return
            xml_text = resp.text

        # Extract <loc> URLs
        urls = re.findall(r"<loc>\s*(.*?)\s*</loc>", xml_text, re.IGNORECASE)
        for url in urls:
            if _ZONING_URL_PATHS.search(url):
                if url not in result.zoning_department_urls:
                    result.zoning_department_urls.append(url)
                    result.sitemap_urls.append(url)
    except Exception:
        pass


def _playwright_fetch(
    url: str,
    http: TieredHttpClient,
) -> tuple[int, str]:
    """Fetch a URL using Playwright (tier 3), bypassing challenge detection.

    Uses the http client's existing Playwright infrastructure to avoid
    spinning up a separate browser instance.

    Returns:
        Tuple of (status_code, html_text). Returns (0, "") on failure.
    """
    try:
        # Use tier 3 directly — reuses the lazy-initialized browser
        resp = http._dispatch(3, "GET", url, timeout=30)
        return resp.status_code, resp.text
    except ImportError:
        log.debug("Playwright not available for fallback fetch")
        return 0, ""
    except Exception as exc:
        log.debug("Playwright fetch failed for %s: %s", url, exc)
        return 0, ""


def _try_domain_fallbacks(
    original_url: str,
    http: TieredHttpClient,
    *,
    state_code: str = "",
) -> str:
    """Try common domain variations when DNS fails or site is blocked.

    Handles cases like:
      www.co.henrico.va.us → henrico.gov          (DNS migration)
      www.pwcgov.org       → pwcva.gov             (domain migration)
      www.oldname.gov      → www.newname.gov        (rename)

    Returns:
        Working URL string, or empty string if none found.
    """
    parsed = urllib.parse.urlparse(original_url)
    hostname = parsed.netloc.lower()

    # Strip www. prefix for manipulation
    bare = hostname
    if bare.startswith("www."):
        bare = bare[4:]

    # Check known domain overrides first
    for stale, replacement in _DOMAIN_OVERRIDES.items():
        if bare == stale or hostname == stale:
            override_url = f"https://{replacement}/"
            try:
                resp = http.get(override_url, timeout=10)
                if resp.status_code < 400:
                    log.info("Domain override: %s → %s (status %d)",
                             hostname, replacement, resp.status_code)
                    return override_url
            except Exception:
                pass

    state_code = state_code.lower() if state_code else ""

    # Generate domain variations
    variations: list[str] = []

    # Strip "co." prefix (e.g., co.henrico.va.us → henrico.va.us)
    if bare.startswith("co."):
        stripped = bare[3:]
        variations.append(stripped)
        variations.append(f"www.{stripped}")

    # Extract the core name (e.g., henrico from co.henrico.va.us)
    parts = bare.split(".")
    if len(parts) >= 3:
        core = parts[-3] if parts[0] in ("co", "city", "town") else parts[0]
    else:
        core = parts[0]

    # Domain migration: strip common suffixes from core name
    # e.g., pwcgov.org → pwc (strip "gov"), princewilliamcounty.org → princewilliam
    stripped_core = core
    for suffix in ("gov", "county", "city", "town"):
        if core.endswith(suffix) and len(core) > len(suffix):
            stripped_core = core[:-len(suffix)]
            break

    # Try .gov and .us variants with both core and stripped core
    cores_to_try = [core]
    if stripped_core != core:
        cores_to_try.append(stripped_core)

    for c in cores_to_try:
        for tld in [".gov", ".us"]:
            variations.append(f"{c}{tld}")
            variations.append(f"www.{c}{tld}")

    # Try state-qualified variants (e.g., henricova.gov, pwcva.gov)
    # Use state_code if provided, otherwise try to extract from hostname
    state_part = state_code
    if not state_part and len(parts) >= 2:
        for p in parts:
            if len(p) == 2 and p.isalpha():
                state_part = p
                break

    if state_part:
        for c in cores_to_try:
            if c != state_part:
                variations.append(f"{c}{state_part}.gov")
                variations.append(f"www.{c}{state_part}.gov")

    # Additional patterns: cityof{name}, {name}county, {name}{state}
    for c in cores_to_try:
        for tld in [".gov", ".org", ".com"]:
            variations.append(f"cityof{c}{tld}")
        for tld in [".gov", ".us", ".org"]:
            variations.append(f"{c}county{tld}")
        if state_part:
            for tld in [".org", ".com"]:
                variations.append(f"{c}{state_part}{tld}")

    # Deduplicate, skip original
    seen = {hostname}
    unique_variations = []
    for v in variations:
        if v not in seen:
            seen.add(v)
            unique_variations.append(v)

    for domain in unique_variations:
        test_url = f"https://{domain}/"
        try:
            resp = http.get(test_url, timeout=10)
            if resp.status_code < 400:
                log.info("Domain fallback: %s → %s (status %d)",
                         hostname, domain, resp.status_code)
                return test_url
        except Exception:
            continue

    return ""
