"""Third-party governance platform detection.

Extracted from crawl-results/analyze.py with additional platforms.
"""
from __future__ import annotations


# Platform name -> list of detection keywords in lowercase HTML
PLATFORM_SIGNATURES: dict[str, list[str]] = {
    "Legistar": ["legistar"],
    "Granicus": ["granicus", "granicusideas", "granicus.com"],
    "BoardDocs": ["boarddocs"],
    "Municode": ["municode", "library.municode"],
    "Socrata": ["socrata", "data.socrata"],
    "OpenGov": ["opengov.com", "opengov"],
    "GovQA": ["govqa"],
    "CivicClerk": ["civicclerk"],
    "PrimeGov": ["primegov"],
    "Novus Agenda": ["novusagenda"],
    "CivicEngage": ["civicengage"],
    "Swagit": ["swagit"],
    "iCompass": ["icompass"],
    "ViewPoint Cloud": ["viewpointcloud"],
    "Tyler Technologies": ["tylertech", "tyler-tech"],
    "Accela": ["accela"],
    "Laserfiche": ["laserfiche"],
    "JotForm": ["jotform"],
    "NIC/eGov": ["egov.com", "nicusa"],
    "CivicRec": ["civicrec"],
    "RecDesk": ["recdesk"],
    "SchoolMessenger": ["schoolmessenger"],
    "PowerSchool": ["powerschool"],
    "Infinite Campus": ["infinitecampus"],
    "Simbli": ["simbli"],
    "SchoolPointe": ["schoolpointe"],
    "Thrillshare": ["thrillshare"],
    "Peachjar": ["peachjar"],
    "FinalSite": ["finalsite.com"],
    # Platforms added from agent crawls
    "Apptegy": ["apptegy"],
    "SOCS": ["socs.net"],
    "Bonfire": ["gobonfire", "bonfirehub"],
    "JustFOIA": ["justfoia"],
    "NextRequest": ["nextrequest"],
    "MuckRock": ["muckrock"],
    "American Legal": ["amlegal", "american legal"],
    "eCode360": ["ecode360"],
    "General Code": ["generalcode"],
    "ClearGov": ["cleargov"],
    "Munetrix": ["munetrix"],
}


def detect_third_party(html: str) -> list[str]:
    """Detect third-party governance platforms from HTML content.

    Returns a list of platform names found.
    """
    platforms = []
    html_lower = html.lower()

    for platform, keywords in PLATFORM_SIGNATURES.items():
        for kw in keywords:
            if kw in html_lower:
                platforms.append(platform)
                break

    return platforms
