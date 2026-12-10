"""Per-domain site strategy registry with JSON persistence.

Tracks which download methods work (or are blocked) for each domain,
so the crawler learns across runs and skips methods known to fail.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

# Method hierarchy — lower number = lighter / faster
METHOD_LEVELS: dict[str, int] = {
    "direct": 0,
    "requests": 1,
    "curl": 2,       # 1.5 in the plan, stored as int 2 for ordering
    "tls_client": 3,
    "playwright": 4,
    "stealth": 5,
    "platform_api": 6,
}

# Ordered list of methods from lightest to heaviest
METHODS_ORDERED: list[str] = [
    "direct", "requests", "curl", "tls_client",
    "playwright", "stealth", "platform_api",
]


@dataclass
class DomainStrategy:
    """Per-domain download strategy state."""

    best_method: str = ""
    blocked_methods: list[str] = field(default_factory=list)
    success_count: int = 0
    failure_count: int = 0
    last_success: float = 0.0
    last_failure: float = 0.0

    def to_dict(self) -> dict:
        return {
            "best_method": self.best_method,
            "blocked_methods": self.blocked_methods,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "last_success": self.last_success,
            "last_failure": self.last_failure,
        }

    @classmethod
    def from_dict(cls, d: dict) -> DomainStrategy:
        return cls(
            best_method=d.get("best_method", ""),
            blocked_methods=d.get("blocked_methods", []),
            success_count=d.get("success_count", 0),
            failure_count=d.get("failure_count", 0),
            last_success=d.get("last_success", 0.0),
            last_failure=d.get("last_failure", 0.0),
        )


class SiteStrategyRegistry:
    """Thread-safe, JSON-backed registry mapping domain -> download strategy.

    Persists between runs so the crawler learns which method works for each
    site and skips lighter methods known to fail.
    """

    def __init__(self, path: Optional[Path] = None):
        self._path = Path(path) if path else None
        self._lock = threading.Lock()
        self._domains: dict[str, DomainStrategy] = {}
        self._dirty = False
        if self._path:
            self._load()

    def _load(self) -> None:
        """Load strategy data from JSON file."""
        if not self._path or not self._path.exists():
            return
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                data = json.load(f)
            version = data.get("version", 1)
            if version != 1:
                log.warning("Unknown strategy file version %s, ignoring", version)
                return
            for domain, ddata in data.get("domains", {}).items():
                self._domains[domain] = DomainStrategy.from_dict(ddata)
            log.debug("Loaded strategies for %d domains from %s",
                      len(self._domains), self._path)
        except Exception as exc:
            log.warning("Failed to load strategy file %s: %s", self._path, exc)

    def save(self) -> None:
        """Atomically persist strategy data to JSON."""
        if not self._path:
            log.debug("Strategy save skipped: no path configured")
            return
        with self._lock:
            if not self._dirty:
                log.debug("Strategy save skipped: not dirty (%d domains)", len(self._domains))
                return
            data = {
                "version": 1,
                "domains": {
                    domain: strat.to_dict()
                    for domain, strat in self._domains.items()
                },
            }
            self._dirty = False

        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            tmp.replace(self._path)
            log.debug("Saved strategies for %d domains to %s",
                      len(data["domains"]), self._path)
        except Exception as exc:
            log.warning("Failed to save strategy file: %s", exc)
            tmp.unlink(missing_ok=True)

    def get_strategy(self, domain: str) -> DomainStrategy:
        """Get or create the strategy for a domain."""
        with self._lock:
            if domain not in self._domains:
                self._domains[domain] = DomainStrategy()
            return self._domains[domain]

    def get_methods_to_try(
        self,
        domain: str,
        max_level: int = 6,
    ) -> list[str]:
        """Return ordered list of methods to try, skipping blocked ones.

        If a best_method is known, starts from that method. Otherwise starts
        from the lightest method. Methods in blocked_methods are skipped.

        Args:
            domain: Normalized domain string.
            max_level: Maximum method level to include (default 6 = platform_api).

        Returns:
            Ordered list of method names to attempt.
        """
        with self._lock:
            strat = self._domains.get(domain)
            if strat is None:
                # No prior data — try all methods up to max_level
                return [
                    m for m in METHODS_ORDERED
                    if METHOD_LEVELS[m] <= max_level
                ]

            blocked = set(strat.blocked_methods)
            start_idx = 0
            if strat.best_method and strat.best_method in METHOD_LEVELS:
                # Start from the best known method
                try:
                    start_idx = METHODS_ORDERED.index(strat.best_method)
                except ValueError:
                    start_idx = 0

            return [
                m for m in METHODS_ORDERED[start_idx:]
                if m not in blocked and METHOD_LEVELS[m] <= max_level
            ]

    def record_success(self, domain: str, method: str) -> None:
        """Record a successful download with the given method."""
        with self._lock:
            if domain not in self._domains:
                self._domains[domain] = DomainStrategy()
            strat = self._domains[domain]
            strat.best_method = method
            strat.success_count += 1
            strat.last_success = time.time()
            self._dirty = True

    def record_failure(self, domain: str, method: str) -> None:
        """Record a failed download attempt with the given method."""
        with self._lock:
            if domain not in self._domains:
                self._domains[domain] = DomainStrategy()
            strat = self._domains[domain]
            strat.failure_count += 1
            strat.last_failure = time.time()
            # Only mark as blocked if we've never had success with this method
            # on this domain (the best_method could be this same method if it
            # was intermittently failing)
            if strat.best_method != method and method not in strat.blocked_methods:
                strat.blocked_methods.append(method)
            self._dirty = True

    def __bool__(self) -> bool:
        return True

    def __len__(self) -> int:
        with self._lock:
            return len(self._domains)

    def summary(self) -> dict[str, dict]:
        """Return a summary dict for logging/debugging."""
        with self._lock:
            return {
                domain: {
                    "best": s.best_method,
                    "blocked": s.blocked_methods,
                    "ok": s.success_count,
                    "fail": s.failure_count,
                }
                for domain, s in self._domains.items()
            }
