"""Find zoning ordinances on code hosting platforms.

Strategy cascade:
  1. Municode — Render ToC, navigate to Zoning chapter
  2. American Legal / eCode360 — Similar ToC navigation
  3. Legistar Matters API — Query recent zoning ordinance amendments
  4. Direct PDF search — Links matching "zoning ordinance" on department pages
  5. Google fallback (optional)
"""
from __future__ import annotations

import logging
import re
import urllib.parse

from crawler.analysis.html_extract import extract_links, extract_pdf_links
from crawler.fetching.http_client import TieredHttpClient

from .schemas import OrdinanceInfo, SiteReconResult, ZoningDocument

log = logging.getLogger(__name__)

# ── Zoning chapter detection patterns ────────────────────────────────────

_ZONING_CHAPTER_TEXT = re.compile(
    r"\bzoning\b|land\s*use|land\s*development|"
    r"unified\s*development\s*ordinance|"
    r"development\s*code|zoning\s*regulations",
    re.IGNORECASE,
)

_ZONING_TOC_LINK = re.compile(
    r"(?:title|chapter|article|part|division)\s*\d*\s*[-:.]?\s*zoning",
    re.IGNORECASE,
)


def find_ordinances(
    recon: SiteReconResult,
    http: TieredHttpClient,
    entity_name: str = "",
    state_code: str = "",
) -> tuple[list[OrdinanceInfo], list[ZoningDocument]]:
    """Find zoning ordinances using a cascade of strategies.

    Returns:
        Tuple of (ordinance info list, additional document list).
    """
    ordinances: list[OrdinanceInfo] = []
    documents: list[ZoningDocument] = []

    # Try each code hosting platform detected in recon
    for code_host in recon.code_hosting_urls:
        platform = code_host.platform.lower()

        if platform == "municode":
            info, docs = _crawl_municode(code_host.url, http, entity_name)
        elif platform == "amlegal":
            info, docs = _crawl_amlegal(code_host.url, http, entity_name)
        elif platform == "ecode360":
            info, docs = _crawl_ecode360(code_host.url, http, entity_name)
        elif platform in ("sterling", "qcode", "generalcode"):
            info, docs = _crawl_generic_code(code_host.url, http, entity_name, platform)
        else:
            continue

        if info:
            ordinances.append(info)
        documents.extend(docs)

    # Probe Municode library when no code hosting detected
    if not recon.code_hosting_urls and state_code:
        mc_info, mc_docs = _probe_municode_library(entity_name, state_code, http)
        if mc_info:
            ordinances.append(mc_info)
        documents.extend(mc_docs)

    # Try Legistar if detected
    if "Legistar" in recon.platforms_detected:
        legistar_docs = _query_legistar_zoning(recon.homepage_url, http, entity_name)
        documents.extend(legistar_docs)

    # Direct PDF search on department pages for "zoning ordinance"
    direct_docs = _direct_pdf_search(recon, http, entity_name)
    documents.extend(direct_docs)

    log.info(
        "%s: ordinance finder found %d ordinances, %d documents",
        entity_name, len(ordinances), len(documents),
    )

    return ordinances, documents


def _crawl_municode(
    url: str,
    http: TieredHttpClient,
    entity_name: str,
) -> tuple[OrdinanceInfo | None, list[ZoningDocument]]:
    """Crawl Municode ToC to find zoning chapter."""
    documents: list[ZoningDocument] = []
    info = OrdinanceInfo(platform="Municode", url=url, codified=True, searchable=True)

    try:
        resp = http.get(url, timeout=30)
        if resp.status_code >= 400:
            return info, documents
        html = resp.text
    except Exception as exc:
        log.debug("%s: municode fetch failed: %s", entity_name, exc)
        return info, documents

    info.toc_url = url

    # Look for zoning chapter links in the ToC
    zoning_url = _find_zoning_chapter_url(html, url)
    if zoning_url:
        info.zoning_chapter_url = zoning_url
        log.info("%s: Municode zoning chapter at %s", entity_name, zoning_url)

        # Fetch the zoning chapter page for sub-links and PDFs
        try:
            resp2 = http.get(zoning_url, timeout=30)
            if resp2.status_code < 400:
                pdfs = extract_pdf_links(resp2.text, zoning_url)
                for pdf in pdfs:
                    documents.append(ZoningDocument(
                        url=pdf["url"],
                        link_text=pdf.get("link_text", ""),
                        source_page=zoning_url,
                        classification="ordinance",
                        relevance_score=5.0,
                    ))
        except Exception:
            pass

    return info, documents


def _crawl_amlegal(
    url: str,
    http: TieredHttpClient,
    entity_name: str,
) -> tuple[OrdinanceInfo | None, list[ZoningDocument]]:
    """Crawl American Legal Publishing ToC."""
    documents: list[ZoningDocument] = []
    info = OrdinanceInfo(platform="AMLegal", url=url, codified=True, searchable=True)

    try:
        resp = http.get(url, timeout=30)
        if resp.status_code >= 400:
            return info, documents
        html = resp.text
    except Exception:
        return info, documents

    info.toc_url = url
    zoning_url = _find_zoning_chapter_url(html, url)
    if zoning_url:
        info.zoning_chapter_url = zoning_url
        log.info("%s: AMLegal zoning chapter at %s", entity_name, zoning_url)

    return info, documents


def _crawl_ecode360(
    url: str,
    http: TieredHttpClient,
    entity_name: str,
) -> tuple[OrdinanceInfo | None, list[ZoningDocument]]:
    """Crawl eCode360 ToC."""
    documents: list[ZoningDocument] = []
    info = OrdinanceInfo(platform="eCode360", url=url, codified=True, searchable=True)

    try:
        resp = http.get(url, timeout=30)
        if resp.status_code >= 400:
            return info, documents
        html = resp.text
    except Exception:
        return info, documents

    info.toc_url = url
    zoning_url = _find_zoning_chapter_url(html, url)
    if zoning_url:
        info.zoning_chapter_url = zoning_url
        log.info("%s: eCode360 zoning chapter at %s", entity_name, zoning_url)

    return info, documents


def _crawl_generic_code(
    url: str,
    http: TieredHttpClient,
    entity_name: str,
    platform: str,
) -> tuple[OrdinanceInfo | None, list[ZoningDocument]]:
    """Crawl a generic code hosting platform."""
    documents: list[ZoningDocument] = []
    info = OrdinanceInfo(
        platform=platform.title(),
        url=url,
        codified=True,
        searchable=True,
    )

    try:
        resp = http.get(url, timeout=30)
        if resp.status_code >= 400:
            return info, documents
        html = resp.text
    except Exception:
        return info, documents

    info.toc_url = url
    zoning_url = _find_zoning_chapter_url(html, url)
    if zoning_url:
        info.zoning_chapter_url = zoning_url

    return info, documents


def _query_legistar_zoning(
    homepage_url: str,
    http: TieredHttpClient,
    entity_name: str,
) -> list[ZoningDocument]:
    """Query Legistar Matters API for zoning-related ordinances.

    Avoids the full event enumeration (15-min problem) by querying
    only MatterTypeName 'Ordinance' with a zoning filter, limit 100.
    """
    documents: list[ZoningDocument] = []

    # Try to find the Legistar client name from the homepage
    parsed = urllib.parse.urlparse(homepage_url)
    domain = parsed.netloc.lower()
    # Common pattern: city name is used as the Legistar client
    # e.g., "richmond" for Richmond, VA
    client = domain.split(".")[0]
    if client in ("www", ""):
        return documents

    api_base = f"https://webapi.legistar.com/v1/{client}"
    api_url = (
        f"{api_base}/Matters"
        f"?$filter=MatterTypeName eq 'Ordinance'"
        f"&$orderby=MatterIntroDate desc"
        f"&$top=100"
        f"&$select=MatterId,MatterFile,MatterName,MatterTitle,MatterIntroDate"
    )

    try:
        resp = http.get(api_url, timeout=30)
        if resp.status_code >= 400:
            return documents

        matters = resp.json()
        if not isinstance(matters, list):
            return documents

        for matter in matters:
            title = matter.get("MatterTitle", "") or matter.get("MatterName", "")
            if _ZONING_CHAPTER_TEXT.search(title):
                matter_id = matter.get("MatterId")
                if matter_id:
                    # Get attachments for this matter
                    att_url = f"{api_base}/Matters/{matter_id}/Attachments"
                    try:
                        att_resp = http.get(att_url, timeout=15)
                        if att_resp.status_code < 400:
                            attachments = att_resp.json()
                            for att in attachments:
                                link = att.get("MatterAttachmentHyperlink", "")
                                if link:
                                    documents.append(ZoningDocument(
                                        url=link,
                                        link_text=att.get("MatterAttachmentName", ""),
                                        source_page=api_url,
                                        classification="ordinance",
                                        relevance_score=4.0,
                                    ))
                    except Exception:
                        pass

    except Exception as exc:
        log.debug("%s: Legistar query failed: %s", entity_name, exc)

    if documents:
        log.info(
            "%s: Legistar returned %d zoning documents",
            entity_name, len(documents),
        )

    return documents


def _direct_pdf_search(
    recon: SiteReconResult,
    http: TieredHttpClient,
    entity_name: str,
) -> list[ZoningDocument]:
    """Search department pages for direct zoning ordinance PDF links."""
    documents: list[ZoningDocument] = []
    seen: set[str] = set()

    for dept_url in recon.zoning_department_urls[:5]:  # Limit to first 5 dept pages
        try:
            resp = http.get(dept_url, timeout=30)
            if resp.status_code >= 400:
                continue
            pdfs = extract_pdf_links(resp.text, dept_url)
            for pdf in pdfs:
                url = pdf["url"]
                link_text = pdf.get("link_text", "")
                combined = f"{url} {link_text}"
                if _ZONING_CHAPTER_TEXT.search(combined) and url not in seen:
                    seen.add(url)
                    documents.append(ZoningDocument(
                        url=url,
                        link_text=link_text,
                        source_page=dept_url,
                        classification="ordinance",
                        relevance_score=3.0,
                    ))
        except Exception:
            continue

    return documents


def _probe_municode_library(
    entity_name: str,
    state_code: str,
    http: TieredHttpClient,
) -> tuple[OrdinanceInfo | None, list[ZoningDocument]]:
    """Probe Municode library for an entity that wasn't detected during recon.

    Builds URL like ``https://library.municode.com/va/richmond`` and checks if
    the page exists.  If it does, extract zoning chapter and PDF links.
    """
    documents: list[ZoningDocument] = []

    # Build slug: strip "city of"/"county of" prefix, lowercase, spaces → underscores
    slug = re.sub(r"^(?:city|town|village|county)\s+of\s+", "", entity_name, flags=re.I)
    slug = slug.strip().lower().replace(" ", "_")

    state_abbr = state_code.lower()
    url = f"https://library.municode.com/{state_abbr}/{slug}"

    try:
        resp = http.get(url, timeout=30)
        if resp.status_code >= 400:
            return None, documents
    except Exception:
        return None, documents

    html = resp.text
    info = OrdinanceInfo(platform="Municode", url=url, codified=True, searchable=True)
    info.toc_url = url

    log.info("%s: Municode library probe hit at %s", entity_name, url)

    # Look for zoning chapter
    zoning_url = _find_zoning_chapter_url(html, url)
    if zoning_url:
        info.zoning_chapter_url = zoning_url
        log.info("%s: Municode zoning chapter at %s", entity_name, zoning_url)

        # Fetch zoning chapter for PDF links
        try:
            resp2 = http.get(zoning_url, timeout=30)
            if resp2.status_code < 400:
                pdfs = extract_pdf_links(resp2.text, zoning_url)
                for pdf in pdfs:
                    documents.append(ZoningDocument(
                        url=pdf["url"],
                        link_text=pdf.get("link_text", ""),
                        source_page=zoning_url,
                        classification="ordinance",
                        relevance_score=5.0,
                    ))
        except Exception:
            pass

    return info, documents


def _find_zoning_chapter_url(html: str, base_url: str) -> str:
    """Find a zoning chapter link in a code hosting ToC page.

    Looks for anchor links whose text matches zoning patterns.
    """
    for m in re.finditer(
        r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>',
        html,
        re.IGNORECASE | re.DOTALL,
    ):
        href = m.group(1)
        link_text = re.sub(r"<[^>]+>", "", m.group(2)).strip()

        if _ZONING_TOC_LINK.search(link_text) or (
            _ZONING_CHAPTER_TEXT.search(link_text)
            and len(link_text) < 100
        ):
            return urllib.parse.urljoin(base_url, href)

    return ""
