"""Download zoning PDFs from probe report queues.

Scans probe reports for zoning_permitting and ordinance category documents,
downloads them via the existing download_file() infrastructure, and maintains
a manifest for resume capability.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any, Optional

from crawler.fetching.downloader import download_file

log = logging.getLogger(__name__)

# Terms that indicate a zoning-related document even if not classified as such
_ZONING_TITLE_TERMS = [
    "zoning", "rezoning", "variance", "conditional use", "special use",
    "site plan", "subdivision", "plat", "annexation", "overlay",
    "proffer", "pud", "planned unit", "board of zoning",
    "planning commission", "staff report", "land use",
]


class ZoningDownloader:
    """Download zoning PDFs from probe inventory data."""

    def __init__(
        self,
        cache_dir: Path,
        *,
        user_agent: str = "WeCanVote-Crawler/0.1 (civic data project; polite; cached)",
        download_timeout: int = 120,
        min_size: int = 1024,
        max_size: int = 50 * 1024 * 1024,
    ):
        self.cache_dir = Path(cache_dir)
        self.user_agent = user_agent
        self.download_timeout = download_timeout
        self.min_size = min_size
        self.max_size = max_size

    def find_zoning_documents(
        self,
        documents: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Filter probe inventory for zoning-relevant documents.

        Selects documents classified as zoning_permitting or ordinance,
        plus any whose title matches zoning vocabulary seeds.
        """
        zoning_docs: list[dict[str, Any]] = []
        seen_urls: set[str] = set()

        for doc in documents:
            url = doc.get("url", "")
            if not url or url in seen_urls:
                continue

            classifications = doc.get("classifications", [])
            title = doc.get("title", "").lower()
            link_text = doc.get("link_text", "").lower()
            combined = f"{title} {link_text}"

            is_zoning = (
                "zoning_permitting" in classifications
                or "ordinance" in classifications
                or any(term in combined for term in _ZONING_TITLE_TERMS)
            )

            if is_zoning and doc.get("file_type") == "pdf":
                seen_urls.add(url)
                zoning_docs.append(doc)

        # Sort by priority descending
        zoning_docs.sort(key=lambda d: d.get("priority", 0), reverse=True)
        log.info("Found %d zoning-related PDFs in inventory", len(zoning_docs))
        return zoning_docs

    def download_for_entity(
        self,
        entity_slug: str,
        documents: list[dict[str, Any]],
        *,
        max_downloads: int = 50,
    ) -> list[dict[str, Any]]:
        """Download zoning PDFs for an entity.

        Returns list of manifest entries with download status.
        """
        pdf_dir = self.cache_dir / entity_slug / "zoning-pdfs"
        pdf_dir.mkdir(parents=True, exist_ok=True)

        manifest_path = pdf_dir / "manifest.json"
        manifest = self._load_manifest(manifest_path)

        zoning_docs = self.find_zoning_documents(documents)
        downloaded = 0
        results: list[dict[str, Any]] = []

        for doc in zoning_docs:
            if downloaded >= max_downloads:
                break

            url = doc["url"]
            url_hash = hashlib.md5(url.encode()).hexdigest()
            local_path = pdf_dir / f"{url_hash}.pdf"

            # Check manifest for already-downloaded
            if url in manifest and manifest[url].get("status") == "ok":
                if local_path.exists():
                    results.append(manifest[url])
                    downloaded += 1
                    continue

            entry: dict[str, Any] = {
                "url": url,
                "local_path": str(local_path),
                "title": doc.get("title", ""),
                "source_body": doc.get("source_body", ""),
                "source_meeting_date": doc.get("source_meeting_date", ""),
                "classifications": doc.get("classifications", []),
                "url_hash": url_hash,
                "status": "pending",
                "size": None,
            }

            size = download_file(
                url,
                local_path,
                timeout=self.download_timeout,
                user_agent=self.user_agent,
                min_size=self.min_size,
                max_size=self.max_size,
            )

            if size:
                entry["status"] = "ok"
                entry["size"] = size
                downloaded += 1
                log.debug("Downloaded zoning PDF: %s (%d bytes)", url, size)
            else:
                entry["status"] = "failed"
                log.debug("Failed to download: %s", url)

            manifest[url] = entry
            results.append(entry)

        # Save manifest
        self._save_manifest(manifest_path, manifest)
        log.info(
            "Downloaded %d/%d zoning PDFs for %s",
            downloaded, len(zoning_docs), entity_slug,
        )
        return results

    def _load_manifest(self, path: Path) -> dict[str, dict[str, Any]]:
        """Load download manifest for resume capability."""
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
        return {}

    def _save_manifest(self, path: Path, manifest: dict[str, Any]) -> None:
        """Atomic write of download manifest."""
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(
            dir=path.parent, suffix=".tmp", prefix="manifest_"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2, default=str)
            os.replace(tmp, path)
        except Exception:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
