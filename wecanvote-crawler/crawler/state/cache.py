"""HTML/PDF cache path management."""
from __future__ import annotations
import hashlib
from pathlib import Path


class CrawlCache:
    """Manage cache paths for HTML pages and PDFs.

    Structure:
        cache_dir/
        ├── {entity_slug}/
        │   ├── pages/
        │   │   └── {url_hash}.html
        │   ├── pdfs/
        │   │   └── {url_hash}.pdf
        │   └── sitemap.xml
    """

    def __init__(self, cache_dir: Path):
        self.cache_dir = Path(cache_dir)

    def entity_dir(self, slug: str) -> Path:
        return self.cache_dir / slug

    def pages_dir(self, slug: str) -> Path:
        return self.entity_dir(slug) / "pages"

    def pdfs_dir(self, slug: str) -> Path:
        return self.entity_dir(slug) / "pdfs"

    def page_path(self, slug: str, url: str) -> Path:
        h = self._url_hash(url)
        return self.pages_dir(slug) / f"{h}.html"

    def pdf_path(self, slug: str, url: str) -> Path:
        h = self._url_hash(url)
        return self.pdfs_dir(slug) / f"{h}.pdf"

    def sitemap_path(self, slug: str) -> Path:
        return self.entity_dir(slug) / "sitemap.xml"

    def is_cached(self, slug: str, url: str, file_type: str = "page") -> bool:
        if file_type == "page":
            return self.page_path(slug, url).exists()
        elif file_type == "pdf":
            return self.pdf_path(slug, url).exists()
        return False

    def ensure_dirs(self, slug: str) -> None:
        self.pages_dir(slug).mkdir(parents=True, exist_ok=True)
        self.pdfs_dir(slug).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _url_hash(url: str) -> str:
        return hashlib.md5(url.encode("utf-8")).hexdigest()
