"""CivicClerk OData API adapter."""
from __future__ import annotations
import re
from typing import Any

from . import register_adapter
from .base import BasePlatformAdapter


@register_adapter("civicclerk")
class CivicClerkAdapter(BasePlatformAdapter):
    name = "civicclerk"

    @classmethod
    def detect(cls, html: str, url: str = "") -> bool:
        return "civicclerk" in html.lower()

    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        tenant = kwargs.get("tenant") or self._find_tenant(html)
        api_base = f"https://{tenant}.api.civicclerk.com/v1" if tenant else ""
        web_url = f"https://{tenant}.civicclerk.com" if tenant else url

        result: dict[str, Any] = {
            "legislative_documents": {
                "council_meetings": {
                    "available": True,
                    "url": web_url,
                    "platform": "CivicClerk",
                    "includes_agendas": True,
                    "includes_minutes": True,
                },
            },
            "site_metadata": {
                "third_party_platforms": [{
                    "platform": "CivicClerk",
                    "url": web_url,
                    "purpose": "meeting management",
                }],
            },
        }

        if api_base:
            # Probe Events endpoint
            try:
                resp = self.http.get(f"{api_base}/Events?$top=1", timeout=15)
                if resp.status_code == 200:
                    result["legislative_documents"]["council_meetings"]["includes_minutes"] = True
            except Exception:
                pass

        return result

    @staticmethod
    def _find_tenant(html: str) -> str:
        m = re.search(r'([\w-]+)\.(?:api\.)?civicclerk\.com', html, re.I)
        return m.group(1) if m else ""
