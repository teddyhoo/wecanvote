"""GoverningBodyEnumerator — find all legislative bodies for a municipality.

Strategy depends on the detected platform:
  - Legistar: ``GET /v1/{client}/Bodies``
  - CivicClerk: ``GET /v1/MeetingTypes``
  - Granicus: Parse meeting category pages
  - Generic: BFS from meeting section URLs, match vocabulary body patterns
"""
from __future__ import annotations

import logging
import re
from typing import Any, Optional, TYPE_CHECKING

from crawler.probe.vocabulary import VocabularyStore
from crawler.probe.link_text_extractor import extract_nav_links

if TYPE_CHECKING:
    from crawler.fetching.http_client import TieredHttpClient

log = logging.getLogger(__name__)

# ── Body type keyword map ───────────────────────────────────────────────────

BODY_TYPE_KEYWORDS: dict[str, list[str]] = {
    "council": ["council", "alderm", "selectm", "commissioner", "legislat"],
    "planning": ["planning", "plan comm", "land use"],
    "zoning": ["zoning", "zone", "bza", "board of zoning", "appeals"],
    "historic": ["historic", "preservation", "architectural review", "arb"],
    "budget": ["finance", "budget", "audit", "fiscal"],
    "school": ["school board", "board of education"],
    "utility": ["utility", "water", "sewer", "electric"],
    "housing": ["housing", "redevelopment", "community development"],
}


def _classify_body_type(name: str, vocab: Optional[VocabularyStore] = None) -> str:
    """Classify a body name into a type using keywords and vocabulary."""
    lower = name.lower()

    # Vocabulary match first
    if vocab:
        btype = vocab.match_body_name(name)
        if btype:
            return btype

    # Keyword fallback
    for btype, keywords in BODY_TYPE_KEYWORDS.items():
        for kw in keywords:
            if kw in lower:
                return btype
    return "other"


def _is_primary_body(name: str, body_type: str) -> bool:
    """Heuristic: the main council/supervisors body is considered primary."""
    return body_type == "council"


# ── Enumerator ──────────────────────────────────────────────────────────────

class GoverningBodyEnumerator:
    """Discover all governing bodies for a municipality."""

    def __init__(
        self,
        http_client: "TieredHttpClient",
        vocab: VocabularyStore,
        *,
        max_bodies: int = 50,
    ):
        self.http = http_client
        self.vocab = vocab
        self.max_bodies = max_bodies

    def enumerate(
        self,
        *,
        platforms: list[str],
        legistar_client: str = "",
        meeting_section_urls: list[str] | None = None,
        homepage_html: str = "",
        homepage_url: str = "",
    ) -> list[dict[str, Any]]:
        """Find all governing bodies.

        Returns list of::

            {
                "name": "City Council",
                "type": "council",
                "platform_id": "123",   # API id if available
                "meeting_page_url": "https://...",
                "is_primary": True,
            }
        """
        bodies: list[dict[str, Any]] = []

        # Strategy 1: Legistar API
        if "Legistar" in platforms and legistar_client:
            bodies = self._enumerate_legistar(legistar_client)
            if bodies:
                log.info("Found %d bodies via Legistar API", len(bodies))
                return bodies[:self.max_bodies]

        # Strategy 2: CivicClerk API
        if "CivicClerk" in platforms:
            bodies = self._enumerate_civicclerk(homepage_url)
            if bodies:
                log.info("Found %d bodies via CivicClerk", len(bodies))
                return bodies[:self.max_bodies]

        # Strategy 3: Granicus category pages
        if "Granicus" in platforms:
            bodies = self._enumerate_granicus(meeting_section_urls or [], homepage_url)
            if bodies:
                log.info("Found %d bodies via Granicus", len(bodies))
                return bodies[:self.max_bodies]

        # Strategy 4: Generic HTML scraping from meeting section pages
        bodies = self._enumerate_generic(
            meeting_section_urls or [],
            homepage_html,
            homepage_url,
        )
        log.info("Found %d bodies via generic scraping", len(bodies))
        return bodies[:self.max_bodies]

    # ── Legistar ────────────────────────────────────────────────────────

    def _enumerate_legistar(self, client: str) -> list[dict[str, Any]]:
        api_base = f"https://webapi.legistar.com/v1/{client}"
        try:
            resp = self.http.get(f"{api_base}/Bodies", timeout=30)
            if resp.status_code != 200:
                return []
            raw_bodies = resp.json()
        except Exception as exc:
            log.debug("Legistar Bodies request failed: %s", exc)
            return []

        bodies = []
        for b in raw_bodies:
            name = b.get("BodyName", "")
            if not name:
                continue
            body_id = str(b.get("BodyId", ""))
            btype = _classify_body_type(name, self.vocab)
            bodies.append({
                "name": name,
                "type": btype,
                "platform_id": body_id,
                "meeting_page_url": (
                    f"https://{client}.legistar.com/Calendar.aspx"
                ),
                "is_primary": _is_primary_body(name, btype),
            })

        # Cache the slug
        self.vocab.learn_platform_slug("legistar", client, client)
        return bodies

    # ── CivicClerk ──────────────────────────────────────────────────────

    def _enumerate_civicclerk(self, homepage_url: str) -> list[dict[str, Any]]:
        """Probe CivicClerk meeting-type endpoints."""
        import urllib.parse
        domain = urllib.parse.urlparse(homepage_url).netloc
        # CivicClerk typically runs on a subdomain
        api_url = f"https://{domain}/api/v1/MeetingTypes"
        try:
            resp = self.http.get(api_url, timeout=20)
            if resp.status_code != 200:
                return []
            types = resp.json()
        except Exception:
            return []

        bodies = []
        for t in types if isinstance(types, list) else []:
            name = t.get("Name", "") or t.get("name", "")
            if not name:
                continue
            btype = _classify_body_type(name, self.vocab)
            bodies.append({
                "name": name,
                "type": btype,
                "platform_id": str(t.get("Id", t.get("id", ""))),
                "meeting_page_url": homepage_url,
                "is_primary": _is_primary_body(name, btype),
            })
        return bodies

    # ── Granicus ────────────────────────────────────────────────────────

    def _enumerate_granicus(
        self,
        meeting_urls: list[str],
        homepage_url: str,
    ) -> list[dict[str, Any]]:
        """Parse Granicus meeting category pages for body names."""
        bodies: list[dict[str, Any]] = []
        seen_names: set[str] = set()

        for url in meeting_urls[:5]:
            try:
                resp = self.http.get(url, timeout=30)
                if resp.status_code != 200:
                    continue
                html = resp.text
            except Exception:
                continue

            bodies.extend(
                self._extract_bodies_from_html(html, url, seen_names)
            )

        return bodies

    # ── Generic HTML scraping ───────────────────────────────────────────

    def _enumerate_generic(
        self,
        meeting_urls: list[str],
        homepage_html: str,
        homepage_url: str,
    ) -> list[dict[str, Any]]:
        """BFS from meeting section URLs, matching vocabulary body patterns."""
        bodies: list[dict[str, Any]] = []
        seen_names: set[str] = set()

        # First pass: extract from homepage
        if homepage_html:
            bodies.extend(
                self._extract_bodies_from_html(homepage_html, homepage_url, seen_names)
            )

        # Second pass: fetch meeting section pages
        for url in meeting_urls[:10]:
            try:
                resp = self.http.get(url, timeout=30)
                if resp.status_code != 200:
                    continue
                html = resp.text
            except Exception:
                continue

            bodies.extend(
                self._extract_bodies_from_html(html, url, seen_names)
            )

        # If no bodies found, create a default council body
        if not bodies:
            bodies.append({
                "name": "City Council",
                "type": "council",
                "platform_id": "",
                "meeting_page_url": meeting_urls[0] if meeting_urls else homepage_url,
                "is_primary": True,
            })

        return bodies

    def _extract_bodies_from_html(
        self,
        html: str,
        page_url: str,
        seen_names: set[str],
    ) -> list[dict[str, Any]]:
        """Extract governing body names from an HTML page.

        Looks for:
          1. Links whose text matches vocabulary body names
          2. Headings that match body-type keywords
          3. Select/option elements (common in meeting filters)
        """
        from bs4 import BeautifulSoup

        bodies: list[dict[str, Any]] = []
        soup = BeautifulSoup(html, "html.parser")

        # Check <a> tags
        for a in soup.find_all("a", href=True):
            text = a.get_text(separator=" ", strip=True)
            if not text or len(text) < 4 or len(text) > 100:
                continue
            btype = _classify_body_type(text, self.vocab)
            if btype != "other":
                key = text.strip().lower()
                if key not in seen_names:
                    seen_names.add(key)
                    import urllib.parse
                    full_url = urllib.parse.urljoin(page_url, a["href"])
                    bodies.append({
                        "name": text.strip(),
                        "type": btype,
                        "platform_id": "",
                        "meeting_page_url": full_url,
                        "is_primary": _is_primary_body(text, btype),
                    })

        # Check <select> / <option> elements (meeting type dropdowns)
        for option in soup.find_all("option"):
            text = option.get_text(strip=True)
            if not text or len(text) < 4 or len(text) > 100:
                continue
            btype = _classify_body_type(text, self.vocab)
            if btype != "other":
                key = text.strip().lower()
                if key not in seen_names:
                    seen_names.add(key)
                    bodies.append({
                        "name": text.strip(),
                        "type": btype,
                        "platform_id": option.get("value", ""),
                        "meeting_page_url": page_url,
                        "is_primary": _is_primary_body(text, btype),
                    })

        # Check headings
        for tag_name in ["h1", "h2", "h3", "h4"]:
            for h in soup.find_all(tag_name):
                text = h.get_text(separator=" ", strip=True)
                if not text or len(text) < 4 or len(text) > 100:
                    continue
                btype = _classify_body_type(text, self.vocab)
                if btype != "other":
                    key = text.strip().lower()
                    if key not in seen_names:
                        seen_names.add(key)
                        bodies.append({
                            "name": text.strip(),
                            "type": btype,
                            "platform_id": "",
                            "meeting_page_url": page_url,
                            "is_primary": _is_primary_body(text, btype),
                        })

        return bodies
