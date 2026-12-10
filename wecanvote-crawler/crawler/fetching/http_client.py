"""Tiered HTTP client with automatic challenge detection and escalation."""
from __future__ import annotations
import json
import time
import urllib.parse
from datetime import datetime
from typing import Optional

import requests

from .challenge import ChallengeDetector
from .rate_limiter import PerDomainRateLimiter
from .request_logger import RequestLogger

DEFAULT_TIMEOUT = 60


class _PlaywrightResponse:
    """Minimal shim matching ``requests.Response`` for Playwright results."""

    def __init__(self, status_code: int, headers: dict, body: bytes, url: str):
        self.status_code = status_code
        self.headers = headers
        self.content = body
        self.url = url

    @property
    def text(self):
        return self.content.decode("utf-8", errors="replace")

    @property
    def cookies(self):
        return {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(
                f"{self.status_code} for url: {self.url}", response=self
            )

    def json(self, **kwargs):
        return json.loads(self.text)


class TieredHttpClient:
    """HTTP client with tiered access for bypassing bot protection.

    Tiers:
      1. requests.Session (stdlib)
      2. tls_client (optional) - TLS fingerprint impersonation
      3. Playwright headless Chromium (optional)
      4. CAPTCHA-solving service (placeholder)

    Every HTTP call is logged via *request_logger* (if provided).
    Rate limiting is enforced via *rate_limiter* (if provided).
    """

    _DEFAULT_UA = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )

    def __init__(
        self,
        request_logger: Optional[RequestLogger] = None,
        rate_limiter: Optional[PerDomainRateLimiter] = None,
        entity: str = "",
        max_tier: int = 2,
        phase: str = "discovery",
        user_agent: str = "",
    ):
        self.request_logger = request_logger
        self.rate_limiter = rate_limiter
        self.entity = entity
        self.max_tier = max_tier
        self.phase = phase
        self.item_id = ""
        self._ua = user_agent or self._DEFAULT_UA

        # Tier 1 - plain requests
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": self._ua})

        # Tier 2 / 3 - lazy init
        self._tls_session = None
        self._browser = None
        self._playwright = None

        # Persistent Playwright contexts keyed by domain
        self._pw_contexts: dict = {}

    # -- requests.Session-compatible interface --------------------------------

    @property
    def headers(self):
        return self._session.headers

    @headers.setter
    def headers(self, value):
        self._session.headers = value

    @property
    def cookies(self):
        return self._session.cookies

    @cookies.setter
    def cookies(self, value):
        self._session.cookies = value

    def get(self, url, timeout=DEFAULT_TIMEOUT, stream=False, params=None,
            headers=None, **kwargs):
        return self._request("GET", url, timeout=timeout, stream=stream,
                             params=params, headers=headers, **kwargs)

    def post(self, url, timeout=DEFAULT_TIMEOUT, data=None, headers=None,
             **kwargs):
        return self._request("POST", url, timeout=timeout, data=data,
                             headers=headers, **kwargs)

    # -- context setters -----------------------------------------------------

    def set_phase(self, phase: str):
        self.phase = phase

    def set_item_id(self, item_id: str):
        self.item_id = item_id

    def set_entity(self, entity: str):
        self.entity = entity
        if self.request_logger:
            self.request_logger.set_entity(entity)

    # -- cookie export -------------------------------------------------------

    def export_cookies(self, url: str) -> dict[str, str]:
        """Export cookies applicable to *url* as a simple name→value dict.

        Merges cookies from requests.Session and any persistent Playwright
        context for the domain.
        """
        domain = urllib.parse.urlparse(url).hostname or ""
        cookies: dict[str, str] = {}

        # Cookies from requests.Session
        for cookie in self._session.cookies:
            cookie_domain = (cookie.domain or "").lstrip(".")
            if cookie_domain and (domain == cookie_domain or domain.endswith("." + cookie_domain)):
                cookies[cookie.name] = cookie.value

        # Cookies from persistent Playwright context
        ctx = self._pw_contexts.get(domain)
        if ctx is not None:
            try:
                for c in ctx.cookies():
                    c_domain = (c.get("domain", "") or "").lstrip(".")
                    if c_domain and (domain == c_domain or domain.endswith("." + c_domain)):
                        cookies[c["name"]] = c["value"]
            except Exception:
                pass

        return cookies

    def export_cookie_string(self, url: str) -> str:
        """Export cookies for *url* as a curl-compatible cookie header string."""
        cookies = self.export_cookies(url)
        return "; ".join(f"{k}={v}" for k, v in cookies.items())

    def get_playwright_context(self, domain: str):
        """Return the persistent Playwright BrowserContext for *domain*, or None."""
        return self._pw_contexts.get(domain)

    # -- tiered dispatch -----------------------------------------------------

    def _request(self, method, url, **kwargs):
        if self.rate_limiter:
            self.rate_limiter.wait(url)

        last_resp = None
        last_error = None
        for tier in range(1, self.max_tier + 1):
            t0 = time.time()
            try:
                resp = self._dispatch(tier, method, url, **kwargs)
                duration_ms = int((time.time() - t0) * 1000)
                self._log(method, url, tier, getattr(resp, "status_code", 0),
                          duration_ms, escalated=False)
                if ChallengeDetector.is_challenge(resp) and tier < self.max_tier:
                    self._log(method, url, tier, resp.status_code,
                              duration_ms, escalated=True)
                    last_resp = resp
                    continue
                return resp
            except ImportError:
                continue
            except Exception as exc:
                duration_ms = int((time.time() - t0) * 1000)
                self._log(method, url, tier, 0, duration_ms,
                          escalated=(tier < self.max_tier), error=str(exc))
                last_error = exc
                last_resp = None
                continue

        if last_resp is not None:
            return last_resp
        if last_error is not None:
            raise last_error
        raise RuntimeError(f"No tiers available (max_tier={self.max_tier})")

    def _dispatch(self, tier, method, url, **kwargs):
        if tier == 1:
            return self._tier1_request(method, url, **kwargs)
        elif tier == 2:
            return self._tier2_request(method, url, **kwargs)
        elif tier == 3:
            return self._tier3_request(method, url, **kwargs)
        elif tier == 4:
            return self._tier4_request(method, url, **kwargs)
        raise ValueError(f"Unknown tier: {tier}")

    def _tier1_request(self, method, url, **kwargs):
        return self._session.request(method, url, **kwargs)

    def _tier2_request(self, method, url, **kwargs):
        import tls_client
        if self._tls_session is None:
            self._tls_session = tls_client.Session(client_identifier="chrome_120")
        for cookie in self._session.cookies:
            self._tls_session.cookies.set(cookie.name, cookie.value, domain=cookie.domain)
        timeout = kwargs.pop("timeout", DEFAULT_TIMEOUT)
        kwargs.pop("stream", None)
        resp = self._tls_session.execute_request(method, url, timeout_seconds=timeout, **kwargs)
        if not hasattr(resp, "raise_for_status"):
            def _raise(_resp=resp):
                if _resp.status_code >= 400:
                    raise requests.HTTPError(f"{_resp.status_code} for url: {_resp.url}", response=_resp)
            resp.raise_for_status = _raise
        return resp

    def _tier3_request(self, method, url, **kwargs):
        from playwright.sync_api import sync_playwright
        if self._browser is None:
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(headless=True)

        domain = urllib.parse.urlparse(url).hostname or ""

        # Reuse persistent context for this domain, or create a new one
        context = self._pw_contexts.get(domain)
        if context is None:
            context = self._browser.new_context(user_agent=self._ua)
            # Inject cookies from requests.Session into the new context
            cookie_list = []
            for cookie in self._session.cookies:
                cookie_list.append({
                    "name": cookie.name,
                    "value": cookie.value,
                    "domain": cookie.domain or domain,
                    "path": cookie.path or "/",
                })
            if cookie_list:
                context.add_cookies(cookie_list)
            self._pw_contexts[domain] = context

        page = context.new_page()
        resp = page.goto(url, wait_until="networkidle",
                         timeout=kwargs.get("timeout", DEFAULT_TIMEOUT) * 1000)
        body = page.content().encode("utf-8")
        status = resp.status if resp else 200
        headers = dict(resp.headers) if resp else {}
        page.close()

        # Harvest cookies from Playwright context back to requests.Session
        self._harvest_pw_cookies(context, domain)

        return _PlaywrightResponse(status, headers, body, url)

    def _harvest_pw_cookies(self, context, domain: str) -> None:
        """Copy cookies from a Playwright BrowserContext back to self._session."""
        try:
            pw_cookies = context.cookies()
        except Exception:
            return
        for c in pw_cookies:
            self._session.cookies.set(
                c["name"],
                c["value"],
                domain=c.get("domain", domain),
                path=c.get("path", "/"),
            )

    def _tier4_request(self, method, url, **kwargs):
        raise NotImplementedError("Tier 4 (CAPTCHA-solving service) is not yet implemented")

    # -- logging helper ------------------------------------------------------

    def _log(self, method, url, tier, status_code, duration_ms,
             escalated=False, error=None):
        if self.request_logger is None:
            return
        record = {
            "timestamp": datetime.now().isoformat(),
            "method": method,
            "url": url,
            "access_tier": tier,
            "status_code": status_code,
            "duration_ms": duration_ms,
            "phase": self.phase,
            "item_id": self.item_id,
            "escalated": escalated,
        }
        if error:
            record["error"] = error
        self.request_logger.log_request(record)

    # -- cleanup -------------------------------------------------------------

    def close(self):
        self._session.close()
        if self._tls_session is not None:
            try:
                self._tls_session.close()
            except Exception:
                pass
        # Close all persistent Playwright contexts
        for domain, ctx in list(self._pw_contexts.items()):
            try:
                ctx.close()
            except Exception:
                pass
        self._pw_contexts.clear()
        if self._browser is not None:
            try:
                self._browser.close()
            except Exception:
                pass
        if self._playwright is not None:
            try:
                self._playwright.stop()
            except Exception:
                pass
