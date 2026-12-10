"""Crawl configuration."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class CrawlConfig:
    """Global configuration for a crawl run."""

    # Paths
    project_root: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent.parent)
    targets_file: Path = field(default=None)
    schema_file: Path = field(default=None)
    output_dir: Path = field(default=None)
    cache_dir: Path = field(default=None)
    state_dir: Path = field(default=None)
    strategy_file: Path = field(default=None)
    entity_configs_dir: Path = field(default=None)

    # Rate limiting
    fetch_delay: float = 0.75
    search_delay: float = 2.0
    per_domain_rpm: int = 40

    # Timeouts (seconds)
    request_timeout: int = 60
    download_timeout: int = 120
    head_timeout: int = 15

    # Retries
    max_retries: int = 3
    backoff_schedule: list[int] = field(default_factory=lambda: [5, 10, 20])

    # Crawl limits
    max_pages_per_entity: int = 200
    max_pdfs_per_entity: int = 100
    min_pdf_size: int = 1024

    # HTTP client
    max_tier: int = 2
    user_agent: str = (
        "WeCanVote-Crawler/0.1 (civic data project; polite; cached)"
    )
    realistic_ua: str = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )

    # Filtering
    states: Optional[list[str]] = None
    entity_types: Optional[list[str]] = None
    entity_names: Optional[list[str]] = None

    # Pipeline control
    phases: Optional[list[str]] = None
    resume: bool = False
    dry_run: bool = False
    verbose: bool = False
    parallel: int = 1

    def __post_init__(self):
        if self.targets_file is None:
            self.targets_file = self.project_root / "unified-crawl-targets.json"
        if self.schema_file is None:
            self.schema_file = self.project_root / "municipal-crawl-schema.json"
        if self.output_dir is None:
            self.output_dir = self.project_root / "crawl-results"
        if self.cache_dir is None:
            self.cache_dir = self.project_root / "crawl-cache"
        if self.state_dir is None:
            self.state_dir = self.project_root / "crawl-cache" / "_state"
        if self.strategy_file is None:
            self.strategy_file = self.state_dir / "site_strategies.json"
        if self.entity_configs_dir is None:
            self.entity_configs_dir = Path(__file__).resolve().parent.parent / "entity_configs"
