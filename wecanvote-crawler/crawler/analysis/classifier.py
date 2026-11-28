"""Page and PDF content classification.

Extracted from crawl-va-municipalities.py.
"""
from __future__ import annotations
import re


# Page classification patterns
PAGE_CLASSIFICATIONS: dict[str, re.Pattern] = {
    "budget": re.compile(
        r"budget|fiscal\s*year|fy\s*20\d{2}|adopted\s*budget|proposed\s*budget|"
        r"capital\s*improvement|cip|operating\s*budget|revenue|expenditure",
        re.IGNORECASE,
    ),
    "meeting_minutes": re.compile(
        r"minutes|meeting\s*minutes|approved\s*minutes|draft\s*minutes",
        re.IGNORECASE,
    ),
    "agenda": re.compile(
        r"agenda|meeting\s*agenda|work\s*session|public\s*hearing\s*notice",
        re.IGNORECASE,
    ),
    "press_release": re.compile(
        r"press\s*release|news\s*release|media\s*advisory|public\s*notice|announcement",
        re.IGNORECASE,
    ),
    "department": re.compile(
        r"department|division|office\s*of|bureau|agency|services",
        re.IGNORECASE,
    ),
    "org_chart": re.compile(
        r"org\s*chart|organization\s*chart|organizational\s*structure|staff\s*directory",
        re.IGNORECASE,
    ),
    "ordinance": re.compile(
        r"ordinance|resolution|municipal\s*code|county\s*code|zoning\s*code",
        re.IGNORECASE,
    ),
    "annual_report": re.compile(
        r"annual\s*report|comprehensive\s*annual|cafr|acfr|popular\s*annual",
        re.IGNORECASE,
    ),
    "audit": re.compile(
        r"audit|financial\s*statement|independent\s*auditor",
        re.IGNORECASE,
    ),
    "plan": re.compile(
        r"comprehensive\s*plan|strategic\s*plan|master\s*plan|capital\s*plan",
        re.IGNORECASE,
    ),
}

# PDF classification patterns
PDF_CLASSIFICATIONS: dict[str, re.Pattern] = {
    "budget": re.compile(
        r"budget|fiscal|fy.?20\d{2}|operating|capital.?improvement|cip|revenue",
        re.IGNORECASE,
    ),
    "addendum": re.compile(
        r"addendum|supplement|amendment|errata",
        re.IGNORECASE,
    ),
    "meeting_minutes": re.compile(
        r"minutes|meeting.?minutes",
        re.IGNORECASE,
    ),
    "agenda": re.compile(
        r"agenda|meeting.?agenda",
        re.IGNORECASE,
    ),
    "press_release": re.compile(
        r"press.?release|news.?release|media.?advisory",
        re.IGNORECASE,
    ),
    "annual_report": re.compile(
        r"annual.?report|cafr|acfr|comprehensive.?annual",
        re.IGNORECASE,
    ),
    "audit": re.compile(
        r"audit|financial.?statement",
        re.IGNORECASE,
    ),
    "ordinance": re.compile(
        r"ordinance|resolution|zoning",
        re.IGNORECASE,
    ),
}


def classify_page(url: str, title: str, text: str) -> list[str]:
    """Classify a page based on URL, title, and text content.

    Returns list of classification labels, or ["general"] if none match.
    """
    combined = f"{url} {title} {text[:2000]}"
    classifications = []
    for cls_name, pattern in PAGE_CLASSIFICATIONS.items():
        if pattern.search(combined):
            classifications.append(cls_name)
    return classifications if classifications else ["general"]


def classify_pdf(url: str, link_text: str = "") -> list[str]:
    """Classify a PDF based on its URL and link text.

    Returns list of classification labels, or ["unknown"] if none match.
    """
    combined = f"{url} {link_text}"
    classifications = []
    for cls_name, pattern in PDF_CLASSIFICATIONS.items():
        if pattern.search(combined):
            classifications.append(cls_name)
    return classifications if classifications else ["unknown"]
