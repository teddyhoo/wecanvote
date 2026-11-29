"""Extract ``<a>`` text + href pairs with DOM context.

Extends the basic link extraction in ``analysis.html_extract`` by preserving
the visible link text and the DOM region the link was found in (nav, header,
sidebar, footer, main).  This richer context lets the probe prioritise
meeting-section links over generic navigation.
"""
from __future__ import annotations

import re
import urllib.parse
from typing import Optional

from bs4 import BeautifulSoup, Tag


# ── DOM region classification ───────────────────────────────────────────────

_REGION_TAGS = {
    "nav": "nav",
    "header": "header",
    "footer": "footer",
    "aside": "sidebar",
    "main": "main",
}

_REGION_CLASS_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"nav|menu|navigation", re.I), "nav"),
    (re.compile(r"header|masthead|banner", re.I), "header"),
    (re.compile(r"sidebar|side-bar|aside", re.I), "sidebar"),
    (re.compile(r"footer|bottom-bar", re.I), "footer"),
    (re.compile(r"main|content|body", re.I), "main"),
]


def _classify_region(tag: Tag) -> str:
    """Walk up from *tag* and return the DOM region it lives in."""
    for parent in tag.parents:
        if not isinstance(parent, Tag):
            continue
        # Check tag name
        region = _REGION_TAGS.get(parent.name)
        if region:
            return region
        # Check id / class attributes
        id_attr = parent.get("id", "") or ""
        cls_attr = " ".join(parent.get("class", []))
        combined = f"{id_attr} {cls_attr}"
        for pattern, region_name in _REGION_CLASS_PATTERNS:
            if pattern.search(combined):
                return region_name
    return "unknown"


# ── Main extraction ─────────────────────────────────────────────────────────

def extract_nav_links(
    html: str,
    base_url: str,
    *,
    same_domain_only: bool = True,
) -> list[dict]:
    """Extract all ``<a>`` tags with their visible text and DOM context.

    Returns a list of dicts::

        {
            "text": "City Council",
            "href": "https://city.gov/council",
            "region": "nav",          # nav / header / sidebar / main / footer / unknown
        }

    Args:
        html: Raw HTML of the page.
        base_url: Used to resolve relative hrefs.
        same_domain_only: When True, skip links pointing to other domains.
    """
    soup = BeautifulSoup(html, "html.parser")
    base_domain = urllib.parse.urlparse(base_url).netloc.lower()
    results: list[dict] = []
    seen: set[str] = set()

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        if href.startswith("#") or href.startswith("javascript:") or href.startswith("mailto:"):
            continue

        full_url = urllib.parse.urljoin(base_url, href)

        if same_domain_only:
            link_domain = urllib.parse.urlparse(full_url).netloc.lower()
            if link_domain != base_domain:
                continue

        # De-dup by URL
        if full_url in seen:
            continue
        seen.add(full_url)

        text = a_tag.get_text(separator=" ", strip=True)
        if not text:
            # Try title or aria-label
            text = a_tag.get("title", "") or a_tag.get("aria-label", "")
        text = re.sub(r"\s+", " ", text).strip()[:200]

        if not text:
            continue

        region = _classify_region(a_tag)

        results.append({
            "text": text,
            "href": full_url,
            "region": region,
        })

    return results


def filter_meeting_links(
    links: list[dict],
    vocabulary: Optional[object] = None,
) -> list[dict]:
    """Filter *links* to those likely leading to meeting or legislative pages.

    Uses vocabulary matching when available; falls back to keyword heuristics.
    Each returned dict gets an added ``"subcategory"`` key.
    """
    _MEETING_KEYWORDS = re.compile(
        r"meeting|agenda|minute|council|board|commission|committee|"
        r"legislative|calendar|hearing|session|clerk",
        re.IGNORECASE,
    )

    results = []
    for link in links:
        text = link["text"]
        href = link["href"]

        # Try vocabulary match first
        if vocabulary is not None:
            subcat = vocabulary.match_nav_link(text)
            if subcat:
                results.append({**link, "subcategory": subcat})
                continue

        # Keyword fallback
        combined = f"{text} {href}"
        if _MEETING_KEYWORDS.search(combined):
            results.append({**link, "subcategory": "meeting_legislative"})

    return results


def filter_budget_links(
    links: list[dict],
    vocabulary: Optional[object] = None,
) -> list[dict]:
    """Filter *links* to those likely leading to budget/finance pages."""
    _BUDGET_KEYWORDS = re.compile(
        r"budget|finance|fiscal|revenue|expenditure|audit|cafr|acfr|"
        r"annual.?report|financial|pension|actuarial|capital.?improvement|cip",
        re.IGNORECASE,
    )

    results = []
    for link in links:
        text = link["text"]
        href = link["href"]

        if vocabulary is not None:
            subcat = vocabulary.match_nav_link(text)
            if subcat == "budget_finance":
                results.append({**link, "subcategory": "budget_finance"})
                continue

        combined = f"{text} {href}"
        if _BUDGET_KEYWORDS.search(combined):
            results.append({**link, "subcategory": "budget_finance"})

    return results
