"""BoardDocs meeting documents adapter."""
from __future__ import annotations
import re
from typing import Any

from . import register_adapter
from .base import BasePlatformAdapter


@register_adapter("boarddocs")
class BoardDocsAdapter(BasePlatformAdapter):
    name = "boarddocs"

    @classmethod
    def detect(cls, html: str, url: str = "") -> bool:
        return "boarddocs" in html.lower()

    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        bd_url = self._find_url(html)
        return {
            "legislative_documents": {
                "council_meetings": {
                    "available": True,
                    "url": bd_url or url,
                    "platform": "BoardDocs",
                    "includes_agendas": True,
                    "includes_minutes": True,
                },
            },
            "site_metadata": {
                "third_party_platforms": [{
                    "platform": "BoardDocs",
                    "url": bd_url,
                    "purpose": "board meeting documents",
                }],
            },
        }

    @staticmethod
    def _find_url(html: str) -> str:
        m = re.search(r'https?://go\.boarddocs\.com/[^"\'>\s]+', html, re.I)
        return m.group(0) if m else ""
