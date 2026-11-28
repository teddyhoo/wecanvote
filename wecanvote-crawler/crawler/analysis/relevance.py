"""URL relevance scoring for civic data.

Extracted from crawl-va-municipalities.py.
"""
from __future__ import annotations
import re
import urllib.parse

# Relevance keywords with priority scores.
# Higher score = more important for civic data collection.
RELEVANCE_KEYWORDS: dict[str, int] = {
    # High priority (3): core civic governance documents
    "budget": 3, "finance": 3, "financial": 3, "fiscal": 3, "revenue": 3,
    "meeting": 3, "minutes": 3, "agenda": 3,
    "council": 3, "board-of-supervisors": 3,
    "ordinance": 3, "resolution": 3,
    "audit": 3, "cafr": 3, "acfr": 3,
    "transparency": 3, "open-data": 3, "foia": 3,
    "procurement": 3, "bids": 3,
    # Medium priority (2): departments, reports, plans
    "department": 2, "staff": 2, "directory": 2, "organization": 2, "org-chart": 2,
    "report": 2, "annual": 2, "comprehensive": 2,
    "board": 2, "commission": 2, "committee": 2,
    "comprehensive-plan": 2, "zoning": 2, "planning": 2,
    "human-resources": 2, "economic-development": 2,
    "expenditure": 2, "capital-improvement": 2,
    "policy": 2, "code": 2,
    # Low priority (1): general services, news
    "press": 1, "news": 1, "release": 1, "announcement": 1,
    "calendar": 1,
    "parks": 1, "recreation": 1, "library": 1, "police": 1, "fire": 1,
    "public-works": 1, "utilities": 1, "water": 1, "sewer": 1,
    "community": 1, "housing": 1,
}


def url_relevance_score(url: str) -> tuple[int, int]:
    """Score a URL's relevance for civic data.

    Returns (primary_score, structural_bonus):
      - primary_score: 0 = not relevant, 1-3 = keyword match weight
      - structural_bonus: positive for short structural paths,
        negative for dated news/blog posts

    Structural pages (short paths, no dates) rank above dated news/blog
    posts at the same keyword relevance level.
    """
    url_lower = url.lower()
    score = 0
    for kw, weight in RELEVANCE_KEYWORDS.items():
        if kw in url_lower:
            score = max(score, weight)

    # PDFs always get at least 1
    if url_lower.endswith(".pdf") and score == 0:
        score = 1

    # Structural bonus
    parsed_path = urllib.parse.urlparse(url).path
    segments = [s for s in parsed_path.split("/") if s]
    bonus = 0

    # Penalize dated news/blog URLs
    if re.search(r"/(?:news|blog|post|press-release|announcement)s?/\d{4}/", url_lower):
        bonus -= 2

    # Penalize deeply nested URLs
    if len(segments) > 4:
        bonus -= 1

    # Boost short structural paths
    if len(segments) <= 2 and score > 0:
        bonus += 2

    # Boost agenda center / document index pages
    if any(kw in url_lower for kw in ["agendacenter", "documentcenter", "archive"]):
        bonus += 1

    return (score, bonus)


def is_relevant_url(url: str) -> bool:
    """Check if a URL is likely relevant for civic data."""
    score, _ = url_relevance_score(url)
    return score > 0
