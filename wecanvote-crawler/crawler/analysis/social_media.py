"""Social media link extraction.

Extracted from crawl-results/analyze.py with Bluesky, Threads, TikTok.
"""
from __future__ import annotations
import re
from typing import Optional


def extract_social_media(html: str) -> dict:
    """Extract social media links from HTML.

    Returns dict with keys: youtube, twitter_x, facebook, instagram,
    bluesky, threads, tiktok, other (list of dicts).
    """
    result: dict = {
        "youtube": None,
        "twitter_x": None,
        "facebook": None,
        "instagram": None,
        "bluesky": None,
        "threads": None,
        "tiktok": None,
        "other": [],
    }

    def _first_href(pattern: str) -> Optional[str]:
        m = re.findall(
            r'href=["\']([^"\']*' + pattern + r'[^"\']*)["\']', html, re.I
        )
        return m[0] if m else None

    result["youtube"] = _first_href(r'(?:youtube\.com|youtu\.be)')
    result["twitter_x"] = _first_href(r'(?:twitter\.com|x\.com)/[^"\']+')
    result["facebook"] = _first_href(r'facebook\.com')
    result["instagram"] = _first_href(r'instagram\.com')
    result["bluesky"] = _first_href(r'bsky\.app')
    result["threads"] = _first_href(r'threads\.net')
    result["tiktok"] = _first_href(r'tiktok\.com')

    # Additional platforms -> other
    linkedin = _first_href(r'linkedin\.com')
    if linkedin:
        result["other"].append({"platform": "LinkedIn", "url": linkedin})

    nextdoor = _first_href(r'nextdoor\.com')
    if nextdoor:
        result["other"].append({"platform": "Nextdoor", "url": nextdoor})

    return result
