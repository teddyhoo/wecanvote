"""Focused BFS crawler from zoning department pages."""
from __future__ import annotations

import logging
import re
import urllib.parse
from collections import deque
from dataclasses import dataclass, field

from crawler.analysis.html_extract import extract_links, extract_pdf_links
from crawler.fetching.http_client import TieredHttpClient

from .schemas import SiteReconResult, ZoningDocument

log = logging.getLogger(__name__)

# ── Document hosting URL patterns (serve PDFs without .pdf extension) ────

_DOC_HOSTING_PATTERNS: list[re.Pattern] = [
    re.compile(r"/DocumentCenter/View/\d+", re.IGNORECASE),
    re.compile(r"/AgendaCenter/[^\"'<>\s]+", re.IGNORECASE),
    re.compile(r"/Archive\.aspx\?", re.IGNORECASE),
    re.compile(r"/ViewFile/Item/\d+", re.IGNORECASE),
    re.compile(r"/ArchiveCenter/ViewFile/Item/\d+", re.IGNORECASE),
    # Sitefinity CMS serves PDFs without .pdf extension
    re.compile(r"/docs/default-source/[^\"'<>\s]+", re.IGNORECASE),
]

# ── Relevance scoring ────────────────────────────────────────────────────

# Terms and their relevance boost for deciding which links to follow
_TERM_SCORES: list[tuple[re.Pattern, int]] = [
    # +3: core zoning terms
    (re.compile(r"zoning|rezoning|variance|board\s*of\s*zoning|zoning\s*map",
                re.IGNORECASE), 3),
    # +2: related planning terms
    (re.compile(r"planning|ordinance|comprehensive\s*plan|community\s*development|"
                r"land\s*use|zoning\s*code|municipal\s*code|code\s*of\s*ordinances",
                re.IGNORECASE), 2),
    # +1: adjacent terms
    (re.compile(r"permit|application|staff\s*report|subdivision|"
                r"conditional\s*use|special\s*exception|site\s*plan|"
                r"development\s*review|plat|annexation",
                re.IGNORECASE), 1),
    # -2: date patterns (news articles, meeting minutes)
    (re.compile(r"\b(?:january|february|march|april|may|june|july|august|"
                r"september|october|november|december)\s+\d{1,2},?\s+20\d{2}\b",
                re.IGNORECASE), -2),
]

# Minimum relevance score to follow a link
_FOLLOW_THRESHOLD = 2

# Default crawl limits
DEFAULT_MAX_PAGES = 50
DEFAULT_MAX_DEPTH = 3


@dataclass
class _CrawlItem:
    """A URL queued for crawling with metadata."""
    url: str
    depth: int
    relevance: int = 0
    source_url: str = ""


@dataclass
class NavigatorResult:
    """Results from focused BFS navigation."""
    pages_visited: int = 0
    pdf_docs: list[ZoningDocument] = field(default_factory=list)
    zoning_pages: list[str] = field(default_factory=list)


def score_link(url: str, link_text: str) -> int:
    """Score a link's relevance based on URL + link text."""
    combined = f"{url} {link_text}"
    score = 0
    for pattern, points in _TERM_SCORES:
        if pattern.search(combined):
            score += points
    return score


def navigate_zoning_pages(
    recon: SiteReconResult,
    http: TieredHttpClient,
    *,
    max_pages: int = DEFAULT_MAX_PAGES,
    max_depth: int = DEFAULT_MAX_DEPTH,
    follow_threshold: int = _FOLLOW_THRESHOLD,
) -> NavigatorResult:
    """Focused BFS from department pages, collecting PDF links.

    Args:
        recon: Site reconnaissance result with seed URLs.
        http: HTTP client for fetching pages.
        max_pages: Maximum pages to visit per entity.
        max_depth: Maximum depth from seed URLs.

    Returns:
        NavigatorResult with discovered PDFs and visited pages.
    """
    result = NavigatorResult()

    if not recon.zoning_department_urls:
        log.debug("%s: no department URLs to navigate", recon.entity_name)
        return result

    # Use Playwright for page fetches when site blocks tier 1 requests
    use_playwright = recon.playwright_required and http.max_tier >= 3

    # Determine same-domain constraint
    homepage_domain = _extract_domain(recon.homepage_url)

    # Initialize BFS queue with seed URLs
    queue: deque[_CrawlItem] = deque()
    visited: set[str] = set()
    seen_pdfs: set[str] = set()

    for url in recon.zoning_department_urls:
        normalized = _normalize_url(url)
        if normalized not in visited:
            queue.append(_CrawlItem(url=url, depth=0, relevance=3))
            visited.add(normalized)

    while queue and result.pages_visited < max_pages:
        item = queue.popleft()

        # Fetch the page — use Playwright if site requires it
        try:
            if use_playwright:
                status, html = _playwright_fetch(item.url, http)
                if not status or status >= 400 or not html:
                    continue
            else:
                resp = http.get(item.url, timeout=30)
                if resp.status_code >= 400:
                    continue
                html = resp.text
        except Exception:
            continue

        result.pages_visited += 1
        result.zoning_pages.append(item.url)

        # Extract PDF links from this page (explicit .pdf hrefs)
        pdfs = extract_pdf_links(html, item.url)
        for pdf in pdfs:
            pdf_url = pdf["url"]
            if pdf_url not in seen_pdfs:
                seen_pdfs.add(pdf_url)
                link_text = pdf.get("link_text", "")
                relevance = score_link(pdf_url, link_text)
                result.pdf_docs.append(ZoningDocument(
                    url=pdf_url,
                    link_text=link_text,
                    source_page=item.url,
                    relevance_score=relevance,
                ))

        # Extract document hosting links (DocumentCenter, etc. — no .pdf ext)
        doc_links = _extract_doc_hosting_links(html, item.url)
        for doc_url, link_text in doc_links:
            if doc_url not in seen_pdfs:
                seen_pdfs.add(doc_url)
                relevance = score_link(doc_url, link_text)
                result.pdf_docs.append(ZoningDocument(
                    url=doc_url,
                    link_text=link_text,
                    source_page=item.url,
                    relevance_score=relevance,
                ))

        # Don't go deeper than max_depth
        if item.depth >= max_depth:
            continue

        # Extract and score child links for further crawling
        child_links = extract_links(html, item.url)
        candidates: list[_CrawlItem] = []

        for link in child_links:
            normalized = _normalize_url(link)
            if normalized in visited:
                continue

            # Same domain only
            if _extract_domain(link) != homepage_domain:
                continue

            # Score the link
            # Find link text from HTML for better scoring
            link_text = _find_link_text(html, link, item.url)
            relevance = score_link(link, link_text)

            if relevance >= follow_threshold:
                visited.add(normalized)
                candidates.append(_CrawlItem(
                    url=link,
                    depth=item.depth + 1,
                    relevance=relevance,
                    source_url=item.url,
                ))

        # Sort by relevance descending so highest-relevance pages crawled first
        candidates.sort(key=lambda c: c.relevance, reverse=True)
        queue.extend(candidates)

    log.info(
        "%s: navigator visited %d pages, found %d PDFs",
        recon.entity_name,
        result.pages_visited,
        len(result.pdf_docs),
    )

    return result


def _extract_domain(url: str) -> str:
    """Extract domain from URL, stripping www. prefix."""
    try:
        parsed = urllib.parse.urlparse(url)
        domain = parsed.netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        return domain
    except Exception:
        return ""


def _normalize_url(url: str) -> str:
    """Normalize URL for deduplication (strip fragment, trailing slash)."""
    try:
        parsed = urllib.parse.urlparse(url)
        path = parsed.path.rstrip("/")
        return f"{parsed.scheme}://{parsed.netloc}{path}".lower()
    except Exception:
        return url.lower()


def _find_link_text(html: str, target_url: str, base_url: str) -> str:
    """Find the link text for a URL in the HTML."""
    for m in re.finditer(
        r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>',
        html,
        re.IGNORECASE | re.DOTALL,
    ):
        href = m.group(1)
        resolved = urllib.parse.urljoin(base_url, href)
        if resolved == target_url:
            return re.sub(r"<[^>]+>", "", m.group(2)).strip()
    return ""


def _extract_doc_hosting_links(
    html: str, base_url: str,
) -> list[tuple[str, str]]:
    """Extract document hosting links that serve PDFs without .pdf extension.

    Matches patterns like /DocumentCenter/View/12345, /AgendaCenter/*, etc.

    Returns list of (url, link_text) tuples.
    """
    results: list[tuple[str, str]] = []
    seen: set[str] = set()

    for m in re.finditer(
        r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>',
        html,
        re.IGNORECASE | re.DOTALL,
    ):
        href = m.group(1)
        for pattern in _DOC_HOSTING_PATTERNS:
            if pattern.search(href):
                full_url = urllib.parse.urljoin(base_url, href)
                if full_url not in seen:
                    seen.add(full_url)
                    link_text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                    results.append((full_url, link_text))
                break

    return results


def _playwright_fetch(
    url: str,
    http: TieredHttpClient,
) -> tuple[int, str]:
    """Fetch a URL using Playwright (tier 3) directly.

    Returns:
        Tuple of (status_code, html_text). Returns (0, "") on failure.
    """
    try:
        resp = http._dispatch(3, "GET", url, timeout=30)
        return resp.status_code, resp.text
    except ImportError:
        log.debug("Playwright not available for fallback fetch")
        return 0, ""
    except Exception as exc:
        log.debug("Playwright fetch failed for %s: %s", url, exc)
        return 0, ""
