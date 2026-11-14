#!/usr/bin/env python3
"""Virginia Municipality Website Crawler.

Discovers official websites for all 133 Virginia localities, maps their
site structure, and downloads budget documents, meeting minutes, agendas,
press releases, department info, and PDF resources.

Five phases:
  A. URL Discovery     - verify/find official website URLs
  B. Sitemap Discovery - fetch and parse sitemaps for relevant pages
  C. Page Crawling     - render pages with Playwright, extract content
  D. PDF Download      - download discovered PDFs to local cache
  E. Data Assembly     - compile virginia-municipality-sites.json

Usage:
  python3 crawl-va-municipalities.py                                    # full crawl
  python3 crawl-va-municipalities.py --locality Alexandria --max-pages 20
  python3 crawl-va-municipalities.py --phase sitemap --dry-run
  python3 crawl-va-municipalities.py --resume
"""

import argparse
import hashlib
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SEED_FILE = os.path.join(SCRIPT_DIR, "virginia-municipalities.json")
OUTPUT_FILE = os.path.join(SCRIPT_DIR, "virginia-municipality-sites.json")
CACHE_DIR = os.path.join(SCRIPT_DIR, "municipality-cache")
STATE_FILE = os.path.join(CACHE_DIR, "_crawl_state.json")
STAGING_FILE = os.path.join(CACHE_DIR, "_staging.jsonl")

TODAY = datetime.now().strftime("%Y-%m-%d")
USER_AGENT = "WeCanVote-VA-Municipality-Crawler/1.0 (civic data project; polite; cached)"

# Rate limiting
FETCH_DELAY = 0.75
SEARCH_DELAY = 2.0

# Defaults
DEFAULT_MAX_PAGES = 200
DEFAULT_MAX_PDFS = 100

# SSL context (some .gov sites have cert issues)
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

# Relevance keywords for sitemap/link filtering
RELEVANCE_KEYWORDS = [
    "budget", "finance", "financial", "fiscal", "revenue", "expenditure",
    "meeting", "minutes", "agenda", "calendar",
    "department", "staff", "directory", "organization", "org-chart",
    "press", "news", "release", "announcement",
    "report", "annual", "audit", "comprehensive",
    "ordinance", "resolution", "code", "policy",
    "board", "council", "commission", "committee",
    "plan", "comprehensive-plan", "zoning", "planning",
    "parks", "recreation", "library", "police", "fire",
    "public-works", "utilities", "water", "sewer",
    "economic-development", "community", "housing",
    "human-resources", "procurement", "bids",
    "transparency", "open-data", "foia",
]

# Page classification patterns
PAGE_CLASSIFICATIONS = {
    "budget": re.compile(
        r"budget|fiscal\s*year|fy\s*20\d{2}|adopted\s*budget|proposed\s*budget|"
        r"capital\s*improvement|cip|operating\s*budget|revenue|expenditure",
        re.IGNORECASE),
    "meeting_minutes": re.compile(
        r"minutes|meeting\s*minutes|approved\s*minutes|draft\s*minutes",
        re.IGNORECASE),
    "agenda": re.compile(
        r"agenda|meeting\s*agenda|work\s*session|public\s*hearing\s*notice",
        re.IGNORECASE),
    "press_release": re.compile(
        r"press\s*release|news\s*release|media\s*advisory|public\s*notice|announcement",
        re.IGNORECASE),
    "department": re.compile(
        r"department|division|office\s*of|bureau|agency|services",
        re.IGNORECASE),
    "org_chart": re.compile(
        r"org\s*chart|organization\s*chart|organizational\s*structure|staff\s*directory",
        re.IGNORECASE),
    "ordinance": re.compile(
        r"ordinance|resolution|municipal\s*code|county\s*code|zoning\s*code",
        re.IGNORECASE),
    "annual_report": re.compile(
        r"annual\s*report|comprehensive\s*annual|cafr|acfr|popular\s*annual",
        re.IGNORECASE),
    "audit": re.compile(
        r"audit|financial\s*statement|independent\s*auditor",
        re.IGNORECASE),
    "plan": re.compile(
        r"comprehensive\s*plan|strategic\s*plan|master\s*plan|capital\s*plan",
        re.IGNORECASE),
}

# PDF classification patterns
PDF_CLASSIFICATIONS = {
    "budget": re.compile(
        r"budget|fiscal|fy.?20\d{2}|operating|capital.?improvement|cip|revenue",
        re.IGNORECASE),
    "addendum": re.compile(
        r"addendum|supplement|amendment|errata",
        re.IGNORECASE),
    "meeting_minutes": re.compile(
        r"minutes|meeting.?minutes",
        re.IGNORECASE),
    "agenda": re.compile(
        r"agenda|meeting.?agenda",
        re.IGNORECASE),
    "press_release": re.compile(
        r"press.?release|news.?release|media.?advisory",
        re.IGNORECASE),
    "annual_report": re.compile(
        r"annual.?report|cafr|acfr|comprehensive.?annual",
        re.IGNORECASE),
    "audit": re.compile(
        r"audit|financial.?statement",
        re.IGNORECASE),
    "ordinance": re.compile(
        r"ordinance|resolution|zoning",
        re.IGNORECASE),
}

# Department name patterns
DEPARTMENT_PATTERN = re.compile(
    r"(?:Department|Division|Office|Bureau)\s+of\s+[\w\s&,]+",
    re.IGNORECASE)


def log(msg):
    print(msg, flush=True)


def make_slug(name):
    """Convert locality name to filesystem-safe slug."""
    return name.lower().replace(" ", "-").replace(".", "")


def md5_url(url):
    """MD5 hash of URL for cache filenames."""
    return hashlib.md5(url.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# HTTP fetching (urllib, matching project conventions)
# ---------------------------------------------------------------------------

def fetch_url(url, timeout=30, method="GET", accept=None):
    """Fetch a URL using urllib. Returns (status_code, headers, body_bytes) or (None, None, None)."""
    headers = {"User-Agent": USER_AGENT}
    if accept:
        headers["Accept"] = accept

    try:
        req = urllib.request.Request(url, method=method, headers=headers)
        resp = urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX)
        body = resp.read() if method != "HEAD" else b""
        return resp.getcode(), dict(resp.headers), body
    except urllib.error.HTTPError as e:
        return e.code, {}, b""
    except Exception as e:
        log("    fetch error: %s -> %s" % (url[:80], e))
        return None, None, None


def fetch_text(url, timeout=30):
    """Fetch URL and return decoded text or None."""
    code, headers, body = fetch_url(url, timeout=timeout)
    if code and code < 400 and body:
        # Try to detect encoding from headers
        ct = headers.get("Content-Type", "")
        charset = "utf-8"
        m = re.search(r"charset=([\w-]+)", ct)
        if m:
            charset = m.group(1)
        try:
            return body.decode(charset, errors="replace")
        except (LookupError, UnicodeDecodeError):
            return body.decode("utf-8", errors="replace")
    return None


def fetch_head(url, timeout=15):
    """HEAD request. Returns status code or None."""
    code, _, _ = fetch_url(url, timeout=timeout, method="HEAD")
    if code is None:
        # Some servers reject HEAD, try GET with small read
        code, _, _ = fetch_url(url, timeout=timeout)
    return code


def download_file(url, local_path, timeout=120):
    """Download a file to local_path. Returns file size or None."""
    headers = {"User-Agent": USER_AGENT}
    try:
        req = urllib.request.Request(url, headers=headers)
        resp = urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX)

        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        total = 0
        with open(local_path, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                total += len(chunk)
        return total
    except Exception as e:
        log("    download error: %s -> %s" % (url[:80], e))
        if os.path.exists(local_path):
            os.remove(local_path)
        return None


# ---------------------------------------------------------------------------
# Crawl state management
# ---------------------------------------------------------------------------

def load_state():
    """Load crawl state from disk."""
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {"localities": {}}


def save_state(state):
    """Save crawl state to disk."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def get_locality_state(state, slug):
    """Get or create state entry for a locality."""
    if slug not in state["localities"]:
        state["localities"][slug] = {
            "phases_completed": [],
            "pages_discovered": [],
            "pages_crawled": [],
            "pdfs_discovered": [],
            "pdfs_downloaded": [],
            "skip": False,
            "skip_reason": "",
        }
    return state["localities"][slug]


def append_staging(record):
    """Append a record to the JSONL staging file."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(STAGING_FILE, "a") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------------
# Seed data loading
# ---------------------------------------------------------------------------

def load_seed():
    """Load virginia-municipalities.json."""
    if not os.path.exists(SEED_FILE):
        log("ERROR: %s not found. Run build-municipality-seed.py first." % SEED_FILE)
        sys.exit(1)
    with open(SEED_FILE, "r") as f:
        return json.load(f)


def save_seed(data):
    """Save updated seed data."""
    with open(SEED_FILE, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Phase A: URL Discovery
# ---------------------------------------------------------------------------

def search_duckduckgo(query):
    """Search DuckDuckGo HTML for a query. Returns list of (title, url) tuples."""
    encoded = urllib.parse.quote_plus(query)
    search_url = "https://html.duckduckgo.com/html/?q=%s" % encoded

    text = fetch_text(search_url, timeout=20)
    if not text:
        return []

    results = []
    # Parse result links from DDG HTML
    for m in re.finditer(
        r'<a\s+rel="nofollow"\s+class="result__a"\s+href="([^"]+)"[^>]*>(.*?)</a>',
        text, re.DOTALL
    ):
        url = m.group(1)
        title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        # DDG wraps URLs in a redirect; extract actual URL
        um = re.search(r"uddg=([^&]+)", url)
        if um:
            url = urllib.parse.unquote(um.group(1))
        if url.startswith("http"):
            results.append((title, url))

    return results[:10]


def validate_municipality_url(url, locality_name, locality_type):
    """Check if URL looks like an official municipality website."""
    # Must be .gov, .us, .org, .com, or .net
    parsed = urllib.parse.urlparse(url)
    domain = parsed.netloc.lower()

    # Prefer .gov and .us domains
    is_gov = domain.endswith(".gov") or domain.endswith(".us")

    # Check reachability
    code = fetch_head(url)
    if not code or code >= 400:
        return False, "unreachable (HTTP %s)" % code

    # Optionally check page content for locality name
    text = fetch_text(url, timeout=15)
    if text:
        name_lower = locality_name.lower().replace(" county", "").replace(" city", "")
        if name_lower in text.lower():
            return True, "name found on page"
        elif is_gov:
            return True, "gov domain (name not confirmed on page)"

    if is_gov:
        return True, "gov domain"

    return False, "not a gov domain and name not found"


def phase_discovery(seed_data, state, single_locality=None, dry_run=False):
    """Phase A: Discover/verify website URLs for all localities."""
    log("=" * 60)
    log("PHASE A: URL Discovery")
    log("=" * 60)

    localities = seed_data["localities"]
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]
        if not localities:
            log("ERROR: locality '%s' not found" % single_locality)
            return

    discovered = 0
    verified = 0
    failed = 0

    for loc in localities:
        name = loc["name"]
        slug = make_slug(name)
        loc_state = get_locality_state(state, slug)

        if "discovery" in loc_state["phases_completed"]:
            log("  [skip] %s - already discovered" % name)
            continue

        url = loc.get("website_url", "")

        if url:
            # Verify existing seed URL
            log("  [verify] %s -> %s" % (name, url))
            if not dry_run:
                code = fetch_head(url)
                if code and code < 400:
                    log("    OK (%d)" % code)
                    verified += 1
                    loc_state["phases_completed"].append("discovery")
                    save_state(state)
                    time.sleep(FETCH_DELAY)
                    continue
                else:
                    log("    FAILED (%s) - will search" % code)

        # Search for URL
        if not dry_run:
            type_label = "city" if loc["type"] == "city" else "county"
            query = "%s %s Virginia official website" % (name.replace(" County", "").replace(" City", ""), type_label)
            log("  [search] %s: %s" % (name, query))

            results = search_duckduckgo(query)
            time.sleep(SEARCH_DELAY)

            found = False
            for title, result_url in results:
                valid, reason = validate_municipality_url(result_url, name, loc["type"])
                if valid:
                    log("    FOUND: %s (%s)" % (result_url, reason))
                    loc["website_url"] = result_url
                    loc["website_source"] = "search"
                    discovered += 1
                    found = True
                    save_seed(seed_data)
                    break
                time.sleep(FETCH_DELAY)

            if not found:
                log("    NOT FOUND")
                loc["website_source"] = "unknown"
                failed += 1

            loc_state["phases_completed"].append("discovery")
            save_state(state)
        else:
            if not url:
                log("  [dry-run] Would search for: %s" % name)

    log("\nPhase A complete: %d verified, %d discovered, %d failed" %
        (verified, discovered, failed))


# ---------------------------------------------------------------------------
# Phase B: Sitemap Discovery
# ---------------------------------------------------------------------------

def parse_sitemap_xml(xml_text, base_url):
    """Parse sitemap XML and return list of URLs. Handles sitemap index files."""
    urls = []
    sub_sitemaps = []

    try:
        # Strip XML namespace for easier parsing
        xml_text = re.sub(r'\s+xmlns\s*=\s*"[^"]*"', '', xml_text, count=1)
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return urls, sub_sitemaps

    # Check if this is a sitemap index
    for sitemap_elem in root.iter("sitemap"):
        loc_elem = sitemap_elem.find("loc")
        if loc_elem is not None and loc_elem.text:
            sub_sitemaps.append(loc_elem.text.strip())

    # Regular sitemap URLs
    for url_elem in root.iter("url"):
        loc_elem = url_elem.find("loc")
        if loc_elem is not None and loc_elem.text:
            urls.append(loc_elem.text.strip())

    return urls, sub_sitemaps


def is_relevant_url(url):
    """Check if a URL is likely relevant for civic data."""
    url_lower = url.lower()
    for kw in RELEVANCE_KEYWORDS:
        if kw in url_lower:
            return True
    # Also include PDF links
    if url_lower.endswith(".pdf"):
        return True
    return False


def extract_links_from_html(html, base_url):
    """Extract all links from an HTML page."""
    links = []
    for m in re.finditer(r'<a\s[^>]*href="([^"]*)"', html, re.IGNORECASE):
        href = m.group(1)
        if href.startswith("#") or href.startswith("javascript:") or href.startswith("mailto:"):
            continue
        full_url = urllib.parse.urljoin(base_url, href)
        links.append(full_url)
    return links


def phase_sitemap(seed_data, state, single_locality=None, dry_run=False, max_pages=DEFAULT_MAX_PAGES):
    """Phase B: Discover sitemaps and relevant page URLs."""
    log("=" * 60)
    log("PHASE B: Sitemap Discovery")
    log("=" * 60)

    localities = seed_data["localities"]
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]

    for loc in localities:
        name = loc["name"]
        slug = make_slug(name)
        url = loc.get("website_url", "")
        loc_state = get_locality_state(state, slug)

        if not url:
            log("  [skip] %s - no URL" % name)
            continue

        if "sitemap" in loc_state["phases_completed"]:
            log("  [skip] %s - sitemap already processed" % name)
            continue

        if loc_state.get("skip"):
            log("  [skip] %s - %s" % (name, loc_state.get("skip_reason", "marked skip")))
            continue

        log("\n  [sitemap] %s (%s)" % (name, url))

        # Try sitemap paths
        parsed = urllib.parse.urlparse(url)
        base = "%s://%s" % (parsed.scheme, parsed.netloc)
        sitemap_paths = [
            "/sitemap.xml",
            "/sitemap_index.xml",
            "/sitemap/sitemap.xml",
            "/sitemaps/sitemap.xml",
        ]

        all_urls = []
        sitemap_found = False

        if not dry_run:
            for spath in sitemap_paths:
                sitemap_url = base + spath
                log("    trying %s" % sitemap_url)
                text = fetch_text(sitemap_url, timeout=20)
                time.sleep(FETCH_DELAY)

                if not text or "<html" in text[:500].lower():
                    continue

                sitemap_found = True
                log("    found sitemap!")

                # Cache the sitemap
                cache_dir = os.path.join(CACHE_DIR, slug)
                os.makedirs(cache_dir, exist_ok=True)
                with open(os.path.join(cache_dir, "sitemap.xml"), "w") as f:
                    f.write(text)

                urls, sub_sitemaps = parse_sitemap_xml(text, base)
                all_urls.extend(urls)
                log("    %d URLs in sitemap" % len(urls))

                # Process sub-sitemaps (1 level deep)
                for sub_url in sub_sitemaps[:20]:
                    log("    fetching sub-sitemap: %s" % sub_url[:80])
                    sub_text = fetch_text(sub_url, timeout=20)
                    time.sleep(FETCH_DELAY)
                    if sub_text and "<html" not in sub_text[:500].lower():
                        sub_urls, _ = parse_sitemap_xml(sub_text, base)
                        all_urls.extend(sub_urls)
                        log("      %d URLs" % len(sub_urls))

                break  # Found a working sitemap, stop trying paths

            # Fallback: crawl homepage links if no sitemap
            if not sitemap_found:
                log("    no sitemap found, crawling homepage links")
                html = fetch_text(url, timeout=20)
                time.sleep(FETCH_DELAY)
                if html:
                    links = extract_links_from_html(html, url)
                    # Only keep links on same domain
                    same_domain = [l for l in links if parsed.netloc in urllib.parse.urlparse(l).netloc]
                    all_urls.extend(same_domain)
                    log("    %d links from homepage" % len(same_domain))

            # Filter for relevant URLs
            relevant = [u for u in all_urls if is_relevant_url(u)]
            # Also keep some non-relevant for general coverage (up to max)
            other = [u for u in all_urls if u not in relevant]

            # Deduplicate
            seen = set()
            deduped_relevant = []
            for u in relevant:
                if u not in seen:
                    seen.add(u)
                    deduped_relevant.append(u)

            deduped_other = []
            for u in other:
                if u not in seen:
                    seen.add(u)
                    deduped_other.append(u)

            # Combine: all relevant + some other up to max_pages
            pages = deduped_relevant[:max_pages]
            remaining_slots = max_pages - len(pages)
            if remaining_slots > 0:
                pages.extend(deduped_other[:remaining_slots])

            # Separate PDF URLs
            pdf_urls = [u for u in pages if u.lower().endswith(".pdf")]
            page_urls = [u for u in pages if not u.lower().endswith(".pdf")]

            loc_state["pages_discovered"] = page_urls
            loc_state["pdfs_discovered"] = pdf_urls
            loc_state["sitemap_available"] = sitemap_found
            loc_state["phases_completed"].append("sitemap")
            save_state(state)

            log("    Result: %d pages, %d PDFs (from %d total URLs)" %
                (len(page_urls), len(pdf_urls), len(all_urls)))
        else:
            log("    [dry-run] Would fetch sitemaps for %s" % url)
            loc_state["phases_completed"].append("sitemap")
            save_state(state)


# ---------------------------------------------------------------------------
# Phase C: Page Crawling (Playwright)
# ---------------------------------------------------------------------------

def classify_page(url, title, text):
    """Classify a page based on URL, title, and text content."""
    combined = "%s %s %s" % (url, title, text[:2000])
    classifications = []
    for cls_name, pattern in PAGE_CLASSIFICATIONS.items():
        if pattern.search(combined):
            classifications.append(cls_name)
    return classifications if classifications else ["general"]


def extract_departments(text):
    """Extract department names from page text."""
    departments = []
    seen = set()
    for m in DEPARTMENT_PATTERN.finditer(text):
        dept = m.group(0).strip()
        # Clean up: remove trailing common words
        dept = re.sub(r"\s+(and|or|the|in|of|for)\s*$", "", dept, flags=re.IGNORECASE)
        key = dept.lower()
        if key not in seen and len(dept) > 10:
            seen.add(key)
            departments.append(dept)
    return departments


def extract_pdf_links(html, base_url):
    """Extract PDF links from HTML."""
    pdfs = []
    seen = set()
    for m in re.finditer(r'<a\s[^>]*href="([^"]*\.pdf[^"]*)"', html, re.IGNORECASE):
        href = m.group(1)
        full_url = urllib.parse.urljoin(base_url, href)
        if full_url not in seen:
            seen.add(full_url)
            # Try to get link text for context
            # Look for text between > and </a>
            start = m.end()
            end_tag = html.find("</a>", start)
            if end_tag != -1:
                link_text = re.sub(r"<[^>]+>", "", html[start:end_tag]).strip()
            else:
                link_text = ""
            pdfs.append({"url": full_url, "link_text": link_text})
    return pdfs


def extract_headings(html):
    """Extract h1-h6 headings from HTML."""
    headings = []
    for m in re.finditer(r"<h([1-6])[^>]*>(.*?)</h\1>", html, re.IGNORECASE | re.DOTALL):
        level = int(m.group(1))
        text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        if text:
            headings.append({"level": level, "text": text[:200]})
    return headings[:50]  # Cap at 50 headings


def extract_title(html):
    """Extract page title from HTML."""
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()[:300]
    return ""


def extract_visible_text(html):
    """Extract visible text from HTML, stripping tags and scripts."""
    # Remove script and style blocks
    text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    # Remove tags
    text = re.sub(r"<[^>]+>", " ", text)
    # Decode common entities
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    text = text.replace("&nbsp;", " ").replace("&#39;", "'").replace("&quot;", '"')
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


def crawl_page_simple(url, cache_dir):
    """Crawl a page using urllib (no JS rendering). Returns page data dict or None."""
    html = fetch_text(url, timeout=30)
    if not html:
        return None

    # Cache the HTML
    page_hash = md5_url(url)
    pages_dir = os.path.join(cache_dir, "pages")
    os.makedirs(pages_dir, exist_ok=True)
    cache_path = os.path.join(pages_dir, "%s.html" % page_hash)
    with open(cache_path, "w", encoding="utf-8") as f:
        f.write(html)

    title = extract_title(html)
    headings = extract_headings(html)
    visible_text = extract_visible_text(html)
    pdf_links = extract_pdf_links(html, url)
    departments = extract_departments(visible_text)
    classifications = classify_page(url, title, visible_text)

    return {
        "url": url,
        "title": title,
        "type": classifications[0] if classifications else "general",
        "classifications": classifications,
        "headings": headings[:20],
        "pdf_links": pdf_links,
        "departments": departments,
        "text_preview": visible_text[:500],
        "text_length": len(visible_text),
        "cached_file": cache_path,
    }


def crawl_page_playwright(url, cache_dir, browser):
    """Crawl a page using Playwright (JS rendering). Returns page data dict or None."""
    page_hash = md5_url(url)
    pages_dir = os.path.join(cache_dir, "pages")
    os.makedirs(pages_dir, exist_ok=True)
    cache_path = os.path.join(pages_dir, "%s.html" % page_hash)

    try:
        page = browser.new_page()
        page.set_extra_http_headers({"User-Agent": USER_AGENT})
        page.goto(url, timeout=30000, wait_until="domcontentloaded")
        # Wait a bit for dynamic content
        page.wait_for_timeout(2000)

        html = page.content()
        page.close()
    except Exception as e:
        log("    playwright error: %s -> %s" % (url[:80], e))
        try:
            page.close()
        except Exception:
            pass
        return None

    # Cache
    with open(cache_path, "w", encoding="utf-8") as f:
        f.write(html)

    title = extract_title(html)
    headings = extract_headings(html)
    visible_text = extract_visible_text(html)
    pdf_links = extract_pdf_links(html, url)
    departments = extract_departments(visible_text)
    classifications = classify_page(url, title, visible_text)

    return {
        "url": url,
        "title": title,
        "type": classifications[0] if classifications else "general",
        "classifications": classifications,
        "headings": headings[:20],
        "pdf_links": pdf_links,
        "departments": departments,
        "text_preview": visible_text[:500],
        "text_length": len(visible_text),
        "cached_file": cache_path,
    }


def phase_crawl(seed_data, state, single_locality=None, dry_run=False,
                max_pages=DEFAULT_MAX_PAGES, use_playwright=True):
    """Phase C: Crawl discovered pages."""
    log("=" * 60)
    log("PHASE C: Page Crawling")
    log("=" * 60)

    localities = seed_data["localities"]
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]

    # Lazy-load Playwright
    browser = None
    pw_instance = None
    if use_playwright and not dry_run:
        try:
            from playwright.sync_api import sync_playwright
            pw_instance = sync_playwright().start()
            browser = pw_instance.chromium.launch(headless=True)
            log("  Playwright loaded (headless Chromium)")
        except ImportError:
            log("  WARNING: playwright not installed, falling back to urllib")
            use_playwright = False
        except Exception as e:
            log("  WARNING: playwright launch failed (%s), falling back to urllib" % e)
            use_playwright = False

    try:
        for loc in localities:
            name = loc["name"]
            slug = make_slug(name)
            loc_state = get_locality_state(state, slug)

            if "crawl" in loc_state["phases_completed"]:
                log("  [skip] %s - already crawled" % name)
                continue

            if loc_state.get("skip"):
                log("  [skip] %s - %s" % (name, loc_state.get("skip_reason", "marked skip")))
                continue

            pages_to_crawl = loc_state.get("pages_discovered", [])
            if not pages_to_crawl:
                log("  [skip] %s - no pages discovered" % name)
                loc_state["phases_completed"].append("crawl")
                save_state(state)
                continue

            log("\n  [crawl] %s (%d pages)" % (name, len(pages_to_crawl)))

            cache_dir = os.path.join(CACHE_DIR, slug)
            crawled_pages = []
            all_pdf_links = list(loc_state.get("pdfs_discovered", []))

            for i, page_url in enumerate(pages_to_crawl[:max_pages]):
                if page_url in loc_state.get("pages_crawled", []):
                    continue

                if dry_run:
                    log("    [dry-run] Would crawl: %s" % page_url[:80])
                    continue

                log("    [%d/%d] %s" % (i + 1, len(pages_to_crawl), page_url[:80]))

                if browser:
                    page_data = crawl_page_playwright(page_url, cache_dir, browser)
                else:
                    page_data = crawl_page_simple(page_url, cache_dir)

                if page_data:
                    crawled_pages.append(page_data)
                    # Collect PDF links
                    for pdf_info in page_data.get("pdf_links", []):
                        pdf_url = pdf_info["url"]
                        if pdf_url not in all_pdf_links:
                            all_pdf_links.append(pdf_url)

                    loc_state["pages_crawled"].append(page_url)
                    save_state(state)

                time.sleep(FETCH_DELAY)

            # Update state with discovered PDFs from page crawling
            loc_state["pdfs_discovered"] = all_pdf_links

            # Save crawl results to staging
            if crawled_pages:
                append_staging({
                    "type": "crawl_result",
                    "locality": name,
                    "slug": slug,
                    "pages": crawled_pages,
                    "timestamp": datetime.now().isoformat(),
                })

            loc_state["phases_completed"].append("crawl")
            save_state(state)
            log("    Done: %d pages crawled, %d PDFs discovered" %
                (len(crawled_pages), len(all_pdf_links)))

    finally:
        if browser:
            try:
                browser.close()
            except Exception:
                pass
        if pw_instance:
            try:
                pw_instance.stop()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Phase D: PDF Download
# ---------------------------------------------------------------------------

def classify_pdf(url, link_text="", source_page_title=""):
    """Classify a PDF based on URL and context."""
    combined = "%s %s %s" % (url, link_text, source_page_title)
    for cls_name, pattern in PDF_CLASSIFICATIONS.items():
        if pattern.search(combined):
            return cls_name
    return "other"


def phase_pdfs(seed_data, state, single_locality=None, dry_run=False,
               max_pdfs=DEFAULT_MAX_PDFS):
    """Phase D: Download discovered PDFs."""
    log("=" * 60)
    log("PHASE D: PDF Download")
    log("=" * 60)

    localities = seed_data["localities"]
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]

    total_downloaded = 0
    total_bytes = 0

    for loc in localities:
        name = loc["name"]
        slug = make_slug(name)
        loc_state = get_locality_state(state, slug)

        if "pdfs" in loc_state["phases_completed"]:
            log("  [skip] %s - PDFs already downloaded" % name)
            continue

        if loc_state.get("skip"):
            log("  [skip] %s - %s" % (name, loc_state.get("skip_reason", "marked skip")))
            continue

        pdf_urls = loc_state.get("pdfs_discovered", [])
        if not pdf_urls:
            log("  [skip] %s - no PDFs discovered" % name)
            loc_state["phases_completed"].append("pdfs")
            save_state(state)
            continue

        log("\n  [pdfs] %s (%d PDFs)" % (name, len(pdf_urls)))

        pdf_dir = os.path.join(CACHE_DIR, slug, "pdfs")
        os.makedirs(pdf_dir, exist_ok=True)

        downloaded = 0
        for i, pdf_url in enumerate(pdf_urls[:max_pdfs]):
            if pdf_url in loc_state.get("pdfs_downloaded", []):
                continue

            if dry_run:
                log("    [dry-run] Would download: %s" % pdf_url[:80])
                continue

            # Derive filename from URL
            parsed = urllib.parse.urlparse(pdf_url)
            filename = os.path.basename(parsed.path)
            if not filename or not filename.lower().endswith(".pdf"):
                filename = md5_url(pdf_url) + ".pdf"
            # Sanitize filename
            filename = re.sub(r'[^\w\-.]', '_', filename)
            local_path = os.path.join(pdf_dir, filename)

            # Skip if already downloaded
            if os.path.exists(local_path):
                log("    [cached] %s" % filename)
                loc_state["pdfs_downloaded"].append(pdf_url)
                downloaded += 1
                continue

            log("    [%d/%d] %s" % (i + 1, len(pdf_urls), filename[:60]))
            file_size = download_file(pdf_url, local_path)

            if file_size is not None:
                downloaded += 1
                total_bytes += file_size
                loc_state["pdfs_downloaded"].append(pdf_url)

                classification = classify_pdf(pdf_url)

                append_staging({
                    "type": "pdf_download",
                    "locality": name,
                    "slug": slug,
                    "url": pdf_url,
                    "local_path": local_path,
                    "file_size_bytes": file_size,
                    "classification": classification,
                    "download_date": TODAY,
                })

                save_state(state)

            time.sleep(FETCH_DELAY)

        total_downloaded += downloaded
        loc_state["phases_completed"].append("pdfs")
        save_state(state)
        log("    Done: %d PDFs downloaded" % downloaded)

    log("\nPhase D complete: %d PDFs downloaded (%.1f MB)" %
        (total_downloaded, total_bytes / (1024 * 1024)))


# ---------------------------------------------------------------------------
# Phase E: Data Assembly
# ---------------------------------------------------------------------------

def phase_assemble(seed_data, state, single_locality=None):
    """Phase E: Compile final output JSON."""
    log("=" * 60)
    log("PHASE E: Data Assembly")
    log("=" * 60)

    # Load staging data
    staging_records = []
    if os.path.exists(STAGING_FILE):
        with open(STAGING_FILE, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        staging_records.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    log("  Loaded %d staging records" % len(staging_records))

    # Index staging by locality slug
    crawl_by_slug = {}
    pdfs_by_slug = {}
    for rec in staging_records:
        slug = rec.get("slug", "")
        if rec["type"] == "crawl_result":
            if slug not in crawl_by_slug:
                crawl_by_slug[slug] = []
            crawl_by_slug[slug].extend(rec.get("pages", []))
        elif rec["type"] == "pdf_download":
            if slug not in pdfs_by_slug:
                pdfs_by_slug[slug] = []
            pdfs_by_slug[slug].append(rec)

    localities_output = []
    total_pages = 0
    total_pdfs = 0
    total_departments = 0
    sites_discovered = 0

    target_localities = seed_data["localities"]
    if single_locality:
        target_localities = [l for l in target_localities if l["name"] == single_locality]

    for loc in target_localities:
        name = loc["name"]
        slug = make_slug(name)
        loc_state = get_locality_state(state, slug)

        url = loc.get("website_url", "")
        if url:
            sites_discovered += 1

        # Gather crawled pages
        pages = crawl_by_slug.get(slug, [])
        pdfs = pdfs_by_slug.get(slug, [])

        # Build page inventory
        page_inventory = []
        for p in pages:
            page_inventory.append({
                "url": p["url"],
                "title": p.get("title", ""),
                "type": p.get("type", "general"),
                "headings": [h["text"] for h in p.get("headings", [])[:10]],
            })

        # Collect departments
        departments = []
        dept_seen = set()
        for p in pages:
            for dept_name in p.get("departments", []):
                key = dept_name.lower()
                if key not in dept_seen:
                    dept_seen.add(key)
                    departments.append({
                        "name": dept_name,
                        "url": "",
                        "source_page": p["url"],
                    })

        # Classify documents
        budgets = []
        meeting_minutes = []
        agendas = []
        press_releases = []
        other_pdfs_list = []

        for pdf_rec in pdfs:
            cls = pdf_rec.get("classification", "other")
            pdf_entry = {
                "url": pdf_rec["url"],
                "local_path": pdf_rec.get("local_path", ""),
                "file_size_bytes": pdf_rec.get("file_size_bytes", 0),
                "classification": cls,
                "source_page_title": pdf_rec.get("source_page_title", ""),
                "download_date": pdf_rec.get("download_date", TODAY),
            }

            if cls == "budget":
                budgets.append(pdf_entry)
            elif cls == "meeting_minutes":
                meeting_minutes.append(pdf_entry)
            elif cls == "agenda":
                agendas.append(pdf_entry)
            elif cls == "press_release":
                press_releases.append(pdf_entry)
            else:
                other_pdfs_list.append(pdf_entry)

        # Determine crawl status
        completed_phases = loc_state.get("phases_completed", [])
        if "pdfs" in completed_phases or "crawl" in completed_phases:
            crawl_status = "completed"
        elif "sitemap" in completed_phases:
            crawl_status = "partial"
        elif "discovery" in completed_phases:
            crawl_status = "discovered"
        else:
            crawl_status = "pending"

        loc["crawl_status"] = crawl_status

        locality_record = {
            "name": name,
            "type": loc["type"],
            "website_url": url,
            "website_source": loc.get("website_source", "unknown"),
            "crawl_status": crawl_status,
            "crawl_date": TODAY,
            "site_structure": {
                "pages_discovered": len(loc_state.get("pages_discovered", [])),
                "pages_crawled": len(pages),
                "sitemap_available": loc_state.get("sitemap_available", False),
                "page_inventory": page_inventory,
            },
            "departments": departments,
            "documents": {
                "budgets": budgets,
                "meeting_minutes": meeting_minutes,
                "agendas": agendas,
                "press_releases": press_releases,
                "other_pdfs": other_pdfs_list,
            },
            "pdfs": [
                {
                    "url": p["url"],
                    "local_path": p.get("local_path", ""),
                    "file_size_bytes": p.get("file_size_bytes", 0),
                    "classification": p.get("classification", "other"),
                    "source_page_title": p.get("source_page_title", ""),
                    "download_date": p.get("download_date", TODAY),
                }
                for p in pdfs
            ],
        }

        localities_output.append(locality_record)
        total_pages += len(pages)
        total_pdfs += len(pdfs)
        total_departments += len(departments)

    # Build final output
    output = {
        "schema": "wecanvote-va-municipality-sites-v1",
        "generated": TODAY,
        "state": "Virginia",
        "summary": {
            "total_localities": len(target_localities),
            "sites_discovered": sites_discovered,
            "pages_crawled": total_pages,
            "pdfs_downloaded": total_pdfs,
            "departments_identified": total_departments,
        },
        "localities": localities_output,
    }

    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    # Update seed file crawl statuses
    save_seed(seed_data)

    log("\nAssembly complete:")
    log("  Output: %s" % OUTPUT_FILE)
    log("  Localities: %d" % len(localities_output))
    log("  Sites discovered: %d" % sites_discovered)
    log("  Pages crawled: %d" % total_pages)
    log("  PDFs downloaded: %d" % total_pdfs)
    log("  Departments: %d" % total_departments)

    return output


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Crawl Virginia municipality websites for civic data")
    parser.add_argument("--locality", type=str, default=None,
                        help="Crawl a single locality by name")
    parser.add_argument("--phase", type=str, default=None,
                        choices=["discovery", "sitemap", "crawl", "pdfs", "assemble"],
                        help="Run a single phase")
    parser.add_argument("--resume", action="store_true",
                        help="Resume from saved crawl state")
    parser.add_argument("--max-pages", type=int, default=DEFAULT_MAX_PAGES,
                        help="Max pages to crawl per locality (default %d)" % DEFAULT_MAX_PAGES)
    parser.add_argument("--max-pdfs", type=int, default=DEFAULT_MAX_PDFS,
                        help="Max PDFs to download per locality (default %d)" % DEFAULT_MAX_PDFS)
    parser.add_argument("--skip-pdfs", action="store_true",
                        help="Skip PDF download phase")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would be done without fetching")
    parser.add_argument("--no-playwright", action="store_true",
                        help="Use urllib instead of Playwright for page crawling")
    args = parser.parse_args()

    log("Virginia Municipality Website Crawler")
    log("Date: %s" % TODAY)
    log("")

    # Load seed data
    seed_data = load_seed()
    log("Loaded %d localities from %s" % (len(seed_data["localities"]), SEED_FILE))

    # Load or initialize state
    if args.resume:
        state = load_state()
        log("Resuming from saved state (%d locality records)" %
            len(state.get("localities", {})))
    else:
        state = load_state()  # Still load to not lose progress
        if not state["localities"]:
            log("Starting fresh crawl")
        else:
            log("Found existing state (%d locality records)" %
                len(state["localities"]))

    os.makedirs(CACHE_DIR, exist_ok=True)

    # Determine which phases to run
    phases_to_run = []
    if args.phase:
        phases_to_run = [args.phase]
    else:
        phases_to_run = ["discovery", "sitemap", "crawl"]
        if not args.skip_pdfs:
            phases_to_run.append("pdfs")
        phases_to_run.append("assemble")

    # Run phases
    if "discovery" in phases_to_run:
        phase_discovery(seed_data, state,
                        single_locality=args.locality,
                        dry_run=args.dry_run)

    if "sitemap" in phases_to_run:
        phase_sitemap(seed_data, state,
                      single_locality=args.locality,
                      dry_run=args.dry_run,
                      max_pages=args.max_pages)

    if "crawl" in phases_to_run:
        phase_crawl(seed_data, state,
                    single_locality=args.locality,
                    dry_run=args.dry_run,
                    max_pages=args.max_pages,
                    use_playwright=not args.no_playwright)

    if "pdfs" in phases_to_run:
        phase_pdfs(seed_data, state,
                   single_locality=args.locality,
                   dry_run=args.dry_run,
                   max_pdfs=args.max_pdfs)

    if "assemble" in phases_to_run:
        phase_assemble(seed_data, state,
                       single_locality=args.locality)

    log("\nDone.")


if __name__ == "__main__":
    main()
