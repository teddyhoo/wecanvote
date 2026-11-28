"""Municode municipal code adapter.

URL pattern: library.municode.com/{state}/{city}
"""
from __future__ import annotations
import re
from typing import Any

from . import register_adapter
from .base import BasePlatformAdapter


@register_adapter("municode")
class MunicodeAdapter(BasePlatformAdapter):
    name = "municode"

    @classmethod
    def detect(cls, html: str, url: str = "") -> bool:
        return "municode" in html.lower()

    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        municode_url = self._find_municode_url(html) or url
        return {
            "legislative_documents": {
                "ordinances": {
                    "available": True,
                    "url": municode_url,
                    "platform": "Municode",
                    "searchable": True,
                    "codified": True,
                },
            },
            "site_metadata": {
                "third_party_platforms": [{
                    "platform": "Municode",
                    "url": municode_url,
                    "purpose": "code of ordinances",
                }],
            },
        }

    @staticmethod
    def _find_municode_url(html: str) -> str:
        m = re.search(r'https?://library\.municode\.com/[^"\'>\s]+', html, re.I)
        return m.group(0) if m else ""
