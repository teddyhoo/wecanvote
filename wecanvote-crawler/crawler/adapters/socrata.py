"""Socrata open data platform adapter.

API: data.{city}.gov/api/catalog/v1
"""
from __future__ import annotations
import re
from typing import Any

from . import register_adapter
from .base import BasePlatformAdapter


@register_adapter("socrata")
class SocrataAdapter(BasePlatformAdapter):
    name = "socrata"

    @classmethod
    def detect(cls, html: str, url: str = "") -> bool:
        html_lower = html.lower()
        return "socrata" in html_lower or bool(
            re.search(r'data\.\w+\.gov', html_lower)
        )

    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        portal_url = kwargs.get("portal_url") or self._find_portal(html)
        result: dict[str, Any] = {
            "open_data": {
                "portal_url": portal_url,
                "platform": "Socrata",
            },
            "site_metadata": {
                "third_party_platforms": [{
                    "platform": "Socrata",
                    "url": portal_url,
                    "purpose": "open data portal",
                }],
            },
        }

        if portal_url:
            # Try to get dataset count from catalog API
            try:
                api_url = f"{portal_url.rstrip('/')}/api/catalog/v1?limit=0"
                resp = self.http.get(api_url, timeout=15)
                if resp.status_code == 200:
                    data = resp.json()
                    result["open_data"]["dataset_count"] = data.get("resultSetSize", 0)
            except Exception:
                pass

        return result

    @staticmethod
    def _find_portal(html: str) -> str:
        m = re.search(r'https?://data\.[\w-]+\.gov', html, re.I)
        return m.group(0) if m else ""
