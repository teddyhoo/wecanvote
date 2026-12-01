"""Enhanced crawl strategies for entities where the standard pipeline returns 0 results.

Five supplementary strategies that discover documents the homepage-only
analysis misses:

1. Deep Link Explorer      — follow governance/about links one level deep
2. Document Center Probe   — try known document center paths
3. CMS-Aware Paths         — try CMS-specific document paths
4. Sitemap Document Discovery — parse sitemap.xml for civic document URLs
5. Link-Text Heuristic     — follow links matching civic terms
"""
from __future__ import annotations

import logging
import re
import urllib.parse
from typing import Any, Optional, TYPE_CHECKING

from crawler.analysis.html_extract import extract_pdf_links, extract_links
from crawler.fetching.sitemap import parse_sitemap_xml

if TYPE_CHECKING:
    from crawler.fetching.http_client import TieredHttpClient

log = logging.getLogger(__name__)

# ── Strategy 1: Deep Link Patterns ──────────────────────────────────────────

DEEP_LINK_PATTERNS = re.compile(
    r"about|governance|government|departments|investor.?relations|"
    r"publications|resources|board|council|commission|transparency|"
    r"administration|officials|elected|leadership|public.?info",
    re.IGNORECASE,
)

# ── Strategy 2: Known document center paths ─────────────────────────────────

DOCUMENT_CENTER_PATHS = [
    "/DocumentCenter",
    "/DocumentCenter/Index/",
    "/documents",
    "/document-library",
    "/ArchiveCenter",
    "/AgendaCenter",
    "/Publications",
    "/Resources",
    "/public-documents",
    "/reports",
    "/financial-reports",
    "/investor-relations",
    "/transparency",
]

# ── Strategy 3: CMS-specific paths ─────────────────────────────────────────

CMS_DOCUMENT_PATHS: dict[str, list[str]] = {
    "CivicEngage": [
        "/DocumentCenter/Index/",
        "/AgendaCenter",
        "/ArchiveCenter",
        "/FAQ.aspx",
    ],
    "CivicPlus": [
        "/DocumentCenter/Index/",
        "/AgendaCenter",
    ],
    "WordPress": [
        "/wp-content/uploads/",
        "/documents/",
        "/meetings/",
    ],
    "Drupal": [
        "/sites/default/files/",
        "/documents",
        "/media/documents",
    ],
    "Granicus": [
        "/meetings",
        "/boards-and-commissions",
    ],
}

# ── Strategy 5: Civic link-text terms ───────────────────────────────────────

CIVIC_LINK_TERMS = re.compile(
    r"\b(?:budget|finance|audit|zoning|planning|minutes|agenda|"
    r"ordinance|quarterly.?report|annual.?report|comprehensive.?plan|"
    r"capital.?improvement|strategic.?plan|financial.?statement|"
    r"board.?packet|meeting.?packet|staff.?report|public.?hearing|"
    r"resolution|proclamation|code.?of.?ordinances|municipal.?code)\b",
    re.IGNORECASE,
)

# ── Sitemap relevance scoring ───────────────────────────────────────────────

_SITEMAP_RELEVANCE_TERMS = [
    "meeting", "agenda", "minutes", "budget", "finance", "zoning",
    "planning", "ordinance", "resolution", "board", "council",
    "commission", "document", "report", "audit", "transparency",
]


def _score_sitemap_url(url: str) -> float:
    """Score a sitemap URL for civic document relevance (0-1)."""
    lower = url.lower()
    score = 0.0
    for term in _SITEMAP_RELEVANCE_TERMS:
        if term in lower:
            score += 0.15
    if lower.endswith(".pdf"):
        score += 0.2
    return min(score, 1.0)


# ── EnhancedCrawler ─────────────────────────────────────────────────────────

class EnhancedCrawler:
    """Run supplementary crawl strategies when standard pipeline returns 0 results."""

    def __init__(
        self,
        http_client: "TieredHttpClient",
        *,
        max_deep_links: int = 15,
        max_civic_links: int = 20,
        request_timeout: int = 30,
    ):
        self.http = http_client
        self.max_deep_links = max_deep_links
        self.max_civic_links = max_civic_links
        self.timeout = request_timeout

    def discover(
        self,
        base_url: str,
        nav_links: list[dict[str, Any]],
        cms: Optional[str] = None,
        *,
        strategies: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        """Run enhanced discovery strategies.

        Args:
            base_url: Entity homepage URL.
            nav_links: Navigation links already extracted from homepage.
            cms: Detected CMS name (if any).
            strategies: Which strategies to run (default: all).

        Returns:
            {
                "meeting_urls": [...],
                "budget_urls": [...],
                "document_urls": [...],  # PDF links discovered
                "strategies_run": [...],
                "strategies_found": {...},  # strategy → count
            }
        """
        all_strategies = strategies or [
            "deep_links", "document_center", "cms_paths",
            "sitemap", "link_text_heuristic",
        ]

        meeting_urls: list[str] = []
        budget_urls: list[str] = []
        document_urls: list[dict[str, Any]] = []
        strategies_found: dict[str, int] = {}
        seen_urls: set[str] = set()

        for strategy in all_strategies:
            try:
                if strategy == "deep_links":
                    result = self._strategy_deep_links(base_url, nav_links)
                elif strategy == "document_center":
                    result = self._strategy_document_center(base_url)
                elif strategy == "cms_paths":
                    result = self._strategy_cms_paths(base_url, cms)
                elif strategy == "sitemap":
                    result = self._strategy_sitemap(base_url)
                elif strategy == "link_text_heuristic":
                    result = self._strategy_link_text(base_url, nav_links)
                else:
                    continue

                new_docs = 0
                for doc in result.get("documents", []):
                    if doc["url"] not in seen_urls:
                        seen_urls.add(doc["url"])
                        document_urls.append(doc)
                        new_docs += 1

                for url in result.get("meeting_urls", []):
                    if url not in seen_urls:
                        seen_urls.add(url)
                        meeting_urls.append(url)

                for url in result.get("budget_urls", []):
                    if url not in seen_urls:
                        seen_urls.add(url)
                        budget_urls.append(url)

                strategies_found[strategy] = new_docs
                log.info(
                    "  Enhanced strategy '%s': %d new documents",
                    strategy, new_docs,
                )

            except Exception as exc:
                log.warning("  Enhanced strategy '%s' failed: %s", strategy, exc)
                strategies_found[strategy] = 0

        return {
            "meeting_urls": meeting_urls,
            "budget_urls": budget_urls,
            "document_urls": document_urls,
            "strategies_run": all_strategies,
            "strategies_found": strategies_found,
        }

    # ── Strategy 1: Deep Link Explorer ───────────────────────────────

    def _strategy_deep_links(
        self,
        base_url: str,
        nav_links: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Follow governance/about links one level deep."""
        documents: list[dict[str, Any]] = []
        meeting_urls: list[str] = []
        budget_urls: list[str] = []

        # Find deep links from nav
        deep_links: list[str] = []
        for link in nav_links:
            text = link.get("text", "")
            href = link.get("href", "")
            if DEEP_LINK_PATTERNS.search(text) and href:
                deep_links.append(href)

        # Cap to prevent over-crawling
        deep_links = deep_links[:self.max_deep_links]

        for link_url in deep_links:
            try:
                resp = self.http.get(link_url, timeout=self.timeout)
                if resp.status_code != 200:
                    continue
                html = resp.text

                # Extract PDFs
                pdfs = extract_pdf_links(html, link_url)
                for pdf in pdfs:
                    documents.append({
                        "url": pdf["url"],
                        "link_text": pdf.get("link_text", ""),
                        "source": f"deep_link:{link_url}",
                    })

                # Look for meeting/budget links on this page
                page_links = extract_links(html, link_url)
                for purl in page_links:
                    lower = purl.lower()
                    if any(t in lower for t in ("agenda", "minutes", "meeting")):
                        meeting_urls.append(purl)
                    elif any(t in lower for t in ("budget", "finance", "audit", "cafr")):
                        budget_urls.append(purl)

            except Exception:
                continue

        return {
            "documents": documents,
            "meeting_urls": meeting_urls,
            "budget_urls": budget_urls,
        }

    # ── Strategy 2: Document Center Probe ────────────────────────────

    def _strategy_document_center(
        self,
        base_url: str,
    ) -> dict[str, Any]:
        """Try known document center paths."""
        documents: list[dict[str, Any]] = []
        parsed = urllib.parse.urlparse(base_url)
        origin = f"{parsed.scheme}://{parsed.netloc}"

        for path in DOCUMENT_CENTER_PATHS:
            url = origin + path
            try:
                resp = self.http.get(url, timeout=self.timeout)
                if resp.status_code != 200:
                    continue

                pdfs = extract_pdf_links(resp.text, url)
                for pdf in pdfs:
                    documents.append({
                        "url": pdf["url"],
                        "link_text": pdf.get("link_text", ""),
                        "source": f"document_center:{path}",
                    })

                if pdfs:
                    log.debug("  Document center found at %s (%d PDFs)", url, len(pdfs))

            except Exception:
                continue

        return {"documents": documents, "meeting_urls": [], "budget_urls": []}

    # ── Strategy 3: CMS-Aware Paths ──────────────────────────────────

    def _strategy_cms_paths(
        self,
        base_url: str,
        cms: Optional[str],
    ) -> dict[str, Any]:
        """Try CMS-specific document paths."""
        documents: list[dict[str, Any]] = []

        if not cms:
            return {"documents": documents, "meeting_urls": [], "budget_urls": []}

        paths = CMS_DOCUMENT_PATHS.get(cms, [])
        if not paths:
            # Try partial match
            for cms_name, cms_paths in CMS_DOCUMENT_PATHS.items():
                if cms_name.lower() in cms.lower() or cms.lower() in cms_name.lower():
                    paths = cms_paths
                    break

        if not paths:
            return {"documents": documents, "meeting_urls": [], "budget_urls": []}

        parsed = urllib.parse.urlparse(base_url)
        origin = f"{parsed.scheme}://{parsed.netloc}"

        for path in paths:
            url = origin + path
            try:
                resp = self.http.get(url, timeout=self.timeout)
                if resp.status_code != 200:
                    continue

                pdfs = extract_pdf_links(resp.text, url)
                for pdf in pdfs:
                    documents.append({
                        "url": pdf["url"],
                        "link_text": pdf.get("link_text", ""),
                        "source": f"cms_path:{cms}:{path}",
                    })

            except Exception:
                continue

        return {"documents": documents, "meeting_urls": [], "budget_urls": []}

    # ── Strategy 4: Sitemap Document Discovery ───────────────────────

    def _strategy_sitemap(
        self,
        base_url: str,
    ) -> dict[str, Any]:
        """Fetch and parse sitemap.xml for civic document URLs."""
        documents: list[dict[str, Any]] = []
        meeting_urls: list[str] = []
        budget_urls: list[str] = []

        parsed = urllib.parse.urlparse(base_url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        sitemap_url = origin + "/sitemap.xml"

        try:
            resp = self.http.get(sitemap_url, timeout=self.timeout)
            if resp.status_code != 200:
                return {"documents": [], "meeting_urls": [], "budget_urls": []}
        except Exception:
            return {"documents": [], "meeting_urls": [], "budget_urls": []}

        page_urls, sub_sitemaps = parse_sitemap_xml(resp.text, sitemap_url)

        # Also fetch sub-sitemaps (up to 5)
        for sub_url in sub_sitemaps[:5]:
            try:
                sub_resp = self.http.get(sub_url, timeout=self.timeout)
                if sub_resp.status_code == 200:
                    sub_pages, _ = parse_sitemap_xml(sub_resp.text, sub_url)
                    page_urls.extend(sub_pages)
            except Exception:
                continue

        # Score and filter URLs
        for url in page_urls:
            score = _score_sitemap_url(url)
            if score < 0.15:
                continue

            lower = url.lower()
            if lower.endswith(".pdf"):
                documents.append({
                    "url": url,
                    "link_text": "",
                    "source": "sitemap",
                    "relevance_score": score,
                })
            elif any(t in lower for t in ("agenda", "minutes", "meeting")):
                meeting_urls.append(url)
            elif any(t in lower for t in ("budget", "finance", "audit")):
                budget_urls.append(url)

        return {
            "documents": documents,
            "meeting_urls": meeting_urls,
            "budget_urls": budget_urls,
        }

    # ── Strategy 5: Link-Text Heuristic ──────────────────────────────

    def _strategy_link_text(
        self,
        base_url: str,
        nav_links: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Follow homepage links whose text matches civic terms."""
        documents: list[dict[str, Any]] = []
        meeting_urls: list[str] = []
        budget_urls: list[str] = []

        civic_links: list[str] = []
        for link in nav_links:
            text = link.get("text", "")
            href = link.get("href", "")
            if CIVIC_LINK_TERMS.search(text) and href:
                civic_links.append(href)

        # Cap to prevent excessive crawling
        civic_links = civic_links[:self.max_civic_links]

        for link_url in civic_links:
            try:
                resp = self.http.get(link_url, timeout=self.timeout)
                if resp.status_code != 200:
                    continue
                html = resp.text

                pdfs = extract_pdf_links(html, link_url)
                for pdf in pdfs:
                    documents.append({
                        "url": pdf["url"],
                        "link_text": pdf.get("link_text", ""),
                        "source": f"link_text:{link_url}",
                    })

                # Categorize the page itself
                lower = link_url.lower()
                if any(t in lower for t in ("agenda", "minutes", "meeting")):
                    meeting_urls.append(link_url)
                elif any(t in lower for t in ("budget", "finance", "audit")):
                    budget_urls.append(link_url)

            except Exception:
                continue

        return {
            "documents": documents,
            "meeting_urls": meeting_urls,
            "budget_urls": budget_urls,
        }


# ── Entity Override Loader ───────────────────────────────────────────────────

def load_entity_overrides(overrides_dir: str | Path) -> dict[str, dict[str, Any]]:
    """Load entity override JSON files from the overrides directory.

    Returns dict mapping entity_name → override config.
    """
    import json
    from pathlib import Path

    overrides_dir = Path(overrides_dir)
    all_overrides: dict[str, dict[str, Any]] = {}

    if not overrides_dir.is_dir():
        return all_overrides

    for json_file in overrides_dir.glob("*.json"):
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                all_overrides.update(data)
        except (json.JSONDecodeError, OSError) as exc:
            log.warning("Failed to load override file %s: %s", json_file, exc)

    log.info("Loaded %d entity overrides from %s", len(all_overrides), overrides_dir)
    return all_overrides


def apply_entity_override(
    homepage_data: dict[str, Any],
    override: dict[str, Any],
    entity_name: str,
) -> dict[str, Any]:
    """Apply an entity override to homepage_data.

    Injects platform info, known URLs, and Legistar client slugs.

    Returns modified homepage_data.
    """
    # Inject Legistar client slug
    legistar_client = override.get("legistar_client", "")
    if legistar_client:
        homepage_data["legistar_client"] = legistar_client
        if "Legistar" not in homepage_data.get("platforms_detected", []):
            homepage_data.setdefault("platforms_detected", []).append("Legistar")
        log.info("  Override: injected Legistar client '%s' for %s", legistar_client, entity_name)

    # Inject known URLs
    known_urls = override.get("known_urls", {})
    if "meetings" in known_urls:
        meeting_urls = homepage_data.get("meeting_section_urls", [])
        if known_urls["meetings"] not in meeting_urls:
            meeting_urls.append(known_urls["meetings"])
            homepage_data["meeting_section_urls"] = meeting_urls
            log.info("  Override: added meeting URL for %s", entity_name)

    if "documents" in known_urls:
        budget_urls = homepage_data.get("budget_section_urls", [])
        if known_urls["documents"] not in budget_urls:
            budget_urls.append(known_urls["documents"])
            homepage_data["budget_section_urls"] = budget_urls
            log.info("  Override: added document URL for %s", entity_name)

    # Inject platform
    platform = override.get("platform", "")
    if platform:
        platforms = homepage_data.get("platforms_detected", [])
        if platform not in platforms:
            platforms.append(platform)
            homepage_data["platforms_detected"] = platforms

    return homepage_data
