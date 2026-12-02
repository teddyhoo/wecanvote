"""DocumentInventory — classify documents without downloading.

Collects document URLs from meeting attachments, document centers,
budget/finance pages, and ordinance pages.  Uses HEAD requests on a
sample to estimate sizes.
"""
from __future__ import annotations

import logging
import re
import urllib.parse
from typing import Any, Optional, TYPE_CHECKING

from crawler.analysis.classifier import classify_pdf, classify_page
from crawler.analysis.html_extract import extract_pdf_links, extract_links
from crawler.probe.vocabulary import VocabularyStore

if TYPE_CHECKING:
    from crawler.fetching.http_client import TieredHttpClient

log = logging.getLogger(__name__)

# ── Priority scores by category ─────────────────────────────────────────────

CATEGORY_PRIORITY: dict[str, int] = {
    "budget_finance": 10,
    "zoning_permitting": 8,
    "pension": 7,
    "meeting_minutes": 5,
    "agenda": 5,
    "ordinance": 4,
    "annual_report": 4,
    "audit": 6,
    "plan": 3,
    "procurement": 2,
    "other": 1,
}


def _classify_document(
    url: str,
    link_text: str,
    vocab: Optional[VocabularyStore] = None,
) -> tuple[list[str], int]:
    """Classify a document URL and return (categories, priority).

    Combines the base classifier with vocabulary-enhanced matching.
    """
    categories: list[str] = []

    # Base classification
    if url.lower().endswith(".pdf"):
        categories = classify_pdf(url, link_text)
    else:
        categories = classify_page(url, link_text, "")

    # Vocabulary enhancement
    if vocab:
        combined = f"{url} {link_text}"
        subcat = vocab.match_document_term(combined)
        if subcat == "zoning_permitting" and "zoning_permitting" not in categories:
            categories.append("zoning_permitting")
        elif subcat == "budget_pension":
            if "budget_finance" not in categories and "budget" not in categories:
                categories.append("budget_finance")

    # Map base classifier labels to our categories
    mapped: list[str] = []
    for cat in categories:
        if cat in ("budget",):
            mapped.append("budget_finance")
        elif cat in ("ordinance",) and _is_zoning_related(url, link_text):
            mapped.append("zoning_permitting")
        elif cat in ("annual_report", "audit"):
            mapped.append(cat)
        elif cat in ("meeting_minutes", "agenda"):
            mapped.append(cat)
        elif cat in ("unknown", "general"):
            mapped.append("other")
        else:
            mapped.append(cat)

    if not mapped:
        mapped = ["other"]

    # Deduplicate
    mapped = list(dict.fromkeys(mapped))

    # Priority = max of all categories
    priority = max(CATEGORY_PRIORITY.get(c, 1) for c in mapped)

    return mapped, priority


def _is_zoning_related(url: str, text: str) -> bool:
    """Check if content is specifically zoning/permitting related."""
    combined = f"{url} {text}".lower()
    zoning_terms = [
        "zoning", "rezoning", "variance", "conditional use", "special use",
        "site plan", "subdivision", "plat", "annexation", "overlay",
        "sup", "cup", "pud",
    ]
    return any(t in combined for t in zoning_terms)


# ── DocumentInventory ───────────────────────────────────────────────────────

class DocumentInventory:
    """Collect and classify document URLs without downloading."""

    def __init__(
        self,
        http_client: "TieredHttpClient",
        vocab: VocabularyStore,
        *,
        head_timeout: int = 15,
        sample_size: int = 20,
    ):
        self.http = http_client
        self.vocab = vocab
        self.head_timeout = head_timeout
        self.sample_size = sample_size

    def collect(
        self,
        *,
        meetings: dict[str, list[dict[str, Any]]],
        budget_section_urls: list[str] | None = None,
        homepage_html: str = "",
        homepage_url: str = "",
    ) -> list[dict[str, Any]]:
        """Collect all document URLs from multiple sources.

        Returns list of::

            {
                "url": "https://...",
                "title": "FY2024 Budget",
                "source_body": "City Council",
                "source_meeting_date": "2024-01-15",
                "source_agenda_item": "Item 5",
                "file_type": "pdf",
                "link_text": "...",
                "classifications": ["budget_finance"],
                "priority": 10,
            }
        """
        documents: list[dict[str, Any]] = []
        seen_urls: set[str] = set()

        # Source 1: Meeting attachments
        for body_name, body_meetings in meetings.items():
            for meeting in body_meetings:
                for item in meeting.get("agenda_items", []):
                    for att_url in item.get("attachment_urls", []):
                        if att_url in seen_urls:
                            continue
                        seen_urls.add(att_url)

                        link_text = item.get("title", "")
                        cats, priority = _classify_document(att_url, link_text, self.vocab)

                        documents.append({
                            "url": att_url,
                            "title": link_text or _url_basename(att_url),
                            "source_body": body_name,
                            "source_meeting_date": meeting.get("date", ""),
                            "source_agenda_item": link_text,
                            "file_type": _file_type(att_url),
                            "link_text": link_text,
                            "classifications": cats,
                            "priority": priority,
                        })

        # Source 2: Budget/finance section pages
        for url in (budget_section_urls or []):
            docs = self._scrape_documents_from_page(url, "Budget/Finance Section")
            for doc in docs:
                if doc["url"] not in seen_urls:
                    seen_urls.add(doc["url"])
                    documents.append(doc)

        # Source 3: Homepage document links
        if homepage_html:
            pdf_links = extract_pdf_links(homepage_html, homepage_url)
            for plink in pdf_links:
                purl = plink["url"]
                if purl in seen_urls:
                    continue
                seen_urls.add(purl)
                link_text = plink.get("link_text", "")
                cats, priority = _classify_document(purl, link_text, self.vocab)
                documents.append({
                    "url": purl,
                    "title": link_text or _url_basename(purl),
                    "source_body": "",
                    "source_meeting_date": "",
                    "source_agenda_item": "",
                    "file_type": "pdf",
                    "link_text": link_text,
                    "classifications": cats,
                    "priority": priority,
                })

        log.info("Document inventory: %d total documents", len(documents))
        return documents

    def estimate_sizes(
        self,
        documents: list[dict[str, Any]],
    ) -> dict[str, int | None]:
        """Use HEAD requests on a sample to estimate document sizes.

        Returns dict mapping URL → content-length (or None if unavailable).
        """
        # Sample the highest-priority documents
        sorted_docs = sorted(documents, key=lambda d: d.get("priority", 0), reverse=True)
        sample = sorted_docs[:self.sample_size]

        sizes: dict[str, int | None] = {}
        for doc in sample:
            url = doc["url"]
            try:
                resp = self.http.get(url, timeout=self.head_timeout, stream=True)
                cl = resp.headers.get("Content-Length")
                sizes[url] = int(cl) if cl else None
                resp.close()
            except Exception:
                sizes[url] = None

        return sizes

    def _scrape_documents_from_page(
        self,
        url: str,
        source_label: str,
    ) -> list[dict[str, Any]]:
        """Fetch a page and extract document links."""
        try:
            resp = self.http.get(url, timeout=30)
            if resp.status_code != 200:
                return []
            html = resp.text
        except Exception:
            return []

        documents: list[dict[str, Any]] = []
        pdf_links = extract_pdf_links(html, url)

        for plink in pdf_links:
            purl = plink["url"]
            link_text = plink.get("link_text", "")
            cats, priority = _classify_document(purl, link_text, self.vocab)
            documents.append({
                "url": purl,
                "title": link_text or _url_basename(purl),
                "source_body": source_label,
                "source_meeting_date": "",
                "source_agenda_item": "",
                "file_type": "pdf",
                "link_text": link_text,
                "classifications": cats,
                "priority": priority,
            })

        return documents


def _file_type(url: str) -> str:
    """Guess file type from URL extension or URL pattern."""
    path = urllib.parse.urlparse(url).path.lower()
    if path.endswith(".pdf"):
        return "pdf"
    if path.endswith((".doc", ".docx")):
        return "doc"
    if path.endswith((".xls", ".xlsx")):
        return "xls"
    # CivicEngage AgendaCenter serves PDFs without extension
    if "/agendacenter/viewfile/" in path:
        return "pdf"
    return "html"


def _url_basename(url: str) -> str:
    """Extract the filename from a URL path."""
    path = urllib.parse.urlparse(url).path
    return urllib.parse.unquote(path.split("/")[-1]) if path else ""
