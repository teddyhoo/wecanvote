"""Priority-queue BFS web crawler.

Crawls pages starting from an entity's homepage, using url_relevance_score
to prioritize which pages to visit next.
"""
from __future__ import annotations
import heapq
import logging
import urllib.parse
from typing import TYPE_CHECKING

from crawler.analysis.relevance import url_relevance_score
from crawler.analysis.html_extract import (
    extract_links,
    extract_pdf_links,
    extract_title,
    extract_headings,
    extract_visible_text,
)
from crawler.analysis.classifier import classify_page

if TYPE_CHECKING:
    from crawler.fetching.http_client import TieredHttpClient
    from crawler.state.cache import CrawlCache

logger = logging.getLogger(__name__)


class BFSCrawler:
    """Priority-queue BFS crawler for a single entity.

    Crawls pages in order of civic relevance, extracts content,
    and discovers PDF links along the way.
    """

    def __init__(
        self,
        http_client: "TieredHttpClient",
        cache: "CrawlCache",
        entity_slug: str,
        base_url: str,
        max_pages: int = 200,
    ):
        self.http = http_client
        self.cache = cache
        self.entity_slug = entity_slug
        self.base_url = base_url
        self.max_pages = max_pages
        self._base_domain = urllib.parse.urlparse(base_url).netloc.lower()

    def crawl(self, seed_urls: list[str] = None) -> dict:
        """Run BFS crawl from seed URLs.

        Returns:
            {
                "pages": [page_data, ...],
                "pdf_links": [{"url": ..., "link_text": ...}, ...],
            }
        """
        if seed_urls is None:
            seed_urls = [self.base_url]

        visited: set[str] = set()
        # Priority queue: (-score, -bonus, url)
        pq: list[tuple[int, int, str]] = []
        for url in seed_urls:
            score, bonus = url_relevance_score(url)
            heapq.heappush(pq, (-score, -bonus, url))

        pages: list[dict] = []
        all_pdfs: list[dict] = []

        while pq and len(pages) < self.max_pages:
            neg_score, neg_bonus, url = heapq.heappop(pq)
            if url in visited:
                continue
            visited.add(url)

            # Only crawl same domain
            domain = urllib.parse.urlparse(url).netloc.lower()
            if domain != self._base_domain:
                continue

            # Skip non-HTML by extension
            if any(url.lower().endswith(ext) for ext in (
                ".pdf", ".jpg", ".png", ".gif", ".css", ".js", ".zip", ".doc", ".docx",
                ".xls", ".xlsx", ".ppt", ".pptx", ".mp4", ".mp3", ".wav", ".svg",
                ".ico", ".woff", ".woff2", ".ttf", ".eot",
            )):
                continue

            # Skip known file-serving and infrastructure URL patterns
            url_lower = url.lower()
            if any(pat in url_lower for pat in (
                "/viewfile/", "/downloadfile/", "/download/", "/getfile/",
                "/blobserver/", "/getattachment/", "/getdocument/",
                "/documentcenter/view/", "/archive/view/",
                "/cdn-cgi/", "/wp-json/", "/xmlrpc.php",
                "/wp-admin/", "/wp-login.php",
            )):
                continue

            page_data = self._crawl_page(url)
            if page_data is None:
                continue

            pages.append(page_data)
            all_pdfs.extend(page_data.get("pdf_links", []))

            # Add discovered links to queue
            for link in page_data.get("_links", []):
                if link not in visited:
                    score, bonus = url_relevance_score(link)
                    heapq.heappush(pq, (-score, -bonus, link))

        # Deduplicate PDFs
        seen_pdfs: set[str] = set()
        unique_pdfs = []
        for pdf in all_pdfs:
            if pdf["url"] not in seen_pdfs:
                seen_pdfs.add(pdf["url"])
                unique_pdfs.append(pdf)

        return {"pages": pages, "pdf_links": unique_pdfs}

    def _crawl_page(self, url: str) -> dict | None:
        """Fetch and analyze a single page."""
        try:
            resp = self.http.get(url, timeout=30)
            if resp.status_code >= 400:
                return None

            # Skip non-HTML responses (PDFs served without .pdf extension, etc.)
            content_type = resp.headers.get("Content-Type", "")
            if content_type and not any(
                ct in content_type.lower()
                for ct in ("text/html", "text/xml", "application/xhtml", "text/plain")
            ):
                return None

            html = resp.text
        except Exception:
            return None

        if not html or len(html) < 100:
            return None

        # Cache
        cache_path = self.cache.page_path(self.entity_slug, url)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(html, encoding="utf-8")

        title = extract_title(html)
        headings = extract_headings(html)
        visible_text = extract_visible_text(html)
        pdf_links = extract_pdf_links(html, url)
        classifications = classify_page(url, title, visible_text)
        all_links = extract_links(html, url)

        return {
            "url": url,
            "title": title,
            "type": classifications[0] if classifications else "general",
            "classifications": classifications,
            "headings": headings[:20],
            "pdf_links": pdf_links,
            "text_preview": visible_text[:500],
            "text_length": len(visible_text),
            "_links": all_links,  # Internal; not saved to output
        }
