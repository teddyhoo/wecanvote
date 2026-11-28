"""OpenGov budget transparency adapter."""
from __future__ import annotations
import re
from typing import Any

from . import register_adapter
from .base import BasePlatformAdapter


@register_adapter("opengov")
class OpenGovAdapter(BasePlatformAdapter):
    name = "opengov"

    @classmethod
    def detect(cls, html: str, url: str = "") -> bool:
        return "opengov" in html.lower()

    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        og_url = self._find_url(html) or url
        return {
            "budget_and_finance": {
                "open_budget_portal": {
                    "available": True,
                    "url": og_url,
                    "platform": "OpenGov",
                },
            },
            "site_metadata": {
                "third_party_platforms": [{
                    "platform": "OpenGov",
                    "url": og_url,
                    "purpose": "budget transparency",
                }],
            },
        }

    @staticmethod
    def _find_url(html: str) -> str:
        m = re.search(r'https?://[^"\'>\s]*opengov\.com[^"\'>\s]*', html, re.I)
        return m.group(0) if m else ""
