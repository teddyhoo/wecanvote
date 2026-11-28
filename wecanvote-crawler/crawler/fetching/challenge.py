"""Detect Cloudflare / Akamai bot-mitigation challenges."""
from __future__ import annotations


class ChallengeDetector:
    """Detect Cloudflare / Akamai challenges in HTTP responses."""

    _CF_HEADERS = {"cf-mitigated", "cf-chl-bypass"}
    _CF_COOKIES = {"__cf_bm", "cf_clearance"}
    _AK_COOKIES = {"_abck", "bm_sz"}
    _CHALLENGE_TITLES = [
        "just a moment",
        "access denied",
        "attention required",
    ]

    @staticmethod
    def is_challenge(response) -> bool:
        """Return True when *response* looks like a bot-mitigation challenge."""
        if response is None:
            return False
        status = getattr(response, "status_code", 0)
        headers = getattr(response, "headers", {})

        # Extract cookie names robustly across response types
        try:
            cookies = {c.name for c in response.cookies}
        except (TypeError, AttributeError):
            try:
                cookies = set(response.cookies.keys())
            except (TypeError, AttributeError):
                cookies = set()

        # Cloudflare header indicators
        for hdr in ChallengeDetector._CF_HEADERS:
            if hdr in headers:
                return True

        # Cloudflare / Akamai cookie indicators
        if cookies & (ChallengeDetector._CF_COOKIES | ChallengeDetector._AK_COOKIES):
            if status in (403, 503):
                return True

        # HTML title patterns on 403/503
        if status in (403, 503):
            text = getattr(response, "text", "") or ""
            snippet = text[:2048].lower()
            for title in ChallengeDetector._CHALLENGE_TITLES:
                if title in snippet:
                    return True

        return False
