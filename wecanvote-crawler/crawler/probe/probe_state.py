"""ProbeStateManager — extends CrawlStateManager with probe-specific fields.

Separate state file: ``probe_state_{run_id}.json``.  Same atomic-save pattern
(temp + rename) as the base class.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from crawler.probe import ProbePhase, PROBE_PHASES_REQUIRED


class ProbeStateManager:
    """Per-entity progress tracking for probe runs.

    State file schema::

        {
            "run_id": "probe-001",
            "entities": {
                "<census_id>": {
                    "phases_completed": ["homepage", "bodies", ...],
                    "bodies_discovered": [...],
                    "meetings_discovered": {...},
                    "document_inventory": [...],
                    "probe_data": {...},
                    "skip": false,
                    "skip_reason": ""
                }
            }
        }
    """

    def __init__(self, state_dir: Path, run_id: str = "default"):
        self.state_dir = Path(state_dir)
        self.run_id = run_id
        self._state_file = self.state_dir / f"probe_state_{run_id}.json"
        self._state: dict = self._load()

    def _load(self) -> dict:
        if self._state_file.exists():
            with open(self._state_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"run_id": self.run_id, "entities": {}}

    def reset(self) -> None:
        """Clear all state for a fresh run."""
        self._state = {"run_id": self.run_id, "entities": {}}
        if self._state_file.exists():
            self._state_file.unlink()

    def save(self) -> None:
        """Atomic write of state to disk."""
        self.state_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(
            dir=self.state_dir, suffix=".tmp", prefix="pstate_"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._state, f, indent=2, default=str)
            os.replace(tmp, self._state_file)
        except Exception:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    # ── Entity state ────────────────────────────────────────────────────

    def get_entity_state(self, census_id: str) -> dict:
        """Get or create state for an entity."""
        if census_id not in self._state["entities"]:
            self._state["entities"][census_id] = {
                "phases_completed": [],
                "bodies_discovered": [],
                "meetings_discovered": {},
                "document_inventory": [],
                "probe_data": {},
                "skip": False,
                "skip_reason": "",
            }
        return self._state["entities"][census_id]

    def mark_phase_complete(self, census_id: str, phase: str | ProbePhase) -> None:
        """Mark a phase as completed for an entity."""
        entity = self.get_entity_state(census_id)
        phase_str = str(phase)
        if phase_str not in entity["phases_completed"]:
            entity["phases_completed"].append(phase_str)
        self.save()

    def is_phase_complete(self, census_id: str, phase: str | ProbePhase) -> bool:
        entity = self.get_entity_state(census_id)
        return str(phase) in entity["phases_completed"]

    def is_entity_complete(self, census_id: str) -> bool:
        """Check if all required phases are completed."""
        entity = self.get_entity_state(census_id)
        completed = set(entity["phases_completed"])
        return all(str(p) in completed for p in PROBE_PHASES_REQUIRED)

    def set_skip(self, census_id: str, reason: str) -> None:
        entity = self.get_entity_state(census_id)
        entity["skip"] = True
        entity["skip_reason"] = reason
        self.save()

    def should_skip(self, census_id: str) -> bool:
        entity = self.get_entity_state(census_id)
        return entity.get("skip", False)

    # ── Probe-specific data storage ─────────────────────────────────────

    def store_bodies(self, census_id: str, bodies: list[dict]) -> None:
        entity = self.get_entity_state(census_id)
        entity["bodies_discovered"] = bodies
        self.save()

    def get_bodies(self, census_id: str) -> list[dict]:
        entity = self.get_entity_state(census_id)
        return entity.get("bodies_discovered", [])

    def store_meetings(self, census_id: str, meetings: dict) -> None:
        entity = self.get_entity_state(census_id)
        entity["meetings_discovered"] = meetings
        self.save()

    def get_meetings(self, census_id: str) -> dict:
        entity = self.get_entity_state(census_id)
        return entity.get("meetings_discovered", {})

    def store_document_inventory(self, census_id: str, docs: list[dict]) -> None:
        entity = self.get_entity_state(census_id)
        entity["document_inventory"] = docs
        self.save()

    def get_document_inventory(self, census_id: str) -> list[dict]:
        entity = self.get_entity_state(census_id)
        return entity.get("document_inventory", [])

    def store_probe_data(self, census_id: str, key: str, data) -> None:
        entity = self.get_entity_state(census_id)
        entity["probe_data"][key] = data
        self.save()

    def get_probe_data(self, census_id: str, key: str, default=None):
        entity = self.get_entity_state(census_id)
        return entity.get("probe_data", {}).get(key, default)

    # ── Aggregate stats ─────────────────────────────────────────────────

    @property
    def completed_count(self) -> int:
        return sum(
            1 for e in self._state["entities"].values()
            if all(
                str(p) in e.get("phases_completed", [])
                for p in PROBE_PHASES_REQUIRED
            )
        )

    @property
    def total_count(self) -> int:
        return len(self._state["entities"])
