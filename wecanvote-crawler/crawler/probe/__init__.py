"""Deep crawl probe — meeting-centric navigation for civic document discovery.

The probe system finds governing bodies, enumerates their meetings and
agenda items, and inventories attached documents with a growing vocabulary
that transfers knowledge across municipalities and states.
"""
from __future__ import annotations

from enum import Enum


class ProbePhase(str, Enum):
    """Phases of the deep crawl probe pipeline."""

    HOMEPAGE = "homepage"
    BODIES = "bodies"
    MEETINGS = "meetings"
    INVENTORY = "inventory"
    CLASSIFY = "classify"
    DOWNLOAD = "download"
    REPORT = "report"

    def __str__(self) -> str:
        return self.value


PROBE_PHASES_REQUIRED = [
    ProbePhase.HOMEPAGE,
    ProbePhase.BODIES,
    ProbePhase.MEETINGS,
    ProbePhase.INVENTORY,
    ProbePhase.CLASSIFY,
    ProbePhase.REPORT,
]
"""Phases that must complete for a probe to be considered done (download is optional)."""
