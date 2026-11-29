"""VocabularyStore — growing taxonomy of civic navigation and document terms.

Persists as ``{state_dir}/probe_vocabulary.json``. Loaded at startup, saved
after every entity.  Grows continuously — frequency across entities directly
influences BFS priority scoring on subsequent entities.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Optional

from crawler.analysis.relevance import RELEVANCE_KEYWORDS

# ── Stop-words for nav-link learning ────────────────────────────────────────
_STOP_NAV = frozenset({
    "home", "contact", "login", "sign in", "sign up", "register",
    "search", "menu", "close", "skip to content", "skip to main",
    "back to top", "toggle navigation", "accessibility", "sitemap",
    "privacy", "privacy policy", "terms", "terms of use",
    "disclaimer", "copyright", "translate", "language", "english",
    "espanol", "twitter", "facebook", "instagram", "youtube", "linkedin",
})

_MIN_TERM_LEN = 3


# ── Seed data ───────────────────────────────────────────────────────────────

def _seed_nav_link_patterns() -> dict[str, dict]:
    """Seed ~50 nav-link patterns subcategorised."""
    meeting_legislative = [
        "city council", "town council", "village board", "board of supervisors",
        "board of trustees", "commissioners court", "board of aldermen",
        "council meetings", "legislative meetings", "public meetings",
        "meeting agendas", "agendas & minutes", "agendas and minutes",
        "meeting calendar", "board meetings", "council agenda",
        "council minutes", "board of commissioners", "selectmen",
        "town meeting", "council chambers", "public hearings",
        "planning commission", "plan commission", "board of zoning appeals",
        "zoning board", "historic preservation", "architectural review board",
        "housing authority", "redevelopment authority",
    ]
    budget_finance = [
        "budget", "finance", "financial reports", "annual budget",
        "adopted budget", "proposed budget", "capital improvement",
        "capital improvement plan", "audit", "cafr", "acfr",
        "comprehensive annual financial report", "fiscal year",
        "revenue", "expenditures",
    ]
    document_centers = [
        "document center", "document library", "documents",
        "agenda center", "minutestraq", "records", "public records",
        "ordinances", "resolutions", "code of ordinances",
    ]

    patterns: dict[str, dict] = {}
    for text in meeting_legislative:
        patterns[text.lower()] = {
            "subcategory": "meeting_legislative",
            "count": 1,
            "first_seen": "_seed",
        }
    for text in budget_finance:
        patterns[text.lower()] = {
            "subcategory": "budget_finance",
            "count": 1,
            "first_seen": "_seed",
        }
    for text in document_centers:
        patterns[text.lower()] = {
            "subcategory": "document_centers",
            "count": 1,
            "first_seen": "_seed",
        }
    return patterns


def _seed_governing_body_names() -> dict[str, dict]:
    """Seed ~30 governing-body names with type classification."""
    bodies = {
        "city council": "council",
        "town council": "council",
        "village board": "council",
        "board of supervisors": "council",
        "board of trustees": "council",
        "board of aldermen": "council",
        "commissioners court": "council",
        "board of commissioners": "council",
        "selectboard": "council",
        "planning commission": "planning",
        "plan commission": "planning",
        "planning board": "planning",
        "land use committee": "planning",
        "board of zoning appeals": "zoning",
        "zoning board of adjustment": "zoning",
        "zoning hearing board": "zoning",
        "historic preservation commission": "historic",
        "architectural review board": "historic",
        "landmarks commission": "historic",
        "finance committee": "budget",
        "budget committee": "budget",
        "audit committee": "budget",
        "school board": "school",
        "board of education": "school",
        "utility board": "utility",
        "water authority": "utility",
        "housing authority": "housing",
        "redevelopment authority": "housing",
        "community development commission": "housing",
        "parks and recreation board": "other",
    }
    return {
        name: {"type": btype, "count": 1, "first_seen": "_seed"}
        for name, btype in bodies.items()
    }


def _seed_document_type_terms() -> dict[str, dict]:
    """Seed ~40 document-type terms in two subcategories."""
    zoning_permitting = [
        "special use permit", "sup", "conditional use permit", "cup",
        "variance", "rezoning", "site plan review", "site plan",
        "subdivision", "plat", "annexation", "overlay district",
        "design review", "certificate of appropriateness",
        "planned unit development", "pud", "zoning amendment",
        "zoning map amendment", "text amendment", "proffer",
        "proffers", "special exception",
    ]
    budget_pension = [
        "cafr", "acfr", "adopted budget", "proposed budget",
        "capital improvement plan", "cip", "pension fund report",
        "actuarial valuation", "annual financial report",
        "comprehensive annual financial report", "audit report",
        "single audit", "popular annual financial report", "pafr",
        "operating budget", "debt service", "bond issuance",
        "tax rate", "millage rate", "revenue forecast",
    ]

    terms: dict[str, dict] = {}
    for t in zoning_permitting:
        terms[t.lower()] = {
            "subcategory": "zoning_permitting",
            "count": 1,
            "first_seen": "_seed",
        }
    for t in budget_pension:
        terms[t.lower()] = {
            "subcategory": "budget_pension",
            "count": 1,
            "first_seen": "_seed",
        }
    return terms


def _seed_url_path_patterns() -> dict[str, dict]:
    """Seed URL path segments that commonly contain target documents."""
    segments = [
        "/agendacenter", "/agenda-center", "/agendas-minutes",
        "/minutestraq", "/meetingportal",
        "/finance/budget", "/budget", "/financial-reports",
        "/council/meetings", "/meetings", "/public-meetings",
        "/boards-commissions", "/boards-and-commissions",
        "/documentcenter", "/document-center", "/documents",
        "/planning/zoning", "/zoning", "/permits",
        "/ordinances", "/resolutions", "/legislation",
    ]
    return {
        s: {"count": 1, "first_seen": "_seed"}
        for s in segments
    }


# ── VocabularyStore ─────────────────────────────────────────────────────────

class VocabularyStore:
    """Growing taxonomy that transfers knowledge across municipalities.

    Categories:
        nav_link_patterns     — link text leading to meeting/budget/doc pages
        governing_body_names  — names with type classification
        document_type_terms   — specific document types (zoning/budget)
        url_path_patterns     — URL path segments containing target docs
        platform_slugs        — cached platform client slugs
    """

    def __init__(self, state_dir: Path):
        self._path = Path(state_dir) / "probe_vocabulary.json"
        self._data: dict = self._load()

    # ── persistence ─────────────────────────────────────────────────────

    def _load(self) -> dict:
        if self._path.exists():
            with open(self._path, "r", encoding="utf-8") as f:
                return json.load(f)
        return self._seed()

    def _seed(self) -> dict:
        return {
            "nav_link_patterns": _seed_nav_link_patterns(),
            "governing_body_names": _seed_governing_body_names(),
            "document_type_terms": _seed_document_type_terms(),
            "url_path_patterns": _seed_url_path_patterns(),
            "platform_slugs": {},
        }

    def save(self) -> None:
        """Atomic write to disk."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(
            dir=self._path.parent, suffix=".tmp", prefix="vocab_"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, default=str)
            os.replace(tmp, self._path)
        except Exception:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    def reset(self) -> None:
        """Reset to seed vocabulary."""
        self._data = self._seed()
        if self._path.exists():
            self._path.unlink()

    # ── read accessors ──────────────────────────────────────────────────

    @property
    def nav_link_patterns(self) -> dict[str, dict]:
        return self._data["nav_link_patterns"]

    @property
    def governing_body_names(self) -> dict[str, dict]:
        return self._data["governing_body_names"]

    @property
    def document_type_terms(self) -> dict[str, dict]:
        return self._data["document_type_terms"]

    @property
    def url_path_patterns(self) -> dict[str, dict]:
        return self._data["url_path_patterns"]

    @property
    def platform_slugs(self) -> dict[str, dict]:
        return self._data["platform_slugs"]

    # ── matching helpers ────────────────────────────────────────────────

    def match_nav_link(self, link_text: str) -> Optional[str]:
        """Return subcategory if *link_text* matches a known nav pattern, else None."""
        key = link_text.strip().lower()
        entry = self._data["nav_link_patterns"].get(key)
        if entry:
            return entry["subcategory"]
        # Partial match: check if any pattern is contained in the text
        for pat, info in self._data["nav_link_patterns"].items():
            if len(pat) >= _MIN_TERM_LEN and pat in key:
                return info["subcategory"]
        return None

    def match_body_name(self, name: str) -> Optional[str]:
        """Return body type if *name* matches a known governing body, else None."""
        key = name.strip().lower()
        entry = self._data["governing_body_names"].get(key)
        if entry:
            return entry["type"]
        for pat, info in self._data["governing_body_names"].items():
            if len(pat) >= _MIN_TERM_LEN and pat in key:
                return info["type"]
        return None

    def match_document_term(self, text: str) -> Optional[str]:
        """Return subcategory if *text* contains a known document term, else None."""
        lower = text.strip().lower()
        for term, info in self._data["document_type_terms"].items():
            if len(term) >= _MIN_TERM_LEN and term in lower:
                return info["subcategory"]
        return None

    def url_pattern_boost(self, url: str) -> int:
        """Return a priority boost for *url* based on known path patterns.

        Patterns seen 10+ times across entities get +2, 5+ get +1.
        """
        url_lower = url.lower()
        boost = 0
        for pat, info in self._data["url_path_patterns"].items():
            if pat in url_lower:
                count = info.get("count", 1)
                if count >= 10:
                    boost = max(boost, 2)
                elif count >= 5:
                    boost = max(boost, 1)
        return boost

    def get_platform_slug(self, platform: str, entity_key: str) -> Optional[str]:
        """Retrieve a cached platform slug."""
        return self._data["platform_slugs"].get(platform, {}).get(entity_key)

    # ── learning methods (called after each entity completes) ───────────

    def learn_nav_links(
        self,
        links: list[dict],
        entity_name: str,
    ) -> list[str]:
        """Learn new nav-link patterns from discovered links.

        Args:
            links: list of ``{"text": str, "href": str, "subcategory": str}``
            entity_name: name of the entity that produced these.

        Returns:
            List of newly added patterns.
        """
        new = []
        for link in links:
            text = link.get("text", "").strip().lower()
            if len(text) < _MIN_TERM_LEN or text in _STOP_NAV:
                continue
            subcat = link.get("subcategory", "meeting_legislative")
            store = self._data["nav_link_patterns"]
            if text in store:
                store[text]["count"] = store[text].get("count", 1) + 1
            else:
                store[text] = {
                    "subcategory": subcat,
                    "count": 1,
                    "first_seen": entity_name,
                }
                new.append(text)
        return new

    def learn_governing_bodies(
        self,
        bodies: list[dict],
        entity_name: str,
    ) -> list[str]:
        """Learn new governing body names.

        Args:
            bodies: list of ``{"name": str, "type": str}``

        Returns:
            List of newly added body names.
        """
        new = []
        for body in bodies:
            name = body.get("name", "").strip().lower()
            btype = body.get("type", "other")
            if len(name) < _MIN_TERM_LEN or name in _STOP_NAV:
                continue
            store = self._data["governing_body_names"]
            if name in store:
                store[name]["count"] = store[name].get("count", 1) + 1
            else:
                store[name] = {
                    "type": btype,
                    "count": 1,
                    "first_seen": entity_name,
                }
                new.append(name)
        return new

    def learn_document_terms(
        self,
        terms: list[dict],
        entity_name: str,
    ) -> list[str]:
        """Learn new document-type terms.

        Args:
            terms: list of ``{"term": str, "subcategory": str}``

        Returns:
            List of newly added terms.
        """
        new = []
        for item in terms:
            term = item.get("term", "").strip().lower()
            subcat = item.get("subcategory", "zoning_permitting")
            if len(term) < _MIN_TERM_LEN or term in _STOP_NAV:
                continue
            store = self._data["document_type_terms"]
            if term in store:
                store[term]["count"] = store[term].get("count", 1) + 1
            else:
                store[term] = {
                    "subcategory": subcat,
                    "count": 1,
                    "first_seen": entity_name,
                }
                new.append(term)
        return new

    def learn_url_patterns(
        self,
        urls: list[str],
        entity_name: str,
    ) -> list[str]:
        """Learn new URL path patterns from discovered document URLs.

        Extracts the first two path segments and stores them if they look
        like navigation paths (not hashes, not too long).

        Returns:
            List of newly added patterns.
        """
        import urllib.parse

        new = []
        for url in urls:
            path = urllib.parse.urlparse(url).path.lower()
            segments = [s for s in path.split("/") if s]
            # Take first 1-2 meaningful segments
            prefix = "/" + "/".join(segments[:2]) if segments else ""
            if len(prefix) < 3 or len(prefix) > 60:
                continue
            store = self._data["url_path_patterns"]
            if prefix in store:
                store[prefix]["count"] = store[prefix].get("count", 1) + 1
            else:
                store[prefix] = {"count": 1, "first_seen": entity_name}
                new.append(prefix)
        return new

    def learn_platform_slug(
        self,
        platform: str,
        entity_key: str,
        slug: str,
    ) -> None:
        """Cache a platform client slug for future lookups."""
        if platform not in self._data["platform_slugs"]:
            self._data["platform_slugs"][platform] = {}
        self._data["platform_slugs"][platform][entity_key] = slug

    # ── statistics ──────────────────────────────────────────────────────

    def stats(self) -> dict:
        """Return vocabulary statistics."""
        return {
            "nav_link_patterns": len(self._data["nav_link_patterns"]),
            "governing_body_names": len(self._data["governing_body_names"]),
            "document_type_terms": len(self._data["document_type_terms"]),
            "url_path_patterns": len(self._data["url_path_patterns"]),
            "platform_slugs": sum(
                len(v) for v in self._data["platform_slugs"].values()
            ),
            "total_entries": (
                len(self._data["nav_link_patterns"])
                + len(self._data["governing_body_names"])
                + len(self._data["document_type_terms"])
                + len(self._data["url_path_patterns"])
            ),
        }

    def top_patterns(self, category: str, n: int = 10) -> list[tuple[str, int]]:
        """Return the *n* most frequent entries in *category*."""
        store = self._data.get(category, {})
        items = [(k, v.get("count", 1)) for k, v in store.items()]
        items.sort(key=lambda x: x[1], reverse=True)
        return items[:n]
