"""Load and filter unified crawl targets."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Optional

from .entity import EntityTarget


def load_targets(
    path: Path,
    *,
    states: Optional[list[str]] = None,
    entity_types: Optional[list[str]] = None,
    entity_names: Optional[list[str]] = None,
    web_only: bool = False,
    active_only: bool = True,
) -> list[EntityTarget]:
    """Load entities from unified-crawl-targets.json, applying optional filters.

    Args:
        path: Path to the JSON file.
        states: Filter to these state codes (e.g. ["VA", "CA"]).
        entity_types: Filter to these entity types.
        entity_names: Filter to entities whose name contains any of these strings.
        web_only: If True, exclude entities without a web_address.
        active_only: If True, exclude inactive entities.

    Returns:
        List of EntityTarget objects matching all filters.
    """
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    entities = [EntityTarget.from_dict(e) for e in data.get("entities", [])]

    if active_only:
        entities = [e for e in entities if e.active]
    if web_only:
        entities = [e for e in entities if e.has_web]
    if states:
        upper = {s.upper() for s in states}
        entities = [e for e in entities if e.state_code in upper]
    if entity_types:
        lower = {t.lower() for t in entity_types}
        entities = [e for e in entities if e.entity_type in lower]
    if entity_names:
        entities = [
            e for e in entities
            if any(n.lower() in e.name.lower() for n in entity_names)
        ]

    return entities


def load_metadata(path: Path) -> dict:
    """Load just the metadata section from unified-crawl-targets.json."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("metadata", {})
