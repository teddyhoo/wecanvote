"""ArcGIS Hub / open data portal adapter."""
from __future__ import annotations
import re
from typing import Any

from . import register_adapter
from .base import BasePlatformAdapter


@register_adapter("arcgis_hub")
class ArcGISHubAdapter(BasePlatformAdapter):
    name = "arcgis_hub"

    @classmethod
    def detect(cls, html: str, url: str = "") -> bool:
        html_lower = html.lower()
        return "hub.arcgis.com" in html_lower or "arcgis" in html_lower

    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        hub_url = self._find_url(html) or url
        return {
            "open_data": {
                "portal_url": hub_url,
                "platform": "ArcGIS Hub",
            },
            "real_estate_assessment": {
                "gis_portal": {
                    "available": True,
                    "url": hub_url,
                    "platform": "ArcGIS",
                },
            },
            "site_metadata": {
                "third_party_platforms": [{
                    "platform": "ArcGIS Hub",
                    "url": hub_url,
                    "purpose": "open data / GIS portal",
                }],
            },
        }

    @staticmethod
    def _find_url(html: str) -> str:
        m = re.search(r'https?://[^"\'>\s]*hub\.arcgis\.com[^"\'>\s]*', html, re.I)
        if m:
            return m.group(0)
        m = re.search(r'https?://[^"\'>\s]*arcgis\.com[^"\'>\s]*', html, re.I)
        return m.group(0) if m else ""
