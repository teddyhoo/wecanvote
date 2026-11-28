"""Append-only JSONL request logger."""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from typing import Optional


class RequestLogger:
    """Append-only JSONL logger for HTTP requests.

    Writes one JSON object per line to ``_request_log_YYYY-MM-DD.jsonl`` in
    *base_dir*.  The file rotates daily (checked on each write).
    """

    def __init__(self, base_dir: Path, job_id: str = "",
                 entity: str = ""):
        self.base_dir = Path(base_dir)
        self.job_id = job_id
        self.entity = entity
        self._fh = None
        self._current_date: Optional[str] = None

    def set_entity(self, slug: str):
        self.entity = slug

    def log_request(self, record: dict):
        """Append *record* as a single JSONL line, rotating daily."""
        today = datetime.now().strftime("%Y-%m-%d")
        if today != self._current_date:
            self._rotate(today)
        enriched = {
            "job_id": self.job_id,
            "entity": self.entity,
            **record,
        }
        self._fh.write(json.dumps(enriched, default=str) + "\n")
        self._fh.flush()

    def close(self):
        if self._fh is not None:
            self._fh.close()
            self._fh = None

    def _rotate(self, date_str: str):
        self.close()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        path = self.base_dir / f"_request_log_{date_str}.jsonl"
        self._fh = open(path, "a", encoding="utf-8")
        self._current_date = date_str
