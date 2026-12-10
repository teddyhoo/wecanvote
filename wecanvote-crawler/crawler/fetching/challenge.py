"""Detect Cloudflare / Akamai / Imperva / PerimeterX / DataDome bot-mitigation challenges."""
from __future__ import annotations


class ChallengeDetector:
    """Detect bot-mitigation challenges and soft-blocks in HTTP responses."""

    _CF_HEADERS = {"cf-mitigated", "cf-chl-bypass"}
    _CF_COOKIES = {"__cf_bm", "cf_clearance"}
    _AK_COOKIES = {"_abck", "bm_sz"}
    _IMPERVA_COOKIES = {"incap_ses_", "visid_incap_"}
    _CHALLENGE_TITLES = [
        "just a moment",
        "access denied",
        "attention required",
        "checking your browser",
        "please wait",
        "one more step",
        "verify you are human",
        "ddos protection",
    ]
    _BLOCK_BODY_PATTERNS = [
        "cdn-cgi/challenge-platform",
        "_incapsula_resource",
        "px-captcha",
        "distil_r_blocked",
        "datadome",
        "perimeterx",
        "human verification",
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

        # Imperva cookie indicators (prefix match)
        if status in (403, 503):
            for cookie_name in cookies:
                for prefix in ChallengeDetector._IMPERVA_COOKIES:
                    if cookie_name.startswith(prefix):
                        return True

        # HTML title patterns on 403/503
        if status in (403, 503):
            text = getattr(response, "text", "") or ""
            snippet = text[:4096].lower()
            for title in ChallengeDetector._CHALLENGE_TITLES:
                if title in snippet:
                    return True
            # Body pattern indicators
            for pattern in ChallengeDetector._BLOCK_BODY_PATTERNS:
                if pattern in snippet:
                    return True

        return False

    @staticmethod
    def is_soft_block(response) -> bool:
        """Detect 200-status HTML error pages served instead of PDFs.

        Many WAFs return HTTP 200 with an HTML page containing "access denied"
        or "forbidden" instead of the requested PDF.  This catches those.
        """
        if response is None:
            return False
        status = getattr(response, "status_code", 0)
        if status != 200:
            return False

        # Check Content-Type — a soft block serves HTML instead of PDF
        content_type = ""
        headers = getattr(response, "headers", {})
        if hasattr(headers, "get"):
            content_type = (headers.get("content-type", "") or "").lower()
        elif isinstance(headers, dict):
            content_type = headers.get("content-type", "").lower()

        if "text/html" not in content_type:
            return False

        text = getattr(response, "text", "") or ""
        snippet = text[:4096].lower()

        soft_block_phrases = [
            "access denied",
            "forbidden",
            "login required",
            "authentication required",
            "you do not have permission",
            "request blocked",
            "this content is restricted",
        ]
        for phrase in soft_block_phrases:
            if phrase in snippet:
                return True

        # Also check body-level WAF patterns
        for pattern in ChallengeDetector._BLOCK_BODY_PATTERNS:
            if pattern in snippet:
                return True

        return False
