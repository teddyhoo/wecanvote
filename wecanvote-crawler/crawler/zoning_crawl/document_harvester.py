"""Download, classify, and catalog zoning documents."""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
import urllib.parse
from pathlib import Path
from typing import Optional

from crawler.analysis.classifier import classify_pdf
from crawler.fetching.downloader import download_file

from .schemas import ZoningDocument

log = logging.getLogger(__name__)

# ── Enhanced zoning classification patterns ──────────────────────────────

_ZONING_CLASSIFICATIONS: dict[str, re.Pattern] = {
    "ordinance": re.compile(
        r"zoning\s*code|municipal\s*code|code\s*of\s*ordinances|"
        r"zoning\s*ordinance|unified\s*development|"
        r"land\s*development\s*code|development\s*regulations",
        re.IGNORECASE,
    ),
    "staff_report": re.compile(
        r"staff\s*(?:analysis|report|memo|recommendation)|"
        r"planning\s*report|case\s*report",
        re.IGNORECASE,
    ),
    "application": re.compile(
        r"(?:zoning|rezoning|variance|conditional\s*use|special\s*exception|"
        r"special\s*permit)\s*application|"
        r"application\s*(?:for|to)\s*(?:rezone|variance)",
        re.IGNORECASE,
    ),
    "decision": re.compile(
        r"(?:approval|denial|determination|decision|resolution)\s*"
        r"(?:of|for|regarding)?\s*(?:zoning|rezoning|variance|"
        r"conditional\s*use|special\s*exception)",
        re.IGNORECASE,
    ),
    "comprehensive_plan": re.compile(
        r"comprehensive\s*plan|comp\s*plan|future\s*land\s*use|"
        r"general\s*plan|master\s*plan",
        re.IGNORECASE,
    ),
    "zoning_map": re.compile(
        r"zoning\s*map|district\s*map|land\s*use\s*map|"
        r"official\s*map|zoning\s*atlas",
        re.IGNORECASE,
    ),
}


def classify_zoning_document(url: str, link_text: str) -> str:
    """Classify a document using enhanced zoning patterns.

    Falls back to the base classifier if no zoning-specific match.
    """
    combined = f"{url} {link_text}"

    # Try zoning-specific patterns first
    for cls_name, pattern in _ZONING_CLASSIFICATIONS.items():
        if pattern.search(combined):
            return cls_name

    # Fall back to base classifier
    base_classes = classify_pdf(url, link_text)
    if "ordinance" in base_classes:
        return "ordinance"

    # Check if it's zoning-related at all
    if re.search(r"zoning|rezone|variance|planning|land.?use", combined, re.I):
        return "other_zoning"

    return base_classes[0] if base_classes else "unknown"


def harvest_documents(
    documents: list[ZoningDocument],
    output_dir: Path,
    *,
    max_per_entity: int = 200,
    fetch_delay: float = 0.75,
    download_timeout: int = 120,
    user_agent: str = "WeCanVote-Crawler/0.1 (civic data project; polite; cached)",
    min_pdf_size: int = 1024,
) -> list[ZoningDocument]:
    """Download and classify zoning documents.

    Args:
        documents: List of ZoningDocument with URLs to download.
        output_dir: Directory for downloaded PDFs (entity-specific).
        max_per_entity: Maximum documents to download.
        fetch_delay: Delay between downloads in seconds.
        download_timeout: Download timeout in seconds.
        user_agent: User-Agent header value.
        min_pdf_size: Minimum PDF size in bytes.

    Returns:
        Updated list of ZoningDocument with local paths and classifications.
    """
    # Deduplicate by normalized URL
    seen: set[str] = set()
    unique_docs: list[ZoningDocument] = []
    for doc in documents:
        normalized = doc.url.lower().rstrip("/")
        if normalized not in seen:
            seen.add(normalized)
            unique_docs.append(doc)

    # Classify all documents
    for doc in unique_docs:
        if doc.classification in ("", "other_zoning"):
            doc.classification = classify_zoning_document(doc.url, doc.link_text)

    # Sort by relevance descending so most relevant get downloaded first
    unique_docs.sort(key=lambda d: d.relevance_score, reverse=True)

    # Limit
    to_download = unique_docs[:max_per_entity]

    pdf_dir = output_dir / "pdfs"
    pdf_dir.mkdir(parents=True, exist_ok=True)

    downloaded = 0
    skipped = 0
    failed = 0

    for doc in to_download:
        # Only download PDF-like URLs
        if not _looks_like_pdf(doc.url):
            continue

        url_hash = hashlib.md5(doc.url.encode()).hexdigest()[:12]
        local_path = pdf_dir / f"{url_hash}.pdf"
        doc.md5_hash = url_hash

        # Skip if already downloaded
        if local_path.exists() and local_path.stat().st_size >= min_pdf_size:
            doc.local_path = str(local_path)
            doc.file_size = local_path.stat().st_size
            skipped += 1
            continue

        download_url = _rewrite_download_url(doc.url)
        size = download_file(
            download_url,
            local_path,
            timeout=download_timeout,
            user_agent=user_agent,
            min_size=min_pdf_size,
        )
        if size:
            doc.local_path = str(local_path)
            doc.file_size = size
            downloaded += 1
        else:
            failed += 1

        time.sleep(fetch_delay)

    log.info(
        "Harvest: %d downloaded, %d cached, %d failed out of %d",
        downloaded, skipped, failed, len(to_download),
    )

    return unique_docs


def write_entity_manifest(
    documents: list[ZoningDocument],
    output_dir: Path,
    entity_name: str,
    **extra_fields,
) -> Path:
    """Write a per-entity document manifest."""
    manifest_path = output_dir / "manifest.json"
    manifest = {
        "entity_name": entity_name,
        "total_documents": len(documents),
        "downloaded": sum(1 for d in documents if d.local_path),
        "by_classification": _count_by_classification(documents),
        "documents": [d.to_dict() for d in documents],
        **extra_fields,
    }

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    return manifest_path


def _count_by_classification(documents: list[ZoningDocument]) -> dict[str, int]:
    """Count documents by classification."""
    counts: dict[str, int] = {}
    for doc in documents:
        cls = doc.classification
        counts[cls] = counts.get(cls, 0) + 1
    return counts


def _looks_like_pdf(url: str) -> bool:
    """Check if a URL looks like it points to a PDF."""
    lower = url.lower()
    if lower.endswith(".pdf"):
        return True
    if "filetype=pdf" in lower or "format=pdf" in lower:
        return True
    if "/pdf/" in lower or "/pdfs/" in lower:
        return True
    # Municode and similar platforms serve PDFs at certain paths
    if "viewtype=pdf" in lower:
        return True
    # .gov document hosting systems serve PDFs without .pdf extension
    if re.search(r"/documentcenter/view/\d+", lower):
        return True
    if re.search(r"/archivecenter/viewfile/item/\d+", lower):
        return True
    if re.search(r"/viewfile/item/\d+", lower):
        return True
    # Sitefinity CMS serves PDFs at /docs/default-source/ without .pdf extension
    if "/docs/default-source/" in lower:
        return True
    return False


def _rewrite_download_url(url: str) -> str:
    """Rewrite a URL for better download success.

    Transformations:
      - DocumentCenter ``/View/ID`` → append ``/file`` suffix (actual PDF endpoint)
      - HTTP → HTTPS upgrade for ``.gov`` domains
      - Encode spaces in URL paths (Casper WY pattern)
    """
    parsed = urllib.parse.urlparse(url)

    # DocumentCenter: /View/<id> serves HTML wrapper; /View/<id>/file serves PDF
    if re.search(r"/documentcenter/view/\d+$", parsed.path, re.IGNORECASE):
        url = url + "/file"
        parsed = urllib.parse.urlparse(url)

    # HTTP → HTTPS upgrade for .gov domains
    if parsed.scheme == "http" and parsed.netloc.lower().endswith(".gov"):
        url = urllib.parse.urlunparse(("https",) + parsed[1:])
        parsed = urllib.parse.urlparse(url)

    # Encode spaces in path (some sites have literal spaces in URLs)
    if " " in parsed.path:
        new_path = parsed.path.replace(" ", "%20")
        url = urllib.parse.urlunparse(
            (parsed.scheme, parsed.netloc, new_path,
             parsed.params, parsed.query, parsed.fragment)
        )

    return url
