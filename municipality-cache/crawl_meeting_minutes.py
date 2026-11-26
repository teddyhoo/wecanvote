#!/usr/bin/env python3
"""
Municipal Meeting Minutes Crawler

Crawls Virginia municipal websites for meeting minutes PDFs and saves them
to existing {municipality}/pdfs/ directories.

Supported platforms:
  - Granicus (Arlington County)
  - Granicus Standard RSS (Prince William, Fairfax City, Falls Church, Fauquier)
  - Legistar REST API (Richmond, Alexandria)
  - CivicClerk OData API (Charlottesville, Chesterfield, Danville, Stafford,
    Lynchburg, Petersburg, Salem, Roanoke, York, Bedford, Spotsylvania, Norfolk,
    Goochland, Greene, Hanover, King William, Louisa, Orange, Scott, Warren, Herndon)
  - CivicEngage AgendaCenter (Madison, King George, Henry, Page)
  - Direct PDF scraping (Henrico County)

Usage:
  python crawl_meeting_minutes.py                          # crawl all configured municipalities
  python crawl_meeting_minutes.py --municipality arlington  # single municipality
  python crawl_meeting_minutes.py --discover-only           # discover meetings, don't download
  python crawl_meeting_minutes.py --download-only           # download previously discovered meetings
  python crawl_meeting_minutes.py --dry-run                 # show what would be done
  python crawl_meeting_minutes.py --start-year 2023         # override start year
  python crawl_meeting_minutes.py -m charlottesville --reset # clear state and re-crawl
"""

import argparse
import json
import logging
import os
import re
import sys
import time
import urllib.parse
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests
from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "_minutes_crawl_state.json"

DEFAULT_START_YEAR = 2020
DEFAULT_END_YEAR = datetime.now().year

REQUEST_TIMEOUT = 60
MAX_RETRIES = 3
BACKOFF_SCHEDULE = [5, 10, 20]
DOWNLOAD_DELAY = 1.0  # seconds between downloads
MIN_PDF_SIZE = 1024   # 1 KB minimum


# ---------------------------------------------------------------------------
# Request Logging & Tiered HTTP Client
# ---------------------------------------------------------------------------

class RequestLogger:
    """Append-only JSONL logger for HTTP requests.

    Writes one JSON object per line to ``_request_log_YYYY-MM-DD.jsonl`` in
    *base_dir*.  The file rotates daily (checked on each write).
    """

    def __init__(self, base_dir: Path, job_id: str = "",
                 municipality: str = ""):
        self.base_dir = base_dir
        self.job_id = job_id
        self.municipality = municipality
        self._fh = None
        self._current_date = None

    # -- public API ----------------------------------------------------------

    def set_municipality(self, slug: str):
        self.municipality = slug

    def log_request(self, record: dict):
        """Append *record* as a single JSONL line, rotating daily."""
        today = datetime.now().strftime("%Y-%m-%d")
        if today != self._current_date:
            self._rotate(today)
        enriched = {
            "job_id": self.job_id,
            "municipality": self.municipality,
            **record,
        }
        self._fh.write(json.dumps(enriched, default=str) + "\n")
        self._fh.flush()

    def close(self):
        if self._fh is not None:
            self._fh.close()
            self._fh = None

    # -- internals -----------------------------------------------------------

    def _rotate(self, date_str: str):
        self.close()
        path = self.base_dir / f"_request_log_{date_str}.jsonl"
        self._fh = open(path, "a", encoding="utf-8")
        self._current_date = date_str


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
            # Only check the first 2KB to avoid scanning huge bodies
            snippet = text[:2048].lower()
            for title in ChallengeDetector._CHALLENGE_TITLES:
                if title in snippet:
                    return True

        return False


class _PlaywrightResponse:
    """Minimal shim matching ``requests.Response`` for Playwright results."""

    def __init__(self, status_code: int, headers: dict, body: bytes,
                 url: str):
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


class HttpClient:
    """Drop-in replacement for ``requests.Session`` with tiered access.

    Tiers:
      1. ``requests.Session`` (stdlib)
      2. ``tls_client`` (optional) – TLS fingerprint impersonation
      3. Playwright headless Chromium (optional)
      4. CAPTCHA-solving service (placeholder)

    Every HTTP call is logged via *request_logger* (if provided).
    """

    _DEFAULT_UA = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )

    def __init__(self, request_logger=None, municipality: str = "",
                 max_tier: int = 2, phase: str = "discovery",
                 user_agent: str = ""):
        self.request_logger = request_logger
        self.municipality = municipality
        self.max_tier = max_tier
        self.phase = phase
        self.item_id = ""
        self._ua = user_agent or self._DEFAULT_UA

        # Tier 1 – plain requests
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": self._ua})

        # Tier 2 / 3 – lazy
        self._tls_session = None
        self._browser = None
        self._playwright = None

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

    def get(self, url, timeout=REQUEST_TIMEOUT, stream=False, params=None,
            headers=None, **kwargs):
        return self._request("GET", url, timeout=timeout, stream=stream,
                             params=params, headers=headers, **kwargs)

    def post(self, url, timeout=REQUEST_TIMEOUT, data=None, headers=None,
             **kwargs):
        return self._request("POST", url, timeout=timeout, data=data,
                             headers=headers, **kwargs)

    # -- context setters -----------------------------------------------------

    def set_phase(self, phase: str):
        self.phase = phase

    def set_item_id(self, item_id: str):
        self.item_id = item_id

    # -- tiered dispatch -----------------------------------------------------

    def _request(self, method, url, **kwargs):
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
                # Optional dependency not installed – skip tier
                continue
            except Exception as exc:
                duration_ms = int((time.time() - t0) * 1000)
                self._log(method, url, tier, 0, duration_ms,
                          escalated=(tier < self.max_tier),
                          error=str(exc))
                last_error = exc
                last_resp = None
                continue
        # All tiers exhausted – return last response or raise last error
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

    # -- tier implementations ------------------------------------------------

    def _tier1_request(self, method, url, **kwargs):
        return self._session.request(method, url, **kwargs)

    def _tier2_request(self, method, url, **kwargs):
        import tls_client  # optional dependency
        if self._tls_session is None:
            self._tls_session = tls_client.Session(
                client_identifier="chrome_120"
            )
        # Copy cookies from requests session
        for cookie in self._session.cookies:
            self._tls_session.cookies.set(
                cookie.name, cookie.value, domain=cookie.domain
            )
        # tls_client uses timeout_seconds, not timeout
        timeout = kwargs.pop("timeout", REQUEST_TIMEOUT)
        kwargs.pop("stream", None)  # tls_client doesn't support stream
        resp = self._tls_session.execute_request(
            method, url, timeout_seconds=timeout, **kwargs
        )
        # tls_client.Response lacks raise_for_status(); patch it in
        if not hasattr(resp, "raise_for_status"):
            def _raise_for_status(_resp=resp):
                if _resp.status_code >= 400:
                    raise requests.HTTPError(
                        f"{_resp.status_code} for url: {_resp.url}",
                        response=_resp,
                    )
            resp.raise_for_status = _raise_for_status
        return resp

    def _tier3_request(self, method, url, **kwargs):
        from playwright.sync_api import sync_playwright  # optional dependency
        if self._browser is None:
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(headless=True)
        context = self._browser.new_context(
            user_agent=self._ua,
        )
        # Copy cookies from requests session
        cookie_list = []
        for cookie in self._session.cookies:
            cookie_list.append({
                "name": cookie.name,
                "value": cookie.value,
                "domain": cookie.domain or urllib.parse.urlparse(url).hostname,
                "path": cookie.path or "/",
            })
        if cookie_list:
            context.add_cookies(cookie_list)
        page = context.new_page()
        resp = page.goto(url, wait_until="networkidle",
                         timeout=kwargs.get("timeout", REQUEST_TIMEOUT) * 1000)
        body = page.content().encode("utf-8")
        status = resp.status if resp else 200
        headers = dict(resp.headers) if resp else {}
        page.close()
        context.close()
        return _PlaywrightResponse(status, headers, body, url)

    def _tier4_request(self, method, url, **kwargs):
        raise NotImplementedError(
            "Tier 4 (CAPTCHA-solving service) is not yet implemented"
        )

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


@dataclass
class MunicipalityConfig:
    slug: str                     # directory name in municipality-cache
    name: str                     # human-readable name
    platform: str                 # granicus, legistar, direct_pdf
    base_url: str                 # primary URL for crawling
    body_slug: str                # slug for PDF naming (e.g. county-board)
    body_ids: list = field(default_factory=list)       # for Legistar filtering
    archive_urls: list = field(default_factory=list)   # additional pages to scrape
    start_year: int = DEFAULT_START_YEAR
    end_year: int = DEFAULT_END_YEAR
    extra: dict = field(default_factory=dict)


MUNICIPALITIES = {
    "arlington": MunicipalityConfig(
        slug="arlington",
        name="Arlington County",
        platform="granicus",
        base_url="https://meetings.arlingtonva.us/CountyBoard",
        body_slug="county-board",
        start_year=2020,
        end_year=DEFAULT_END_YEAR,
    ),
    "richmond": MunicipalityConfig(
        slug="richmond",
        name="Richmond City",
        platform="legistar",
        base_url="https://webapi.legistar.com/v1/richmondva",
        body_slug="city-council",
        body_ids=[138, 139, 140, 154, 173, 174, 175, 177, 178, 180],
        start_year=2020,
        end_year=DEFAULT_END_YEAR,
    ),
    "henrico": MunicipalityConfig(
        slug="henrico",
        name="Henrico County",
        platform="direct_pdf",
        base_url="https://henrico.gov/supervisors/supervisors-agenda-o-gram/",
        body_slug="board-of-supervisors",
        archive_urls=[],  # populated dynamically
        start_year=2020,
        end_year=DEFAULT_END_YEAR,
    ),
    # --- CivicClerk municipalities ---
    "charlottesville": MunicipalityConfig(
        slug="charlottesville",
        name="City of Charlottesville",
        platform="civicclerk",
        base_url="https://charlottesvilleva.api.civicclerk.com/v1",
        body_slug="city-council",
        extra={"tenant": "charlottesvilleva"},
    ),
    "chesterfield": MunicipalityConfig(
        slug="chesterfield",
        name="Chesterfield County",
        platform="civicclerk",
        base_url="https://chesterfieldcova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "chesterfieldcova"},
    ),
    "danville": MunicipalityConfig(
        slug="danville",
        name="City of Danville",
        platform="civicclerk",
        base_url="https://danvilleva.api.civicclerk.com/v1",
        body_slug="city-council",
        extra={"tenant": "danvilleva"},
    ),
    "stafford": MunicipalityConfig(
        slug="stafford",
        name="Stafford County",
        platform="civicclerk",
        base_url="https://staffordcova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "staffordcova"},
    ),
    "lynchburg": MunicipalityConfig(
        slug="lynchburg",
        name="City of Lynchburg",
        platform="civicclerk",
        base_url="https://lynchburgva.api.civicclerk.com/v1",
        body_slug="city-council",
        extra={"tenant": "lynchburgva"},
    ),
    "petersburg": MunicipalityConfig(
        slug="petersburg",
        name="City of Petersburg",
        platform="civicclerk",
        base_url="https://petersburgva.api.civicclerk.com/v1",
        body_slug="city-council",
        extra={"tenant": "petersburgva"},
    ),
    "salem": MunicipalityConfig(
        slug="salem",
        name="City of Salem",
        platform="civicclerk",
        base_url="https://salemva.api.civicclerk.com/v1",
        body_slug="city-council",
        extra={"tenant": "salemva"},
    ),
    "roanoke": MunicipalityConfig(
        slug="roanoke",
        name="City of Roanoke",
        platform="civicclerk",
        base_url="https://roanokeva.api.civicclerk.com/v1",
        body_slug="city-council",
        extra={"tenant": "roanokeva"},
    ),
    "york": MunicipalityConfig(
        slug="york",
        name="York County",
        platform="civicclerk",
        base_url="https://yorkcova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "yorkcova"},
    ),
    "bedford": MunicipalityConfig(
        slug="bedford",
        name="Town of Bedford",
        platform="civicengage",
        base_url="https://www.bedfordva.gov",
        body_slug="town-council",
    ),
    "spotsylvania": MunicipalityConfig(
        slug="spotsylvania",
        name="Spotsylvania County",
        platform="civicclerk",
        base_url="https://spotsylvaniacova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "spotsylvaniacova"},
    ),
    "norfolk": MunicipalityConfig(
        slug="norfolk",
        name="City of Norfolk",
        platform="civicengage",
        base_url="https://www.norfolk.gov",
        body_slug="city-council",
    ),
    # --- New CivicClerk municipalities ---
    "goochland": MunicipalityConfig(
        slug="goochland",
        name="Goochland County",
        platform="civicclerk",
        base_url="https://goochlandcova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "goochlandcova"},
    ),
    "greene": MunicipalityConfig(
        slug="greene",
        name="Greene County",
        platform="civicclerk",
        base_url="https://greenecova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "greenecova"},
    ),
    "hanover": MunicipalityConfig(
        slug="hanover",
        name="Hanover County",
        platform="civicclerk",
        base_url="https://hanovercova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "hanovercova"},
    ),
    "king-william": MunicipalityConfig(
        slug="king-william",
        name="King William County",
        platform="civicclerk",
        base_url="https://kingwilliamcova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "kingwilliamcova"},
    ),
    "louisa": MunicipalityConfig(
        slug="louisa",
        name="Louisa County",
        platform="civicclerk",
        base_url="https://louisacova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "louisacova"},
    ),
    "orange": MunicipalityConfig(
        slug="orange",
        name="Orange County",
        platform="civicclerk",
        base_url="https://orangecova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "orangecova"},
    ),
    "scott": MunicipalityConfig(
        slug="scott",
        name="Scott County",
        platform="civicclerk",
        base_url="https://scottcova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "scottcova"},
    ),
    "warren": MunicipalityConfig(
        slug="warren",
        name="Town of Front Royal",
        platform="civicclerk",
        base_url="https://frontroyalva.api.civicclerk.com/v1",
        body_slug="town-council",
        extra={"tenant": "frontroyalva"},
    ),
    "herndon": MunicipalityConfig(
        slug="herndon",
        name="Town of Herndon",
        platform="civicclerk",
        base_url="https://herndonva.api.civicclerk.com/v1",
        body_slug="town-council",
        extra={"tenant": "herndonva"},
    ),
    # --- Legistar: Alexandria ---
    "alexandria": MunicipalityConfig(
        slug="alexandria",
        name="City of Alexandria",
        platform="legistar",
        base_url="https://webapi.legistar.com/v1/alexandria",
        body_slug="city-council",
        body_ids=[138, 212, 213, 219, 154, 172, 225],
    ),
    # --- Granicus Standard municipalities ---
    "prince-william": MunicipalityConfig(
        slug="prince-william",
        name="Prince William County",
        platform="granicus_standard",
        base_url="https://pwcgov.granicus.com",
        body_slug="board-of-supervisors",
        extra={"view_id": 2},
    ),
    "fairfax-city": MunicipalityConfig(
        slug="fairfax-city",
        name="City of Fairfax",
        platform="granicus_standard",
        base_url="https://fairfax.granicus.com",
        body_slug="city-council",
        extra={"view_id": 11},
    ),
    "falls-church": MunicipalityConfig(
        slug="falls-church",
        name="City of Falls Church",
        platform="granicus_standard",
        base_url="https://fallschurch-va.granicus.com",
        body_slug="city-council",
        extra={"view_id": 2},
    ),
    "fauquier": MunicipalityConfig(
        slug="fauquier",
        name="Fauquier County",
        platform="granicus_standard",
        base_url="https://fauquier-va.granicus.com",
        body_slug="board-of-supervisors",
        start_year=2010,
        extra={"view_id": 1},
    ),
    # --- CivicEngage AgendaCenter municipalities ---
    "madison": MunicipalityConfig(
        slug="madison",
        name="Madison County",
        platform="civicengage",
        base_url="https://www.madisonco.virginia.gov",
        body_slug="board-of-supervisors",
    ),
    "king-george": MunicipalityConfig(
        slug="king-george",
        name="King George County",
        platform="civicengage",
        base_url="https://www.kinggeorgecountyva.gov",
        body_slug="board-of-supervisors",
    ),
    "henry": MunicipalityConfig(
        slug="henry",
        name="Henry County",
        platform="civicengage",
        base_url="https://www.henrycountyva.gov",
        body_slug="board-of-supervisors",
    ),
    "page": MunicipalityConfig(
        slug="page",
        name="Page County",
        platform="civicengage",
        base_url="https://www.pagecounty.virginia.gov",
        body_slug="board-of-supervisors",
    ),
    # --- New CivicEngage AgendaCenter municipalities (Phase 6) ---
    "chesapeake": MunicipalityConfig(
        slug="chesapeake",
        name="City of Chesapeake",
        platform="civicengage",
        base_url="https://www.cityofchesapeake.net",
        body_slug="city-council",
    ),
    "suffolk": MunicipalityConfig(
        slug="suffolk",
        name="City of Suffolk",
        platform="civicengage",
        base_url="https://www.suffolkva.us",
        body_slug="city-council",
    ),
    "rockingham": MunicipalityConfig(
        slug="rockingham",
        name="Rockingham County",
        platform="civicengage",
        base_url="https://rockinghamcountyva.gov",
        body_slug="board-of-supervisors",
    ),
    "campbell": MunicipalityConfig(
        slug="campbell",
        name="Campbell County",
        platform="civicengage",
        base_url="https://www.co.campbell.va.us",
        body_slug="board-of-supervisors",
    ),
    "franklin-county": MunicipalityConfig(
        slug="franklin-county",
        name="Franklin County",
        platform="civicengage",
        base_url="https://franklincountyva.gov",
        body_slug="board-of-supervisors",
    ),
    "shenandoah": MunicipalityConfig(
        slug="shenandoah",
        name="Shenandoah County",
        platform="civicengage",
        base_url="https://shenandoahcountyva.gov",
        body_slug="board-of-supervisors",
    ),
    "wise-county": MunicipalityConfig(
        slug="wise-county",
        name="Wise County",
        platform="civicengage",
        base_url="https://www.wisecounty.org",
        body_slug="board-of-supervisors",
    ),
    "botetourt": MunicipalityConfig(
        slug="botetourt",
        name="Botetourt County",
        platform="civicengage",
        base_url="https://www.botetourtva.gov",
        body_slug="board-of-supervisors",
    ),
    "powhatan": MunicipalityConfig(
        slug="powhatan",
        name="Powhatan County",
        platform="civicengage",
        base_url="https://www.powhatanva.gov",
        body_slug="board-of-supervisors",
    ),
    "mecklenburg": MunicipalityConfig(
        slug="mecklenburg",
        name="Mecklenburg County",
        platform="civicengage",
        base_url="https://www.mecklenburgva.com",
        body_slug="board-of-supervisors",
    ),
    "dinwiddie": MunicipalityConfig(
        slug="dinwiddie",
        name="Dinwiddie County",
        platform="civicengage",
        base_url="https://www.dinwiddieva.us",
        body_slug="board-of-supervisors",
    ),
    "fredericksburg": MunicipalityConfig(
        slug="fredericksburg",
        name="City of Fredericksburg",
        platform="civicengage",
        base_url="https://va-fredericksburg.civicplus.com",
        body_slug="city-council",
    ),
    "wythe": MunicipalityConfig(
        slug="wythe",
        name="Wythe County",
        platform="civicengage",
        base_url="https://www.wytheco.org",
        body_slug="board-of-supervisors",
    ),
    "waynesboro": MunicipalityConfig(
        slug="waynesboro",
        name="City of Waynesboro",
        platform="civicengage",
        base_url="https://va-waynesboro.civicplus.com",
        body_slug="city-council",
    ),
    "westmoreland": MunicipalityConfig(
        slug="westmoreland",
        name="Westmoreland County",
        platform="civicclerk",
        base_url="https://westmorelandcova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "westmorelandcova"},
    ),
    "appomattox": MunicipalityConfig(
        slug="appomattox",
        name="Appomattox County",
        platform="civicclerk",
        base_url="https://appomattoxcova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "appomattoxcova"},
    ),
    "patrick": MunicipalityConfig(
        slug="patrick",
        name="Patrick County",
        platform="civicengage",
        base_url="https://www.co.patrick.va.us",
        body_slug="board-of-supervisors",
    ),
    "bristol": MunicipalityConfig(
        slug="bristol",
        name="City of Bristol",
        platform="civicengage",
        base_url="https://www.bristolva.gov",
        body_slug="city-council",
    ),
    "grayson": MunicipalityConfig(
        slug="grayson",
        name="Grayson County",
        platform="civicengage",
        base_url="https://www.graysoncountyva.gov",
        body_slug="board-of-supervisors",
    ),
    "poquoson": MunicipalityConfig(
        slug="poquoson",
        name="City of Poquoson",
        platform="civicengage",
        base_url="https://www.poquoson-va.gov",
        body_slug="city-council",
    ),
    "dickenson": MunicipalityConfig(
        slug="dickenson",
        name="Dickenson County",
        platform="civicengage",
        base_url="https://www.dickensonva.org",
        body_slug="board-of-supervisors",
    ),
    "middlesex": MunicipalityConfig(
        slug="middlesex",
        name="Middlesex County",
        platform="civicengage",
        base_url="https://www.co.middlesex.va.us",
        body_slug="board-of-supervisors",
    ),
    "cumberland": MunicipalityConfig(
        slug="cumberland",
        name="Cumberland County",
        platform="civicengage",
        base_url="https://cumberlandcounty.virginia.gov",
        body_slug="board-of-supervisors",
    ),
    "smithfield": MunicipalityConfig(
        slug="smithfield",
        name="Town of Smithfield",
        platform="civicengage",
        base_url="https://smithfieldva.gov",
        body_slug="town-council",
    ),
    "farmville": MunicipalityConfig(
        slug="farmville",
        name="Town of Farmville",
        platform="civicengage",
        base_url="https://www.farmvilleva.com",
        body_slug="town-council",
    ),
    "surry": MunicipalityConfig(
        slug="surry",
        name="Surry County",
        platform="civicengage",
        base_url="https://www.surrycountyva.gov",
        body_slug="board-of-supervisors",
    ),
    "charles-city": MunicipalityConfig(
        slug="charles-city",
        name="Charles City County",
        platform="civicengage",
        base_url="https://www.charlescityva.us",
        body_slug="board-of-supervisors",
    ),
    "woodstock": MunicipalityConfig(
        slug="woodstock",
        name="Town of Woodstock",
        platform="civicengage",
        base_url="https://www.woodstockva.gov",
        body_slug="town-council",
    ),
    "marion": MunicipalityConfig(
        slug="marion",
        name="Town of Marion",
        platform="civicengage",
        base_url="https://www.marionva.org",
        body_slug="town-council",
    ),
    "rocky-mount": MunicipalityConfig(
        slug="rocky-mount",
        name="Town of Rocky Mount",
        platform="civicclerk",
        base_url="https://rockymountva.api.civicclerk.com/v1",
        body_slug="town-council",
        extra={"tenant": "rockymountva"},
    ),
    "craig": MunicipalityConfig(
        slug="craig",
        name="Craig County",
        platform="civicengage",
        base_url="https://www.craigcountyva.gov",
        body_slug="board-of-supervisors",
    ),
    "colonial-beach": MunicipalityConfig(
        slug="colonial-beach",
        name="Town of Colonial Beach",
        platform="civicengage",
        base_url="https://www.colonialbeachva.gov",
        body_slug="town-council",
    ),
    # --- New Granicus Standard municipalities (Phase 6) ---
    "frederick": MunicipalityConfig(
        slug="frederick",
        name="Frederick County",
        platform="laserfiche_weblink",
        base_url="https://fclfweblinkpub.fcva.us/WebLink",
        body_slug="board-of-supervisors",
        extra={
            "repo": "Frederick-County-Admin",
            "minutes_folder_id": 24955,
        },
    ),
    "washington-county": MunicipalityConfig(
        slug="washington-county",
        name="Washington County",
        platform="granicus_standard",
        base_url="https://washcova.granicus.com",
        body_slug="board-of-supervisors",
        extra={"view_id": 2},
    ),
    "leesburg": MunicipalityConfig(
        slug="leesburg",
        name="Town of Leesburg",
        platform="laserfiche_cloud",
        base_url="https://portal.laserfiche.com/Portal",
        body_slug="town-council",
        extra={
            "repo": "r-165d21d4",
            "browse_entry_id": 27482,  # Town_Clerk parent (for session init)
            "minutes_folder_id": 28437,  # Minutes-Regular Session
            "work_session_folder_id": 32176,  # Minutes-Work Session
        },
    ),
    "manassas": MunicipalityConfig(
        slug="manassas",
        name="City of Manassas",
        platform="granicus_standard",
        base_url="https://manassascity.granicus.com",
        body_slug="city-council",
        extra={"view_id": 1},
    ),
    "new-kent": MunicipalityConfig(
        slug="new-kent",
        name="New Kent County",
        platform="granicus_standard",
        base_url="https://newkentcounty.granicus.com",
        body_slug="board-of-supervisors",
        extra={"view_id": 1},
    ),
    "mathews": MunicipalityConfig(
        slug="mathews",
        name="Mathews County",
        platform="granicus_standard",
        base_url="https://mathewsva.granicus.com",
        body_slug="board-of-supervisors",
        extra={"view_id": 1},
    ),
    "ashland": MunicipalityConfig(
        slug="ashland",
        name="Town of Ashland",
        platform="granicus_standard",
        base_url="https://ashland-va.granicus.com",
        body_slug="town-council",
        extra={"view_id": 1},
    ),
    "dumfries": MunicipalityConfig(
        slug="dumfries",
        name="Town of Dumfries",
        platform="granicus_standard",
        base_url="https://dumfries.granicus.com",
        body_slug="town-council",
        extra={"view_id": 3},
    ),
    # --- New Legistar municipalities (Phase 6) ---
    "hampton": MunicipalityConfig(
        slug="hampton",
        name="City of Hampton",
        platform="legistar",
        base_url="https://webapi.legistar.com/v1/hampton",
        body_slug="city-council",
        body_ids=[138],
    ),
    "albemarle": MunicipalityConfig(
        slug="albemarle",
        name="Albemarle County",
        platform="legistar",
        base_url="https://webapi.legistar.com/v1/albemarle",
        body_slug="board-of-supervisors",
        body_ids=[138],
    ),
    "harrisonburg": MunicipalityConfig(
        slug="harrisonburg",
        name="City of Harrisonburg",
        platform="legistar",
        base_url="https://webapi.legistar.com/v1/harrisonburg-va",
        body_slug="city-council",
        body_ids=[138],
    ),
    "vienna": MunicipalityConfig(
        slug="vienna",
        name="Town of Vienna",
        platform="legistar",
        base_url="https://webapi.legistar.com/v1/vienna-va",
        body_slug="town-council",
        body_ids=[138],
    ),
    # --- New CivicClerk municipalities (Phase 6) ---
    "james-city": MunicipalityConfig(
        slug="james-city",
        name="James City County",
        platform="civicclerk",
        base_url="https://jamescitycova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "jamescitycova"},
    ),
    "pittsylvania": MunicipalityConfig(
        slug="pittsylvania",
        name="Pittsylvania County",
        platform="civicclerk",
        base_url="https://pittsylvaniacova.api.civicclerk.com/v1",
        body_slug="board-of-supervisors",
        extra={"tenant": "pittsylvaniacova"},
    ),
    # --- BoardDocs municipalities (Phase 6) ---
    "prince-george": MunicipalityConfig(
        slug="prince-george",
        name="Prince George County",
        platform="diligent",
        base_url="https://pgcountyva.community.diligentoneplatform.com",
        body_slug="board-of-supervisors",
        extra={"body_keywords": ["supervisor", "board"]},
    ),
    "culpeper-town": MunicipalityConfig(
        slug="culpeper-town",
        name="Town of Culpeper",
        platform="diligent",
        base_url="https://culpeperva-gov.community.highbond.com",
        body_slug="town-council",
        extra={"body_keywords": ["council"]},
    ),
    # --- Revize municipalities (Phase 6) ---
    "smyth": MunicipalityConfig(
        slug="smyth",
        name="Smyth County",
        platform="revize",
        base_url="https://www.smythcounty.gov",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/government/agendas___minutes_/board_of_supervisors_agendas___minutes.php"},
    ),
    "carroll": MunicipalityConfig(
        slug="carroll",
        name="Carroll County",
        platform="revize",
        base_url="https://carrollcountyva.gov",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/government/board_of_supervisors/meeting_documentation.php"},
    ),
    "southampton": MunicipalityConfig(
        slug="southampton",
        name="Southampton County",
        platform="revize",
        base_url="https://www.southamptoncounty.org",
        body_slug="board-of-supervisors",
        extra={"minutes_pages": [
            "/departments/board_of_supervisors/bos_meeting_minutes_2026.php",
            "/departments/board_of_supervisors/bos_meeting_minutes_2025.php",
            "/departments/board_of_supervisors/bos_meeting_minutes_2024.php",
            "/departments/board_of_supervisors/bos_meeting_minutes_2023.php",
            "/departments/board_of_supervisors/bos_meeting_minutes_2022.php",
            "/departments/board_of_supervisors/bos_meeting_minutes_2021.php",
            "/departments/board_of_supervisors/bos_meeting_minutes_2020.php",
        ]},
    ),
    "nottoway": MunicipalityConfig(
        slug="nottoway",
        name="Nottoway County",
        platform="revize",
        base_url="https://nottoway.org",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/administration/boards___commissions/board_of_supervisors_(bos)/board_agendas_minutes.php"},
    ),
    "amelia": MunicipalityConfig(
        slug="amelia",
        name="Amelia County",
        platform="revize",
        base_url="https://ameliacova.com",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/departments/boards_and_commissions/agendas_and_minutes.php"},
    ),
    "lunenburg": MunicipalityConfig(
        slug="lunenburg",
        name="Lunenburg County",
        platform="revize",
        base_url="https://lunenburgva.gov",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/government/board_of_supervisors/agendas___minutes.php"},
    ),
    "charlotte": MunicipalityConfig(
        slug="charlotte",
        name="Charlotte County",
        platform="revize",
        base_url="https://www.charlottecountyva.gov",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/government/board_of_supervisors/agendas___minutes.php"},
    ),
    "greensville": MunicipalityConfig(
        slug="greensville",
        name="Greensville County",
        platform="revize",
        base_url="https://www.greensvillecountyva.gov",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/boards___commissions/board_of_supervisors/agendas___minutes/board_of_supervisors.php"},
    ),
    "south-boston": MunicipalityConfig(
        slug="south-boston",
        name="Town of South Boston",
        platform="revize",
        base_url="https://www.southboston.com",
        body_slug="town-council",
        extra={"minutes_path": "/departments/council/council_minutes_of_meetings.php"},
    ),
    "bridgewater": MunicipalityConfig(
        slug="bridgewater",
        name="Town of Bridgewater",
        platform="revize",
        base_url="https://www.bridgewater.town",
        body_slug="town-council",
        extra={"minutes_path": "/town_hall/town_council/meetings.php"},
    ),
    "bland": MunicipalityConfig(
        slug="bland",
        name="Bland County",
        platform="revize",
        base_url="https://blandcountyva.gov",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/government/board_of_supervisors/agendas_and_minutes.php"},
    ),
    "bluefield": MunicipalityConfig(
        slug="bluefield",
        name="Town of Bluefield",
        platform="revize",
        base_url="https://www.bluefieldva.org",
        body_slug="town-council",
        extra={"minutes_path": "/government/town_council/meeting_agendas_minutes_videos.php"},
    ),
    "south-hill": MunicipalityConfig(
        slug="south-hill",
        name="Town of South Hill",
        platform="revize",
        base_url="https://www.southhillva.gov",
        body_slug="town-council",
        extra={"minutes_path": "/agendas_and_minutes.php"},
    ),
    "west-point": MunicipalityConfig(
        slug="west-point",
        name="Town of West Point",
        platform="revize",
        base_url="https://www.west-point.va.us",
        body_slug="town-council",
        extra={"minutes_path": "/government/town_council/town_council_minutes.php"},
    ),
    # --- WordPress municipalities (Phase 6) ---
    "buchanan": MunicipalityConfig(
        slug="buchanan",
        name="Buchanan County",
        platform="wordpress",
        base_url="https://buchanancountyvirginia.gov",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/board-of-supervisors/"},
    ),
    "giles": MunicipalityConfig(
        slug="giles",
        name="Giles County",
        platform="wordpress",
        base_url="https://virginiasmtnplayground.com",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/bos/", "all_pdfs": True},
    ),
    "alleghany": MunicipalityConfig(
        slug="alleghany",
        name="Alleghany County",
        platform="wordpress",
        base_url="https://www.co.alleghany.va.us",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/board-of-supervisors/minutes/"},
    ),
    "nelson": MunicipalityConfig(
        slug="nelson",
        name="Nelson County",
        platform="wordpress",
        base_url="https://www.nelsoncounty-va.gov",
        body_slug="board-of-supervisors",
        extra={"minutes_path": "/government/board-of-supervisors/"},
    ),
    "galax": MunicipalityConfig(
        slug="galax",
        name="City of Galax",
        platform="wordpress",
        base_url="https://galaxva.com",
        body_slug="city-council",
        extra={"minutes_pages": [
            "/2026-galax-city-council-meeting-minutes/",
            "/2025-galax-city-council-meeting-minutes/",
            "/2024-city-council-minutes/",
            "/2023-city-council-minutes/",
            "/2022-city-council-minutes/",
            "/2021-city-council-minutes/",
            "/2020-city-council-minutes/",
        ]},
    ),
    "buena-vista": MunicipalityConfig(
        slug="buena-vista",
        name="City of Buena Vista",
        platform="wordpress",
        base_url="https://buenavistava.gov",
        body_slug="city-council",
        extra={"minutes_path": "/government/city-council/agenda-and-minutes/"},
    ),
    "tazewell": MunicipalityConfig(
        slug="tazewell",
        name="Town of Tazewell",
        platform="wordpress",
        base_url="https://www.townoftazewell.org",
        body_slug="town-council",
        extra={"minutes_path": "/document-category/town-council-meetings/"},
    ),
    # --- CivicWeb municipalities (Phase 6) ---
    "newport-news": MunicipalityConfig(
        slug="newport-news",
        name="City of Newport News",
        platform="civicweb",
        base_url="https://nngov.civicweb.net",
        body_slug="city-council",
        extra={"subdomain": "nngov"},
    ),
    "winchester": MunicipalityConfig(
        slug="winchester",
        name="City of Winchester",
        platform="civicweb",
        base_url="https://winchesterva.civicweb.net",
        body_slug="city-council",
        extra={"subdomain": "winchesterva"},
    ),
    "lancaster": MunicipalityConfig(
        slug="lancaster",
        name="Lancaster County",
        platform="civicweb",
        base_url="https://lancova.civicweb.net",
        body_slug="board-of-supervisors",
        extra={"subdomain": "lancova"},
    ),
    "lexington": MunicipalityConfig(
        slug="lexington",
        name="City of Lexington",
        platform="civicweb",
        base_url="https://lexingtonva.civicweb.net",
        body_slug="city-council",
        extra={"subdomain": "lexingtonva"},
    ),
    "williamsburg": MunicipalityConfig(
        slug="williamsburg",
        name="City of Williamsburg",
        platform="civicweb",
        base_url="https://williamsburg.civicweb.net",
        body_slug="city-council",
        extra={"subdomain": "williamsburg"},
    ),
    # --- Additional BoardDocs municipalities (Task 17) ---
    "culpeper-county": MunicipalityConfig(
        slug="culpeper-county",
        name="Culpeper County",
        platform="boarddocs",
        base_url="https://go.boarddocs.com/va/ccva/Board.nsf/Public",
        body_slug="board-of-supervisors",
        extra={"org": "ccva"},
    ),
    "accomack": MunicipalityConfig(
        slug="accomack",
        name="Accomack County",
        platform="civicengage_archive",
        base_url="https://www.accomack.gov",
        body_slug="board-of-supervisors",
        extra={"body_keywords": ["supervisors"]},
    ),
    "essex": MunicipalityConfig(
        slug="essex",
        name="Essex County",
        platform="civicengage",
        base_url="https://www.essexva.gov",
        body_slug="board-of-supervisors",
    ),
    "rappahannock": MunicipalityConfig(
        slug="rappahannock",
        name="Rappahannock County",
        platform="boarddocs",
        base_url="https://go.boarddocs.com/va/corva/Board.nsf/Public",
        body_slug="board-of-supervisors",
        extra={"org": "corva"},
    ),
    "rockbridge": MunicipalityConfig(
        slug="rockbridge",
        name="Rockbridge County",
        platform="civicengage_archive",
        base_url="https://www.co.rockbridge.va.us",
        body_slug="board-of-supervisors",
        extra={"body_keywords": ["supervisors"]},
    ),
    # --- CivicEngage quick wins (Task 17) ---
    "wise-town": MunicipalityConfig(
        slug="wise-town",
        name="Town of Wise",
        platform="civicengage",
        base_url="https://www.townofwise.net",
        body_slug="town-council",
    ),
    "highland": MunicipalityConfig(
        slug="highland",
        name="Highland County",
        platform="civicengage",
        base_url="https://www.highlandcova.org",
        body_slug="board-of-supervisors",
    ),
    "bath": MunicipalityConfig(
        slug="bath",
        name="Bath County",
        platform="civicengage",
        base_url="https://www.bathcountyva.gov",
        body_slug="board-of-supervisors",
    ),
    "christiansburg": MunicipalityConfig(
        slug="christiansburg",
        name="Town of Christiansburg",
        platform="civicengage_archive",
        base_url="https://www.christiansburg.org",
        body_slug="town-council",
        extra={"body_keywords": ["council"]},
    ),
    "clarke": MunicipalityConfig(
        slug="clarke",
        name="Clarke County",
        platform="civicengage",
        base_url="https://www.clarkecounty.gov",
        body_slug="board-of-supervisors",
    ),
    # --- CivicClerk quick win (Task 17) ---
    "berryville": MunicipalityConfig(
        slug="berryville",
        name="Town of Berryville",
        platform="civicclerk",
        base_url="https://berryvilleva.api.civicclerk.com/v1",
        body_slug="town-council",
        extra={"tenant": "berryvilleva"},
    ),
    # --- Laserfiche quick wins (Task 17) ---
    "virginia-beach": MunicipalityConfig(
        slug="virginia-beach",
        name="City of Virginia Beach",
        platform="laserfiche_weblink",
        base_url="https://edocs.vbgov.com/WebLink/",
        body_slug="city-council",
        extra={"repo": "CityClerk", "minutes_folder_id": 7248},
    ),
    "pulaski": MunicipalityConfig(
        slug="pulaski",
        name="Town of Pulaski",
        platform="laserfiche_weblink",
        base_url="https://laserfiche.pulaskitown.org/WebLink/",
        body_slug="town-council",
        extra={"repo": "PulaskiLaserfiche"},
    ),
    # --- DirectPDF / WordPress scrape municipalities (Task 17) ---
    "covington": MunicipalityConfig(
        slug="covington",
        name="City of Covington",
        platform="wordpress",
        base_url="https://covington.va.us",
        body_slug="city-council",
        extra={"minutes_pages": [
            "https://covington.va.us/about-covington/agenda-and-minutes.html",
        ]},
    ),
    "prince-edward": MunicipalityConfig(
        slug="prince-edward",
        name="Prince Edward County",
        platform="wordpress",
        base_url="https://www.co.prince-edward.va.us",
        body_slug="board-of-supervisors",
        extra={"minutes_pages": [
            "https://www.co.prince-edward.va.us/Government/Board-of-Supervisors/Board-Meeting-Agendas-and-Meeting-Minutes",
        ]},
    ),
    "luray": MunicipalityConfig(
        slug="luray",
        name="Town of Luray",
        platform="wordpress",
        base_url="https://www.townofluray.com",
        body_slug="town-council",
        extra={"minutes_pages": [
            "https://www.townofluray.com/government/town-council-meetings",
            "https://www.townofluray.com/government/tol-archived-meetings",
        ]},
    ),
    "abingdon": MunicipalityConfig(
        slug="abingdon",
        name="Town of Abingdon",
        platform="wordpress",
        base_url="https://www.abingdon-va.gov",
        body_slug="town-council",
        extra={"minutes_pages": [
            "https://www.abingdon-va.gov/documents/town-council/town-council-meetings/774523",
        ]},
    ),
    # --- Municipalities needing new crawlers (Task 17) ---
    # Northampton County (migrated from BoardDocs to Diligent Community)
    "northampton": MunicipalityConfig(
        slug="northampton",
        name="Northampton County",
        platform="diligent",
        base_url="https://co-northampton-va.community.highbond.com/Portal/",
        body_slug="board-of-supervisors",
    ),
    "montgomery": MunicipalityConfig(
        slug="montgomery",
        name="Montgomery County",
        platform="diligent",
        base_url="https://montva.community.highbond.com/Portal/",
        body_slug="board-of-supervisors",
    ),
    "loudoun": MunicipalityConfig(
        slug="loudoun",
        name="Loudoun County",
        platform="laserfiche_portal",
        base_url="https://lfportal.loudoun.gov/LFPortalinternet",
        body_slug="board-of-supervisors",
        start_year=1870,
        extra={"folder_id": 131578},  # Minute Books folder
    ),
    "staunton": MunicipalityConfig(
        slug="staunton",
        name="City of Staunton",
        platform="civiclive",
        base_url="https://www.ci.staunton.va.us",
        body_slug="city-council",
    ),
    "warrenton": MunicipalityConfig(
        slug="warrenton",
        name="Town of Warrenton",
        platform="municode_meetings",
        base_url="https://warrenton-va.municodemeetings.com",
        body_slug="town-council",
        extra={"blob_code": "warrntonva-pubu"},
    ),
    "wytheville": MunicipalityConfig(
        slug="wytheville",
        name="Town of Wytheville",
        platform="municode_meetings",
        base_url="https://www.wytheville.org",
        body_slug="town-council",
        extra={"blob_code": "wythevilva-pubu"},
    ),
    "fluvanna": MunicipalityConfig(
        slug="fluvanna",
        name="Fluvanna County",
        platform="wordpress",
        base_url="https://www.fluvanna.gov",
        body_slug="board-of-supervisors",
        extra={"minutes_pages": ["https://www.fluvanna.gov/meetings"]},
    ),
    "strasburg": MunicipalityConfig(
        slug="strasburg",
        name="Town of Strasburg",
        platform="wordpress",
        base_url="https://www.strasburgva.com",
        body_slug="town-council",
        extra={"minutes_pages": ["https://www.strasburgva.com/meetings"]},
    ),
}

# Body ID → slug mapping for Legistar municipalities
LEGISTAR_BODY_SLUGS = {
    "richmond": {
        138: "city-council",
        139: "urban-design-committee",
        140: "commission-of-architectural-review",
        154: "planning-commission",
        173: "finance-economic-development",
        174: "public-safety",
        175: "education-human-services",
        177: "organizational-development",
        178: "land-use-housing-transportation",
        180: "governmental-operations",
    },
    "alexandria": {
        138: "city-council",
        212: "public-hearing",
        213: "special-meeting",
        219: "work-session",
        154: "planning-commission",
        172: "board-of-zoning-appeals",
        225: "board-of-architectural-review",
    },
    "hampton": {
        138: "city-council",
    },
    "albemarle": {
        138: "board-of-supervisors",
    },
    "harrisonburg": {
        138: "city-council",
    },
    "vienna": {
        138: "town-council",
    },
}


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("minutes_crawler")


# ---------------------------------------------------------------------------
# Crawl State Persistence
# ---------------------------------------------------------------------------

class CrawlState:
    """JSON-persisted state tracking discovered meetings and downloads."""

    def __init__(self, path: Path = STATE_FILE):
        self.path = path
        self.data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            with open(self.path, "r") as f:
                return json.load(f)
        return {}

    def save(self):
        with open(self.path, "w") as f:
            json.dump(self.data, f, indent=2, default=str)

    def _muni(self, slug: str) -> dict:
        if slug not in self.data:
            self.data[slug] = {"meetings": {}, "stats": {}}
        return self.data[slug]

    def add_meeting(self, slug: str, meeting_id: str, info: dict):
        muni = self._muni(slug)
        if meeting_id not in muni["meetings"]:
            muni["meetings"][meeting_id] = {
                **info,
                "status": "discovered",
                "discovered_at": datetime.now().isoformat(),
            }

    def mark_downloaded(self, slug: str, meeting_id: str, filepath: str, file_size: int):
        muni = self._muni(slug)
        if meeting_id in muni["meetings"]:
            muni["meetings"][meeting_id]["status"] = "downloaded"
            muni["meetings"][meeting_id]["filepath"] = filepath
            muni["meetings"][meeting_id]["file_size"] = file_size
            muni["meetings"][meeting_id]["downloaded_at"] = datetime.now().isoformat()

    def mark_failed(self, slug: str, meeting_id: str, error: str):
        muni = self._muni(slug)
        if meeting_id in muni["meetings"]:
            muni["meetings"][meeting_id]["status"] = "failed"
            muni["meetings"][meeting_id]["error"] = error

    def mark_unavailable(self, slug: str, meeting_id: str):
        muni = self._muni(slug)
        if meeting_id in muni["meetings"]:
            muni["meetings"][meeting_id]["status"] = "unavailable"

    def get_pending(self, slug: str) -> dict:
        muni = self._muni(slug)
        return {
            mid: info for mid, info in muni["meetings"].items()
            if info["status"] == "discovered"
        }

    def get_all_meetings(self, slug: str) -> dict:
        return self._muni(slug).get("meetings", {})

    def update_stats(self, slug: str):
        muni = self._muni(slug)
        meetings = muni["meetings"]
        muni["stats"] = {
            "total_discovered": len(meetings),
            "downloaded": sum(1 for m in meetings.values() if m["status"] == "downloaded"),
            "failed": sum(1 for m in meetings.values() if m["status"] == "failed"),
            "unavailable": sum(1 for m in meetings.values() if m["status"] == "unavailable"),
            "pending": sum(1 for m in meetings.values() if m["status"] == "discovered"),
            "last_updated": datetime.now().isoformat(),
        }


# ---------------------------------------------------------------------------
# Base Crawler
# ---------------------------------------------------------------------------

class BaseCrawler(ABC):
    """Abstract base for platform-specific crawlers."""

    def __init__(self, config: MunicipalityConfig, state: CrawlState,
                 dry_run: bool = False, start_year: Optional[int] = None,
                 request_logger=None, max_tier: int = 2):
        self.config = config
        self.state = state
        self.dry_run = dry_run
        self.start_year = start_year or config.start_year
        self.end_year = config.end_year
        self.pdf_dir = BASE_DIR / config.slug / "pdfs" / "meeting-minutes"
        self.session = HttpClient(
            request_logger=request_logger,
            municipality=config.slug,
            max_tier=max_tier,
            phase="discovery",
        )

    @abstractmethod
    def discover_meetings(self) -> int:
        """Discover meetings and add them to state. Returns count discovered."""
        ...

    def download_all(self) -> tuple[int, int]:
        """Download all pending meetings. Returns (success_count, fail_count)."""
        pending = self.state.get_pending(self.config.slug)
        if not pending:
            log.info(f"[{self.config.name}] No pending downloads")
            return 0, 0

        self.session.set_phase("download")

        log.info(f"[{self.config.name}] {len(pending)} meetings to download")
        success = 0
        failed = 0

        for meeting_id, info in pending.items():
            url = info["url"]
            filename = info["filename"]
            filepath = self.pdf_dir / filename

            if self.dry_run:
                log.info(f"  [DRY RUN] Would download: {filename}")
                success += 1
                continue

            self.session.set_item_id(meeting_id)
            ok = self._download_pdf(url, filepath, meeting_id)
            if ok:
                success += 1
            else:
                failed += 1

            time.sleep(DOWNLOAD_DELAY)
            # Save state periodically
            if (success + failed) % 10 == 0:
                self.state.save()

        self.state.update_stats(self.config.slug)
        self.state.save()
        return success, failed

    def _download_pdf(self, url: str, filepath: Path, meeting_id: str) -> bool:
        """Download a single PDF with retries and validation."""
        for attempt in range(MAX_RETRIES):
            try:
                resp = self.session.get(url, timeout=REQUEST_TIMEOUT, stream=True)

                if resp.status_code == 404:
                    log.warning(f"  404 Not Found: {url}")
                    self.state.mark_unavailable(self.config.slug, meeting_id)
                    return False

                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", BACKOFF_SCHEDULE[attempt]))
                    log.warning(f"  429 Rate limited, waiting {retry_after}s")
                    time.sleep(retry_after)
                    continue

                if resp.status_code >= 500:
                    log.warning(f"  {resp.status_code} Server error (attempt {attempt + 1})")
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(BACKOFF_SCHEDULE[attempt])
                    continue

                resp.raise_for_status()

                content = resp.content
                if not self._validate_pdf(content, url):
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(BACKOFF_SCHEDULE[attempt])
                        continue
                    self.state.mark_failed(self.config.slug, meeting_id, "Invalid PDF content")
                    return False

                filepath.parent.mkdir(parents=True, exist_ok=True)
                with open(filepath, "wb") as f:
                    f.write(content)

                file_size = len(content)
                self.state.mark_downloaded(
                    self.config.slug, meeting_id,
                    str(filepath.relative_to(BASE_DIR)), file_size
                )
                log.info(f"  Downloaded: {filepath.name} ({file_size:,} bytes)")
                return True

            except requests.exceptions.RequestException as e:
                log.warning(f"  Request error (attempt {attempt + 1}): {e}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(BACKOFF_SCHEDULE[attempt])

        self.state.mark_failed(self.config.slug, meeting_id, "Max retries exceeded")
        return False

    def _validate_pdf(self, content: bytes, url: str) -> bool:
        """Check PDF magic bytes and minimum size."""
        if len(content) < MIN_PDF_SIZE:
            log.warning(f"  File too small ({len(content)} bytes): {url}")
            return False
        if not content[:5].startswith(b"%PDF"):
            log.warning(f"  Invalid PDF header: {url}")
            return False
        return True

    def make_filename(self, body_slug: str, date_str: str, meeting_type: str = "regular") -> str:
        """Generate standardized filename: {body-slug}_minutes_{YYYY-MM-DD}_{type}.pdf"""
        return f"{body_slug}_minutes_{date_str}_{meeting_type}.pdf"


# ---------------------------------------------------------------------------
# DirectPDFCrawler (Henrico County)
# ---------------------------------------------------------------------------

class DirectPDFCrawler(BaseCrawler):
    """Scrapes Henrico County Agenda-O-Gram pages for minutes PDF links."""

    ARCHIVE_URL_TEMPLATES = {
        # 2025 uses a different URL pattern
        2025: "https://henrico.gov/supervisors/supervisors-agenda-o-gram/archives/2025-supervisor-meeting-archives/",
    }
    ARCHIVE_URL_DEFAULT = "https://henrico.gov/supervisors/supervisors-agenda-o-gram/archives/{year}-back-issues/"

    # Matches regmins.PDF / spmins.PDF (case-insensitive)
    MINUTES_PATTERN = re.compile(r'(reg|sp)mins\.pdf', re.IGNORECASE)
    # Extract MMDDYY from filename like 101326regmins.PDF
    DATE_PATTERN = re.compile(r'(\d{5,6})(reg|sp)mins\.pdf', re.IGNORECASE)

    def discover_meetings(self) -> int:
        urls_to_scrape = self._build_page_urls()
        total = 0

        for url in urls_to_scrape:
            count = self._scrape_page(url)
            total += count

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes PDFs")
        return total

    def _build_page_urls(self) -> list[str]:
        """Build list of pages to scrape for the configured year range."""
        urls = []
        current_year = datetime.now().year

        # Current year is on the main page
        if self.end_year >= current_year:
            urls.append(self.config.base_url)

        # Archive pages for past years
        for year in range(self.start_year, min(self.end_year + 1, current_year)):
            if year in self.ARCHIVE_URL_TEMPLATES:
                urls.append(self.ARCHIVE_URL_TEMPLATES[year])
            else:
                urls.append(self.ARCHIVE_URL_DEFAULT.format(year=year))

        return urls

    def _scrape_page(self, url: str) -> int:
        """Scrape a single page for minutes PDF links."""
        log.info(f"[{self.config.name}] Scraping: {url}")
        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.error(f"  Failed to fetch {url}: {e}")
            return 0

        soup = BeautifulSoup(resp.text, "html.parser")
        count = 0

        for link in soup.find_all("a", href=True):
            href = link["href"]
            if not self.MINUTES_PATTERN.search(href):
                continue

            # Resolve relative URLs
            full_url = urllib.parse.urljoin(url, href)
            filename_in_url = href.rsplit("/", 1)[-1]

            date_match = self.DATE_PATTERN.search(filename_in_url)
            if not date_match:
                log.warning(f"  Could not parse date from: {filename_in_url}")
                continue

            date_digits = date_match.group(1)
            meeting_type_code = date_match.group(2).lower()
            meeting_type = "regular" if meeting_type_code == "reg" else "special"

            date_str = self._parse_date(date_digits)
            if not date_str:
                log.warning(f"  Could not parse date digits: {date_digits}")
                continue

            # Check year filter
            year = int(date_str[:4])
            if year < self.start_year or year > self.end_year:
                continue

            filename = self.make_filename(self.config.body_slug, date_str, meeting_type)
            meeting_id = f"henrico_{date_str}_{meeting_type}"

            self.state.add_meeting(self.config.slug, meeting_id, {
                "url": full_url,
                "filename": filename,
                "date": date_str,
                "body": "Board of Supervisors",
                "meeting_type": meeting_type,
                "source_page": url,
            })
            count += 1

        return count

    def _parse_date(self, digits: str) -> Optional[str]:
        """Parse MMDDYY from 5 or 6 digit string to YYYY-MM-DD.

        Handles:
          6 digits (normal): MMDDYY → 012326 → Jan 23, 2026
          5 digits (dropped leading zero on month): MDDYY → 82526 → Aug 25, 2026
          5 digits (dropped digit from day, rare data error): e.g. 02321 for Feb 23, 2021
        """
        candidates = []

        if len(digits) == 6:
            candidates.append((digits[0:2], digits[2:4], digits[4:6]))
        elif len(digits) == 5:
            # Interpretation 1: leading zero dropped from month → MDDYY
            candidates.append(("0" + digits[0], digits[1:3], digits[3:5]))
            # Interpretation 2: dropped digit in day (rare) → MMDY Y
            # e.g. 02321 → MM=02, D=3, YY=21 (Feb 3) — less likely but try it
            candidates.append((digits[0:2], "0" + digits[2], digits[3:5]))
        else:
            return None

        for mm, dd, yy in candidates:
            year = int(yy)
            year = 2000 + year if year < 50 else 1900 + year
            try:
                dt = datetime(year, int(mm), int(dd))
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                continue

        return None


# ---------------------------------------------------------------------------
# GranicusCrawler (Arlington County)
# ---------------------------------------------------------------------------

class GranicusCrawler(BaseCrawler):
    """Scrapes Arlington County Granicus meetings page for minutes PDFs."""

    # Match documentType=2 (minutes) in links
    DOC_TYPE_PATTERN = re.compile(r'documentType=2', re.IGNORECASE)

    # Extract date from the PDF download URL filename portion
    # Pattern: ..._{M}_{D}_{YYYY}_{H}_{MM}_{SS}_{AMPM}.pdf
    DATE_IN_URL = re.compile(r'_(\d{1,2})_(\d{1,2})_(\d{4})_\d{1,2}_\d{1,2}_\d{1,2}_')

    # Extract meeting ID from URL
    MEETING_ID_PATTERN = re.compile(r'meetingId=(\d+)')

    # Detect meeting type from URL/text
    SPECIAL_KEYWORDS = re.compile(
        r'(closed.?session|work.?session|special|recessed|budget)',
        re.IGNORECASE
    )

    def discover_meetings(self) -> int:
        log.info(f"[{self.config.name}] Scraping: {self.config.base_url}")
        try:
            resp = self.session.get(self.config.base_url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.error(f"  Failed to fetch {self.config.base_url}: {e}")
            return 0

        soup = BeautifulSoup(resp.text, "html.parser")

        # Two-pass approach: collect all links first, then prefer DownloadFile over ViewMeeting
        # Key: granicus_meeting_id → {link, href, is_download}
        candidates: dict[str, list] = {}  # meeting_id → list of (href, link_tag, is_download)

        for link in soup.find_all("a", href=True):
            href = link["href"]
            if "documentType=2" not in href and "doctype=2" not in href.lower():
                continue

            mid_match = self.MEETING_ID_PATTERN.search(href) or re.search(r'id=(\d+)', href)
            if not mid_match:
                continue

            granicus_meeting_id = mid_match.group(1)
            is_download = "/DownloadFile/" in href
            candidates.setdefault(granicus_meeting_id, []).append((href, link, is_download))

        total = 0
        for granicus_meeting_id, links in candidates.items():
            # Prefer DownloadFile links over ViewMeeting links
            download_links = [(h, l) for h, l, is_dl in links if is_dl]
            view_links = [(h, l) for h, l, is_dl in links if not is_dl]

            if download_links:
                href, link_tag = download_links[0]
            elif view_links:
                href, link_tag = view_links[0]
            else:
                continue

            full_url = urllib.parse.urljoin(self.config.base_url, href)
            is_download_link = "/DownloadFile/" in href

            # Extract date
            date_str = None
            # Try the download link first (has date in filename), even if we picked a view link
            for h, _, is_dl in links:
                if is_dl:
                    date_match = self.DATE_IN_URL.search(h)
                    if date_match:
                        month = int(date_match.group(1))
                        day = int(date_match.group(2))
                        year_val = int(date_match.group(3))
                        try:
                            date_str = datetime(year_val, month, day).strftime("%Y-%m-%d")
                        except ValueError:
                            pass
                    break

            if not date_str:
                date_str = self._extract_date_from_context(link_tag, soup)

            if not date_str:
                log.warning(f"  Could not determine date for meeting {granicus_meeting_id}")
                continue

            year = int(date_str[:4])
            if year < self.start_year or year > self.end_year:
                continue

            # Determine meeting type from any DownloadFile URL (more info in filename)
            meeting_type = "regular"
            type_href = href
            for h, _, is_dl in links:
                if is_dl:
                    type_href = h
                    break
            decoded_href = urllib.parse.unquote(type_href)
            if self.SPECIAL_KEYWORDS.search(decoded_href):
                match = self.SPECIAL_KEYWORDS.search(decoded_href)
                keyword = match.group(1).lower().replace(" ", "-")
                if "closed" in keyword:
                    meeting_type = "closed-session"
                elif "work" in keyword:
                    meeting_type = "work-session"
                elif "budget" in keyword:
                    meeting_type = "budget-work-session"
                else:
                    meeting_type = "special"

            # Use DownloadFileBytes for actual PDF downloads
            if "/DownloadFile/" in full_url:
                download_url = full_url.replace("/DownloadFile/", "/DownloadFileBytes/")
            else:
                download_url = full_url

            filename = self.make_filename(self.config.body_slug, date_str, meeting_type)
            meeting_id = f"arlington_{granicus_meeting_id}_{meeting_type}"

            self.state.add_meeting(self.config.slug, meeting_id, {
                "url": download_url,
                "filename": filename,
                "date": date_str,
                "body": "County Board",
                "meeting_type": meeting_type,
                "granicus_id": granicus_meeting_id,
            })
            total += 1

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes PDFs")
        return total

    def _extract_date_from_context(self, link_tag, soup) -> Optional[str]:
        """Try to extract date from surrounding HTML context."""
        # Look at parent/sibling elements for date text
        # Common patterns: "1/5/2026", "January 5, 2026"
        parent = link_tag.parent
        for _ in range(5):
            if parent is None:
                break
            text = parent.get_text(" ", strip=True)
            # Try M/D/YYYY pattern
            match = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})', text)
            if match:
                try:
                    dt = datetime(int(match.group(3)), int(match.group(1)), int(match.group(2)))
                    return dt.strftime("%Y-%m-%d")
                except ValueError:
                    pass
            parent = parent.parent
        return None

    def _download_pdf(self, url: str, filepath: Path, meeting_id: str) -> bool:
        """Override to handle ViewMeeting redirects that may serve HTML wrappers."""
        if "/ViewMeeting?" in url:
            # ViewMeeting pages serve an HTML viewer — try to find the actual PDF link
            actual_url = self._resolve_view_meeting(url)
            if actual_url:
                url = actual_url
            else:
                log.warning(f"  Could not resolve PDF from ViewMeeting: {url}")
                self.state.mark_failed(self.config.slug, meeting_id, "Could not resolve ViewMeeting URL")
                return False

        return super()._download_pdf(url, filepath, meeting_id)

    def _resolve_view_meeting(self, view_url: str) -> Optional[str]:
        """Fetch a ViewMeeting page and extract the actual PDF download URL."""
        try:
            resp = self.session.get(view_url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException:
            return None

        # Check if the response is already a PDF
        content_type = resp.headers.get("Content-Type", "")
        if "application/pdf" in content_type:
            return view_url

        # Parse HTML for the PDF download link
        soup = BeautifulSoup(resp.text, "html.parser")
        for link in soup.find_all("a", href=True):
            href = link["href"]
            if "/DownloadFile/" in href and "documentType=2" in href:
                resolved = urllib.parse.urljoin(view_url, href)
                return resolved.replace("/DownloadFile/", "/DownloadFileBytes/")

        # Try iframe src
        for iframe in soup.find_all("iframe", src=True):
            src = iframe["src"]
            if ".pdf" in src.lower() or "/DownloadFile/" in src:
                resolved = urllib.parse.urljoin(view_url, src)
                return resolved.replace("/DownloadFile/", "/DownloadFileBytes/")

        return None


# ---------------------------------------------------------------------------
# LegistarCrawler (Richmond, Alexandria)
# ---------------------------------------------------------------------------

class LegistarCrawler(BaseCrawler):
    """Uses Legistar REST API to discover and download meeting minutes."""

    PAGE_SIZE = 100  # OData $top

    def discover_meetings(self) -> int:
        total = 0
        total += self._discover_via_api()

        if total == 0:
            log.info(f"[{self.config.name}] API returned no results, trying Calendar.aspx fallback")
            total += self._discover_via_calendar_fallback()

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes PDFs total")
        return total

    def _discover_via_api(self) -> int:
        """Discover meetings using the Legistar OData REST API."""
        total = 0

        for year in range(self.start_year, self.end_year + 1):
            skip = 0
            while True:
                # Build OData filter
                filters = [
                    "EventMinutesFile ne null",
                    f"EventDate ge datetime'{year}-01-01'",
                    f"EventDate lt datetime'{year + 1}-01-01'",
                ]
                if self.config.body_ids:
                    body_filter = " or ".join(
                        f"EventBodyId eq {bid}" for bid in self.config.body_ids
                    )
                    filters.append(f"({body_filter})")

                filter_str = " and ".join(filters)
                params = {
                    "$filter": filter_str,
                    "$top": self.PAGE_SIZE,
                    "$skip": skip,
                    "$orderby": "EventDate desc",
                }

                url = f"{self.config.base_url}/events"
                log.info(f"[{self.config.name}] API: year={year}, skip={skip}")

                try:
                    resp = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)
                    resp.raise_for_status()
                    events = resp.json()
                except requests.exceptions.RequestException as e:
                    log.error(f"  API request failed: {e}")
                    break
                except json.JSONDecodeError as e:
                    log.error(f"  Invalid JSON response: {e}")
                    break

                if not events:
                    break

                for event in events:
                    if self._add_event(event):
                        total += 1

                if len(events) < self.PAGE_SIZE:
                    break
                skip += self.PAGE_SIZE
                time.sleep(0.5)  # Be polite to the API

        return total

    def _add_event(self, event: dict) -> bool:
        """Add a single Legistar event to the crawl state."""
        minutes_url = event.get("EventMinutesFile")
        if not minutes_url:
            return False

        event_id = event["EventId"]
        event_date = event.get("EventDate", "")
        body_id = event.get("EventBodyId")
        body_name = event.get("EventBodyName", "Unknown")

        # Parse date from ISO format: "2026-11-19T00:00:00"
        try:
            dt = datetime.fromisoformat(event_date)
            date_str = dt.strftime("%Y-%m-%d")
        except (ValueError, TypeError):
            log.warning(f"  Could not parse date: {event_date}")
            return False

        year = dt.year
        if year < self.start_year or year > self.end_year:
            return False

        # Get body slug from per-municipality mapping
        slug_map = LEGISTAR_BODY_SLUGS.get(self.config.slug, {})
        body_slug = slug_map.get(body_id, self._slugify(body_name))

        filename = self.make_filename(body_slug, date_str, "regular")
        meeting_id = f"{self.config.slug}_{event_id}"

        self.state.add_meeting(self.config.slug, meeting_id, {
            "url": minutes_url,
            "filename": filename,
            "date": date_str,
            "body": body_name,
            "body_id": body_id,
            "meeting_type": "regular",
            "legistar_event_id": event_id,
        })
        return True

    def _discover_via_calendar_fallback(self) -> int:
        """Fallback: scrape Calendar.aspx for View.ashx?M=M links."""
        total = 0
        # Derive Legistar web client name from API base_url
        # e.g. "https://webapi.legistar.com/v1/richmondva" → "richmondva"
        client = self.config.base_url.rstrip("/").rsplit("/", 1)[-1]
        calendar_url = f"https://{client}.legistar.com/Calendar.aspx"

        for year in range(self.start_year, self.end_year + 1):
            for month in range(1, 13):
                url = f"{calendar_url}?Mode=Monthly&Year={year}&Month={month}"
                log.info(f"[{self.config.name}] Calendar fallback: {year}-{month:02d}")

                try:
                    resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
                    resp.raise_for_status()
                except requests.exceptions.RequestException as e:
                    log.error(f"  Calendar request failed: {e}")
                    continue

                soup = BeautifulSoup(resp.text, "html.parser")

                for link in soup.find_all("a", href=True):
                    href = link["href"]
                    if "View.ashx" not in href or "M=M" not in href:
                        continue

                    full_url = urllib.parse.urljoin(url, href)

                    # Try to extract date and body from table row context
                    date_str, body_name = self._parse_calendar_row(link)
                    if not date_str:
                        continue

                    body_slug = self._slugify(body_name) if body_name else "city-council"
                    filename = self.make_filename(body_slug, date_str, "regular")
                    meeting_id = f"{self.config.slug}_cal_{date_str}_{body_slug}"

                    self.state.add_meeting(self.config.slug, meeting_id, {
                        "url": full_url,
                        "filename": filename,
                        "date": date_str,
                        "body": body_name or "Unknown",
                        "meeting_type": "regular",
                        "source": "calendar_fallback",
                    })
                    total += 1

                time.sleep(0.5)

        return total

    def _parse_calendar_row(self, link_tag) -> tuple[Optional[str], Optional[str]]:
        """Extract date and body name from a Calendar.aspx table row."""
        row = link_tag
        for _ in range(5):
            row = row.parent
            if row is None:
                break
            if row.name == "tr":
                break

        if row is None or row.name != "tr":
            return None, None

        text = row.get_text(" ", strip=True)

        # Try MM/DD/YYYY pattern
        date_match = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})', text)
        if not date_match:
            return None, None

        try:
            dt = datetime(int(date_match.group(3)), int(date_match.group(1)), int(date_match.group(2)))
            date_str = dt.strftime("%Y-%m-%d")
        except ValueError:
            return None, None

        # Body name is often in a preceding cell
        cells = row.find_all("td")
        body_name = None
        for cell in cells:
            cell_text = cell.get_text(strip=True)
            if cell_text and not re.match(r'^\d', cell_text) and "View.ashx" not in cell_text:
                if len(cell_text) > 3 and cell_text not in ("Minutes", "Agenda"):
                    body_name = cell_text
                    break

        return date_str, body_name

    @staticmethod
    def _slugify(name: str) -> str:
        """Convert body name to slug."""
        slug = name.lower().strip()
        slug = re.sub(r'[^a-z0-9]+', '-', slug)
        slug = slug.strip('-')
        return slug


# ---------------------------------------------------------------------------
# CivicClerkCrawler (12 Virginia municipalities)
# ---------------------------------------------------------------------------

class CivicClerkCrawler(BaseCrawler):
    """Uses CivicClerk OData API to discover and download meeting minutes."""

    PAGE_SIZE = 15  # Hard server cap

    def discover_meetings(self) -> int:
        tenant = self.config.extra["tenant"]
        total = 0

        for year in range(self.start_year, self.end_year + 1):
            skip = 0
            while True:
                url = (
                    f"https://{tenant}.api.civicclerk.com/v1/Events"
                    f"?$top={self.PAGE_SIZE}&$skip={skip}"
                    f"&$orderby=eventDate asc"
                    f"&$filter=eventDate ge {year}-01-01 and eventDate lt {year + 1}-01-01"
                )

                log.info(f"[{self.config.name}] API: year={year}, skip={skip}")

                try:
                    resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
                    resp.raise_for_status()
                    data = resp.json()
                except requests.exceptions.RequestException as e:
                    log.error(f"  API request failed: {e}")
                    break
                except json.JSONDecodeError as e:
                    log.error(f"  Invalid JSON response: {e}")
                    break

                events = data.get("value", [])
                if not events:
                    break

                for event in events:
                    total += self._process_event(event, tenant)

                if len(events) < self.PAGE_SIZE:
                    break
                skip += self.PAGE_SIZE
                time.sleep(0.5)

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes PDFs")
        return total

    def _process_event(self, event: dict, tenant: str) -> int:
        """Extract minutes files from a single event. Returns count added."""
        published = event.get("publishedFiles", [])
        if not published:
            return 0

        event_date = event.get("eventDate", "")
        category = event.get("categoryName", "")

        try:
            dt = datetime.fromisoformat(event_date.replace("Z", "+00:00"))
            date_str = dt.strftime("%Y-%m-%d")
        except (ValueError, TypeError):
            log.warning(f"  Could not parse date: {event_date}")
            return 0

        body_slug = self._slugify(category) if category else self.config.body_slug

        count = 0
        for pf in published:
            if pf.get("fileType") != 4:
                continue

            file_id = pf.get("fileId")
            if file_id is None:
                continue

            download_url = (
                f"https://{tenant}.api.civicclerk.com/v1/Meetings"
                f"/GetMeetingFileStream(fileId={file_id},plainText=false)"
            )

            filename = self.make_filename(body_slug, date_str, "regular")
            meeting_id = f"{self.config.slug}_cc_{file_id}"

            self.state.add_meeting(self.config.slug, meeting_id, {
                "url": download_url,
                "filename": filename,
                "date": date_str,
                "body": category or "Unknown",
                "meeting_type": "regular",
                "civicclerk_file_id": file_id,
            })
            count += 1

        return count

    @staticmethod
    def _slugify(name: str) -> str:
        slug = name.lower().strip()
        slug = re.sub(r'[^a-z0-9]+', '-', slug)
        slug = slug.strip('-')
        return slug


# ---------------------------------------------------------------------------
# GranicusStandardCrawler (Prince William, Fairfax City, Falls Church, etc.)
# ---------------------------------------------------------------------------

class GranicusStandardCrawler(BaseCrawler):
    """Discovers minutes via Granicus RSS feeds and downloads from MinutesViewer pages."""

    # Extract clip_id from MinutesViewer URL
    CLIP_ID_PATTERN = re.compile(r'clip_id=(\d+)')
    # Extract date from RSS title: "... - Mon DD, YYYY" or "... - Mon DD YYYY"
    RSS_DATE_PATTERN = re.compile(
        r'-\s*([A-Z][a-z]{2})\s+(\d{1,2}),?\s+(\d{4})\s*$'
    )
    MONTH_MAP = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
    }

    def discover_meetings(self) -> int:
        view_id = self.config.extra.get("view_id", 2)
        rss_url = (
            f"{self.config.base_url}/ViewPublisherRSS.php"
            f"?view_id={view_id}&mode=minutes"
        )

        log.info(f"[{self.config.name}] Fetching RSS: {rss_url}")
        try:
            resp = self.session.get(rss_url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.error(f"  RSS fetch failed: {e}")
            return 0

        total = self._parse_rss(resp.text, view_id)
        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes from RSS")
        return total

    def _parse_rss(self, xml_text: str, view_id: int) -> int:
        """Parse RSS XML and extract minutes entries."""
        soup = BeautifulSoup(xml_text, "html.parser")
        total = 0

        for item in soup.find_all("item"):
            title_tag = item.find("title")
            link_tag = item.find("link")
            if not title_tag or not link_tag:
                continue

            title = title_tag.get_text(strip=True)
            link = link_tag.get_text(strip=True)
            # BeautifulSoup may not find link text properly in RSS;
            # the link is often the next sibling text node after <link>
            if not link and link_tag.next_sibling:
                link = str(link_tag.next_sibling).strip()

            if not link or "MinutesViewer" not in link:
                continue

            # Extract clip_id
            clip_match = self.CLIP_ID_PATTERN.search(link)
            if not clip_match:
                continue
            clip_id = clip_match.group(1)

            # Extract date from title
            date_str = self._parse_rss_date(title)
            if not date_str:
                log.debug(f"  Could not parse date from title: {title}")
                continue

            year = int(date_str[:4])
            if year < self.start_year or year > self.end_year:
                continue

            # Determine meeting type from title
            meeting_type = "regular"
            title_lower = title.lower()
            if "work session" in title_lower:
                meeting_type = "work-session"
            elif "special" in title_lower:
                meeting_type = "special"
            elif "budget" in title_lower:
                meeting_type = "budget"
            elif "closed" in title_lower:
                meeting_type = "closed-session"

            filename = self.make_filename(self.config.body_slug, date_str, meeting_type)
            meeting_id = f"{self.config.slug}_gr_{clip_id}"

            self.state.add_meeting(self.config.slug, meeting_id, {
                "url": link,
                "filename": filename,
                "date": date_str,
                "body": title.rsplit(" - ", 1)[0].strip() if " - " in title else title,
                "meeting_type": meeting_type,
                "granicus_clip_id": clip_id,
                "granicus_view_id": view_id,
            })
            total += 1

        return total

    def _parse_rss_date(self, title: str) -> Optional[str]:
        """Parse date from RSS item title like 'Board Meeting - Nov 17, 2026'."""
        match = self.RSS_DATE_PATTERN.search(title)
        if not match:
            return None
        month_str, day_str, year_str = match.group(1), match.group(2), match.group(3)
        month = self.MONTH_MAP.get(month_str)
        if not month:
            return None
        try:
            dt = datetime(int(year_str), month, int(day_str))
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return None

    def _download_pdf(self, url: str, filepath: Path, meeting_id: str) -> bool:
        """Override to handle MinutesViewer pages that may serve HTML instead of PDF."""
        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT, stream=True)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.warning(f"  Request error: {e}")
            self.state.mark_failed(self.config.slug, meeting_id, str(e))
            return False

        content_type = resp.headers.get("Content-Type", "")

        # Direct PDF response
        if "application/pdf" in content_type:
            content = resp.content
            if self._validate_pdf(content, url):
                filepath.parent.mkdir(parents=True, exist_ok=True)
                with open(filepath, "wb") as f:
                    f.write(content)
                self.state.mark_downloaded(
                    self.config.slug, meeting_id,
                    str(filepath.relative_to(BASE_DIR)), len(content)
                )
                log.info(f"  Downloaded: {filepath.name} ({len(content):,} bytes)")
                return True

        # HTML response — look for embedded PDF or iframe
        if "text/html" in content_type:
            html = resp.text
            pdf_url = self._extract_pdf_from_html(html, url)
            if pdf_url:
                return super()._download_pdf(pdf_url, filepath, meeting_id)

            # Save as HTML if no PDF found
            html_filepath = filepath.with_suffix(".html")
            html_filepath.parent.mkdir(parents=True, exist_ok=True)
            with open(html_filepath, "w", encoding="utf-8") as f:
                f.write(html)
            file_size = len(html.encode("utf-8"))
            self.state.mark_downloaded(
                self.config.slug, meeting_id,
                str(html_filepath.relative_to(BASE_DIR)), file_size
            )
            log.info(f"  Saved as HTML: {html_filepath.name} ({file_size:,} bytes)")
            return True

        log.warning(f"  Unexpected content type: {content_type}")
        self.state.mark_failed(self.config.slug, meeting_id, f"Unexpected content type: {content_type}")
        return False

    def _extract_pdf_from_html(self, html: str, base_url: str) -> Optional[str]:
        """Look for PDF links or iframes in a MinutesViewer HTML page."""
        soup = BeautifulSoup(html, "html.parser")

        # Check iframes first
        for iframe in soup.find_all("iframe", src=True):
            src = iframe["src"]
            if ".pdf" in src.lower():
                return urllib.parse.urljoin(base_url, src)

        # Check embed tags
        for embed in soup.find_all("embed", src=True):
            src = embed["src"]
            if ".pdf" in src.lower():
                return urllib.parse.urljoin(base_url, src)

        # Check object tags
        for obj in soup.find_all("object", data=True):
            data = obj["data"]
            if ".pdf" in data.lower():
                return urllib.parse.urljoin(base_url, data)

        # Check links
        for link in soup.find_all("a", href=True):
            href = link["href"]
            if ".pdf" in href.lower() and "minute" in href.lower():
                return urllib.parse.urljoin(base_url, href)

        return None


# ---------------------------------------------------------------------------
# CivicEngageCrawler (CivicPlus AgendaCenter sites)
# ---------------------------------------------------------------------------

class CivicEngageCrawler(BaseCrawler):
    """Scrapes CivicEngage/CivicPlus AgendaCenter pages for minutes PDFs."""

    # Extract date and ID from minutes URL: /AgendaCenter/ViewFile/Minutes/_MMDDYYYY-ID
    MINUTES_URL_PATTERN = re.compile(
        r'/AgendaCenter/ViewFile/Minutes/_(\d{8})-(\d+)'
    )

    def discover_meetings(self) -> int:
        total = 0

        # First, discover categories from the main AgendaCenter page
        categories = self._discover_categories()
        if not categories:
            log.warning(f"[{self.config.name}] No categories found")
            return 0

        for cat_id, cat_name in categories.items():
            for year in range(self.start_year, self.end_year + 1):
                count = self._scrape_category_year(cat_id, cat_name, year)
                total += count
                time.sleep(0.3)

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes PDFs")
        return total

    def _discover_categories(self) -> dict:
        """Scrape the AgendaCenter page to find category IDs and names."""
        url = f"{self.config.base_url}/AgendaCenter"
        log.info(f"[{self.config.name}] Fetching categories: {url}")

        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.error(f"  Failed to fetch AgendaCenter: {e}")
            return {}

        categories = {}
        soup = BeautifulSoup(resp.text, "html.parser")

        # Look for category sections — typically have IDs like "cat3", "cat5"
        # or changeYear(year, catId, anchor) calls in JavaScript
        for script in soup.find_all("script"):
            script_text = script.get_text()
            # Pattern: changeYear(YYYY, catId, 'anchor')
            for match in re.finditer(r'changeYear\(\d+,\s*(\d+),', script_text):
                cat_id = int(match.group(1))
                categories[cat_id] = None  # name filled below

        # Also look for category headers/sections
        for heading in soup.find_all(["h2", "h3", "h4"]):
            heading_id = heading.get("id", "")
            # Look for anchors like "a3", "a5"
            match = re.match(r'a(\d+)', heading_id)
            if match:
                cat_id = int(match.group(1))
                cat_name = heading.get_text(strip=True)
                categories[cat_id] = cat_name

        # Also scrape minutes links from the main page (current year)
        for link in soup.find_all("a", href=True):
            href = link["href"]
            m = self.MINUTES_URL_PATTERN.search(href)
            if m:
                # This confirms the site has minutes; categories will be found above
                pass

        # If we couldn't find named categories, try common IDs
        if not categories:
            # Try IDs 1-15 and see which ones return content
            for cat_id in range(1, 16):
                test_url = (
                    f"{self.config.base_url}/AgendaCenter"
                    f"/UpdateCategoryList?catID={cat_id}&year={self.end_year}"
                )
                try:
                    resp = self.session.get(test_url, timeout=REQUEST_TIMEOUT)
                    if resp.status_code == 200 and len(resp.text.strip()) > 50:
                        categories[cat_id] = f"category-{cat_id}"
                except requests.exceptions.RequestException:
                    continue
                time.sleep(0.2)

        # Fill in missing names
        for cat_id in categories:
            if categories[cat_id] is None:
                categories[cat_id] = f"category-{cat_id}"

        log.info(f"[{self.config.name}] Found {len(categories)} categories: "
                 f"{', '.join(str(v) for v in categories.values())}")
        return categories

    def _scrape_category_year(self, cat_id: int, cat_name: str, year: int) -> int:
        """Scrape a single category/year combination via AJAX endpoint."""
        url = (
            f"{self.config.base_url}/AgendaCenter"
            f"/UpdateCategoryList?catID={cat_id}&year={year}"
        )
        log.info(f"[{self.config.name}] Scraping: {cat_name} / {year}")

        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.error(f"  Request failed: {e}")
            return 0

        soup = BeautifulSoup(resp.text, "html.parser")
        count = 0

        for link in soup.find_all("a", href=True):
            href = link["href"]
            m = self.MINUTES_URL_PATTERN.search(href)
            if not m:
                continue

            date_digits = m.group(1)  # MMDDYYYY
            entry_id = m.group(2)

            date_str = self._parse_date(date_digits)
            if not date_str:
                log.warning(f"  Could not parse date: {date_digits}")
                continue

            entry_year = int(date_str[:4])
            if entry_year < self.start_year or entry_year > self.end_year:
                continue

            full_url = urllib.parse.urljoin(
                self.config.base_url, href
            )

            body_slug = self._slugify(cat_name) if cat_name and not cat_name.startswith("category-") else self.config.body_slug
            filename = self.make_filename(body_slug, date_str, "regular")
            meeting_id = f"{self.config.slug}_ce_{entry_id}"

            self.state.add_meeting(self.config.slug, meeting_id, {
                "url": full_url,
                "filename": filename,
                "date": date_str,
                "body": cat_name,
                "meeting_type": "regular",
                "civicengage_id": entry_id,
                "category_id": cat_id,
            })
            count += 1

        return count

    @staticmethod
    def _parse_date(digits: str) -> Optional[str]:
        """Parse MMDDYYYY to YYYY-MM-DD."""
        if len(digits) != 8:
            return None
        try:
            mm = int(digits[0:2])
            dd = int(digits[2:4])
            yyyy = int(digits[4:8])
            dt = datetime(yyyy, mm, dd)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return None

    @staticmethod
    def _slugify(name: str) -> str:
        slug = name.lower().strip()
        slug = re.sub(r'[^a-z0-9]+', '-', slug)
        slug = slug.strip('-')
        return slug


# ---------------------------------------------------------------------------
# CivicEngageArchiveCrawler (Christiansburg — CivicPlus ArchiveCenter)
# ---------------------------------------------------------------------------

class CivicEngageArchiveCrawler(BaseCrawler):
    """Scrapes CivicEngage/CivicPlus ArchiveCenter pages for minutes PDFs.

    ArchiveCenter is an alternative to AgendaCenter used by some CivicPlus
    sites.  Items are organized by AMID (Archive Master ID = category) and
    each document has an ADID (Archive Document ID).  PDFs are served at
    /ArchiveCenter/ViewFile/Item/{adid}.
    """

    def discover_meetings(self) -> int:
        total = 0
        categories = self._discover_categories()
        if not categories:
            log.warning(f"[{self.config.name}] No archive categories found")
            return 0

        for amid, cat_name in categories.items():
            count = self._scrape_category(amid, cat_name)
            total += count
            time.sleep(0.5)

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes PDFs")
        return total

    def _discover_categories(self) -> dict:
        """Scrape the Archive.aspx page to find AMID categories."""
        url = f"{self.config.base_url}/Archive.aspx"
        log.info(f"[{self.config.name}] Fetching archive categories: {url}")

        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.error(f"  Failed to fetch Archive page: {e}")
            return {}

        soup = BeautifulSoup(resp.text, "html.parser")
        categories = {}

        # Look for category labels: <label for="amidDDN{amid}">Name</label>
        for label in soup.find_all("label"):
            for_attr = label.get("for", "")
            m = re.match(r'amidDDN(\d+)', for_attr)
            if m:
                amid = int(m.group(1))
                name = label.get_text(strip=True)
                categories[amid] = name

        # Also look for links: Archive.aspx?AMID={amid}
        if not categories:
            for link in soup.find_all("a", href=True):
                href = link["href"]
                m = re.search(r'AMID=(\d+)', href)
                if m:
                    amid = int(m.group(1))
                    name = link.get_text(strip=True)
                    if name:
                        categories[amid] = name

        # Filter for relevant bodies (town council, board of supervisors, etc.)
        body_keywords = self.config.extra.get("body_keywords", ["council", "supervisor"])
        if body_keywords:
            filtered = {}
            for amid, name in categories.items():
                name_lower = name.lower()
                if any(kw.lower() in name_lower for kw in body_keywords):
                    filtered[amid] = name
            if filtered:
                categories = filtered

        log.info(f"[{self.config.name}] Found {len(categories)} categories: "
                 f"{', '.join(str(v) for v in categories.values())}")
        return categories

    def _scrape_category(self, amid: int, cat_name: str) -> int:
        """Scrape all items from one archive category."""
        url = f"{self.config.base_url}/Archive.aspx?AMID={amid}"
        log.info(f"[{self.config.name}] Scraping: {cat_name} (AMID={amid})")

        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.error(f"  Request failed: {e}")
            return 0

        soup = BeautifulSoup(resp.text, "html.parser")
        count = 0

        # Find all ADID links
        for link in soup.find_all("a", href=True):
            href = link["href"]
            m = re.search(r'ADID=(\d+)', href)
            if not m:
                continue

            adid = m.group(1)

            # Get item title from surrounding span or link text
            title = ""
            span = link.find("span")
            if span:
                title = span.get_text(strip=True)
            if not title:
                title = link.get_text(strip=True)
            if not title:
                # Fallback: check parent/sibling text (dt/dd structure)
                parent = link.find_parent(["dt", "li", "div", "tr"])
                if parent:
                    title = parent.get_text(strip=True)
            if not title:
                continue

            # Only include minutes (skip agendas, packets)
            # If the category name already contains "minute", all items are minutes
            cat_is_minutes = "minute" in cat_name.lower()
            title_lower = title.lower()
            if not cat_is_minutes and "minute" not in title_lower:
                # Also check sibling dd element for dt/dd structure
                sibling_text = ""
                parent_dt = link.find_parent("dt")
                if parent_dt:
                    dd = parent_dt.find_next_sibling("dd")
                    if dd:
                        sibling_text = dd.get_text(strip=True).lower()
                if "minute" not in sibling_text:
                    continue

            # Extract date from title (e.g., "October 27, 2026 Signed Minutes")
            date_str = RevizeCrawler._parse_date_text(title)
            # Try YYYY.MM.DD format (e.g., "2026.06.17 BOS Minutes")
            if not date_str:
                dot_match = re.search(r'(\d{4})\.(\d{1,2})\.(\d{1,2})', title)
                if dot_match:
                    yr, mo, dy = dot_match.group(1), dot_match.group(2), dot_match.group(3)
                    date_str = f"{yr}-{int(mo):02d}-{int(dy):02d}"
            if not date_str:
                continue

            year = int(date_str[:4])
            if year < self.start_year or year > self.end_year:
                continue

            # Build download URL
            pdf_url = f"{self.config.base_url}/ArchiveCenter/ViewFile/Item/{adid}"
            body_slug = CivicEngageCrawler._slugify(cat_name) if not cat_name.startswith("category-") else self.config.body_slug
            filename = self.make_filename(body_slug, date_str, "regular")
            meeting_id = f"{self.config.slug}_arc_{adid}"

            self.state.add_meeting(self.config.slug, meeting_id, {
                "url": pdf_url,
                "filename": filename,
                "date": date_str,
                "body": cat_name,
                "meeting_type": "regular",
                "archive_adid": adid,
                "archive_amid": amid,
            })
            count += 1

        return count


# ---------------------------------------------------------------------------
# LaserficheWeblinkCrawler (Frederick County — on-prem Laserfiche WebLink)
# ---------------------------------------------------------------------------

class LaserficheWeblinkCrawler(BaseCrawler):
    """Crawls Laserfiche WebLink on-prem portals for meeting minutes PDFs.

    Uses the internal JSON POST endpoints:
      - FolderListingService.aspx/GetFolderListing2  (folder navigation)
      - ZipEntriesHandler.aspx/StartExport           (begin PDF export)
      - ZipEntriesHandler.aspx/CheckExportStatus      (poll for completion)
      - ExportJobHandler.aspx/GetExportJob             (download PDF)
    """

    PAGE_SIZE = 50

    # Match minutes-related document names (case-insensitive)
    MINUTES_NAME_PATTERN = re.compile(
        r'(minute|work.?session.?minute)', re.IGNORECASE
    )

    def discover_meetings(self) -> int:
        base = self.config.base_url.rstrip("/")
        minutes_folder_id = self.config.extra.get("minutes_folder_id")
        if not minutes_folder_id:
            log.error(f"[{self.config.name}] No minutes_folder_id in config extra")
            return 0

        repo = self.config.extra.get("repo", "")
        total = 0

        # Navigate year folders inside the minutes folder
        year_folders = self._list_folder(base, repo, minutes_folder_id)
        for item in year_folders:
            if item.get("type") != "folder":
                continue

            folder_name = item.get("name", "")
            # Extract year from folder name
            year_match = re.search(r'((?:19|20)\d{2})', folder_name)
            if not year_match:
                continue
            year = int(year_match.group(1))
            if year < self.start_year or year > self.end_year:
                continue

            # List contents of year folder (may have month sub-folders or direct docs)
            year_items = self._list_folder(base, repo, item["id"])
            for yitem in year_items:
                if yitem.get("type") == "folder":
                    # Month sub-folder — list its documents
                    month_items = self._list_folder(base, repo, yitem["id"])
                    for doc in month_items:
                        if doc.get("type") == "document":
                            total += self._add_document(base, repo, doc, year)
                elif yitem.get("type") == "document":
                    total += self._add_document(base, repo, yitem, year)

            time.sleep(0.3)

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes documents")
        return total

    def _list_folder(self, base: str, repo: str, folder_id: int) -> list:
        """List contents of a folder via the JSON POST endpoint."""
        url = f"{base}/FolderListingService.aspx/GetFolderListing2"
        all_items = []
        start = 0

        while True:
            payload = {
                "repoName": repo,
                "folderId": folder_id,
                "getNewListing": True,
                "start": start,
                "end": start + self.PAGE_SIZE,
                "sortColumn": "",
                "sortAscending": True,
            }
            try:
                resp = self.session.post(
                    url, json=payload, timeout=REQUEST_TIMEOUT,
                    headers={"X-Requested-With": "XMLHttpRequest"},
                )
                resp.raise_for_status()
                data = resp.json()
            except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
                log.error(f"  Folder listing failed for {folder_id}: {e}")
                break

            # Parse response: {d: {data: {results: [...], totalEntries: N}}}
            inner = data
            if "d" in inner and isinstance(inner["d"], dict):
                inner = inner["d"]
            if "data" in inner and isinstance(inner["data"], dict):
                inner = inner["data"]
            rows = inner.get("results", [])

            if not rows:
                break

            for row in rows:
                entry_id = row.get("entryId")
                entry_name = row.get("name", "")
                # type: 0 = folder; documents can be 1, -2, or other non-zero
                entry_type_raw = row.get("type", 0)
                entry_type = "folder" if entry_type_raw == 0 else "document"

                all_items.append({
                    "id": entry_id,
                    "name": entry_name,
                    "type": entry_type,
                })

            if len(rows) < self.PAGE_SIZE:
                break
            start += self.PAGE_SIZE
            time.sleep(0.2)

        return all_items

    def _add_document(self, base: str, repo: str, doc: dict, year: int) -> int:
        """Add a minutes document to crawl state. Returns 1 if added, 0 otherwise."""
        name = doc.get("name", "")
        doc_id = doc.get("id")

        if not doc_id:
            return 0

        # Filter for minutes documents
        if not self.MINUTES_NAME_PATTERN.search(name):
            return 0

        # Parse date from document name
        date_str = self._parse_date_from_name(name, year)
        if not date_str:
            log.debug(f"  Could not parse date from: {name}")
            # Use a placeholder date based on year
            date_str = f"{year}-01-01"

        # Determine meeting type
        name_lower = name.lower()
        if "work" in name_lower and "session" in name_lower:
            meeting_type = "work-session"
        elif "special" in name_lower:
            meeting_type = "special"
        else:
            meeting_type = "regular"

        filename = self.make_filename(self.config.body_slug, date_str, meeting_type)
        meeting_id = f"{self.config.slug}_lf_{doc_id}"

        self.state.add_meeting(self.config.slug, meeting_id, {
            "url": f"{base}|{repo}|{doc_id}",  # encoded as base|repo|docId
            "filename": filename,
            "date": date_str,
            "body": self.config.name,
            "meeting_type": meeting_type,
            "laserfiche_doc_id": doc_id,
            "source_name": name,
        })
        return 1

    def _parse_date_from_name(self, name: str, fallback_year: int) -> Optional[str]:
        """Extract date from document names like 'January 8 2025 Regular Meeting Minutes'."""
        # Pattern: Month DD YYYY or Month DD, YYYY
        months = {
            "january": 1, "february": 2, "march": 3, "april": 4,
            "may": 5, "june": 6, "july": 7, "august": 8,
            "september": 9, "october": 10, "november": 11, "december": 12,
        }
        m = re.search(
            r'(January|February|March|April|May|June|July|August|September|October|November|December)'
            r'\s+(\d{1,2}),?\s+(\d{4})',
            name, re.IGNORECASE
        )
        if m:
            month = months.get(m.group(1).lower())
            day = int(m.group(2))
            year = int(m.group(3))
            try:
                return datetime(year, month, day).strftime("%Y-%m-%d")
            except ValueError:
                pass

        # Pattern: MM-DD-YYYY or MM/DD/YYYY
        m = re.search(r'(\d{1,2})[-/](\d{1,2})[-/](\d{4})', name)
        if m:
            try:
                return datetime(int(m.group(3)), int(m.group(1)), int(m.group(2))).strftime("%Y-%m-%d")
            except ValueError:
                pass

        # Pattern: YYYYMMDD
        m = re.search(r'(20\d{2})(\d{2})(\d{2})', name)
        if m:
            try:
                return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).strftime("%Y-%m-%d")
            except ValueError:
                pass

        return None

    def _download_pdf(self, url: str, filepath: Path, meeting_id: str) -> bool:
        """Mark documents as unavailable — WebLink public portals are browse-only.

        The Laserfiche WebLink public portal allows directory browsing and
        metadata access but blocks all document content access (PDF export,
        image tiles, text extraction).  Documents discovered here serve as
        an authoritative index of what minutes exist.
        """
        parts = url.split("|")
        if len(parts) != 3:
            log.error(f"  Invalid Laserfiche URL format: {url}")
            self.state.mark_failed(self.config.slug, meeting_id, "Invalid URL format")
            return False

        _base, _repo, doc_id = parts
        log.info(f"  WebLink browse-only: marking doc {doc_id} as unavailable")
        self.state.mark_unavailable(self.config.slug, meeting_id)
        return False


# ---------------------------------------------------------------------------
# LaserfichePortalCrawler (Loudoun — Laserfiche WebLink 9 portal)
# ---------------------------------------------------------------------------

class LaserfichePortalCrawler(BaseCrawler):
    """Crawls Laserfiche WebLink 9 HTML portals for meeting minutes PDFs.

    These portals use HTML-based browsing (Browse.aspx) with cookie sessions.
    Documents are downloadable via /0/edoc/{doc_id}/Document.aspx.
    Used for Loudoun County's Minute Books collection.
    """

    ROWS_PER_PAGE = 50

    def _init_session(self):
        """Get session cookies from the Welcome page."""
        base = self.config.base_url.rstrip("/")
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        })
        resp = self.session.get(f"{base}/Welcome.aspx", timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        log.info(f"[{self.config.name}] Laserfiche session established")

    def discover_meetings(self) -> int:
        base = self.config.base_url.rstrip("/")
        folder_id = self.config.extra.get("folder_id")
        if not folder_id:
            log.error(f"[{self.config.name}] No folder_id in config extra")
            return 0

        self._init_session()

        total = 0
        row_start = 1

        while True:
            url = f"{base}/0/fol/{folder_id}/Row{row_start}.aspx"
            try:
                resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
                resp.raise_for_status()
            except requests.exceptions.RequestException as e:
                log.error(f"  Failed to fetch folder page Row{row_start}: {e}")
                break

            html = resp.text
            if len(html) < 5000:
                log.warning(f"  Page too small ({len(html)} bytes), session may have expired")
                break

            # Extract document entries: doc/{id}/{filename}
            entries = re.findall(
                r'doc/(\d+)/([^"&\']+?)(?:\.pdf)?["\'\s&#]',
                html, re.IGNORECASE,
            )

            if not entries:
                break

            seen_ids = set()
            for doc_id, raw_name in entries:
                if doc_id in seen_ids:
                    continue
                seen_ids.add(doc_id)

                name = urllib.parse.unquote(raw_name).strip()
                # Parse date range from name like "127 - Minute Book 11-07-2019 thru 12-17-2019"
                date_range = re.search(
                    r'(\d{1,2})-(\d{1,2})-(\d{4})\s+thru\s+(\d{1,2})-(\d{1,2})-(\d{4})',
                    name,
                )
                if date_range:
                    sm, sd, sy = int(date_range.group(1)), int(date_range.group(2)), int(date_range.group(3))
                    em, ed, ey = int(date_range.group(3 + 1)), int(date_range.group(3 + 2)), int(date_range.group(3 + 3))
                    try:
                        start_date = datetime(sy, sm, sd).strftime("%Y-%m-%d")
                        end_date = datetime(ey, em, ed).strftime("%Y-%m-%d")
                    except ValueError:
                        start_date = f"{sy}-01-01"
                        end_date = f"{ey}-12-31"
                    year = sy
                else:
                    # Try single date
                    single = re.search(r'(\d{1,2})-(\d{1,2})-(\d{4})', name)
                    if single:
                        try:
                            sm, sd, sy = int(single.group(1)), int(single.group(2)), int(single.group(3))
                            start_date = datetime(sy, sm, sd).strftime("%Y-%m-%d")
                            end_date = start_date
                            year = sy
                        except ValueError:
                            start_date = "unknown"
                            end_date = "unknown"
                            year = 0
                    else:
                        start_date = "unknown"
                        end_date = "unknown"
                        year = 0

                if year and (year < self.start_year or year > self.end_year):
                    continue

                # Build filename preserving the date range
                if start_date != end_date and start_date != "unknown":
                    filename = f"{self.config.body_slug}_minute-book_{start_date}_thru_{end_date}.pdf"
                elif start_date != "unknown":
                    filename = f"{self.config.body_slug}_minute-book_{start_date}.pdf"
                else:
                    safe = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:80]
                    filename = f"{self.config.body_slug}_minute-book_{safe}.pdf"

                meeting_id = f"{self.config.slug}_lfp_{doc_id}"
                download_url = f"{base}/0/edoc/{doc_id}/Document.aspx"

                self.state.add_meeting(self.config.slug, meeting_id, {
                    "url": download_url,
                    "filename": filename,
                    "date": start_date,
                    "body": self.config.name,
                    "meeting_type": "minute-book",
                    "laserfiche_doc_id": doc_id,
                    "source_name": name,
                })
                total += 1

            # Next page
            next_row = row_start + self.ROWS_PER_PAGE
            if f"Row{next_row}.aspx" in html or f"Row{next_row}" in html:
                row_start = next_row
                time.sleep(0.5)
            else:
                break

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minute book documents")
        return total

    def _download_pdf(self, url: str, filepath: Path, meeting_id: str) -> bool:
        """Download PDF from Laserfiche WebLink 9 edoc endpoint."""
        for attempt in range(MAX_RETRIES):
            try:
                resp = self.session.get(url, timeout=120, stream=True)

                if resp.status_code == 404:
                    log.warning(f"  404 Not Found: {url}")
                    self.state.mark_unavailable(self.config.slug, meeting_id)
                    return False

                if resp.status_code >= 500:
                    log.warning(f"  {resp.status_code} Server error (attempt {attempt + 1})")
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(BACKOFF_SCHEDULE[attempt])
                    continue

                resp.raise_for_status()

                ct = resp.headers.get("Content-Type", "")
                if "html" in ct.lower():
                    # Session expired or error page
                    log.warning(f"  Got HTML instead of PDF, re-initializing session")
                    self._init_session()
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(BACKOFF_SCHEDULE[attempt])
                    continue

                content = resp.content
                if not self._validate_pdf(content, url):
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(BACKOFF_SCHEDULE[attempt])
                        continue
                    self.state.mark_failed(self.config.slug, meeting_id, "Invalid PDF")
                    return False

                filepath.parent.mkdir(parents=True, exist_ok=True)
                with open(filepath, "wb") as f:
                    f.write(content)

                file_size = len(content)
                self.state.mark_downloaded(
                    self.config.slug, meeting_id,
                    str(filepath.relative_to(BASE_DIR)), file_size
                )
                log.info(f"  Downloaded: {filepath.name} ({file_size:,} bytes)")
                return True

            except requests.exceptions.RequestException as e:
                log.warning(f"  Request error (attempt {attempt + 1}): {e}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(BACKOFF_SCHEDULE[attempt])

        self.state.mark_failed(self.config.slug, meeting_id, "Max retries exceeded")
        return False


# ---------------------------------------------------------------------------
# LaserficheCloudCrawler (Leesburg — Laserfiche Cloud portal)
# ---------------------------------------------------------------------------

class LaserficheCloudCrawler(BaseCrawler):
    """Crawls Laserfiche Cloud Public Portal for meeting minutes.

    Uses internal JSON POST endpoints with X-Requested-With header to
    bypass Cloudflare protection:
      - FolderListingService.aspx/GetFolderListing2  (folder navigation)
      - FolderListingService.aspx/GetMetaData         (document metadata)
      - DocumentService.aspx/GetBasicDocumentInfo      (page info)
      - DocumentService.aspx/GetTextHtmlForPage        (OCR text extraction)

    PDF download is Cloudflare-blocked, so we save HTML text extracts instead.
    """

    PAGE_SIZE = 50
    PORTAL_BASE = "https://portal.laserfiche.com/Portal"

    MINUTES_NAME_PATTERN = re.compile(
        r'(minute|regular.?session|work.?session)', re.IGNORECASE
    )

    def discover_meetings(self) -> int:
        repo = self.config.extra.get("repo")
        minutes_folder_id = self.config.extra.get("minutes_folder_id")
        if not repo or not minutes_folder_id:
            log.error(f"[{self.config.name}] Missing repo or minutes_folder_id in config")
            return 0

        # Establish session by visiting the Browse page (required for Cloudflare)
        browse_id = self.config.extra.get("browse_entry_id", minutes_folder_id)
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        })
        init_url = f"{self.PORTAL_BASE}/Browse.aspx?id={browse_id}&repo={repo}"
        try:
            self.session.get(init_url, timeout=REQUEST_TIMEOUT)
            log.info(f"[{self.config.name}] Session established with Laserfiche Cloud")
            self._session_established = True
        except requests.exceptions.RequestException as e:
            log.error(f"[{self.config.name}] Failed to establish session: {e}")
            return 0

        total = 0

        # The minutes folder may contain period sub-folders (e.g. "2020-2024", "2025-Present")
        # or year sub-folders, or direct documents
        top_items = self._list_folder(repo, minutes_folder_id)
        for item in top_items:
            if item["type"] == "folder":
                # Could be a period folder or year folder
                sub_items = self._list_folder(repo, item["id"])
                for sub in sub_items:
                    if sub["type"] == "document":
                        total += self._add_document(repo, sub)
                    elif sub["type"] == "folder":
                        # Another level (year inside period)
                        docs = self._list_folder(repo, sub["id"])
                        for doc in docs:
                            if doc["type"] == "document":
                                total += self._add_document(repo, doc)
                time.sleep(1.5)
            elif item["type"] == "document":
                total += self._add_document(repo, item)

        # Also crawl work session minutes if configured
        ws_folder_id = self.config.extra.get("work_session_folder_id")
        if ws_folder_id:
            ws_items = self._list_folder(repo, ws_folder_id)
            for item in ws_items:
                if item["type"] == "folder":
                    sub_items = self._list_folder(repo, item["id"])
                    for sub in sub_items:
                        if sub["type"] == "document":
                            total += self._add_document(repo, sub, meeting_type="work-session")
                        elif sub["type"] == "folder":
                            docs = self._list_folder(repo, sub["id"])
                            for doc in docs:
                                if doc["type"] == "document":
                                    total += self._add_document(repo, doc, meeting_type="work-session")
                    time.sleep(1.5)
                elif item["type"] == "document":
                    total += self._add_document(repo, item, meeting_type="work-session")

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes documents")
        return total

    def _list_folder(self, repo: str, folder_id: int) -> list:
        """List folder contents via JSON POST endpoint."""
        url = f"{self.PORTAL_BASE}/FolderListingService.aspx/GetFolderListing2"
        all_items = []
        start = 0

        while True:
            payload = {
                "repoName": repo,
                "folderId": folder_id,
                "getNewListing": True,
                "start": start,
                "end": start + self.PAGE_SIZE,
                "sortColumn": "",
                "sortAscending": True,
            }
            data = None
            for attempt in range(3):
                try:
                    resp = self.session.post(
                        url, json=payload, timeout=REQUEST_TIMEOUT,
                        headers={
                            "X-Requested-With": "XMLHttpRequest",
                            "Content-Type": "application/json",
                        },
                    )
                    if resp.status_code == 429:
                        wait = int(resp.headers.get("Retry-After", 5 * (attempt + 1)))
                        log.warning(f"  Rate limited, waiting {wait}s (attempt {attempt + 1})")
                        time.sleep(wait)
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    break
                except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
                    log.error(f"  Cloud folder listing failed for {folder_id}: {e}")
                    if attempt < 2:
                        time.sleep(3 * (attempt + 1))
                    else:
                        break

            if data is None:
                break

            # Parse response: {d: {data: {results: [...], totalEntries: N}}}
            inner = data
            if "d" in inner and isinstance(inner["d"], dict):
                inner = inner["d"]
            if "data" in inner and isinstance(inner["data"], dict):
                inner = inner["data"]
            rows = inner.get("results", [])

            if not rows:
                break

            for row in rows:
                entry_id = row.get("entryId")
                entry_name = row.get("name", "")
                entry_type_raw = row.get("type", 0)
                # type: 0 = folder; documents can be 1, -2, or other non-zero
                entry_type = "folder" if entry_type_raw == 0 else "document"
                all_items.append({
                    "id": entry_id,
                    "name": entry_name,
                    "type": entry_type,
                })

            if len(rows) < self.PAGE_SIZE:
                break
            start += self.PAGE_SIZE
            time.sleep(1.0)

        return all_items

    def _add_document(self, repo: str, doc: dict, meeting_type: str = "regular") -> int:
        """Add a document to crawl state. Returns 1 if added, 0 if skipped."""
        name = doc.get("name", "")
        doc_id = doc.get("id")
        if not doc_id:
            return 0

        date_str = self._parse_date_from_name(name)
        if not date_str:
            return 0

        year = int(date_str[:4])
        if year < self.start_year or year > self.end_year:
            return 0

        # Detect meeting type from name if not explicitly set
        name_lower = name.lower()
        if meeting_type == "regular":
            if "work" in name_lower and "session" in name_lower:
                meeting_type = "work-session"
            elif "special" in name_lower:
                meeting_type = "special"

        filename = self.make_filename(self.config.body_slug, date_str, meeting_type)
        meeting_id = f"{self.config.slug}_lfc_{doc_id}"

        self.state.add_meeting(self.config.slug, meeting_id, {
            "url": f"{repo}|{doc_id}",
            "filename": filename,
            "date": date_str,
            "body": self.config.name,
            "meeting_type": meeting_type,
            "laserfiche_doc_id": doc_id,
            "source_name": name,
        })
        return 1

    def _parse_date_from_name(self, name: str) -> Optional[str]:
        """Extract date from document names.

        Handles patterns like:
          '2026_tcmin0113'              (Leesburg: YYYY_tcminMMDD)
          '2026_wsmin0113'              (Leesburg work session: YYYY_wsminMMDD)
          '2025 December 9 Regular Session Minutes'
          'Council Minutes 2024-01-09'
          'January 8, 2025 Regular Meeting Minutes'
        """
        # Pattern: YYYY_tcminMMDD or YYYY_wsminMMDD (Leesburg format)
        m = re.search(r'(\d{4})_(?:tc|ws)min(\d{2})(\d{2})', name)
        if m:
            try:
                return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).strftime("%Y-%m-%d")
            except ValueError:
                pass

        months = {
            "january": 1, "february": 2, "march": 3, "april": 4,
            "may": 5, "june": 6, "july": 7, "august": 8,
            "september": 9, "october": 10, "november": 11, "december": 12,
        }

        # Pattern: YYYY Month DD
        m = re.search(
            r'(\d{4})\s+(January|February|March|April|May|June|July|August|'
            r'September|October|November|December)\s+(\d{1,2})',
            name, re.IGNORECASE
        )
        if m:
            try:
                return datetime(int(m.group(1)), months[m.group(2).lower()], int(m.group(3))).strftime("%Y-%m-%d")
            except ValueError:
                pass

        # Pattern: Month DD, YYYY or Month DD YYYY
        m = re.search(
            r'(January|February|March|April|May|June|July|August|'
            r'September|October|November|December)\s+(\d{1,2}),?\s+(\d{4})',
            name, re.IGNORECASE
        )
        if m:
            try:
                return datetime(int(m.group(3)), months[m.group(1).lower()], int(m.group(2))).strftime("%Y-%m-%d")
            except ValueError:
                pass

        # Pattern: YYYY-MM-DD
        m = re.search(r'(\d{4})-(\d{2})-(\d{2})', name)
        if m:
            try:
                return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).strftime("%Y-%m-%d")
            except ValueError:
                pass

        return None

    _session_established = False

    def _ensure_session(self):
        """Establish a session with Laserfiche Cloud if not already done."""
        if self._session_established:
            return
        repo = self.config.extra.get("repo")
        browse_id = self.config.extra.get("browse_entry_id",
                                          self.config.extra.get("minutes_folder_id"))
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        })
        init_url = f"{self.PORTAL_BASE}/Browse.aspx?id={browse_id}&repo={repo}"
        try:
            self.session.get(init_url, timeout=REQUEST_TIMEOUT)
            log.info(f"[{self.config.name}] Session established with Laserfiche Cloud")
            self._session_established = True
        except requests.exceptions.RequestException as e:
            log.error(f"[{self.config.name}] Failed to establish session: {e}")

    def download_all(self) -> tuple[int, int]:
        """Override to establish session before downloading."""
        self._ensure_session()
        return super().download_all()

    def _download_pdf(self, url: str, filepath: Path, meeting_id: str) -> bool:
        """Mark documents as unavailable — Laserfiche Cloud public portals are browse-only.

        The Laserfiche Cloud Public Portal allows directory browsing and
        metadata access but blocks all document content access (PDF generation,
        image tiles, text extraction, electronic file download).  Documents
        discovered here serve as an authoritative index of what minutes exist.
        """
        parts = url.split("|")
        if len(parts) != 2:
            log.error(f"  Invalid Laserfiche Cloud URL format: {url}")
            self.state.mark_failed(self.config.slug, meeting_id, "Invalid URL format")
            return False

        _repo, doc_id = parts
        log.info(f"  Cloud portal browse-only: marking doc {doc_id} as unavailable")
        self.state.mark_unavailable(self.config.slug, meeting_id)
        return False


# ---------------------------------------------------------------------------
# BoardDocsCrawler (Prince George, Town of Culpeper)
# ---------------------------------------------------------------------------

class BoardDocsCrawler(BaseCrawler):
    """Crawls BoardDocs meeting portals for minutes (saved as HTML).

    BoardDocs sits behind CloudFront WAF which may block non-browser requests.
    The crawler uses browser-like headers to work around this.
    """

    API_BASE = "https://go.boarddocs.com/va"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/120.0.0.0 Safari/537.36",
        })

    def discover_meetings(self) -> int:
        org = self.config.extra["org"]
        total = 0

        # Step 1: Get committee list
        committees = self._api_post("BD-GetCommitteeList", org, "current_committee_id=")
        if not isinstance(committees, list) or not committees:
            log.warning(f"[{self.config.name}] No committees found")
            return 0

        log.info(f"[{self.config.name}] Found {len(committees)} committees")

        for committee in committees:
            cid = committee.get("unique", "")
            cname = committee.get("title", committee.get("name", "Unknown"))
            log.info(f"[{self.config.name}] Checking committee: {cname}")

            # Step 2: Get meetings for this committee
            meetings = self._api_post("BD-GetMeetingsList", org,
                                       f"current_committee_id={cid}")
            if not isinstance(meetings, list) or not meetings:
                continue

            log.info(f"[{self.config.name}]   {len(meetings)} meetings in {cname}")

            for meeting in meetings:
                mid = meeting.get("unique", "")
                if not mid:
                    continue

                # Parse date
                date_str = self._parse_date(meeting)
                if not date_str:
                    continue

                year = int(date_str[:4])
                if year < self.start_year or year > self.end_year:
                    continue

                # Step 3: Check if minutes exist
                minutes_data = self._api_post("BD-GetMinutes", org, f"id={mid}")
                if not isinstance(minutes_data, dict):
                    time.sleep(0.3)
                    continue

                minutes_text = minutes_data.get("MinutesText", "")
                if not minutes_text or not minutes_text.strip():
                    time.sleep(0.3)
                    continue

                body_slug = self._slugify(cname) if cname else self.config.body_slug
                filename = f"{body_slug}_minutes_{date_str}_regular.html"
                meeting_id = f"{self.config.slug}_bd_{mid}"

                self.state.add_meeting(self.config.slug, meeting_id, {
                    "url": f"boarddocs|{org}|{mid}",
                    "filename": filename,
                    "date": date_str,
                    "body": cname,
                    "meeting_type": "regular",
                })
                total += 1
                time.sleep(0.3)

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} meetings with minutes")
        return total

    def _api_post(self, endpoint: str, org: str, data: str):
        """POST to a BoardDocs API endpoint, return parsed JSON or None."""
        url = f"{self.API_BASE}/{org}/Board.nsf/{endpoint}?open"
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"{self.API_BASE}/{org}/Board.nsf/Public",
            "Origin": "https://go.boarddocs.com",
            "Accept": "application/json, text/javascript, */*; q=0.01",
        }
        try:
            resp = self.session.post(url, data=data, timeout=REQUEST_TIMEOUT,
                                      headers=headers)
            resp.raise_for_status()
            text = resp.text.strip()
            if not text or len(text) < 2:
                log.warning(f"  BoardDocs API empty response ({endpoint}) — "
                            "CloudFront may be blocking access")
                return None
            return resp.json()
        except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
            log.error(f"  BoardDocs API error ({endpoint}): {e}")
            return None

    def _parse_date(self, meeting: dict) -> Optional[str]:
        """Extract YYYY-MM-DD from a meeting record."""
        raw = meeting.get("numberdate", "") or meeting.get("date", "")
        if not raw:
            return None

        # Try Unix timestamp in milliseconds
        try:
            ts = int(str(raw).strip())
            if ts > 1e12:
                ts = ts / 1000
            dt = datetime.fromtimestamp(ts)
            return dt.strftime("%Y-%m-%d")
        except (ValueError, TypeError, OSError):
            pass

        # Try common date string formats
        date_part = str(raw).split()[0] if " " in str(raw) else str(raw)
        for fmt in ("%Y/%m/%d", "%m/%d/%Y", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(date_part, fmt)
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                continue

        log.warning(f"  Could not parse BoardDocs date: {raw}")
        return None

    def _download_pdf(self, url: str, filepath: Path, meeting_id: str) -> bool:
        """Override: BoardDocs minutes are HTML content, not PDF files."""
        parts = url.split("|")
        if len(parts) != 3 or parts[0] != "boarddocs":
            log.error(f"  Invalid BoardDocs URL: {url}")
            self.state.mark_failed(self.config.slug, meeting_id, "Invalid URL format")
            return False

        _, org, meeting_unique = parts

        for attempt in range(MAX_RETRIES):
            try:
                data = self._api_post("BD-GetMinutes", org, f"id={meeting_unique}")
                if not isinstance(data, dict):
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(BACKOFF_SCHEDULE[attempt])
                        continue
                    self.state.mark_failed(self.config.slug, meeting_id, "API error")
                    return False

                html_content = data.get("MinutesText", "")
                if not html_content.strip():
                    self.state.mark_unavailable(self.config.slug, meeting_id)
                    return False

                full_html = (
                    "<!DOCTYPE html>\n<html>\n"
                    '<head><meta charset="utf-8"><title>Meeting Minutes</title></head>\n'
                    f"<body>\n{html_content}\n</body>\n</html>"
                )

                content = full_html.encode("utf-8")
                filepath.parent.mkdir(parents=True, exist_ok=True)
                with open(filepath, "wb") as f:
                    f.write(content)

                file_size = len(content)
                self.state.mark_downloaded(
                    self.config.slug, meeting_id,
                    str(filepath.relative_to(BASE_DIR)), file_size,
                )
                log.info(f"  Downloaded: {filepath.name} ({file_size:,} bytes)")
                return True

            except Exception as e:
                log.warning(f"  Error (attempt {attempt + 1}): {e}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(BACKOFF_SCHEDULE[attempt])

        self.state.mark_failed(self.config.slug, meeting_id, "Max retries exceeded")
        return False

    @staticmethod
    def _slugify(name: str) -> str:
        slug = name.lower().strip()
        slug = re.sub(r'[^a-z0-9]+', '-', slug)
        return slug.strip('-')


# ---------------------------------------------------------------------------
# RevizeCrawler (Smyth, Carroll, Southampton, Nottoway, Amelia, etc.)
# ---------------------------------------------------------------------------

class RevizeCrawler(BaseCrawler):
    """Scrapes Revize CMS meeting pages for minutes PDFs.

    Revize sites use PHP pages that list meetings by year with links to
    Agenda / Packet / Minutes PDFs.  The crawler fetches each configured
    minutes page, finds <a> links whose text contains 'minutes' (case-
    insensitive), filters for .pdf hrefs, and queues them for download.
    """

    def discover_meetings(self) -> int:
        pages = self.config.extra.get("minutes_pages", [])
        if not pages:
            # Single page mode — use base_url + minutes_path
            path = self.config.extra.get("minutes_path", "")
            if path:
                pages = [path]
            else:
                log.warning(f"[{self.config.name}] No minutes pages configured")
                return 0

        total = 0
        for page_path in pages:
            if page_path.startswith("http"):
                url = page_path
            else:
                url = f"{self.config.base_url}{page_path}"

            total += self._scrape_page(url)
            time.sleep(1.0)

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes PDFs")
        return total

    def _scrape_page(self, url: str) -> int:
        """Scrape a single minutes listing page. Returns count of PDFs found."""
        log.info(f"[{self.config.name}] Fetching: {url}")
        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.error(f"  Failed to fetch page: {e}")
            return 0

        soup = BeautifulSoup(resp.text, "html.parser")
        count = 0

        # Find all links whose text OR href contains "minutes" (case-insensitive)
        for link in soup.find_all("a", href=True):
            link_text = link.get_text(strip=True).lower()
            href = link["href"]
            href_lower = href.split("?")[0].lower()

            # Must be a PDF
            if not href_lower.endswith(".pdf"):
                continue

            # Check if link text or href FILENAME contains "minute"
            # (Use filename only to avoid matching directory names like "Agenda & Minutes/")
            href_filename = href_lower.rsplit("/", 1)[-1].split("?")[0]
            if "minute" not in link_text and "minute" not in href_filename:
                continue

            # Resolve relative URLs
            full_url = urllib.parse.urljoin(url, href)

            # Extract date from link text or surrounding context
            date_str = self._extract_date(link, soup)
            if not date_str:
                continue

            year = int(date_str[:4])
            if year < self.start_year or year > self.end_year:
                continue

            filename = self.make_filename(self.config.body_slug, date_str, "regular")
            meeting_id = f"{self.config.slug}_rv_{date_str}"

            # Avoid duplicates from multiple links to same date
            if not self.state.add_meeting(self.config.slug, meeting_id, {
                "url": full_url,
                "filename": filename,
                "date": date_str,
                "body": self.config.body_slug,
                "meeting_type": "regular",
            }):
                pass  # add_meeting silently skips existing IDs
            count += 1

        # Also follow per-year subpage links if configured
        subpages = self.config.extra.get("follow_year_links", False)
        if subpages:
            for link in soup.find_all("a", href=True):
                link_text = link.get_text(strip=True)
                # Match year links like "2024", "2023 Minutes", etc.
                year_match = re.search(r'\b(20[12]\d)\b', link_text)
                if year_match:
                    year_num = int(year_match.group(1))
                    if year_num < self.start_year or year_num > self.end_year:
                        continue
                    sub_url = urllib.parse.urljoin(url, link["href"])
                    if sub_url != url:  # avoid infinite recursion
                        log.info(f"[{self.config.name}] Following year link: {sub_url}")
                        count += self._scrape_page(sub_url)
                        time.sleep(0.5)

        return count

    def _extract_date(self, link_tag, soup) -> Optional[str]:
        """Try to extract a date (YYYY-MM-DD) from a minutes link or its context."""
        # Strategy 1: Look at the link text itself
        text = link_tag.get_text(strip=True)
        date = self._parse_date_text(text)
        if date:
            return date

        # Strategy 2: Look at the href filename for date patterns
        href = link_tag.get("href", "")
        filename = urllib.parse.unquote(href.split("/")[-1].split("?")[0])
        date = self._parse_date_text(filename)
        if date:
            return date

        # Strategy 3: Look at surrounding text (parent element)
        parent = link_tag.parent
        if parent:
            parent_text = parent.get_text(strip=True)
            date = self._parse_date_text(parent_text)
            if date:
                return date

        # Strategy 4: Check previous sibling or grandparent
        for ancestor in [link_tag.find_previous("strong"),
                         link_tag.find_previous("b"),
                         link_tag.find_previous("h3"),
                         link_tag.find_previous("h4")]:
            if ancestor:
                date = self._parse_date_text(ancestor.get_text(strip=True))
                if date:
                    return date

        return None

    @staticmethod
    def _parse_date_text(text: str) -> Optional[str]:
        """Extract YYYY-MM-DD from various date formats found in Revize sites."""
        if not text:
            return None

        MONTH_MAP = {
            "jan": 1, "january": 1, "feb": 2, "february": 2,
            "mar": 3, "march": 3, "apr": 4, "april": 4,
            "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
            "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
            "oct": 10, "october": 10, "nov": 11, "november": 11,
            "dec": 12, "december": 12,
        }
        month_re = "|".join(MONTH_MAP.keys())

        # Pattern: Month DD, YYYY (e.g., "January 14, 2025" or "Sept 30, 2026")
        m = re.search(
            rf'({month_re})\s+(\d{{1,2}}),?\s+(\d{{4}})',
            text, re.IGNORECASE,
        )
        if m:
            mo = MONTH_MAP.get(m.group(1).lower())
            if mo:
                return f"{m.group(3)}-{mo:02d}-{int(m.group(2)):02d}"

        # Pattern: YYYY Month DD (e.g., "2026 Sept 30" or "2026 January 15")
        m = re.search(
            rf'(20[12]\d)\s+({month_re})\s+(\d{{1,2}})',
            text, re.IGNORECASE,
        )
        if m:
            mo = MONTH_MAP.get(m.group(2).lower())
            if mo:
                return f"{m.group(1)}-{mo:02d}-{int(m.group(3)):02d}"

        # Pattern: MM.DD.YYYY (e.g., "11.05.2026")
        m = re.search(r'(\d{1,2})\.(\d{1,2})\.(\d{4})', text)
        if m:
            month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= month <= 12 and 1 <= day <= 31 and 2010 <= year <= 2030:
                return f"{year}-{month:02d}-{day:02d}"

        # Pattern: MM-DD-YYYY or MM/DD/YYYY
        m = re.search(r'(\d{1,2})[-/](\d{1,2})[-/](\d{4})\b', text)
        if m:
            month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= month <= 12 and 1 <= day <= 31 and 2010 <= year <= 2030:
                return f"{year}-{month:02d}-{day:02d}"

        # Pattern: MM-DD-YY or MM/DD/YY or M-DD-YY
        m = re.search(r'(\d{1,2})[-/](\d{1,2})[-/](\d{2})\b', text)
        if m:
            month, day, yr = int(m.group(1)), int(m.group(2)), int(m.group(3))
            year = 2000 + yr if yr < 100 else yr
            if 1 <= month <= 12 and 1 <= day <= 31 and 2010 <= year <= 2030:
                return f"{year}-{month:02d}-{day:02d}"

        # Pattern: YYYY-MM-DD
        m = re.search(r'(20[12]\d)-(\d{1,2})-(\d{1,2})', text)
        if m:
            return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"

        # Pattern: MMDDYYYY (compact 8-digit, e.g., "10222026")
        m = re.search(r'\b(\d{8})\b', text)
        if m:
            digits = m.group(1)
            mo, dy, year = int(digits[:2]), int(digits[2:4]), int(digits[4:8])
            if 1 <= mo <= 12 and 1 <= dy <= 31 and 2010 <= year <= 2030:
                return f"{year}-{mo:02d}-{dy:02d}"

        # Pattern: YYMMDD (compact 6-digit, e.g., "261027")
        m = re.search(r'\b(\d{6})\b', text)
        if m:
            digits = m.group(1)
            yr, mo, dy = int(digits[:2]), int(digits[2:4]), int(digits[4:6])
            year = 2000 + yr
            if 2020 <= year <= 2030 and 1 <= mo <= 12 and 1 <= dy <= 31:
                return f"{year}-{mo:02d}-{dy:02d}"

        return None


# ---------------------------------------------------------------------------
# WordPressCrawler (Buchanan, Giles, Alleghany, Nelson, Galax, Buena Vista, Tazewell)
# ---------------------------------------------------------------------------

class WordPressCrawler(BaseCrawler):
    """Scrapes WordPress pages for meeting minutes PDFs.

    WordPress sites typically host PDFs at /wp-content/uploads/YYYY/MM/.
    The crawler fetches configured minutes page(s), finds PDF links whose
    text or href contains 'minute', and queues them for download.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/120.0.0.0 Safari/537.36",
        })

    def discover_meetings(self) -> int:
        pages = self.config.extra.get("minutes_pages", [])
        if not pages:
            path = self.config.extra.get("minutes_path", "")
            if path:
                pages = [path]
            else:
                log.warning(f"[{self.config.name}] No minutes pages configured")
                return 0

        total = 0
        for page_path in pages:
            if page_path.startswith("http"):
                url = page_path
            else:
                url = f"{self.config.base_url}{page_path}"
            total += self._scrape_page(url)
            time.sleep(1.0)

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes PDFs")
        return total

    def _scrape_page(self, url: str) -> int:
        log.info(f"[{self.config.name}] Fetching: {url}")
        html_text = None
        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            html_text = resp.text
        except requests.exceptions.RequestException as e:
            log.warning(f"  requests failed ({e}), falling back to curl")
            # Fallback to curl for sites that reject Python's TLS fingerprint
            import subprocess
            try:
                result = subprocess.run(
                    ["curl", "-sL", "--http1.1", "-H", "User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36", url],
                    capture_output=True, text=True, timeout=REQUEST_TIMEOUT,
                )
                if result.returncode == 0 and result.stdout:
                    html_text = result.stdout
                else:
                    log.error(f"  curl also failed: rc={result.returncode}")
            except Exception as e2:
                log.error(f"  curl fallback failed: {e2}")

        if not html_text:
            return 0

        soup = BeautifulSoup(html_text, "html.parser")
        count = 0

        for link in soup.find_all("a", href=True):
            href = link["href"]
            href_lower = href.split("?")[0].lower()
            link_text = link.get_text(strip=True)
            href_filename = href_lower.rsplit("/", 1)[-1]

            # Accept .pdf links or /attachment/{ID} redirect links
            is_pdf = href_lower.endswith(".pdf")
            is_attachment = "/attachment/" in href_lower
            if not is_pdf and not is_attachment:
                continue

            # Skip keyword filter when all PDFs on page are minutes
            if not self.config.extra.get("all_pdfs"):
                if ("minute" not in link_text.lower()
                        and "minute" not in href_filename
                        and not is_attachment):
                    continue

            full_url = urllib.parse.urljoin(url, href)
            date_str = RevizeCrawler._parse_date_text(
                link_text
            ) or RevizeCrawler._parse_date_text(
                urllib.parse.unquote(href_filename)
            )

            # Try parent element text
            if not date_str and link.parent:
                date_str = RevizeCrawler._parse_date_text(
                    link.parent.get_text(strip=True)
                )

            # Try extracting year from /wp-content/uploads/YYYY/MM/ path
            if date_str is None:
                wp_match = re.search(r'/wp-content/uploads/(\d{4})/(\d{1,2})/', href)
                if wp_match:
                    yr, mo = int(wp_match.group(1)), int(wp_match.group(2))
                    # Try to get day from link text (e.g., "January 7")
                    day_match = re.search(
                        r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|'
                        r'May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|'
                        r'Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{1,2})',
                        link_text, re.IGNORECASE,
                    )
                    if day_match:
                        # Extract month from the link text month name
                        month_text = link_text[:day_match.start() + len(day_match.group(0))]
                        full_text = f"{month_text}, {yr}"
                        date_str = RevizeCrawler._parse_date_text(full_text)

            if not date_str:
                continue

            year = int(date_str[:4])
            if year < self.start_year or year > self.end_year:
                continue

            filename = self.make_filename(self.config.body_slug, date_str, "regular")
            meeting_id = f"{self.config.slug}_wp_{date_str}"

            self.state.add_meeting(self.config.slug, meeting_id, {
                "url": full_url,
                "filename": filename,
                "date": date_str,
                "body": self.config.body_slug,
                "meeting_type": "regular",
            })
            count += 1

        return count

    def _download_pdf(self, url: str, filepath: Path, meeting_id: str) -> bool:
        """Download PDF, falling back to curl for TLS-fingerprint-blocked sites."""
        # Try normal requests first
        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT, stream=True)
            if resp.status_code == 404:
                self.state.mark_unavailable(self.config.slug, meeting_id)
                return False
            resp.raise_for_status()
            content = resp.content
            if self._validate_pdf(content, url):
                filepath.parent.mkdir(parents=True, exist_ok=True)
                with open(filepath, "wb") as f:
                    f.write(content)
                self.state.mark_downloaded(
                    self.config.slug, meeting_id,
                    str(filepath.relative_to(BASE_DIR)), len(content)
                )
                log.info(f"  Downloaded: {filepath.name} ({len(content):,} bytes)")
                return True
        except requests.exceptions.RequestException:
            pass  # Fall through to curl

        # Fallback: use curl for sites that reject Python's TLS fingerprint
        import subprocess
        try:
            filepath.parent.mkdir(parents=True, exist_ok=True)
            result = subprocess.run(
                ["curl", "-sL", "--fail", "--http1.1", "-o", str(filepath),
                 "-H", f"User-Agent: {self.session.headers.get('User-Agent', 'Mozilla/5.0')}",
                 url],
                capture_output=True, timeout=REQUEST_TIMEOUT,
            )
            if result.returncode == 0 and filepath.exists():
                content = filepath.read_bytes()
                if self._validate_pdf(content, url):
                    self.state.mark_downloaded(
                        self.config.slug, meeting_id,
                        str(filepath.relative_to(BASE_DIR)), len(content)
                    )
                    log.info(f"  Downloaded (curl): {filepath.name} ({len(content):,} bytes)")
                    return True
                else:
                    filepath.unlink(missing_ok=True)
        except Exception as e:
            log.warning(f"  curl fallback failed: {e}")

        # Fallback: use tls_client for aggressive TLS fingerprint blocking
        try:
            import tls_client
            tls_session = tls_client.Session(client_identifier="chrome_120")
            resp = tls_session.get(url, timeout_seconds=REQUEST_TIMEOUT)
            if resp.status_code == 404:
                self.state.mark_unavailable(self.config.slug, meeting_id)
                return False
            content = resp.content
            if self._validate_pdf(content, url):
                filepath.parent.mkdir(parents=True, exist_ok=True)
                with open(filepath, "wb") as f:
                    f.write(content)
                self.state.mark_downloaded(
                    self.config.slug, meeting_id,
                    str(filepath.relative_to(BASE_DIR)), len(content)
                )
                log.info(f"  Downloaded (tls_client): {filepath.name} ({len(content):,} bytes)")
                return True
        except ImportError:
            pass
        except Exception as e:
            log.warning(f"  tls_client fallback failed: {e}")

        self.state.mark_failed(self.config.slug, meeting_id, "Download failed")
        return False


# ---------------------------------------------------------------------------
# DiligentCrawler (Prince George, Culpeper Town — Diligent Community portal)
# ---------------------------------------------------------------------------

class DiligentCrawler(BaseCrawler):
    """Crawls Diligent Community (formerly iCompass/CivicWeb) portals.

    Uses the WCF REST API at /Services/MeetingsService.svc/ to discover
    meetings and download minutes.  Minutes are available as GUID-based
    PDF attachments embedded in agenda HTML, or as rendered PDF documents.
    """

    # Document type codes for minutes
    MINUTES_DOC_TYPES = {10, 53}  # Published Minutes Open PDF, Adopted Open Minutes PDF

    def discover_meetings(self) -> int:
        base = self.config.base_url.rstrip("/")
        total = 0

        # Step 1: Discover meeting types
        meeting_types = self._get_meeting_types(base)
        if not meeting_types:
            log.warning(f"[{self.config.name}] No meeting types found")
            return 0

        for type_id, type_name in meeting_types.items():
            meeting_ids = self._get_meeting_ids(base, type_id)
            log.info(f"[{self.config.name}] {type_name}: {len(meeting_ids)} meetings")

            for mid in meeting_ids:
                count = self._process_meeting(base, mid, type_name)
                total += count
                time.sleep(0.3)

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes documents")
        return total

    def _get_meeting_types(self, base: str) -> dict:
        """Parse MeetingTypeList.aspx for meeting type IDs and names."""
        url = f"{base}/Portal/MeetingTypeList.aspx"
        log.info(f"[{self.config.name}] Fetching meeting types: {url}")

        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.error(f"  Failed to fetch meeting types: {e}")
            return {}

        types = {}
        soup = BeautifulSoup(resp.text, "html.parser")

        for link in soup.find_all("a", href=True):
            href = link["href"]
            m = re.search(r'MeetingInformation\.aspx\?Id=(\d+)', href)
            if m:
                type_id = int(m.group(1))
                name = link.get_text(strip=True)
                if name:
                    types[type_id] = name

        # Filter for relevant bodies if configured
        body_keywords = self.config.extra.get("body_keywords")
        if body_keywords:
            filtered = {}
            for tid, name in types.items():
                name_lower = name.lower()
                if any(kw.lower() in name_lower for kw in body_keywords):
                    filtered[tid] = name
            if filtered:
                types = filtered

        log.info(f"[{self.config.name}] Found {len(types)} meeting types")
        return types

    def _get_meeting_ids(self, base: str, type_id: int) -> list:
        """Extract meeting IDs from MeetingInformation page."""
        url = f"{base}/Portal/MeetingInformation.aspx?Id={type_id}"
        try:
            resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            log.error(f"  Failed to fetch meeting info: {e}")
            return []

        # Extract MeetingButton{id} patterns
        ids = []
        for m in re.finditer(r'MeetingButton(\d+)', resp.text):
            ids.append(int(m.group(1)))

        return sorted(set(ids))

    def _process_meeting(self, base: str, meeting_id: int, type_name: str) -> int:
        """Fetch documents for a meeting and queue minutes for download."""
        url = f"{base}/Services/MeetingsService.svc/meetings/{meeting_id}/meetingDocuments"
        try:
            resp = self.session.get(
                url, timeout=REQUEST_TIMEOUT,
                headers={"Accept": "application/json"},
            )
            resp.raise_for_status()
            data = resp.json()
        except (requests.exceptions.RequestException, ValueError) as e:
            log.warning(f"  Failed to get docs for meeting {meeting_id}: {e}")
            return 0

        count = 0
        date_str = None

        # Extract date from MeetingDateFormatted
        date_formatted = data.get("MeetingDateFormatted", "")
        if date_formatted:
            date_str = RevizeCrawler._parse_date_text(date_formatted)

        documents = data.get("Documents", [])

        # Strategy: search ALL public documents' HTML for minutes PDF attachments
        # Minutes are typically embedded as GUID-based PDF links in agenda HTML
        for doc in documents:
            doc_id = doc.get("Id")
            is_public = doc.get("IsPublic", False)
            if not is_public:
                continue

            html = doc.get("Html", "")
            pdf_urls = self._extract_pdf_urls(base, html)

            for pdf_url, pdf_name in pdf_urls:
                if "minute" not in pdf_name.lower():
                    continue

                # Extract date from the PDF filename
                pdf_date = RevizeCrawler._parse_date_text(pdf_name)
                if not pdf_date and date_str:
                    pdf_date = date_str
                if not pdf_date:
                    continue

                year = int(pdf_date[:4])
                if year < self.start_year or year > self.end_year:
                    continue

                body_slug = CivicEngageCrawler._slugify(type_name) if type_name else self.config.body_slug
                filename = self.make_filename(body_slug, pdf_date, "regular")
                # Use GUID from URL as unique key
                guid = pdf_url.rsplit("/", 1)[-1][:36] if "/" in pdf_url else str(doc_id)
                mid = f"{self.config.slug}_dil_{guid}"

                self.state.add_meeting(self.config.slug, mid, {
                    "url": pdf_url,
                    "filename": filename,
                    "date": pdf_date,
                    "body": type_name,
                    "meeting_type": "regular",
                    "diligent_meeting_id": meeting_id,
                    "diligent_doc_id": doc_id,
                })
                count += 1

        # Fallback: check for public Type=2 (Minutes) documents with known PDF types
        if count == 0:
            for doc in documents:
                doc_type = doc.get("DocumentType", 0)
                doc_id = doc.get("Id")
                is_public = doc.get("IsPublic", False)
                doc_kind = doc.get("Type", 0)

                if not is_public or doc_kind != 2:
                    continue
                if doc_type not in self.MINUTES_DOC_TYPES:
                    continue
                if not date_str:
                    continue

                year = int(date_str[:4])
                if year < self.start_year or year > self.end_year:
                    continue

                pdf_url = f"{base}/document/{doc_id}?printPdf=true"
                body_slug = CivicEngageCrawler._slugify(type_name) if type_name else self.config.body_slug
                filename = self.make_filename(body_slug, date_str, "regular")
                mid = f"{self.config.slug}_dil_{meeting_id}_{doc_id}"

                self.state.add_meeting(self.config.slug, mid, {
                    "url": pdf_url,
                    "filename": filename,
                    "date": date_str,
                    "body": type_name,
                    "meeting_type": "regular",
                    "diligent_meeting_id": meeting_id,
                    "diligent_doc_id": doc_id,
                })
                count += 1

        return count

    def _extract_pdf_urls(self, base: str, html: str) -> list:
        """Extract PDF attachment URLs from document HTML."""
        if not html:
            return []

        results = []
        # Match /document/{guid} links
        for m in re.finditer(
            r'href=["\']?(/document/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})["\']?[^>]*>([^<]*)',
            html, re.IGNORECASE,
        ):
            path = m.group(1)
            name = m.group(2).strip()
            results.append((f"{base}{path}", name))

        return results


# ---------------------------------------------------------------------------
# CivicWebCrawler (Newport News, Winchester, Lancaster, Lexington, Williamsburg)
# ---------------------------------------------------------------------------

class CivicWebCrawler(BaseCrawler):
    """Crawls CivicWeb (iCompass/Diligent) portals via their JSON API.

    API endpoints:
      GET /Services/MeetingsService.svc/meetings?from=YYYY-MM-DD&to=YYYY-MM-DD
      GET /Services/MeetingsService.svc/meetings/{id}/meetingDocuments

    Minutes documents have DocumentType in (10, 12, 53) and are downloaded
    via /document/{docId}/?printPdf=true for HTML-rendered minutes.
    """

    # Document types that represent minutes
    MINUTES_DOC_TYPES = {9, 10, 12, 53}

    @staticmethod
    def _meeting_name_slug(name: str) -> str:
        """Turn meeting name into a short slug for filenames.

        'City Council Regular Meeting - Nov 24, 2026 - ...' -> 'regular'
        'City Council Work Session - ...' -> 'work-session'
        'Planning Commission - ...' -> 'planning-commission'
        """
        import re as _re
        # Strip date/location suffix after " - "
        short = name.split(" - ")[0].strip()
        # Remove common prefixes (city name, board name)
        for prefix in ("City Council", "Board of Supervisors", "Town Council"):
            if short.startswith(prefix):
                short = short[len(prefix):].strip()
        if not short:
            short = "regular"
        # Slugify
        slug = _re.sub(r"[^a-z0-9]+", "-", short.lower()).strip("-")
        return slug or "regular"

    def discover_meetings(self) -> int:
        subdomain = self.config.extra["subdomain"]
        base = f"https://{subdomain}.civicweb.net"
        total = 0

        # Fetch all meetings in date range
        from_date = f"{self.start_year}-01-01"
        to_date = f"{self.end_year}-12-31"
        meetings_url = (
            f"{base}/Services/MeetingsService.svc/meetings"
            f"?from={from_date}&to={to_date}"
        )

        log.info(f"[{self.config.name}] Fetching meetings: {from_date} to {to_date}")
        try:
            resp = self.session.get(meetings_url, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            meetings = resp.json()
        except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
            log.error(f"  Failed to fetch meetings list: {e}")
            return 0

        if not isinstance(meetings, list):
            log.warning(f"[{self.config.name}] Unexpected meetings response")
            return 0

        log.info(f"[{self.config.name}] Found {len(meetings)} meetings")

        for meeting in meetings:
            if not meeting.get("Published"):
                continue

            meeting_id_num = meeting.get("Id")
            meeting_name = meeting.get("Name", "")
            meeting_date = meeting.get("MeetingDate", "")

            if not meeting_id_num or not meeting_date:
                continue

            # Parse date (format: YYYY-MM-DD)
            date_str = meeting_date[:10]

            # Get documents for this meeting
            docs_url = (
                f"{base}/Services/MeetingsService.svc"
                f"/meetings/{meeting_id_num}/meetingDocuments"
            )
            try:
                resp = self.session.get(docs_url, timeout=REQUEST_TIMEOUT)
                resp.raise_for_status()
                docs = resp.json()
            except (requests.exceptions.RequestException, json.JSONDecodeError):
                time.sleep(0.3)
                continue

            if not isinstance(docs, list):
                time.sleep(0.3)
                continue

            for doc in docs:
                doc_type = doc.get("DocumentType") or doc.get("Type")
                if doc_type not in self.MINUTES_DOC_TYPES:
                    continue
                # Note: IsPublic is often False for minutes even when
                # the document is publicly accessible via /document/{id}/
                doc_id = doc.get("Id")
                if not doc_id:
                    continue

                download_url = f"{base}/document/{doc_id}/?printPdf=true"
                # Create a short meeting-type slug from the meeting name
                # e.g. "City Council Work Session" -> "work-session"
                # e.g. "Planning Commission" -> "planning-commission"
                meeting_type_slug = self._meeting_name_slug(meeting_name)
                filename = (
                    f"{self.config.body_slug}_minutes_{date_str}"
                    f"_{meeting_type_slug}_{doc_id}.pdf"
                )
                mid = f"{self.config.slug}_cw_{doc_id}"

                self.state.add_meeting(self.config.slug, mid, {
                    "url": download_url,
                    "filename": filename,
                    "date": date_str,
                    "body": meeting_name,
                    "meeting_type": meeting_type_slug,
                    "civicweb_doc_id": doc_id,
                    "civicweb_meeting_id": meeting_id_num,
                })
                total += 1

            time.sleep(0.3)

        self.state.update_stats(self.config.slug)
        self.state.save()
        log.info(f"[{self.config.name}] Discovered {total} minutes documents")
        return total


# ---------------------------------------------------------------------------
# Crawler Factory
# ---------------------------------------------------------------------------

CRAWLER_MAP = {
    "granicus": GranicusCrawler,
    "legistar": LegistarCrawler,
    "direct_pdf": DirectPDFCrawler,
    "civicclerk": CivicClerkCrawler,
    "granicus_standard": GranicusStandardCrawler,
    "civicengage": CivicEngageCrawler,
    "civicengage_archive": CivicEngageArchiveCrawler,
    "diligent": DiligentCrawler,
    "laserfiche_weblink": LaserficheWeblinkCrawler,
    "laserfiche_cloud": LaserficheCloudCrawler,
    "laserfiche_portal": LaserfichePortalCrawler,
    "boarddocs": BoardDocsCrawler,
    "revize": RevizeCrawler,
    "wordpress": WordPressCrawler,
    "civicweb": CivicWebCrawler,
}


def get_crawler(config: MunicipalityConfig, state: CrawlState,
                dry_run: bool = False, start_year: Optional[int] = None,
                request_logger=None, max_tier: int = 2) -> BaseCrawler:
    cls = CRAWLER_MAP.get(config.platform)
    if not cls:
        raise ValueError(f"Unknown platform: {config.platform}")
    return cls(config, state, dry_run=dry_run, start_year=start_year,
               request_logger=request_logger, max_tier=max_tier)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def print_summary(state: CrawlState, slugs: list[str]):
    """Print summary of crawl results."""
    print("\n" + "=" * 60)
    print("CRAWL SUMMARY")
    print("=" * 60)
    for slug in slugs:
        stats = state.data.get(slug, {}).get("stats", {})
        meetings = state.data.get(slug, {}).get("meetings", {})
        name = MUNICIPALITIES.get(slug, MunicipalityConfig(slug=slug, name=slug, platform="", base_url="", body_slug="")).name
        print(f"\n{name} ({slug}):")
        print(f"  Discovered: {stats.get('total_discovered', len(meetings))}")
        print(f"  Downloaded: {stats.get('downloaded', 0)}")
        print(f"  Failed:     {stats.get('failed', 0)}")
        print(f"  Unavailable:{stats.get('unavailable', 0)}")
        print(f"  Pending:    {stats.get('pending', 0)}")

        # Show downloaded files by year
        downloaded = [m for m in meetings.values() if m.get("status") == "downloaded"]
        if downloaded:
            years = {}
            for m in downloaded:
                y = m.get("date", "????")[:4]
                years[y] = years.get(y, 0) + 1
            year_summary = ", ".join(f"{y}: {c}" for y, c in sorted(years.items()))
            print(f"  By year:    {year_summary}")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="Crawl Virginia municipal websites for meeting minutes PDFs"
    )
    parser.add_argument(
        "--municipality", "-m",
        action="append",
        help="Crawl only this municipality (repeatable, default: all)",
    )
    parser.add_argument(
        "--discover-only",
        action="store_true",
        help="Only discover meetings, don't download PDFs",
    )
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Only download previously discovered meetings",
    )
    parser.add_argument(
        "--start-year",
        type=int,
        help=f"Override start year (default: {DEFAULT_START_YEAR})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without downloading",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable debug logging",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Clear state for selected municipalities before crawling",
    )
    parser.add_argument(
        "--max-tier",
        type=int,
        default=2,
        choices=[1, 2, 3, 4],
        help="Maximum HTTP access tier (1=requests, 2=+tls_client, "
             "3=+Playwright, 4=+CAPTCHA). Default: 2",
    )
    parser.add_argument(
        "--no-request-log",
        action="store_true",
        help="Disable JSONL request logging",
    )

    args = parser.parse_args()

    if args.verbose:
        log.setLevel(logging.DEBUG)

    if args.discover_only and args.download_only:
        parser.error("Cannot use --discover-only and --download-only together")

    # Determine which municipalities to process
    if args.municipality:
        for m in args.municipality:
            if m not in MUNICIPALITIES:
                parser.error(f"Unknown municipality: {m}. "
                             f"Available: {', '.join(sorted(MUNICIPALITIES.keys()))}")
        slugs = args.municipality
    else:
        slugs = list(MUNICIPALITIES.keys())

    state = CrawlState()

    # Set up request logging
    request_logger = None
    if not args.no_request_log:
        job_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        request_logger = RequestLogger(
            base_dir=BASE_DIR, job_id=job_id,
        )

    if args.reset:
        for slug in slugs:
            if slug in state.data:
                log.info(f"Resetting state for: {slug}")
                state.data[slug] = {"meetings": {}, "stats": {}}
        state.save()

    try:
        for slug in slugs:
            config = MUNICIPALITIES[slug]
            log.info(f"\n{'=' * 40}")
            log.info(f"Processing: {config.name}")
            log.info(f"{'=' * 40}")

            if request_logger:
                request_logger.set_municipality(slug)

            # Ensure pdf directory exists
            pdf_dir = BASE_DIR / config.slug / "pdfs" / "meeting-minutes"
            pdf_dir.mkdir(parents=True, exist_ok=True)

            try:
                crawler = get_crawler(
                    config, state, dry_run=args.dry_run,
                    start_year=args.start_year,
                    request_logger=request_logger,
                    max_tier=args.max_tier,
                )

                if not args.download_only:
                    discovered = crawler.discover_meetings()
                    log.info(f"[{config.name}] Discovery complete: {discovered} meetings found")

                if not args.discover_only:
                    success, failed = crawler.download_all()
                    log.info(f"[{config.name}] Downloads complete: {success} succeeded, {failed} failed")

            except Exception as e:
                log.error(f"[{config.name}] Error: {e}", exc_info=True)
                continue
    finally:
        if request_logger:
            request_logger.close()

    print_summary(state, slugs)


if __name__ == "__main__":
    main()
