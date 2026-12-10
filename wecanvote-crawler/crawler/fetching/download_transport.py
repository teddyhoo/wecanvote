"""Tiered download orchestrator.

Walks the method hierarchy per-download, respects the site strategy
registry, propagates cookies from navigation, and validates PDFs at
every level.

Method hierarchy:
  Level 0: direct       — urllib with browser UA + Referer
  Level 1: requests     — requests.Session with all navigation cookies
  Level 1.5: curl       — shell curl with real OS TLS + cookie string
  Level 2: tls_client   — in-process Chrome TLS fingerprint impersonation
  Level 3: playwright   — full headless browser with persistent context
  Level 4: stealth      — Playwright + anti-detection patches
  Level 5: platform_api — (placeholder for Legistar/Municode API)
"""
from __future__ import annotations

import logging
import os
import random
import ssl
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from .curl_transport import CURL_AVAILABLE, CURL_CFFI_AVAILABLE, curl_cffi_download, curl_download
from .site_strategies import METHODS_ORDERED, SiteStrategyRegistry

if TYPE_CHECKING:
    from .http_client import TieredHttpClient

log = logging.getLogger(__name__)

# PDF magic bytes
_PDF_MAGIC = b"%PDF-"

# Permissive SSL context for .gov sites with cert issues
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE

_BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

MAX_DOWNLOAD_SIZE = 50 * 1024 * 1024


@dataclass
class DownloadResult:
    """Result of a tiered download attempt."""

    success: bool = False
    file_size: int = 0
    method: str = ""
    attempts: int = 0
    error: str = ""


def tiered_download(
    url: str,
    local_path: Path,
    *,
    http_client: Optional[TieredHttpClient] = None,
    strategy_registry: Optional[SiteStrategyRegistry] = None,
    timeout: int = 120,
    min_size: int = 1024,
    max_size: int = MAX_DOWNLOAD_SIZE,
    max_level: int = 5,
    validate_pdf: bool = True,
) -> DownloadResult:
    """Download a file, walking the method hierarchy until one succeeds.

    For each method in the strategy registry's recommended order:
      1. Attempt download via that method
      2. Validate file size and (optionally) PDF magic bytes
      3. On success: record in registry, return
      4. On failure: record failure, delete partial file, try next

    Args:
        url: URL to download.
        local_path: Where to save the file.
        http_client: TieredHttpClient instance (provides cookies + sessions).
        strategy_registry: Per-domain strategy registry.
        timeout: Per-attempt timeout in seconds.
        min_size: Minimum acceptable file size.
        max_size: Maximum acceptable file size.
        max_level: Highest method level to attempt (0-6).
        validate_pdf: If True, check for %PDF- magic bytes.

    Returns:
        DownloadResult with success status, file size, and method used.
    """
    local_path = Path(local_path)
    domain = _extract_domain(url)
    referer = _build_referer(url)
    result = DownloadResult()

    # Determine methods to try
    if strategy_registry is not None:
        methods = strategy_registry.get_methods_to_try(domain, max_level=max_level)
    else:
        methods = [m for m in METHODS_ORDERED if _method_level(m) <= max_level]

    # Extract cookies once from http_client
    cookie_string, cookie_dict = _extract_cookies(http_client, url)

    for method in methods:
        result.attempts += 1
        log.debug("Trying %s for %s (attempt %d)", method, url, result.attempts)

        try:
            size = _attempt_method(
                method, url, local_path,
                http_client=http_client,
                timeout=timeout,
                max_size=max_size,
                cookie_string=cookie_string,
                cookie_dict=cookie_dict,
                referer=referer,
            )
        except Exception as exc:
            log.debug("Method %s failed for %s: %s", method, url, exc)
            local_path.unlink(missing_ok=True)
            if strategy_registry is not None:
                strategy_registry.record_failure(domain, method)
            continue

        # Validate the downloaded file
        if size is None or size < min_size:
            log.debug("Method %s: too small (%s bytes) for %s",
                      method, size, url)
            local_path.unlink(missing_ok=True)
            if strategy_registry is not None:
                strategy_registry.record_failure(domain, method)
            continue

        if size > max_size:
            log.debug("Method %s: too large (%d bytes) for %s",
                      method, size, url)
            local_path.unlink(missing_ok=True)
            if strategy_registry is not None:
                strategy_registry.record_failure(domain, method)
            continue

        if validate_pdf and not _validate_pdf(local_path):
            log.debug("Method %s: not a valid PDF for %s", method, url)
            local_path.unlink(missing_ok=True)
            if strategy_registry is not None:
                strategy_registry.record_failure(domain, method)
            continue

        # Success
        result.success = True
        result.file_size = size
        result.method = method
        if strategy_registry is not None:
            strategy_registry.record_success(domain, method)
        log.debug("Download succeeded via %s for %s (%d bytes)",
                  method, url, size)
        return result

    # All methods exhausted
    result.error = f"All {result.attempts} methods failed for {url}"
    log.debug(result.error)
    return result


# ── Per-method implementations ───────────────────────────────────────────


def _attempt_method(
    method: str,
    url: str,
    local_path: Path,
    *,
    http_client,
    timeout: int,
    max_size: int,
    cookie_string: str,
    cookie_dict: dict[str, str],
    referer: str,
) -> Optional[int]:
    """Dispatch to the appropriate download implementation."""
    if method == "direct":
        return _download_direct(url, local_path, timeout=timeout,
                                max_size=max_size, referer=referer)
    elif method == "requests":
        return _download_requests(url, local_path, http_client=http_client,
                                  timeout=timeout, max_size=max_size,
                                  referer=referer)
    elif method == "curl":
        return _download_curl(url, local_path, timeout=timeout,
                              max_size=max_size, cookie_string=cookie_string,
                              cookie_dict=cookie_dict, referer=referer)
    elif method == "tls_client":
        return _download_tls_client(url, local_path, http_client=http_client,
                                    timeout=timeout, max_size=max_size,
                                    cookie_dict=cookie_dict, referer=referer)
    elif method == "playwright":
        return _download_playwright(url, local_path, http_client=http_client,
                                    timeout=timeout, max_size=max_size)
    elif method == "stealth":
        return _download_playwright_stealth(url, local_path,
                                            timeout=timeout, max_size=max_size,
                                            cookie_dict=cookie_dict,
                                            http_client=http_client)
    elif method == "platform_api":
        log.debug("platform_api method not yet implemented")
        return None
    else:
        log.debug("Unknown method: %s", method)
        return None


def _download_direct(
    url: str, local_path: Path, *, timeout: int, max_size: int, referer: str,
) -> Optional[int]:
    """Level 0: urllib with browser UA + Referer + Accept headers."""
    headers = {
        "User-Agent": _BROWSER_UA,
        "Referer": referer,
        "Accept": "application/pdf,application/octet-stream,*/*",
    }
    req = urllib.request.Request(url, headers=headers)
    socket_timeout = min(30, timeout)
    resp = urllib.request.urlopen(req, timeout=socket_timeout, context=_SSL_CTX)

    local_path.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    deadline = time.monotonic() + timeout
    with open(local_path, "wb") as f:
        while True:
            if time.monotonic() > deadline:
                break
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > max_size:
                break
            f.write(chunk)

    return total if total > 0 else None


def _download_requests(
    url: str, local_path: Path, *, http_client, timeout: int,
    max_size: int, referer: str,
) -> Optional[int]:
    """Level 1: requests.Session with all navigation cookies."""
    if http_client is None:
        return None
    session = http_client._session
    headers = {
        "Referer": referer,
        "Accept": "application/pdf,application/octet-stream,*/*",
    }
    resp = session.get(url, timeout=timeout, stream=True, headers=headers)
    resp.raise_for_status()

    local_path.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with open(local_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=65536):
            total += len(chunk)
            if total > max_size:
                break
            f.write(chunk)

    return total if total > 0 else None


def _download_curl(
    url: str, local_path: Path, *, timeout: int, max_size: int,
    cookie_string: str, cookie_dict: dict[str, str], referer: str,
) -> Optional[int]:
    """Level 1.5: shell curl or curl_cffi with OS-level TLS."""
    # Try shell curl first (best TLS fingerprint)
    if CURL_AVAILABLE:
        size = curl_download(
            url, local_path,
            timeout=timeout,
            cookie_string=cookie_string,
            referer=referer,
            max_size=max_size,
        )
        if size is not None:
            return size

    # Fall back to curl_cffi
    if CURL_CFFI_AVAILABLE:
        size = curl_cffi_download(
            url, local_path,
            timeout=timeout,
            cookies=cookie_dict,
            referer=referer,
            max_size=max_size,
        )
        if size is not None:
            return size

    return None


def _download_tls_client(
    url: str, local_path: Path, *, http_client, timeout: int,
    max_size: int, cookie_dict: dict[str, str], referer: str,
) -> Optional[int]:
    """Level 2: tls_client with Chrome TLS fingerprint impersonation."""
    if http_client is None:
        return None

    try:
        import tls_client
    except ImportError:
        return None

    if http_client._tls_session is None:
        http_client._tls_session = tls_client.Session(client_identifier="chrome_120")

    tls_session = http_client._tls_session

    # Inject cookies from navigation
    for name, value in cookie_dict.items():
        domain = _extract_domain(url)
        tls_session.cookies.set(name, value, domain=domain)

    # Also carry over cookies from requests.Session
    for cookie in http_client._session.cookies:
        tls_session.cookies.set(cookie.name, cookie.value, domain=cookie.domain)

    headers = {
        "Referer": referer,
        "Accept": "application/pdf,application/octet-stream,*/*",
    }
    resp = tls_session.get(url, headers=headers, timeout_seconds=timeout)
    if resp.status_code >= 400:
        return None

    content = resp.content
    if len(content) > max_size:
        return None

    local_path.parent.mkdir(parents=True, exist_ok=True)
    with open(local_path, "wb") as f:
        f.write(content)

    return len(content)


def _download_playwright(
    url: str, local_path: Path, *, http_client, timeout: int, max_size: int,
) -> Optional[int]:
    """Level 3: Playwright with persistent context and session cookies."""
    if http_client is None:
        return None

    from playwright.sync_api import sync_playwright

    if http_client._browser is None:
        http_client._playwright = sync_playwright().start()
        http_client._browser = http_client._playwright.chromium.launch(headless=True)

    domain = _extract_domain(url)

    # Get or create persistent context
    context = http_client._pw_contexts.get(domain)
    if context is None:
        context = http_client._browser.new_context(
            user_agent=http_client._ua,
            accept_downloads=True,
        )
        # Inject cookies from requests.Session
        pw_cookies = _build_playwright_cookies(http_client, url)
        if pw_cookies:
            context.add_cookies(pw_cookies)
        http_client._pw_contexts[domain] = context

    page = context.new_page()

    try:
        resp = None
        download = None
        try:
            resp = page.goto(url, wait_until="load", timeout=timeout * 1000)
        except Exception as goto_exc:
            # "Download is starting" means the server sent Content-Disposition
            # and Playwright fired a download event instead of a page load.
            if "download" not in str(goto_exc).lower():
                raise  # genuine navigation error
            # Wait for the download event that triggered the exception
            try:
                download = page.wait_for_event("download", timeout=10000)
            except Exception:
                log.debug("Playwright: download event not received for %s", url)
                return None

        # If we didn't get a download from the exception path, check if the
        # page response itself triggers a download (some servers do inline)
        if download is None and resp is not None:
            # Normal page load — read response body (inline PDF or error page)
            body = resp.body()
            if len(body) > max_size:
                return None
            local_path.parent.mkdir(parents=True, exist_ok=True)
            with open(local_path, "wb") as f:
                f.write(body)
            http_client._harvest_pw_cookies(context, domain)
            return len(body)

        if download is None:
            return None

        # Save the captured download
        local_path.parent.mkdir(parents=True, exist_ok=True)
        download.save_as(str(local_path))
        http_client._harvest_pw_cookies(context, domain)
        if local_path.exists():
            size = local_path.stat().st_size
            return size if 0 < size <= max_size else None
        return None
    except Exception as exc:
        log.debug("Playwright download failed for %s: %s", url, exc)
        return None
    finally:
        page.close()


def _download_playwright_stealth(
    url: str, local_path: Path, *, timeout: int, max_size: int,
    cookie_dict: dict[str, str],
    http_client=None,
) -> Optional[int]:
    """Level 4: Playwright with anti-detection patches.

    Reuses the existing Playwright browser from http_client (if available)
    but creates a fresh context with stealth flags and a randomized viewport.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None

    # Reuse existing Playwright instance or start a new one
    own_pw = False
    browser = None
    if http_client is not None and http_client._browser is not None:
        browser = http_client._browser
    else:
        # No existing browser — need to launch one
        try:
            if http_client is not None and http_client._playwright is None:
                http_client._playwright = sync_playwright().start()
                http_client._browser = http_client._playwright.chromium.launch(
                    headless=True,
                    args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
                )
                browser = http_client._browser
            else:
                # Standalone — no http_client at all
                pw = sync_playwright().start()
                own_pw = True
                browser = pw.chromium.launch(
                    headless=True,
                    args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
                )
        except Exception as exc:
            log.debug("Stealth: could not launch browser: %s", exc)
            return None

    if browser is None:
        return None

    # Random viewport for fingerprint diversity
    width = random.randint(1280, 1920)
    height = random.randint(800, 1080)

    context = browser.new_context(
        user_agent=_BROWSER_UA,
        viewport={"width": width, "height": height},
        accept_downloads=True,
    )

    # Inject anti-detection scripts
    context.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {get: () => false});
        Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
        window.chrome = {runtime: {}};
    """)

    # Inject cookies
    domain = _extract_domain(url)
    pw_cookies = []
    for name, value in cookie_dict.items():
        pw_cookies.append({
            "name": name,
            "value": value,
            "domain": domain,
            "path": "/",
        })
    if pw_cookies:
        context.add_cookies(pw_cookies)

    page = context.new_page()

    try:
        resp = None
        download = None
        try:
            resp = page.goto(url, wait_until="load", timeout=timeout * 1000)
        except Exception as goto_exc:
            if "download" not in str(goto_exc).lower():
                raise
            # Wait for the download event that triggered the exception
            try:
                download = page.wait_for_event("download", timeout=10000)
            except Exception:
                log.debug("Stealth: download event not received for %s", url)
                return None

        # Normal page load — read response body
        if download is None and resp is not None:
            body = resp.body()
            if len(body) > max_size:
                return None
            local_path.parent.mkdir(parents=True, exist_ok=True)
            with open(local_path, "wb") as f:
                f.write(body)
            return len(body)

        if download is None:
            return None

        # Save the captured download
        local_path.parent.mkdir(parents=True, exist_ok=True)
        download.save_as(str(local_path))
        if local_path.exists():
            size = local_path.stat().st_size
            return size if 0 < size <= max_size else None
        return None
    except Exception as exc:
        log.debug("Stealth Playwright failed for %s: %s", url, exc)
        return None
    finally:
        page.close()
        try:
            context.close()
        except Exception:
            pass
        # Only close browser/pw if we started them ourselves
        if own_pw:
            try:
                browser.close()
            except Exception:
                pass
            try:
                pw.stop()
            except Exception:
                pass


# ── Helpers ──────────────────────────────────────────────────────────────


def _extract_cookies(
    http_client: Optional[TieredHttpClient], url: str,
) -> tuple[str, dict[str, str]]:
    """Extract cookies from http_client for the given URL.

    Returns:
        (cookie_string, cookie_dict) — string for curl, dict for others.
    """
    if http_client is None:
        return ("", {})
    cookie_dict = http_client.export_cookies(url)
    cookie_string = "; ".join(f"{k}={v}" for k, v in cookie_dict.items())
    return (cookie_string, cookie_dict)


def _build_playwright_cookies(
    http_client: Optional[TieredHttpClient], url: str,
) -> list[dict]:
    """Build Playwright-format cookie list from http_client."""
    if http_client is None:
        return []
    domain = urllib.parse.urlparse(url).hostname or ""
    cookies = []
    for cookie in http_client._session.cookies:
        cookies.append({
            "name": cookie.name,
            "value": cookie.value,
            "domain": cookie.domain or domain,
            "path": cookie.path or "/",
        })
    return cookies


def _validate_pdf(path: Path) -> bool:
    """Check that *path* starts with the %PDF- magic bytes."""
    try:
        with open(path, "rb") as f:
            header = f.read(5)
        return header == _PDF_MAGIC
    except Exception:
        return False


def _extract_domain(url: str) -> str:
    """Extract normalized hostname from URL."""
    return (urllib.parse.urlparse(url).hostname or "").lower()


def _build_referer(url: str) -> str:
    """Build Referer header from URL origin."""
    parsed = urllib.parse.urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}/"


def _method_level(method: str) -> int:
    """Return the numeric level for a method name."""
    from .site_strategies import METHOD_LEVELS
    return METHOD_LEVELS.get(method, 999)
