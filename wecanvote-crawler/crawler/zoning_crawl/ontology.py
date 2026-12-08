"""Ontology loader — loads zoning-ontology.json and provides classification helpers.

Loads the JSON once at module level and exposes:
    get_document_type_patterns()  — compiled regex patterns sorted by priority
    get_request_type()            — resolve local term to canonical via state terminology
    get_body_canonical()          — normalize body names to canonical form
    classify_by_ontology()        — match a URL+link_text against all document_type patterns
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

# ── Load ontology JSON once at module level ──────────────────────────────

_ONTOLOGY_PATH = (
    Path(__file__).resolve().parents[2]  # wecanvote-crawler/
    / ".."
    / "municipality-cache"
    / "zoning-ontology.json"
)

_ontology: dict = {}


def _load_ontology() -> dict:
    """Load and return the ontology dict, caching in module global."""
    global _ontology
    if _ontology:
        return _ontology

    path = _ONTOLOGY_PATH.resolve()
    if not path.exists():
        log.warning("Ontology file not found at %s", path)
        return {}

    with open(path, encoding="utf-8") as f:
        _ontology = json.load(f)

    log.debug("Loaded zoning ontology v%s from %s", _ontology.get("version"), path)
    return _ontology


# ── Compiled document-type patterns (cached) ─────────────────────────────

_compiled_patterns: list[tuple[str, re.Pattern, int]] | None = None


def get_document_type_patterns() -> list[tuple[str, re.Pattern, int]]:
    """Return (type_key, compiled_pattern, priority) sorted by priority descending.

    Patterns are compiled from both url_pattern and link_text_pattern fields,
    OR-combined into a single regex per document type.
    """
    global _compiled_patterns
    if _compiled_patterns is not None:
        return _compiled_patterns

    ontology = _load_ontology()
    doc_types = ontology.get("document_types", {})

    patterns: list[tuple[str, re.Pattern, int]] = []

    for _category, types in doc_types.items():
        for type_key, entry in types.items():
            url_pat = entry.get("url_pattern", "")
            text_pat = entry.get("link_text_pattern", "")
            priority = entry.get("priority", 5)

            # Combine both patterns with OR — either can match
            parts = [p for p in (url_pat, text_pat) if p]
            if not parts:
                continue

            combined = "|".join(f"(?:{p})" for p in parts)
            try:
                compiled = re.compile(combined, re.IGNORECASE)
            except re.error as exc:
                log.warning("Bad regex for document type %s: %s", type_key, exc)
                continue

            patterns.append((type_key, compiled, priority))

    # Sort by priority descending (highest priority matched first)
    patterns.sort(key=lambda t: t[2], reverse=True)
    _compiled_patterns = patterns
    return _compiled_patterns


# ── Request type resolution ──────────────────────────────────────────────

def get_request_type(term: str, state_code: str | None = None) -> str:
    """Resolve a local term to its canonical request type.

    Checks state_terminology.term_map first (if state_code provided),
    then falls back to matching against request_types synonyms.
    Returns the original term lowered if no match found.
    """
    ontology = _load_ontology()
    term_lower = term.strip().lower()

    # 1. Check state-specific term_map
    if state_code:
        state_info = ontology.get("state_terminology", {}).get(state_code.upper(), {})
        term_map = state_info.get("term_map", {})
        for local_term, canonical in term_map.items():
            if local_term.lower() == term_lower:
                return canonical

    # 2. Check request_types synonyms and abbreviations
    for _key, entry in ontology.get("request_types", {}).items():
        canonical = entry.get("canonical", "")
        if term_lower == canonical:
            return canonical
        for syn in entry.get("synonyms", []):
            if syn.lower() == term_lower:
                return canonical
        for abbr in entry.get("abbreviations", []):
            if abbr.lower() == term_lower:
                return canonical

    return term_lower


# ── Body name normalization ──────────────────────────────────────────────

def get_body_canonical(name: str) -> str:
    """Normalize a body name to its canonical form.

    Returns the canonical name if matched, otherwise the original name stripped.
    """
    ontology = _load_ontology()
    name_lower = name.strip().lower()

    for _key, entry in ontology.get("bodies", {}).items():
        canonical = entry.get("canonical", "")
        if name_lower == canonical.lower():
            return canonical
        abbr = entry.get("abbreviation", "")
        if abbr and name_lower == abbr.lower():
            return canonical
        for syn in entry.get("synonyms", []):
            if syn.lower() == name_lower:
                return canonical

    return name.strip()


# ── Document classification ──────────────────────────────────────────────

def classify_by_ontology(url: str, link_text: str) -> Optional[str]:
    """Classify a document by matching URL + link_text against ontology patterns.

    Tries all document_type patterns in priority order (highest first).
    Returns the first matching type_key, or None if nothing matches.
    """
    combined = f"{url} {link_text}"
    if not combined.strip():
        return None

    for type_key, pattern, _priority in get_document_type_patterns():
        if pattern.search(combined):
            return type_key

    return None
