"""Generic HTML scraper adapter (fallback).

Extracts civic data from HTML using pattern matching when
no specific platform adapter matches.
"""
from __future__ import annotations
import re
from typing import Any

from . import register_adapter
from .base import BasePlatformAdapter
from crawler.analysis.html_extract import extract_urls_by_pattern
from crawler.analysis.social_media import extract_social_media
from crawler.analysis.cms_detect import detect_cms
from crawler.analysis.platform_detect import detect_third_party


@register_adapter("generic")
class GenericScraperAdapter(BasePlatformAdapter):
    name = "generic"

    @classmethod
    def detect(cls, html: str, url: str = "") -> bool:
        # Always matches as fallback
        return True

    def extract(self, url: str, html: str = "", **kwargs) -> dict[str, Any]:
        result: dict[str, Any] = {}

        if not html:
            return result

        # CMS detection
        cms = detect_cms(html, url)
        if cms:
            result["site_metadata"] = {"cms_platform": cms}

        # Third-party platforms
        platforms = detect_third_party(html)
        if platforms:
            result.setdefault("site_metadata", {})["third_party_platforms"] = [
                {"platform": p} for p in platforms
            ]

        # Social media
        social = extract_social_media(html)
        media = {}
        if social.get("youtube"):
            media["youtube"] = {"active": True, "url": social["youtube"]}
        if social.get("twitter_x"):
            media["twitter_x"] = {"active": True, "url": social["twitter_x"]}
        if social.get("facebook"):
            media["facebook"] = {"active": True, "url": social["facebook"]}
        if social.get("instagram"):
            media["instagram"] = {"active": True, "url": social["instagram"]}
        if social.get("bluesky"):
            media["bluesky"] = {"active": True, "url": social["bluesky"]}
        if social.get("threads"):
            media["threads"] = {"active": True, "url": social["threads"]}
        if social.get("tiktok"):
            media["tiktok"] = {"active": True, "url": social["tiktok"]}
        if media:
            result["media_and_communications"] = media

        # Legislative document links
        minutes = extract_urls_by_pattern(html, [r'minut', r'meeting.?minut'])
        agendas = extract_urls_by_pattern(html, [r'agenda'])
        ordinances = extract_urls_by_pattern(html, [r'ordinance'])
        resolutions = extract_urls_by_pattern(html, [r'resolution'])

        leg = {}
        if minutes or agendas:
            leg["council_meetings"] = {
                "available": True,
                "url": (minutes or agendas)[0] if (minutes or agendas) else None,
                "includes_agendas": bool(agendas),
                "includes_minutes": bool(minutes),
            }
        if ordinances:
            leg["ordinances"] = {"available": True, "url": ordinances[0]}
        if resolutions:
            leg["resolutions"] = {"available": True, "url": resolutions[0]}
        if leg:
            result["legislative_documents"] = leg

        # Budget/finance links
        budgets = extract_urls_by_pattern(html, [r'budget'])
        cafrs = extract_urls_by_pattern(html, [
            r'cafr', r'acfr', r'annual.?report', r'comprehensive.?annual',
        ])
        transparency = extract_urls_by_pattern(html, [
            r'transparency', r'checkbook', r'open.?book',
        ])

        fin = {}
        if budgets:
            fin["adopted_budget"] = {"available": True, "url": budgets[0]}
        if cafrs:
            fin["cafr_acfr"] = {"available": True, "url": cafrs[0]}
        if transparency:
            fin["open_budget_portal"] = {"available": True, "url": transparency[0]}
        if fin:
            result["budget_and_finance"] = fin

        # FOIA/records access
        foia = extract_urls_by_pattern(html, [
            r'foia', r'public.?record', r'records.?request',
            r'freedom.?of.?information', r'right.?to.?know', r'govqa',
        ])
        if foia:
            result["records_access"] = {
                "foia_opra_portal": {"available": True, "url": foia[0]},
            }

        # Open data
        opendata = extract_urls_by_pattern(html, [
            r'open.?data', r'data\.', r'socrata',
        ])
        if opendata:
            result["open_data"] = {"portal_url": opendata[0]}

        return result
