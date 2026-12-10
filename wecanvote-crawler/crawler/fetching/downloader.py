"""File downloader for PDFs and other resources.

Delegates to :func:`tiered_download` when an ``http_client`` or
``strategy_registry`` is provided; falls back to a simple direct
download (urllib) for backward compatibility.
"""
from __future__ import annotations

import logging
import urllib.parse
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from .download_transport import DownloadResult, tiered_download

if TYPE_CHECKING:
    from .http_client import TieredHttpClient
    from .site_strategies import SiteStrategyRegistry

log = logging.getLogger(__name__)

# Max file size to download (50 MB)
MAX_DOWNLOAD_SIZE = 50 * 1024 * 1024


def download_file(
    url: str,
    local_path: Path,
    *,
    timeout: int = 60,
    user_agent: str = "",
    min_size: int = 1024,
    max_size: int = MAX_DOWNLOAD_SIZE,
    http_client: Optional[TieredHttpClient] = None,
    strategy_registry: Optional[SiteStrategyRegistry] = None,
    max_level: int = 5,
) -> Optional[int]:
    """Download a file to *local_path*. Returns file size or None on failure.

    When *http_client* or *strategy_registry* are provided, the download
    uses :func:`tiered_download` which walks the method hierarchy and
    propagates cookies from navigation.  Otherwise falls back to
    :func:`tiered_download` with max_level=0 (direct urllib only), which
    preserves the original behavior.

    Args:
        url: URL to download.
        local_path: Local filesystem path to save to.
        timeout: Total download timeout in seconds.
        user_agent: User-Agent header value (unused with tiered download).
        min_size: Minimum acceptable file size in bytes.
        max_size: Maximum file size to download in bytes.
        http_client: TieredHttpClient providing cookies and sessions.
        strategy_registry: Per-domain strategy registry.
        max_level: Maximum method level to attempt (0-6).
    """
    # Normalize URL encoding (preserve original behavior)
    url = _normalize_url(url)

    # Determine effective max_level: if no http_client, only use direct
    effective_level = max_level if http_client is not None else 0

    result: DownloadResult = tiered_download(
        url,
        Path(local_path),
        http_client=http_client,
        strategy_registry=strategy_registry,
        timeout=timeout,
        min_size=min_size,
        max_size=max_size,
        max_level=effective_level,
        validate_pdf=True,
    )

    if result.success:
        return result.file_size
    return None


def download_file_ex(
    url: str,
    local_path: Path,
    *,
    timeout: int = 60,
    min_size: int = 1024,
    max_size: int = MAX_DOWNLOAD_SIZE,
    http_client: Optional[TieredHttpClient] = None,
    strategy_registry: Optional[SiteStrategyRegistry] = None,
    max_level: int = 5,
) -> DownloadResult:
    """Extended download returning the full :class:`DownloadResult`.

    Same as :func:`download_file` but returns the method used and
    attempt count in addition to success/size.
    """
    url = _normalize_url(url)
    effective_level = max_level if http_client is not None else 0

    return tiered_download(
        url,
        Path(local_path),
        http_client=http_client,
        strategy_registry=strategy_registry,
        timeout=timeout,
        min_size=min_size,
        max_size=max_size,
        max_level=effective_level,
        validate_pdf=True,
    )


def _normalize_url(url: str) -> str:
    """Normalize URL encoding — fix double-encoding and ensure safe chars."""
    parsed = urllib.parse.urlparse(url)
    decoded_path = urllib.parse.unquote(parsed.path)
    decoded_query = urllib.parse.unquote(parsed.query)
    safe_path = urllib.parse.quote(decoded_path, safe="/:@!$&'()*+,;=-._~")
    safe_query = urllib.parse.quote(decoded_query, safe="/:@!$&'()*+,;=-._~?=")
    return urllib.parse.urlunparse((
        parsed.scheme, parsed.netloc, safe_path,
        parsed.params, safe_query, parsed.fragment,
    ))
