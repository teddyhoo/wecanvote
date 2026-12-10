"""Curl-based download transport for real OS-level TLS fingerprinting.

Two transports:
  - curl_download()      — shell ``curl`` subprocess (always available on macOS/Linux)
  - curl_cffi_download() — in-process via ``curl_cffi`` with Chrome impersonation

Both degrade gracefully if the binary or library is not installed.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

# Check availability at import time
CURL_AVAILABLE: bool = shutil.which("curl") is not None

try:
    import curl_cffi  # noqa: F401
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False

_BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


def curl_download(
    url: str,
    local_path: Path,
    *,
    timeout: int = 120,
    user_agent: str = "",
    cookie_string: str = "",
    referer: str = "",
    max_size: int = 50 * 1024 * 1024,
) -> Optional[int]:
    """Download a file using shell ``curl``.

    Uses real OS TLS stack — not Python's ssl module — which produces
    a genuine TLS fingerprint that passes JA3/JA4 checks.

    Args:
        url: URL to download.
        local_path: Where to write the file.
        timeout: Max seconds for the whole transfer.
        user_agent: User-Agent header (defaults to Chrome UA).
        cookie_string: Cookie header value ("name1=val1; name2=val2").
        referer: Referer header value.
        max_size: Maximum download size in bytes.

    Returns:
        File size in bytes on success, None on failure.
    """
    if not CURL_AVAILABLE:
        log.debug("curl not available on this system")
        return None

    local_path = Path(local_path)
    local_path.parent.mkdir(parents=True, exist_ok=True)

    ua = user_agent or _BROWSER_UA
    cmd = [
        "curl",
        "--silent",
        "--fail",
        "--location",
        "--output", str(local_path),
        "--compressed",
        "--tlsv1.2",
        "--http2",
        "--max-time", str(timeout),
        "--max-filesize", str(max_size),
        "--user-agent", ua,
        "--header", "Accept: application/pdf,application/octet-stream,*/*",
    ]

    if cookie_string:
        cmd.extend(["--cookie", cookie_string])
    if referer:
        cmd.extend(["--referer", referer])

    cmd.append(url)

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            timeout=timeout + 10,  # extra grace period
        )
        if result.returncode != 0:
            log.debug("curl exit %d for %s: %s",
                      result.returncode, url,
                      result.stderr.decode("utf-8", errors="replace")[:200])
            local_path.unlink(missing_ok=True)
            return None

        if not local_path.exists():
            return None

        size = local_path.stat().st_size
        return size if size > 0 else None

    except subprocess.TimeoutExpired:
        log.debug("curl timeout for %s", url)
        local_path.unlink(missing_ok=True)
        return None
    except Exception as exc:
        log.debug("curl error for %s: %s", url, exc)
        local_path.unlink(missing_ok=True)
        return None


def curl_cffi_download(
    url: str,
    local_path: Path,
    *,
    timeout: int = 120,
    cookies: Optional[dict[str, str]] = None,
    impersonate: str = "chrome120",
    referer: str = "",
    max_size: int = 50 * 1024 * 1024,
) -> Optional[int]:
    """Download a file using ``curl_cffi`` with Chrome TLS impersonation.

    Args:
        url: URL to download.
        local_path: Where to write the file.
        timeout: Request timeout in seconds.
        cookies: Cookie dict to send.
        impersonate: Browser to impersonate (default: chrome120).
        referer: Referer header value.
        max_size: Maximum download size in bytes.

    Returns:
        File size in bytes on success, None on failure.
    """
    if not CURL_CFFI_AVAILABLE:
        log.debug("curl_cffi not available")
        return None

    from curl_cffi import requests as cffi_requests

    local_path = Path(local_path)
    local_path.parent.mkdir(parents=True, exist_ok=True)

    headers = {
        "Accept": "application/pdf,application/octet-stream,*/*",
    }
    if referer:
        headers["Referer"] = referer

    try:
        resp = cffi_requests.get(
            url,
            headers=headers,
            cookies=cookies or {},
            impersonate=impersonate,
            timeout=timeout,
            allow_redirects=True,
        )
        if resp.status_code >= 400:
            log.debug("curl_cffi status %d for %s", resp.status_code, url)
            return None

        content = resp.content
        if len(content) > max_size:
            log.debug("curl_cffi response too large (%d) for %s", len(content), url)
            return None

        with open(local_path, "wb") as f:
            f.write(content)

        return len(content)

    except Exception as exc:
        log.debug("curl_cffi error for %s: %s", url, exc)
        local_path.unlink(missing_ok=True)
        return None
