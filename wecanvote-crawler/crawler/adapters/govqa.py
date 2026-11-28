"""GovQA FOIA portal adapter."""
from __future__ import annotations
import re
from typing import Any

from . import register_adapter
from .base import BasePlatformAdapter


@register_adapter("govqa")
class GovQAAdapter(BasePlatformAdapter):
    name = "govqa"

    @classmethod
    def detect(cls, html: str, url: str = "") -> bool:
        return "govqa" in html.lower()

    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        govqa_url = self._find_url(html) or url
        return {
            "records_access": {
                "foia_opra_portal": {
                    "available": True,
                    "url": govqa_url,
                    "platform": "GovQA",
                },
                "online_submission": True,
                "response_tracking": True,
            },
            "site_metadata": {
                "third_party_platforms": [{
                    "platform": "GovQA",
                    "url": govqa_url,
                    "purpose": "FOIA / public records requests",
                }],
            },
        }

    @staticmethod
    def _find_url(html: str) -> str:
        m = re.search(r'https?://[^"\'>\s]*govqa[^"\'>\s]*', html, re.I)
        return m.group(0) if m else ""
