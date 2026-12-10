"""Data models for the zoning deep crawl pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ZoningDocument:
    """A single zoning-related document discovered during crawl."""

    url: str
    link_text: str = ""
    source_page: str = ""
    classification: str = "other_zoning"
    relevance_score: float = 0.0
    local_path: str = ""
    file_size: int = 0
    md5_hash: str = ""
    download_method: str = ""

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "link_text": self.link_text,
            "source_page": self.source_page,
            "classification": self.classification,
            "relevance_score": self.relevance_score,
            "local_path": self.local_path,
            "file_size": self.file_size,
            "md5_hash": self.md5_hash,
            "download_method": self.download_method,
        }

    @classmethod
    def from_dict(cls, d: dict) -> ZoningDocument:
        return cls(
            url=d.get("url", ""),
            link_text=d.get("link_text", ""),
            source_page=d.get("source_page", ""),
            classification=d.get("classification", "other_zoning"),
            relevance_score=d.get("relevance_score", 0.0),
            local_path=d.get("local_path", ""),
            file_size=d.get("file_size", 0),
            md5_hash=d.get("md5_hash", ""),
            download_method=d.get("download_method", ""),
        )


@dataclass
class OrdinanceInfo:
    """Information about a discovered zoning ordinance / code hosting URL."""

    platform: str = ""          # Municode, AMLegal, eCode360, Sterling, QCode, direct
    url: str = ""
    toc_url: str = ""           # Table of contents URL if different
    zoning_chapter_url: str = ""
    codified: bool = False
    searchable: bool = False

    def to_dict(self) -> dict:
        return {
            "platform": self.platform,
            "url": self.url,
            "toc_url": self.toc_url,
            "zoning_chapter_url": self.zoning_chapter_url,
            "codified": self.codified,
            "searchable": self.searchable,
        }

    @classmethod
    def from_dict(cls, d: dict) -> OrdinanceInfo:
        return cls(
            platform=d.get("platform", ""),
            url=d.get("url", ""),
            toc_url=d.get("toc_url", ""),
            zoning_chapter_url=d.get("zoning_chapter_url", ""),
            codified=d.get("codified", False),
            searchable=d.get("searchable", False),
        )


@dataclass
class SiteReconResult:
    """Results from site reconnaissance for a single entity."""

    entity_name: str = ""
    homepage_url: str = ""
    homepage_status: int = 0
    zoning_department_urls: list[str] = field(default_factory=list)
    code_hosting_urls: list[OrdinanceInfo] = field(default_factory=list)
    platforms_detected: list[str] = field(default_factory=list)
    sitemap_urls: list[str] = field(default_factory=list)
    playwright_required: bool = False   # True when tier 1 is blocked and Playwright is needed
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "entity_name": self.entity_name,
            "homepage_url": self.homepage_url,
            "homepage_status": self.homepage_status,
            "zoning_department_urls": self.zoning_department_urls,
            "code_hosting_urls": [c.to_dict() for c in self.code_hosting_urls],
            "platforms_detected": self.platforms_detected,
            "sitemap_urls": self.sitemap_urls,
            "playwright_required": self.playwright_required,
            "error": self.error,
        }

    @classmethod
    def from_dict(cls, d: dict) -> SiteReconResult:
        return cls(
            entity_name=d.get("entity_name", ""),
            homepage_url=d.get("homepage_url", ""),
            homepage_status=d.get("homepage_status", 0),
            zoning_department_urls=d.get("zoning_department_urls", []),
            code_hosting_urls=[
                OrdinanceInfo.from_dict(c)
                for c in d.get("code_hosting_urls", [])
            ],
            platforms_detected=d.get("platforms_detected", []),
            sitemap_urls=d.get("sitemap_urls", []),
            playwright_required=d.get("playwright_required", False),
            error=d.get("error", ""),
        )


@dataclass
class ZoningCrawlResult:
    """Final result for a single entity's zoning crawl."""

    entity_name: str = ""
    census_id: str = ""
    state_code: str = ""
    population: int = 0
    success: bool = False
    recon: Optional[SiteReconResult] = None
    ordinances: list[OrdinanceInfo] = field(default_factory=list)
    documents: list[ZoningDocument] = field(default_factory=list)
    pages_crawled: int = 0
    pdfs_downloaded: int = 0
    total_bytes: int = 0
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "entity_name": self.entity_name,
            "census_id": self.census_id,
            "state_code": self.state_code,
            "population": self.population,
            "success": self.success,
            "recon": self.recon.to_dict() if self.recon else None,
            "ordinances": [o.to_dict() for o in self.ordinances],
            "documents": [d.to_dict() for d in self.documents],
            "pages_crawled": self.pages_crawled,
            "pdfs_downloaded": self.pdfs_downloaded,
            "total_bytes": self.total_bytes,
            "error": self.error,
        }

    @classmethod
    def from_dict(cls, d: dict) -> ZoningCrawlResult:
        return cls(
            entity_name=d.get("entity_name", ""),
            census_id=d.get("census_id", ""),
            state_code=d.get("state_code", ""),
            population=d.get("population", 0),
            success=d.get("success", False),
            recon=SiteReconResult.from_dict(d["recon"]) if d.get("recon") else None,
            ordinances=[OrdinanceInfo.from_dict(o) for o in d.get("ordinances", [])],
            documents=[ZoningDocument.from_dict(doc) for doc in d.get("documents", [])],
            pages_crawled=d.get("pages_crawled", 0),
            pdfs_downloaded=d.get("pdfs_downloaded", 0),
            total_bytes=d.get("total_bytes", 0),
            error=d.get("error", ""),
        )
