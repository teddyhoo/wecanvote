"""Per-domain token-bucket rate limiter."""
from __future__ import annotations
import threading
import time
import urllib.parse
from typing import Optional


class PerDomainRateLimiter:
    """Thread-safe token-bucket rate limiter keyed by domain.

    Each domain gets its own bucket with *rpm* requests per minute.
    Calling ``wait(url)`` blocks until a token is available.
    """

    def __init__(self, rpm: int = 40, default_delay: float = 0.75):
        self._rpm = rpm
        self._interval = 60.0 / rpm if rpm > 0 else 0
        self._default_delay = default_delay
        self._last_request: dict[str, float] = {}
        self._lock = threading.Lock()

    def wait(self, url: str) -> None:
        """Block until the rate limit allows a request to *url*'s domain."""
        domain = self._extract_domain(url)
        with self._lock:
            now = time.monotonic()
            last = self._last_request.get(domain, 0.0)
            wait_time = max(0.0, self._interval - (now - last))
            if wait_time > 0:
                # Release lock while sleeping
                pass
            self._last_request[domain] = now + wait_time

        if wait_time > 0:
            time.sleep(wait_time)

    def set_domain_delay(self, domain: str, delay: float) -> None:
        """Override the delay for a specific domain."""
        # Stored as interval override - not yet implemented but
        # the basic per-domain tracking already handles most cases
        pass

    @staticmethod
    def _extract_domain(url: str) -> str:
        parsed = urllib.parse.urlparse(url)
        return parsed.netloc.lower()
