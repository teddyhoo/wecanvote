"""File downloader for PDFs and other resources."""
from __future__ import annotations
import logging
import os
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

# Permissive SSL context for .gov sites with cert issues
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE

DEFAULT_UA = "WeCanVote-Crawler/0.1 (civic data project; polite; cached)"

# Max file size to download (50 MB)
MAX_DOWNLOAD_SIZE = 50 * 1024 * 1024

# PDF magic bytes — first 5 bytes of any valid PDF
_PDF_MAGIC = b"%PDF-"


def download_file(
    url: str,
    local_path: Path,
    *,
    timeout: int = 60,
    user_agent: str = DEFAULT_UA,
    min_size: int = 1024,
    max_size: int = MAX_DOWNLOAD_SIZE,
) -> Optional[int]:
    """Download a file to local_path. Returns file size or None on failure.

    Args:
        url: URL to download.
        local_path: Local filesystem path to save to.
        timeout: Total download timeout in seconds (wall clock).
        user_agent: User-Agent header value.
        min_size: Minimum acceptable file size in bytes.
        max_size: Maximum file size to download in bytes.
    """
    # Normalize URL encoding
    parsed = urllib.parse.urlparse(url)
    decoded_path = urllib.parse.unquote(parsed.path)
    decoded_query = urllib.parse.unquote(parsed.query)
    safe_path = urllib.parse.quote(decoded_path, safe="/:@!$&'()*+,;=-._~")
    safe_query = urllib.parse.quote(decoded_query, safe="/:@!$&'()*+,;=-._~?=")
    url = urllib.parse.urlunparse((
        parsed.scheme, parsed.netloc, safe_path,
        parsed.params, safe_query, parsed.fragment,
    ))

    # Derive Referer from URL origin — many .gov sites check this header
    origin = f"{parsed.scheme}://{parsed.netloc}/"
    headers = {
        "User-Agent": user_agent,
        "Referer": origin,
    }
    local_path = Path(local_path)
    try:
        req = urllib.request.Request(url, headers=headers)
        # Socket timeout = min(30s, total timeout) for initial connection
        socket_timeout = min(30, timeout)
        resp = urllib.request.urlopen(req, timeout=socket_timeout, context=_SSL_CTX)

        local_path.parent.mkdir(parents=True, exist_ok=True)
        total = 0
        deadline = time.monotonic() + timeout
        with open(local_path, "wb") as f:
            while True:
                if time.monotonic() > deadline:
                    log.debug("Download timeout for %s after %d bytes", url, total)
                    break  # Total timeout exceeded
                chunk = resp.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_size:
                    log.debug("Download too large for %s: %d > %d", url, total, max_size)
                    break  # File too large
                f.write(chunk)

        if total < min_size or total > max_size:
            log.debug(
                "Download rejected (size %d, min=%d, max=%d): %s",
                total, min_size, max_size, url,
            )
            local_path.unlink(missing_ok=True)
            return None

        # PDF magic byte validation — if the file doesn't start with %PDF-,
        # it's an HTML wrapper or error page, not an actual PDF
        with open(local_path, "rb") as f:
            header = f.read(5)
        if header != _PDF_MAGIC:
            log.debug(
                "Not a valid PDF (header=%r): %s", header[:5], url,
            )
            local_path.unlink(missing_ok=True)
            return None

        return total
    except Exception as exc:
        log.debug("Download failed for %s: %s", url, exc)
        if local_path.exists():
            local_path.unlink(missing_ok=True)
        return None
