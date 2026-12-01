"""Build event timelines by linking zoning matters across meetings.

Groups extracted matter partials by normalized ID, applies fuzzy
matching for unlinked items, cross-references Legistar agenda data,
and infers current status from the last action.
"""
from __future__ import annotations

import json
import logging
import os
import re
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Optional

from crawler.zoning.schemas import ZoningMatter, ZoningEvent

log = logging.getLogger(__name__)


class TimelineBuilder:
    """Assemble zoning matter timelines from extracted partials."""

    def __init__(self, output_dir: Path, state_code: str = "VA"):
        self.output_dir = Path(output_dir) / "zoning-analysis" / state_code.lower()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.state_code = state_code

    def build_entity_timeline(
        self,
        entity_slug: str,
        matters: list[ZoningMatter],
        meetings: Optional[dict[str, list[dict[str, Any]]]] = None,
    ) -> list[dict[str, Any]]:
        """Build a unified timeline for one entity.

        Steps:
        1. Group by normalized matter_id
        2. Fuzzy-link unlinked items
        3. Cross-reference Legistar data from meetings
        4. Sort events chronologically
        5. Infer status
        6. Write output JSON

        Args:
            entity_slug: Entity slug for file naming.
            matters: List of extracted ZoningMatter partials.
            meetings: Optional probe meeting data for cross-referencing.

        Returns:
            List of unified matter dicts.
        """
        if not matters:
            log.info("No matters to build timeline for %s", entity_slug)
            return []

        # Step 1: Group by normalized matter_id
        groups: dict[str, list[ZoningMatter]] = defaultdict(list)
        unlinked: list[ZoningMatter] = []

        for matter in matters:
            norm_id = _normalize_matter_id(matter.matter_id)
            if norm_id.startswith("SYNTH-"):
                unlinked.append(matter)
            else:
                groups[norm_id].append(matter)

        log.info(
            "Entity %s: %d matters grouped by ID, %d unlinked",
            entity_slug, len(groups), len(unlinked),
        )

        # Step 2: Fuzzy-link unlinked items
        for matter in unlinked:
            best_match = self._fuzzy_match(matter, groups)
            if best_match:
                groups[best_match].append(matter)
            else:
                # Keep as standalone
                groups[_normalize_matter_id(matter.matter_id)].append(matter)

        # Step 3: Cross-reference Legistar agenda data
        if meetings:
            self._cross_reference_meetings(groups, meetings)

        # Step 4+5+6: Merge, sort, infer, output
        unified: list[dict[str, Any]] = []
        for norm_id, group in groups.items():
            merged = self._merge_matters(group)
            unified.append(merged.to_dict())

        # Sort by first_seen_date
        unified.sort(key=lambda m: m.get("first_seen_date", ""))

        # Write output
        output_path = self.output_dir / f"{entity_slug}.json"
        self._write_json(output_path, {
            "entity_slug": entity_slug,
            "state": self.state_code,
            "matter_count": len(unified),
            "matters": unified,
        })

        log.info(
            "Built timeline for %s: %d unified matters → %s",
            entity_slug, len(unified), output_path,
        )
        return unified

    def _merge_matters(self, group: list[ZoningMatter]) -> ZoningMatter:
        """Merge multiple partials into one unified matter."""
        if len(group) == 1:
            matter = group[0]
            matter.events.sort(key=lambda e: e.date)
            matter.current_status = _infer_status(matter.events)
            if matter.events:
                matter.first_seen_date = matter.events[0].date
                matter.last_action_date = matter.events[-1].date
            return matter

        # Use the first non-synthetic ID
        primary = group[0]
        for m in group:
            if not m.matter_id.startswith("SYNTH-"):
                primary = m
                break

        # Collect all events
        all_events: list[ZoningEvent] = []
        alternate_ids: set[str] = set()
        max_confidence = 0.0

        for m in group:
            all_events.extend(m.events)
            if m.matter_id != primary.matter_id:
                alternate_ids.add(m.matter_id)
            alternate_ids.update(m.alternate_ids)
            max_confidence = max(max_confidence, m.extraction_confidence)

            # Merge fields — prefer non-empty values
            if not primary.applicant.name and m.applicant.name:
                primary.applicant = m.applicant
            if not primary.property.address and m.property.address:
                primary.property = m.property
            if not primary.description and m.description:
                primary.description = m.description
            if primary.request_type == "other" and m.request_type != "other":
                primary.request_type = m.request_type

        # Deduplicate events by (date, body, source_pdf_url)
        seen: set[tuple[str, str, str]] = set()
        deduped: list[ZoningEvent] = []
        for event in all_events:
            key = (event.date, event.body, event.source_pdf_url)
            if key not in seen:
                seen.add(key)
                deduped.append(event)

        # Sort chronologically
        deduped.sort(key=lambda e: e.date)

        primary.events = deduped
        primary.alternate_ids = sorted(alternate_ids - {primary.matter_id, ""})
        primary.extraction_confidence = max_confidence
        primary.current_status = _infer_status(deduped)

        if deduped:
            primary.first_seen_date = deduped[0].date
            primary.last_action_date = deduped[-1].date

        return primary

    def _fuzzy_match(
        self,
        matter: ZoningMatter,
        groups: dict[str, list[ZoningMatter]],
    ) -> Optional[str]:
        """Try to match an unlinked matter to an existing group.

        Uses property address Jaccard similarity and applicant token overlap.
        """
        if not matter.property.address:
            return None

        matter_tokens = _tokenize(matter.property.address)
        if not matter_tokens:
            return None

        best_score = 0.0
        best_id: Optional[str] = None

        for norm_id, group in groups.items():
            for existing in group:
                score = 0.0

                # Address Jaccard similarity
                existing_tokens = _tokenize(existing.property.address)
                if existing_tokens:
                    intersection = matter_tokens & existing_tokens
                    union = matter_tokens | existing_tokens
                    jaccard = len(intersection) / len(union) if union else 0
                    if jaccard > 0.6:
                        score += jaccard * 0.6

                # Applicant token overlap
                if matter.applicant.name and existing.applicant.name:
                    m_app = _tokenize(matter.applicant.name)
                    e_app = _tokenize(existing.applicant.name)
                    if m_app and e_app:
                        overlap = len(m_app & e_app) / max(len(m_app), len(e_app))
                        if overlap > 0.6:
                            score += overlap * 0.4

                if score > best_score and score > 0.5:
                    best_score = score
                    best_id = norm_id

        return best_id

    def _cross_reference_meetings(
        self,
        groups: dict[str, list[ZoningMatter]],
        meetings: dict[str, list[dict[str, Any]]],
    ) -> None:
        """Cross-reference with Legistar agenda item matter_id fields."""
        # Build lookup from Legistar matter_id → agenda item info
        legistar_items: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for body_name, body_meetings in meetings.items():
            for meeting in body_meetings:
                for item in meeting.get("agenda_items", []):
                    mid = item.get("matter_id", "")
                    if mid:
                        legistar_items[str(mid)].append({
                            "body": body_name,
                            "date": meeting.get("date", ""),
                            "title": item.get("title", ""),
                            "action_text": item.get("action_text", ""),
                            "matter_type": item.get("matter_type", ""),
                            "attachment_urls": item.get("attachment_urls", []),
                        })

        if not legistar_items:
            return

        # Try to match groups by matter_id
        for norm_id, group in groups.items():
            for matter in group:
                # Check if Legistar has this matter
                for lid, items in legistar_items.items():
                    lid_norm = _normalize_matter_id(lid)
                    if lid_norm == norm_id or lid in (matter.matter_id, *matter.alternate_ids):
                        if f"Legistar:{lid}" not in matter.alternate_ids:
                            matter.alternate_ids.append(f"Legistar:{lid}")
                        # Add events from Legistar that we don't already have
                        existing_dates = {e.date for e in matter.events}
                        for item in items:
                            if item["date"] and item["date"] not in existing_dates:
                                matter.events.append(ZoningEvent(
                                    date=item["date"],
                                    body=item["body"],
                                    action_type=_action_text_to_type(item["action_text"]),
                                    description=item["title"],
                                    outcome=_action_text_to_outcome(item["action_text"]),
                                ))

    def _write_json(self, path: Path, data: Any) -> None:
        """Atomic JSON write."""
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(
            dir=path.parent, suffix=".tmp", prefix="timeline_",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
            os.replace(tmp, path)
        except Exception:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise


# ── Helpers ──────────────────────────────────────────────────────────────────

def _normalize_matter_id(matter_id: str) -> str:
    """Normalize a matter ID for grouping.

    Strips leading zeros, uppercases, normalizes separators.
    """
    if not matter_id:
        return matter_id

    s = matter_id.upper().strip()
    # Normalize separators
    s = re.sub(r"[/\\.]", "-", s)
    # Strip leading zeros in numeric segments
    parts = s.split("-")
    normalized = []
    for part in parts:
        if part.isdigit():
            normalized.append(str(int(part)))
        else:
            normalized.append(part)
    return "-".join(normalized)


def _tokenize(text: str) -> set[str]:
    """Tokenize text into lowercase word set for similarity comparison."""
    if not text:
        return set()
    words = re.findall(r"[a-z0-9]+", text.lower())
    # Remove common stop words
    stop = {"the", "of", "at", "in", "on", "and", "or", "a", "an", "to", "for", "st", "rd", "ave", "dr", "ln"}
    return {w for w in words if w not in stop and len(w) > 1}


def _infer_status(events: list[ZoningEvent]) -> str:
    """Infer current status from the last event's outcome."""
    if not events:
        return "pending"

    last = events[-1]
    outcome = last.outcome.lower() if last.outcome else ""

    if outcome in ("approved", "granted", "adopted", "recommended_approval"):
        return "approved"
    if outcome in ("denied", "rejected", "disapproved", "recommended_denial"):
        return "denied"
    if outcome in ("withdrawn", "withdrew"):
        return "withdrawn"
    if outcome in ("deferred", "continued", "postponed", "tabled"):
        return "deferred"

    return "pending"


def _action_text_to_type(action_text: str) -> str:
    """Convert Legistar action_text to our action_type."""
    lower = (action_text or "").lower()
    if "public hearing" in lower:
        return "public_hearing"
    if "first reading" in lower:
        return "first_reading"
    if "second reading" in lower:
        return "second_reading"
    if "work session" in lower:
        return "work_session"
    if any(w in lower for w in ("approved", "denied", "adopted", "passed")):
        return "vote"
    if "deferred" in lower or "continued" in lower:
        return "deferral"
    if "withdrawn" in lower:
        return "withdrawal"
    return "other"


def _action_text_to_outcome(action_text: str) -> str:
    """Convert Legistar action_text to our outcome."""
    lower = (action_text or "").lower()
    if any(w in lower for w in ("approved", "adopted", "passed", "granted")):
        return "approved"
    if any(w in lower for w in ("denied", "rejected", "disapproved", "failed")):
        return "denied"
    if any(w in lower for w in ("deferred", "continued", "postponed", "tabled")):
        return "deferred"
    if "withdrawn" in lower:
        return "withdrawn"
    return ""
