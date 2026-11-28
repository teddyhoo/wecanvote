"""Crawl state management with JSON checkpointing."""
from __future__ import annotations
import json
import os
import tempfile
from pathlib import Path
from typing import Optional


class CrawlStateManager:
    """Per-entity progress tracking with JSON checkpointing.

    State file is a single JSON file per run, stored in state_dir.
    Uses atomic writes (write to temp + rename) to prevent corruption.
    """

    def __init__(self, state_dir: Path, run_id: str = "default"):
        self.state_dir = Path(state_dir)
        self.run_id = run_id
        self._state_file = self.state_dir / f"crawl_state_{run_id}.json"
        self._state: dict = self._load()

    def _load(self) -> dict:
        if self._state_file.exists():
            with open(self._state_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"run_id": self.run_id, "entities": {}}

    def reset(self) -> None:
        """Clear all state for a fresh crawl run."""
        self._state = {"run_id": self.run_id, "entities": {}}
        if self._state_file.exists():
            self._state_file.unlink()

    def save(self) -> None:
        """Atomic write of state to disk."""
        self.state_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            dir=self.state_dir, suffix=".tmp", prefix="state_"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._state, f, indent=2, default=str)
            os.replace(tmp_path, self._state_file)
        except Exception:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise

    def get_entity_state(self, census_id: str) -> dict:
        """Get or create state for an entity."""
        if census_id not in self._state["entities"]:
            self._state["entities"][census_id] = {
                "phases_completed": [],
                "pages_discovered": [],
                "pages_crawled": [],
                "pdfs_discovered": [],
                "pdfs_downloaded": [],
                "skip": False,
                "skip_reason": "",
                "crawl_data": {},
            }
        return self._state["entities"][census_id]

    def mark_phase_complete(self, census_id: str, phase: str) -> None:
        """Mark a phase as completed for an entity."""
        entity = self.get_entity_state(census_id)
        if phase not in entity["phases_completed"]:
            entity["phases_completed"].append(phase)
        self.save()

    def is_phase_complete(self, census_id: str, phase: str) -> bool:
        """Check if a phase is completed for an entity."""
        entity = self.get_entity_state(census_id)
        return phase in entity["phases_completed"]

    def is_entity_complete(self, census_id: str) -> bool:
        """Check if all phases are completed for an entity."""
        entity = self.get_entity_state(census_id)
        required = ["discovery", "sitemap", "crawl", "platforms", "pdfs", "assemble"]
        return all(p in entity["phases_completed"] for p in required)

    def set_skip(self, census_id: str, reason: str) -> None:
        """Mark an entity to be skipped."""
        entity = self.get_entity_state(census_id)
        entity["skip"] = True
        entity["skip_reason"] = reason
        self.save()

    def should_skip(self, census_id: str) -> bool:
        """Check if an entity should be skipped."""
        entity = self.get_entity_state(census_id)
        return entity.get("skip", False)

    def store_crawl_data(self, census_id: str, key: str, data) -> None:
        """Store intermediate crawl data for an entity."""
        entity = self.get_entity_state(census_id)
        entity["crawl_data"][key] = data
        self.save()

    def get_crawl_data(self, census_id: str, key: str, default=None):
        """Retrieve intermediate crawl data for an entity."""
        entity = self.get_entity_state(census_id)
        return entity.get("crawl_data", {}).get(key, default)

    @property
    def completed_count(self) -> int:
        return sum(
            1 for e in self._state["entities"].values()
            if "assemble" in e.get("phases_completed", [])
        )

    @property
    def total_count(self) -> int:
        return len(self._state["entities"])
