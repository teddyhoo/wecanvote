"""Legistar REST API adapter.

API base: webapi.legistar.com/v1/{client}/
Endpoints: Bodies, Events, EventItems, Matters, VoteTypes
"""
from __future__ import annotations
import re
from typing import Any

from . import register_adapter
from .base import BasePlatformAdapter


@register_adapter("legistar")
class LegistarAdapter(BasePlatformAdapter):
    name = "legistar"

    @classmethod
    def detect(cls, html: str, url: str = "") -> bool:
        html_lower = html.lower()
        return "legistar" in html_lower

    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        """Extract legislative data from Legistar API.

        Looks for the client slug from HTML links like {slug}.legistar.com.
        """
        client = kwargs.get("client") or self._find_client_slug(html)
        result: dict[str, Any] = {
            "site_metadata": {
                "third_party_platforms": [{
                    "platform": "Legistar",
                    "url": f"https://{client}.legistar.com" if client else url,
                    "purpose": "meeting management and legislative tracking",
                }],
            },
        }

        if not client:
            return result

        api_base = f"https://webapi.legistar.com/v1/{client}"

        # Probe Bodies endpoint
        try:
            resp = self.http.get(f"{api_base}/Bodies", timeout=15)
            if resp.status_code == 200:
                bodies = resp.json()
                result["legislative_documents"] = {
                    "council_meetings": {
                        "available": True,
                        "url": f"https://{client}.legistar.com/Calendar.aspx",
                        "platform": "Legistar",
                        "includes_agendas": True,
                        "includes_minutes": True,
                    },
                }
        except Exception:
            pass

        # Probe Events endpoint for date range
        try:
            resp = self.http.get(
                f"{api_base}/Events",
                params={"$top": 1, "$orderby": "EventDate desc"},
                timeout=15,
            )
            if resp.status_code == 200:
                events = resp.json()
                if events:
                    latest = events[0].get("EventDate", "")[:10]
                    result.setdefault("legislative_documents", {}).setdefault(
                        "council_meetings", {}
                    )["date_range_end"] = latest
        except Exception:
            pass

        # Probe Matters endpoint for resolutions/ordinances
        try:
            resp = self.http.get(
                f"{api_base}/Matters",
                params={"$top": 1},
                timeout=15,
            )
            if resp.status_code == 200:
                result.setdefault("legislative_documents", {})["resolutions"] = {
                    "available": True,
                    "url": f"https://{client}.legistar.com/Legislation.aspx",
                    "searchable": True,
                }
        except Exception:
            pass

        return result

    @staticmethod
    def _find_client_slug(html: str) -> str:
        """Extract the Legistar client slug from HTML links."""
        m = re.search(r'([\w-]+)\.legistar\.com', html, re.I)
        return m.group(1) if m else ""
