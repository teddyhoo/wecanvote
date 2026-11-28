"""File downloader for PDFs and other resources."""
from __future__ import annotations
import os
import ssl
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

# Permissive SSL context for .gov sites with cert issues
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE

DEFAULT_UA = "WeCanVote-Crawler/0.1 (civic data project; polite; cached)"


def download_file(
    url: str,
    local_path: Path,
    *,
    timeout: int = 120,
    user_agent: str = DEFAULT_UA,
    min_size: int = 1024,
) -> Optional[int]:
    """Download a file to local_path. Returns file size or None on failure.

    Args:
        url: URL to download.
        local_path: Local filesystem path to save to.
        timeout: Request timeout in seconds.
        user_agent: User-Agent header value.
        min_size: Minimum acceptable file size in bytes.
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

    headers = {"User-Agent": user_agent}
    local_path = Path(local_path)
    try:
        req = urllib.request.Request(url, headers=headers)
        resp = urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX)

        local_path.parent.mkdir(parents=True, exist_ok=True)
        total = 0
        with open(local_path, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                total += len(chunk)

        if total < min_size:
            local_path.unlink(missing_ok=True)
            return None

        return total
    except Exception:
        if local_path.exists():
            local_path.unlink(missing_ok=True)
        return None
