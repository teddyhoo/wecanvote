"""Granicus meeting management adapter."""
from __future__ import annotations
import re
from typing import Any

from . import register_adapter
from .base import BasePlatformAdapter


@register_adapter("granicus")
class GranicusAdapter(BasePlatformAdapter):
    name = "granicus"

    @classmethod
    def detect(cls, html: str, url: str = "") -> bool:
        html_lower = html.lower()
        return "granicus" in html_lower and "civicengage" not in html_lower

    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        granicus_url = self._find_url(html) or url
        result: dict[str, Any] = {
            "legislative_documents": {
                "council_meetings": {
                    "available": True,
                    "url": granicus_url,
                    "platform": "Granicus",
                    "includes_agendas": True,
                    "includes_minutes": True,
                    "includes_video_recordings": True,
                    "video_platform": "Granicus",
                },
            },
            "site_metadata": {
                "third_party_platforms": [{
                    "platform": "Granicus",
                    "url": granicus_url,
                    "purpose": "meeting management and video",
                }],
            },
        }
        return result

    @staticmethod
    def _find_url(html: str) -> str:
        m = re.search(r'https?://[\w-]+\.granicus\.com[^"\'>\s]*', html, re.I)
        return m.group(0) if m else ""
