"""Entity target dataclass."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class EntityTarget:
    """A single municipal entity to crawl.

    Fields mirror unified-crawl-targets.json entries.
    """
    census_id: str
    name: str
    entity_type: str
    state_code: str
    state_name: str = ""
    selection_role: Optional[str] = None
    county_area: Optional[str] = None
    web_address: Optional[str] = None
    population: Optional[int] = None
    enrollment: Optional[int] = None
    active: bool = True
    source_tier: int = 1

    @property
    def has_web(self) -> bool:
        return bool(self.web_address and self.web_address not in ("", "null"))

    @property
    def slug(self) -> str:
        return self.name.lower().replace(" ", "-").replace(".", "")

    @classmethod
    def from_dict(cls, d: dict) -> EntityTarget:
        return cls(
            census_id=d.get("census_id", ""),
            name=d.get("name", ""),
            entity_type=d.get("entity_type", ""),
            state_code=d.get("state_code", ""),
            state_name=d.get("state_name", ""),
            selection_role=d.get("selection_role"),
            county_area=d.get("county_area"),
            web_address=d.get("web_address"),
            population=d.get("population"),
            enrollment=d.get("enrollment"),
            active=d.get("active", True),
            source_tier=d.get("source_tier", 1),
        )
