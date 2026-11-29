"""ProbeReportWriter — per-entity and summary report output.

Writes JSON reports to ``output_dir/probe-reports/{state}/{entity_slug}.json``
and a summary across all entities in a run.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from crawler.data.entity import EntityTarget

log = logging.getLogger(__name__)


class ProbeReportWriter:
    """Generate probe reports per-entity and in aggregate."""

    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self._entity_reports: list[dict[str, Any]] = []

    def write_entity_report(
        self,
        entity: EntityTarget,
        *,
        platforms_detected: list[str],
        bodies: list[dict[str, Any]],
        meetings: dict[str, list[dict[str, Any]]],
        document_inventory: list[dict[str, Any]],
        vocabulary_contributions: dict[str, list[str]],
    ) -> Path:
        """Write a per-entity probe report and return its path.

        Report schema::

            {
                "entity": { "name", "state", "census_id" },
                "platforms_detected": [...],
                "governing_bodies_found": [...],
                "document_inventory": {
                    "total_documents": int,
                    "by_category": {...},
                    "by_body": {...}
                },
                "download_queue": [...],
                "vocabulary_contributions": {...}
            }
        """
        report_dir = (
            self.output_dir / "probe-reports" / entity.state_code.lower()
        )
        report_dir.mkdir(parents=True, exist_ok=True)

        # Build body summaries
        body_summaries = []
        for body in bodies:
            name = body["name"]
            meeting_count = len(meetings.get(name, []))
            body_summaries.append({
                "name": name,
                "type": body.get("type", "other"),
                "meetings_found": meeting_count,
            })

        # Document inventory stats
        by_category: Counter[str] = Counter()
        by_body: Counter[str] = Counter()
        for doc in document_inventory:
            for cat in doc.get("classifications", ["other"]):
                by_category[cat] += 1
            source = doc.get("source_body", "unknown")
            if source:
                by_body[source] += 1

        # Download queue: sorted by priority descending
        download_queue = sorted(
            [
                {
                    "url": doc["url"],
                    "priority": doc.get("priority", 1),
                    "category": doc.get("classifications", ["other"])[0],
                    "title": doc.get("title", ""),
                }
                for doc in document_inventory
            ],
            key=lambda d: d["priority"],
            reverse=True,
        )

        report = {
            "entity": {
                "name": entity.name,
                "state": entity.state_code,
                "census_id": entity.census_id,
            },
            "platforms_detected": platforms_detected,
            "governing_bodies_found": body_summaries,
            "document_inventory": {
                "total_documents": len(document_inventory),
                "by_category": dict(by_category),
                "by_body": dict(by_body),
            },
            "download_queue": download_queue,
            "vocabulary_contributions": vocabulary_contributions,
        }

        # Write atomically
        report_path = report_dir / f"{entity.slug}.json"
        self._atomic_write(report_path, report)

        self._entity_reports.append(report)
        log.info("Probe report written: %s", report_path)
        return report_path

    def write_summary_report(
        self,
        *,
        vocabulary_stats: dict[str, Any] | None = None,
    ) -> Path:
        """Write a summary report across all entities in this run."""
        summary_dir = self.output_dir / "probe-reports"
        summary_dir.mkdir(parents=True, exist_ok=True)

        total_docs = 0
        total_bodies = 0
        total_meetings = 0
        all_categories: Counter[str] = Counter()
        all_platforms: Counter[str] = Counter()
        entities_probed = len(self._entity_reports)

        for report in self._entity_reports:
            inv = report.get("document_inventory", {})
            total_docs += inv.get("total_documents", 0)
            for cat, count in inv.get("by_category", {}).items():
                all_categories[cat] += count
            for plat in report.get("platforms_detected", []):
                all_platforms[plat] += 1
            for body in report.get("governing_bodies_found", []):
                total_bodies += 1
                total_meetings += body.get("meetings_found", 0)

        summary = {
            "entities_probed": entities_probed,
            "total_governing_bodies": total_bodies,
            "total_meetings_found": total_meetings,
            "total_documents_inventoried": total_docs,
            "coverage_by_category": dict(all_categories),
            "platforms_detected": dict(all_platforms),
            "vocabulary_stats": vocabulary_stats or {},
        }

        summary_path = summary_dir / "probe-summary.json"
        self._atomic_write(summary_path, summary)

        log.info(
            "Probe summary: %d entities, %d bodies, %d meetings, %d documents",
            entities_probed, total_bodies, total_meetings, total_docs,
        )
        return summary_path

    @staticmethod
    def _atomic_write(path: Path, data: dict) -> None:
        fd, tmp = tempfile.mkstemp(
            dir=path.parent, suffix=".tmp", prefix="report_"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
            os.replace(tmp, path)
        except Exception:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
