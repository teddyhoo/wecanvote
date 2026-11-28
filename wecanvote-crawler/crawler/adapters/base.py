"""Base class for platform adapters."""
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from crawler.fetching.http_client import TieredHttpClient


class BasePlatformAdapter(ABC):
    """Abstract base class for third-party platform adapters.

    Each adapter knows how to:
    - detect() — class method: test if HTML/URL matches this platform
    - probe() — verify the platform instance is accessible
    - extract() — pull structured data from the platform

    extract() returns a dict of schema-compatible fragments that get
    deep-merged into the entity's output by SchemaAssembler.
    """

    name: str = "base"

    def __init__(self, http_client: "TieredHttpClient", entity_name: str = ""):
        self.http = http_client
        self.entity_name = entity_name

    @classmethod
    @abstractmethod
    def detect(cls, html: str, url: str = "") -> bool:
        """Return True if this platform is detected in the HTML/URL."""
        ...

    def probe(self, url: str) -> bool:
        """Verify the platform instance is reachable. Returns True on success."""
        try:
            resp = self.http.get(url, timeout=15)
            return resp.status_code < 400
        except Exception:
            return False

    @abstractmethod
    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        """Extract structured data from this platform.

        Returns a dict of schema-compatible fragments.
        """
        ...
