#!/usr/bin/env python3
"""Arlington County VA Meeting Crawler

Crawls Arlington County's Granicus OnBase Agenda Online system at
meetings.arlingtonva.us to collect meetings, agenda items, documents,
and PDF attachments for County Board, BZA, Planning Commission, and
Transportation Commission.

Data flow:  Body Listing → Meeting Detail → Agenda Items → PDFs

Five-phase pipeline:
  Phase 0 — Discover meetings from body listing pages
  Phase 1 — Fetch meeting detail pages, extract agenda items + attachments
  Phase 2 — Download discovered PDFs
  Phase 3 — Assemble structured output JSON

Usage:
  python3 crawl_arlington_meetings.py                          # all phases, all bodies
  python3 crawl_arlington_meetings.py --phase discover         # discover meetings only
  python3 crawl_arlington_meetings.py --body CountyBoard       # single body
  python3 crawl_arlington_meetings.py --start-year 2024        # recent only
  python3 crawl_arlington_meetings.py --discover-only          # no downloads
  python3 crawl_arlington_meetings.py --download-only          # download only
  python3 crawl_arlington_meetings.py --dry-run
"""

import argparse
import json
import logging
import os
import re
import signal
import sys
import time
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Optional, List

import requests
from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# Import shared infrastructure from crawl_meeting_minutes
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
from crawl_meeting_minutes import RequestLogger

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SITE_BASE = "https://meetings.arlingtonva.us"
MUNICIPALITY = "arlington"
STATE_FILE = BASE_DIR / "_arlington_meetings_state.json"
OUTPUT_FILE = BASE_DIR / MUNICIPALITY / "arlington-meeting-data.json"
PDF_DIR = BASE_DIR / MUNICIPALITY / "meeting-pdfs"

# Rate limiting
API_DELAY = 1.0          # seconds between page fetches
DOWNLOAD_DELAY = 1.0     # seconds between PDF downloads
REQUEST_TIMEOUT = 120    # seconds for page fetches (listing pages are ~1MB)
DOWNLOAD_TIMEOUT = 300   # seconds for PDF downloads

# PDF validation
MIN_PDF_SIZE = 1024      # 1 KB minimum
BACKOFF_SCHEDULE = [5, 10, 20]
MAX_RETRIES = 3

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("arlington")

# ---------------------------------------------------------------------------
# Known Arlington bodies
# ---------------------------------------------------------------------------

KNOWN_BODIES = {
    "CountyBoard": "County Board",
    "BZA": "Board of Zoning Appeals",
    "Planning": "Planning Commission",
    "Transportation": "Transportation Commission",
}

# Phase name mapping for CLI
PHASE_NAMES = {
    "discover": 0, "meetings": 0,
    "details": 1, "items": 1,
    "download": 2, "pdfs": 2,
    "assemble": 3, "output": 3,
}

# ---------------------------------------------------------------------------
# State management
# ---------------------------------------------------------------------------

_shutdown_requested = False


def new_state() -> dict:
    """Return a fresh empty state structure."""
    return {
        "phases_completed": [],
        "bodies": {slug: {"name": name, "meetings_discovered": 0}
                   for slug, name in KNOWN_BODIES.items()},
        "meetings": {},
        "meeting_items": {},
        "pdf_downloads": {},
        "stats": {
            "meetings_discovered": 0,
            "details_fetched": 0,
            "pdfs_discovered": 0,
            "pdfs_downloaded": 0,
            "pdfs_failed": 0,
            "last_updated": "",
        },
    }


def load_state() -> dict:
    """Load state from JSON file, or return fresh state."""
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r") as f:
                data = json.load(f)
            log.info("Loaded state from %s", STATE_FILE.name)
            return data
        except (json.JSONDecodeError, KeyError) as e:
            log.warning("Corrupt state file, starting fresh: %s", e)
    return new_state()


def save_state(state: dict):
    """Atomic save: write to .tmp then rename."""
    state["stats"]["last_updated"] = datetime.now().isoformat()
    tmp = STATE_FILE.with_suffix(".json.tmp")
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2, default=str)
    os.replace(str(tmp), str(STATE_FILE))


def _signal_handler(signum, frame):
    """Handle SIGINT gracefully."""
    global _shutdown_requested
    if _shutdown_requested:
        log.warning("Second SIGINT — forcing exit")
        sys.exit(1)
    _shutdown_requested = True
    log.warning("SIGINT received — finishing current operation, then saving state...")


signal.signal(signal.SIGINT, _signal_handler)

# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------


def _slugify(text: str) -> str:
    """Convert text to a filesystem-safe slug."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-+", "-", text)
    return text.strip("-")[:60]


def _sanitize_filename(name) -> str:
    """Remove unsafe characters from a filename component."""
    if not name:
        return "unnamed"
    name = str(name)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name)
    name = re.sub(r'_+', '_', name)
    name = name.strip('. _')
    return name[:120] if name else "unnamed"


def _parse_date(date_str: str) -> str:
    """Extract YYYY-MM-DD from various date formats."""
    if not date_str:
        return "unknown-date"
    # ISO format: 2024-01-15T00:00:00
    match = re.match(r"(\d{4}-\d{2}-\d{2})", date_str)
    if match:
        return match.group(1)
    # US format: January 15, 2024 or Jan 15, 2024
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%m/%d/%Y"):
        try:
            dt = datetime.strptime(date_str.strip(), fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return "unknown-date"


def _extract_meeting_id(url: str) -> Optional[str]:
    """Extract meetingId parameter from a URL."""
    parsed = urllib.parse.urlparse(url)
    params = urllib.parse.parse_qs(parsed.query)
    ids = params.get("id") or params.get("meetingId")
    if ids:
        return ids[0]
    return None


def _extract_doc_type(url: str) -> Optional[str]:
    """Extract documentType parameter from a URL."""
    parsed = urllib.parse.urlparse(url)
    params = urllib.parse.parse_qs(parsed.query)
    types = params.get("documentType") or params.get("doctype")
    if types:
        return types[0]
    return None


# ---------------------------------------------------------------------------
# HTTP session wrapper
# ---------------------------------------------------------------------------


class ArlingtonSession:
    """HTTP session wrapper with rate limiting, retry, and logging."""

    def __init__(self, dry_run: bool = False):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Accept-Language": "en-US,en;q=0.9",
        })
        self.dry_run = dry_run
        self.request_count = 0
        self._logger = None
        try:
            self._logger = RequestLogger(BASE_DIR, municipality=MUNICIPALITY)
        except Exception:
            pass

    def fetch_page(self, url: str, retries: int = MAX_RETRIES) -> Optional[str]:
        """Fetch an HTML page with retry and backoff. Returns HTML text or None."""
        if self.dry_run:
            log.info("[DRY RUN] Would fetch %s", url)
            return None

        for attempt in range(retries):
            if _shutdown_requested:
                return None
            try:
                time.sleep(API_DELAY)
                self.request_count += 1
                t0 = time.time()
                resp = self.session.get(url, timeout=REQUEST_TIMEOUT)
                duration_ms = int((time.time() - t0) * 1000)

                if self._logger:
                    self._logger.log_request({
                        "timestamp": datetime.now().isoformat(),
                        "method": "GET",
                        "url": url,
                        "status_code": resp.status_code,
                        "duration_ms": duration_ms,
                        "access_tier": 1,
                        "phase": "arlington",
                    })

                if resp.status_code == 200:
                    return resp.text
                elif resp.status_code == 404:
                    log.debug("404 for %s", url)
                    return None
                elif resp.status_code == 429:
                    wait = int(resp.headers.get("Retry-After",
                               BACKOFF_SCHEDULE[min(attempt, len(BACKOFF_SCHEDULE) - 1)]))
                    log.warning("Rate limited (429), waiting %ds...", wait)
                    time.sleep(wait)
                    continue
                else:
                    log.warning("HTTP %d for %s (attempt %d/%d)",
                                resp.status_code, url, attempt + 1, retries)
            except requests.RequestException as e:
                log.warning("Request error for %s: %s (attempt %d/%d)",
                            url, e, attempt + 1, retries)

            if attempt < retries - 1:
                wait = BACKOFF_SCHEDULE[min(attempt, len(BACKOFF_SCHEDULE) - 1)]
                log.info("Retrying in %ds...", wait)
                time.sleep(wait)

        log.error("Failed after %d attempts: %s", retries, url)
        return None

    def close(self):
        """Clean up resources."""
        self.session.close()
        if self._logger:
            self._logger.close()


# ---------------------------------------------------------------------------
# PDF download infrastructure
# ---------------------------------------------------------------------------


def _download_pdf(session: requests.Session, url: str, filepath: Path) -> bool:
    """Download a single PDF with retry, backoff, and validation."""
    max_pdf_size = 100 * 1024 * 1024  # 100 MB hard limit

    for attempt in range(MAX_RETRIES):
        if _shutdown_requested:
            return False

        try:
            time.sleep(DOWNLOAD_DELAY)
            resp = session.get(url, timeout=(30, DOWNLOAD_TIMEOUT), stream=True,
                               headers={"Accept": "*/*"})

            if resp.status_code == 200:
                chunks = []
                total = 0
                content_length = int(resp.headers.get("Content-Length", 0))
                if content_length > max_pdf_size:
                    log.warning("PDF too large (%d MB), skipping: %s",
                                content_length // (1024 * 1024), url[:80])
                    resp.close()
                    return False

                for chunk in resp.iter_content(chunk_size=256 * 1024):
                    if _shutdown_requested:
                        resp.close()
                        return False
                    chunks.append(chunk)
                    total += len(chunk)
                    if total > max_pdf_size:
                        log.warning("PDF exceeds %d MB limit, aborting: %s",
                                    max_pdf_size // (1024 * 1024), url[:80])
                        resp.close()
                        return False

                content = b"".join(chunks)
                if total > 1024 * 1024:
                    log.info("  Downloaded %.1f MB: %s",
                             total / (1024 * 1024), filepath.name)

                if _validate_pdf(content, url):
                    filepath.parent.mkdir(parents=True, exist_ok=True)
                    with open(filepath, "wb") as f:
                        f.write(content)
                    log.debug("Saved %s (%d bytes)", filepath.name, len(content))
                    return True
                else:
                    # Check if we got an HTML wrapper page instead of a PDF
                    if content[:15].startswith(b"<!DOCTYPE") or content[:6].startswith(b"<html"):
                        resolved = _resolve_html_wrapper(content, url)
                        if resolved and resolved != url:
                            log.info("  Resolved HTML wrapper → %s", resolved[:80])
                            # Retry with resolved URL (recursive one level)
                            return _download_pdf_direct(session, resolved, filepath)
                    log.warning("PDF validation failed for %s", url[:80])
            elif resp.status_code == 404:
                log.debug("404 for PDF: %s", url[:80])
                return False
            elif resp.status_code == 429:
                wait = int(resp.headers.get("Retry-After",
                           BACKOFF_SCHEDULE[min(attempt, len(BACKOFF_SCHEDULE) - 1)]))
                log.warning("Rate limited downloading PDF, waiting %ds", wait)
                time.sleep(wait)
                continue
            else:
                log.warning("HTTP %d downloading PDF %s (attempt %d/%d)",
                            resp.status_code, url[:80], attempt + 1, MAX_RETRIES)

        except requests.RequestException as e:
            log.warning("Download error: %s (attempt %d/%d)",
                        e, attempt + 1, MAX_RETRIES)

        if attempt < MAX_RETRIES - 1:
            wait = BACKOFF_SCHEDULE[min(attempt, len(BACKOFF_SCHEDULE) - 1)]
            log.info("Retrying download in %ds...", wait)
            time.sleep(wait)

    return False


def _download_pdf_direct(session: requests.Session, url: str, filepath: Path) -> bool:
    """Download a PDF directly (no HTML wrapper resolution). Single attempt."""
    max_pdf_size = 100 * 1024 * 1024
    try:
        time.sleep(DOWNLOAD_DELAY)
        resp = session.get(url, timeout=(30, DOWNLOAD_TIMEOUT), stream=True,
                           headers={"Accept": "*/*"})
        if resp.status_code == 200:
            chunks = []
            total = 0
            for chunk in resp.iter_content(chunk_size=256 * 1024):
                if _shutdown_requested:
                    resp.close()
                    return False
                chunks.append(chunk)
                total += len(chunk)
                if total > max_pdf_size:
                    resp.close()
                    return False
            content = b"".join(chunks)
            if _validate_pdf(content, url):
                filepath.parent.mkdir(parents=True, exist_ok=True)
                with open(filepath, "wb") as f:
                    f.write(content)
                return True
    except requests.RequestException as e:
        log.warning("Direct download error: %s", e)
    return False


def _resolve_html_wrapper(content: bytes, original_url: str) -> Optional[str]:
    """Resolve an HTML wrapper page to the actual PDF URL.

    Granicus sometimes serves an HTML page that embeds the PDF via iframe
    or meta-refresh. Extract the actual PDF URL.
    """
    try:
        soup = BeautifulSoup(content, "html.parser")
        # Look for meta refresh
        meta = soup.find("meta", attrs={"http-equiv": re.compile(r"refresh", re.I)})
        if meta:
            content_attr = meta.get("content", "")
            match = re.search(r"url=(.+)", content_attr, re.I)
            if match:
                redirect_url = match.group(1).strip()
                return urllib.parse.urljoin(original_url, redirect_url)
        # Look for iframe src with PDF
        iframe = soup.find("iframe", src=True)
        if iframe and ".pdf" in iframe["src"].lower():
            return urllib.parse.urljoin(original_url, iframe["src"])
        # Look for direct PDF links
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "DownloadFileBytes" in href or href.lower().endswith(".pdf"):
                return urllib.parse.urljoin(original_url, href)
    except Exception:
        pass
    return None


def _validate_pdf(content: bytes, url: str) -> bool:
    """Validate downloaded content is a real PDF."""
    if len(content) < MIN_PDF_SIZE:
        log.warning("PDF too small (%d bytes): %s", len(content), url[:80])
        return False
    if not content[:5].startswith(b"%PDF"):
        log.warning("Invalid PDF magic bytes: %s", url[:80])
        return False
    return True


# ---------------------------------------------------------------------------
# Phase 0: Discover Meetings
# ---------------------------------------------------------------------------


def phase_0_discover(client: ArlingtonSession, state: dict,
                     body_filter: Optional[str] = None,
                     start_year: Optional[int] = None) -> dict:
    """Discover meetings from each body's listing page.

    The listing page contains one ``<table class="table table-hover">`` per
    year tab.  Each data row has 6 columns:

        Meeting Type | Meeting Date | Meeting Name | Info | Info | Links

    The Links column contains ``<a>`` tags for Agenda, Minutes, Video, and
    Agenda Packet — both ViewMeeting viewer links and direct DownloadFile
    PDF links.  We register the direct DownloadFile URLs so no HTML
    resolution is needed at download time.
    """
    log.info("=" * 60)
    log.info("PHASE 0: Discover Meetings")
    log.info("=" * 60)

    # Determine which bodies to crawl
    if body_filter:
        if body_filter not in KNOWN_BODIES:
            log.error("Unknown body slug: %s (known: %s)",
                      body_filter, ", ".join(KNOWN_BODIES.keys()))
            return state
        bodies = {body_filter: KNOWN_BODIES[body_filter]}
    else:
        bodies = dict(KNOWN_BODIES)

    current_year = datetime.now().year
    if start_year is None:
        start_year = 2020  # Default lookback

    log.info("Discovering meetings for %d bodies (years %d-%d)",
             len(bodies), start_year, current_year)
    new_meetings = 0

    for body_slug, body_name in bodies.items():
        if _shutdown_requested:
            break

        log.info("--- %s: %s ---", body_slug, body_name)

        # Fetch the body listing page — all year tabs load on one page
        url = f"{SITE_BASE}/{body_slug}"
        html = client.fetch_page(url)
        if html is None:
            if not client.dry_run:
                log.warning("Could not fetch listing page for %s", body_slug)
            continue

        soup = BeautifulSoup(html, "html.parser")
        body_new = 0

        # Each year is a separate <table class="table table-hover">
        for table in soup.find_all("table", class_="table"):
            rows = table.find_all("tr")
            if not rows:
                continue

            for row in rows[1:]:  # Skip header row
                cells = row.find_all("td")
                if len(cells) < 6:
                    continue

                meeting_type = cells[0].get_text(strip=True)
                raw_date = cells[1].get_text(strip=True)
                meeting_name = cells[2].get_text(strip=True)
                links_cell = cells[5]

                # Parse date — format: "M/D/YYYY H:MM:SS AM/PM"
                date_str = _parse_arlington_date(raw_date)

                # Filter by start year
                if date_str != "unknown-date":
                    try:
                        year = int(date_str[:4])
                        if year < start_year:
                            continue
                    except (ValueError, IndexError):
                        pass

                # Extract meeting ID from any link in the row
                meeting_id = None
                for a_tag in links_cell.find_all("a", href=True):
                    mid = _extract_meeting_id(
                        urllib.parse.urljoin(SITE_BASE, a_tag["href"]))
                    if mid:
                        meeting_id = mid
                        break

                if not meeting_id:
                    continue

                meeting_key = f"{body_slug}_{meeting_id}"

                if meeting_key not in state["meetings"]:
                    state["meetings"][meeting_key] = {
                        "meeting_id": meeting_id,
                        "body": body_slug,
                        "body_name": body_name,
                        "date": date_str,
                        "meeting_type": meeting_type,
                        "meeting_name": meeting_name,
                        "url": f"{SITE_BASE}/{body_slug}/Meetings/ViewMeeting?id={meeting_id}&doctype=1",
                        "detail_fetched": False,
                    }
                    new_meetings += 1
                    body_new += 1

                # Register all direct DownloadFile PDF links from the row
                for a_tag in links_cell.find_all("a", href=True):
                    href = a_tag["href"]
                    if "DownloadFile" not in href:
                        continue
                    full_url = urllib.parse.urljoin(SITE_BASE, href)
                    # Determine document type from URL
                    doc_type = _extract_doc_type(full_url)
                    if doc_type == "1":
                        source_type = "agenda"
                    elif doc_type == "2":
                        source_type = "minutes"
                    elif doc_type == "5":
                        source_type = "packet"
                    else:
                        source_type = f"doc_{doc_type}" if doc_type else "document"

                    pdf_key = f"{meeting_key}_{source_type}"
                    if pdf_key not in state["pdf_downloads"]:
                        # Use DownloadFileBytes for direct PDF access
                        download_url = full_url.replace("/DownloadFile/", "/DownloadFileBytes/")
                        filename = (f"{_slugify(body_name)}_{source_type}"
                                    f"_{date_str}_{meeting_id}.pdf")
                        state["pdf_downloads"][pdf_key] = {
                            "url": download_url,
                            "status": "pending",
                            "filename": _sanitize_filename(filename),
                            "source_type": source_type,
                            "body": body_slug,
                            "meeting_id": meeting_id,
                            "needs_resolution": False,
                        }
                        state["stats"]["pdfs_discovered"] = (
                            state["stats"].get("pdfs_discovered", 0) + 1
                        )

        body_meetings = sum(1 for m in state["meetings"].values()
                           if m.get("body") == body_slug)
        state["bodies"][body_slug]["meetings_discovered"] = body_meetings
        log.info("  Found %d meetings for %s (%d new)",
                 body_meetings, body_name, body_new)
        save_state(state)

    state["stats"]["meetings_discovered"] = len(state["meetings"])
    log.info("Phase 0 complete: %d total meetings (%d new)",
             len(state["meetings"]), new_meetings)

    if 0 not in state["phases_completed"]:
        state["phases_completed"].append(0)
    save_state(state)
    return state


def _parse_arlington_date(raw: str) -> str:
    """Parse Arlington OnBase date format: 'M/D/YYYY H:MM:SS AM/PM' → YYYY-MM-DD."""
    if not raw:
        return "unknown-date"
    # Strip time portion — just take the date part before the first space
    date_part = raw.strip().split(" ")[0] if " " in raw else raw.strip()
    # Parse M/D/YYYY
    match = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", date_part)
    if match:
        month, day, year = match.groups()
        return f"{year}-{int(month):02d}-{int(day):02d}"
    return _parse_date(raw)


# ---------------------------------------------------------------------------
# Phase 1: Fetch Meeting Details
# ---------------------------------------------------------------------------


def phase_1_details(client: ArlingtonSession, state: dict,
                    body_filter: Optional[str] = None) -> dict:
    """Fetch detail pages for each discovered meeting."""
    log.info("=" * 60)
    log.info("PHASE 1: Fetch Meeting Details")
    log.info("=" * 60)

    meetings_to_fetch = []
    for mkey, meeting in state["meetings"].items():
        if meeting.get("detail_fetched"):
            continue
        if body_filter and meeting.get("body") != body_filter:
            continue
        meetings_to_fetch.append(mkey)

    log.info("%d meetings need detail fetching", len(meetings_to_fetch))
    fetched = 0

    for mkey in meetings_to_fetch:
        if _shutdown_requested:
            break

        meeting = state["meetings"][mkey]
        meeting_id = meeting["meeting_id"]
        body_slug = meeting["body"]
        body_name = meeting.get("body_name", body_slug)
        date_str = meeting.get("date", "unknown-date")

        # Fetch the agenda view (doctype=1) for the meeting detail
        detail_url = f"{SITE_BASE}/Meetings/ViewMeeting?id={meeting_id}&doctype=1"
        html = client.fetch_page(detail_url)
        if html is None:
            if not client.dry_run:
                state["meetings"][mkey]["detail_fetched"] = True
                state["meetings"][mkey]["detail_error"] = "fetch_failed"
            continue

        soup = BeautifulSoup(html, "html.parser")

        # Extract meeting metadata
        _extract_meeting_metadata(soup, state, mkey)

        # Extract agenda items
        items = _extract_agenda_items(soup, SITE_BASE)
        state["meeting_items"][mkey] = items

        # Register any new PDF URLs from detail page
        _register_detail_pdfs(state, soup, mkey, body_slug, body_name, date_str, meeting_id)

        state["meetings"][mkey]["detail_fetched"] = True
        fetched += 1

        if fetched % 25 == 0:
            save_state(state)
            log.info("  Progress: %d/%d meetings fetched", fetched, len(meetings_to_fetch))

    state["stats"]["details_fetched"] = sum(
        1 for m in state["meetings"].values() if m.get("detail_fetched")
    )
    log.info("Phase 1 complete: fetched details for %d meetings", fetched)

    if 1 not in state["phases_completed"]:
        state["phases_completed"].append(1)
    save_state(state)
    return state


def _extract_meeting_metadata(soup: BeautifulSoup, state: dict, mkey: str):
    """Extract meeting metadata (date, time, location) from detail page."""
    # Look for common metadata patterns on Granicus OnBase pages
    for label_text in ["Date:", "Time:", "Location:", "Meeting Date:"]:
        label = soup.find(string=re.compile(re.escape(label_text), re.I))
        if label:
            parent = label.parent if label.parent else None
            if parent:
                # Get the next sibling or the text after the label
                value = parent.get_text(strip=True).replace(label_text, "").strip()
                if value:
                    field = label_text.rstrip(":").lower().replace(" ", "_")
                    state["meetings"][mkey][field] = value

    # Also check for a title/heading
    title = soup.find("h1") or soup.find("h2")
    if title:
        state["meetings"][mkey]["title"] = title.get_text(strip=True)


def _extract_agenda_items(soup: BeautifulSoup, base_url: str) -> list:
    """Extract agenda items from a meeting detail page."""
    items = []

    # Look for agenda item rows — common patterns in Granicus OnBase
    # Pattern 1: Table rows with agenda items
    for row in soup.find_all("tr"):
        cells = row.find_all("td")
        if len(cells) >= 2:
            # Check if this looks like an agenda item (has number + title)
            first_text = cells[0].get_text(strip=True)
            if first_text and (first_text[0].isdigit() or first_text.upper() in
                               ("A", "B", "C", "D", "E", "F", "I", "II", "III", "IV", "V")):
                title = cells[1].get_text(strip=True) if len(cells) > 1 else ""
                attachments = []
                for a in row.find_all("a", href=True):
                    href = a["href"]
                    if ("DownloadFile" in href or href.lower().endswith(".pdf")
                            or "documentType" in href.lower()):
                        full_url = urllib.parse.urljoin(base_url, href)
                        attachments.append({
                            "url": full_url,
                            "text": a.get_text(strip=True),
                        })
                items.append({
                    "number": first_text,
                    "title": title[:500],
                    "attachments": attachments,
                })

    # Pattern 2: Div-based agenda items
    for div in soup.find_all("div", class_=re.compile(r"agenda.?item|item.?row", re.I)):
        title_el = div.find(["h3", "h4", "span", "strong"])
        title = title_el.get_text(strip=True) if title_el else div.get_text(strip=True)[:200]
        attachments = []
        for a in div.find_all("a", href=True):
            href = a["href"]
            if ("DownloadFile" in href or href.lower().endswith(".pdf")
                    or "documentType" in href.lower()):
                full_url = urllib.parse.urljoin(base_url, href)
                attachments.append({
                    "url": full_url,
                    "text": a.get_text(strip=True),
                })
        if title:
            items.append({
                "number": "",
                "title": title[:500],
                "attachments": attachments,
            })

    # Pattern 3: List-based items
    for li in soup.find_all("li", class_=re.compile(r"agenda|item", re.I)):
        title = li.get_text(strip=True)[:200]
        attachments = []
        for a in li.find_all("a", href=True):
            href = a["href"]
            if ("DownloadFile" in href or href.lower().endswith(".pdf")
                    or "documentType" in href.lower()):
                full_url = urllib.parse.urljoin(base_url, href)
                attachments.append({
                    "url": full_url,
                    "text": a.get_text(strip=True),
                })
        if title and attachments:
            items.append({
                "number": "",
                "title": title,
                "attachments": attachments,
            })

    return items


def _register_detail_pdfs(state: dict, soup: BeautifulSoup, mkey: str,
                          body_slug: str, body_name: str, date_str: str,
                          meeting_id: str):
    """Register all PDF URLs found on a meeting detail page."""
    registered = 0
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        link_text = a_tag.get_text(strip=True)

        # Match DownloadFile URLs
        if "DownloadFile" in href:
            full_url = urllib.parse.urljoin(SITE_BASE, href)
            # Convert DownloadFile to DownloadFileBytes for direct access
            full_url = full_url.replace("/DownloadFile/", "/DownloadFileBytes/")
            url_hash = _slugify(href.split("/")[-1].split("?")[0] if "/" in href else href)[:30]
            pdf_key = f"{mkey}_detail_{url_hash}_{registered}"
            if pdf_key not in state["pdf_downloads"]:
                filename = (f"{_slugify(body_name)}_{date_str}_{meeting_id}"
                            f"_{_sanitize_filename(link_text)}.pdf")
                state["pdf_downloads"][pdf_key] = {
                    "url": full_url,
                    "status": "pending",
                    "filename": _sanitize_filename(filename),
                    "source_type": "detail_attachment",
                    "body": body_slug,
                    "meeting_id": meeting_id,
                    "needs_resolution": False,
                }
                state["stats"]["pdfs_discovered"] = state["stats"].get("pdfs_discovered", 0) + 1
                registered += 1

        # Match direct PDF links
        elif href.lower().endswith(".pdf"):
            full_url = urllib.parse.urljoin(SITE_BASE, href)
            url_hash = _slugify(href.split("/")[-1].replace(".pdf", ""))[:30]
            pdf_key = f"{mkey}_detail_{url_hash}_{registered}"
            if pdf_key not in state["pdf_downloads"]:
                filename = (f"{_slugify(body_name)}_{date_str}_{meeting_id}"
                            f"_{_sanitize_filename(link_text)}.pdf")
                state["pdf_downloads"][pdf_key] = {
                    "url": full_url,
                    "status": "pending",
                    "filename": _sanitize_filename(filename),
                    "source_type": "detail_pdf",
                    "body": body_slug,
                    "meeting_id": meeting_id,
                    "needs_resolution": False,
                }
                state["stats"]["pdfs_discovered"] = state["stats"].get("pdfs_discovered", 0) + 1
                registered += 1

    # Also register per-item attachments from meeting_items
    for item in state.get("meeting_items", {}).get(mkey, []):
        for att in item.get("attachments", []):
            att_url = att.get("url", "")
            if att_url:
                att_text = att.get("text", "")
                resolved_url = att_url.replace("/DownloadFile/", "/DownloadFileBytes/")
                url_hash = _slugify(att_url.split("/")[-1].split("?")[0])[:30]
                pdf_key = f"{mkey}_item_{url_hash}_{registered}"
                if pdf_key not in state["pdf_downloads"]:
                    filename = (f"{_slugify(body_name)}_{date_str}_{meeting_id}"
                                f"_item_{_sanitize_filename(att_text)}.pdf")
                    state["pdf_downloads"][pdf_key] = {
                        "url": resolved_url,
                        "status": "pending",
                        "filename": _sanitize_filename(filename),
                        "source_type": "item_attachment",
                        "body": body_slug,
                        "meeting_id": meeting_id,
                        "needs_resolution": "DownloadFile" not in att_url,
                    }
                    state["stats"]["pdfs_discovered"] = state["stats"].get("pdfs_discovered", 0) + 1
                    registered += 1

    if registered:
        log.debug("  Registered %d PDFs from detail page for %s", registered, mkey)


# ---------------------------------------------------------------------------
# Phase 2: Download PDFs
# ---------------------------------------------------------------------------


def _resolve_view_meeting_pdf(session: requests.Session, url: str) -> Optional[str]:
    """Resolve a ViewMeeting URL to its actual PDF download URL.

    ViewMeeting pages with doctype parameters may serve an HTML page
    rather than the PDF directly. We need to find the DownloadFileBytes link.
    """
    try:
        resp = session.get(url, timeout=REQUEST_TIMEOUT,
                           headers={"Accept": "text/html,*/*"})
        if resp.status_code != 200:
            return None

        content_type = resp.headers.get("Content-Type", "")
        # If we got a PDF directly, the original URL works
        if "pdf" in content_type.lower():
            return url

        # Parse the HTML to find the actual PDF link
        content = resp.content
        if content[:5].startswith(b"%PDF"):
            return url

        soup = BeautifulSoup(content, "html.parser")

        # Look for DownloadFileBytes links
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            if "DownloadFileBytes" in href:
                return urllib.parse.urljoin(url, href)

        # Look for DownloadFile links and convert
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            if "DownloadFile" in href:
                full = urllib.parse.urljoin(url, href)
                return full.replace("/DownloadFile/", "/DownloadFileBytes/")

        # Look for iframe with PDF
        iframe = soup.find("iframe", src=True)
        if iframe:
            src = iframe["src"]
            if "DownloadFile" in src or ".pdf" in src.lower():
                full = urllib.parse.urljoin(url, src)
                return full.replace("/DownloadFile/", "/DownloadFileBytes/")

        # Look for embedded object
        obj = soup.find("object", attrs={"data": True})
        if obj:
            data = obj["data"]
            if "DownloadFile" in data or ".pdf" in data.lower():
                return urllib.parse.urljoin(url, data)

    except requests.RequestException as e:
        log.debug("Error resolving ViewMeeting URL: %s", e)

    return None


def phase_2_download(client: ArlingtonSession, state: dict) -> dict:
    """Download all discovered PDFs with validation and retry."""
    log.info("=" * 60)
    log.info("PHASE 2: Download PDFs")
    log.info("=" * 60)

    PDF_DIR.mkdir(parents=True, exist_ok=True)

    pending = {k: v for k, v in state["pdf_downloads"].items()
               if v.get("status") == "pending"}
    log.info("%d PDFs pending download (of %d total discovered)",
             len(pending), len(state["pdf_downloads"]))

    if client.dry_run:
        log.info("[DRY RUN] Would download %d PDFs to %s", len(pending), PDF_DIR)
        for key, info in list(pending.items())[:10]:
            log.info("  %s → %s", info["filename"], info["url"][:80])
        if len(pending) > 10:
            log.info("  ... and %d more", len(pending) - 10)
        return state

    downloaded = 0
    failed = 0
    skipped = 0

    for key, info in pending.items():
        if _shutdown_requested:
            break

        url = info["url"]
        filename = info["filename"]
        filepath = PDF_DIR / filename

        # Check if already downloaded
        if filepath.exists() and filepath.stat().st_size >= MIN_PDF_SIZE:
            state["pdf_downloads"][key]["status"] = "downloaded"
            state["pdf_downloads"][key]["filepath"] = str(filepath)
            state["pdf_downloads"][key]["file_size"] = filepath.stat().st_size
            downloaded += 1
            continue

        # Resolve ViewMeeting URLs to actual PDF URLs
        actual_url = url
        if info.get("needs_resolution"):
            log.debug("  Resolving ViewMeeting URL: %s", url[:80])
            resolved = _resolve_view_meeting_pdf(client.session, url)
            if resolved:
                actual_url = resolved
                state["pdf_downloads"][key]["resolved_url"] = resolved
            else:
                log.debug("  Could not resolve ViewMeeting URL, trying direct: %s", url[:80])
                skipped += 1
                state["pdf_downloads"][key]["status"] = "unresolved"
                continue

        success = _download_pdf(client.session, actual_url, filepath)
        if success:
            state["pdf_downloads"][key]["status"] = "downloaded"
            state["pdf_downloads"][key]["filepath"] = str(filepath)
            state["pdf_downloads"][key]["file_size"] = filepath.stat().st_size
            state["pdf_downloads"][key]["downloaded_at"] = datetime.now().isoformat()
            downloaded += 1
        else:
            state["pdf_downloads"][key]["status"] = "failed"
            state["pdf_downloads"][key]["error"] = "download_failed"
            failed += 1

        if (downloaded + failed + skipped) % 25 == 0:
            save_state(state)
            log.info("  Progress: %d downloaded, %d failed, %d unresolved",
                     downloaded, failed, skipped)

    state["stats"]["pdfs_downloaded"] = sum(
        1 for v in state["pdf_downloads"].values() if v.get("status") == "downloaded"
    )
    state["stats"]["pdfs_failed"] = sum(
        1 for v in state["pdf_downloads"].values() if v.get("status") == "failed"
    )

    log.info("Phase 2 complete: %d downloaded, %d failed, %d unresolved this run",
             downloaded, failed, skipped)
    log.info("  Totals: %d downloaded, %d failed, %d pending",
             state["stats"]["pdfs_downloaded"],
             state["stats"]["pdfs_failed"],
             sum(1 for v in state["pdf_downloads"].values() if v.get("status") == "pending"))

    if 2 not in state["phases_completed"]:
        state["phases_completed"].append(2)
    save_state(state)
    return state


# ---------------------------------------------------------------------------
# Phase 3: Assemble Output JSON
# ---------------------------------------------------------------------------


def phase_3_assemble(state: dict) -> dict:
    """Compile structured output JSON from collected data."""
    log.info("=" * 60)
    log.info("PHASE 3: Assemble Output JSON")
    log.info("=" * 60)

    output = {
        "metadata": {
            "municipality": "Arlington County, VA",
            "source": "Granicus OnBase Agenda Online",
            "site_base": SITE_BASE,
            "generated_at": datetime.now().isoformat(),
            "stats": dict(state["stats"]),
        },
        "bodies": {},
        "meetings": [],
    }

    # Bodies
    for slug, body_info in state.get("bodies", {}).items():
        output["bodies"][slug] = body_info

    # Meetings with inline items and download status
    for mkey, meeting in state["meetings"].items():
        meeting_record = dict(meeting)
        meeting_record.pop("detail_fetched", None)
        meeting_record.pop("detail_error", None)

        # Attach items
        items = state.get("meeting_items", {}).get(mkey, [])
        meeting_record["items"] = items

        # Attach download info for agenda/minutes/packet
        for doc_type in ["agenda", "minutes", "packet"]:
            pdf_key = f"{mkey}_{doc_type}"
            dl = state["pdf_downloads"].get(pdf_key)
            if dl:
                meeting_record[f"{doc_type}_pdf"] = {
                    "url": dl.get("url", ""),
                    "status": dl.get("status", ""),
                    "filename": dl.get("filename", ""),
                    "file_size": dl.get("file_size"),
                }

        # Count additional attachments
        additional = sum(1 for k, v in state["pdf_downloads"].items()
                        if k.startswith(mkey + "_detail_") or k.startswith(mkey + "_item_"))
        meeting_record["additional_attachments"] = additional

        output["meetings"].append(meeting_record)

    # Sort meetings by date descending
    output["meetings"].sort(
        key=lambda m: m.get("date", ""),
        reverse=True,
    )

    # Write output
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2, default=str)

    log.info("Output written to %s", OUTPUT_FILE)
    log.info("  %d bodies, %d meetings",
             len(output["bodies"]), len(output["meetings"]))

    if 3 not in state["phases_completed"]:
        state["phases_completed"].append(3)
    save_state(state)
    return state


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------


def _print_summary(state: dict):
    """Print a summary of the current state."""
    stats = state["stats"]
    print("\n" + "=" * 60)
    print("ARLINGTON COUNTY MEETING CRAWL SUMMARY")
    print("=" * 60)
    for slug, body_info in state.get("bodies", {}).items():
        print(f"  {slug:20s} {body_info.get('meetings_discovered', 0)} meetings")
    print(f"  {'':20s} --------")
    print(f"  Total Meetings:     {stats.get('meetings_discovered', len(state['meetings']))}")
    print(f"  Details Fetched:    {stats.get('details_fetched', 0)}")
    print(f"  PDFs Discovered:    {stats.get('pdfs_discovered', 0)}")
    print(f"  PDFs Downloaded:    {stats.get('pdfs_downloaded', 0)}")
    print(f"  PDFs Failed:        {stats.get('pdfs_failed', 0)}")
    pending = sum(1 for v in state["pdf_downloads"].values() if v.get("status") == "pending")
    unresolved = sum(1 for v in state["pdf_downloads"].values() if v.get("status") == "unresolved")
    print(f"  PDFs Pending:       {pending}")
    print(f"  PDFs Unresolved:    {unresolved}")
    print(f"  Phases Done:        {sorted(state.get('phases_completed', []))}")
    print(f"  State File:         {STATE_FILE}")
    print(f"  Last Updated:       {stats.get('last_updated', 'never')}")
    print("=" * 60)


# ---------------------------------------------------------------------------
# CLI: argparse, phase dispatch
# ---------------------------------------------------------------------------


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Arlington County VA Meeting Crawler",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                                # all phases, all bodies
  %(prog)s --phase discover               # discover meetings only
  %(prog)s --body CountyBoard             # single body
  %(prog)s --start-year 2024              # recent only
  %(prog)s --discover-only                # enumerate without downloading
  %(prog)s --download-only                # download previously discovered PDFs
  %(prog)s --dry-run                      # preview without fetching
  %(prog)s --reset                        # clear state and start fresh
        """,
    )

    parser.add_argument(
        "--phase",
        choices=list(PHASE_NAMES.keys()),
        help="Run a single phase only",
    )
    parser.add_argument(
        "--body",
        choices=list(KNOWN_BODIES.keys()),
        help="Filter to a specific body (CountyBoard, BZA, Planning, Transportation)",
    )
    parser.add_argument(
        "--start-year",
        type=int,
        help="Only discover meetings from this year onward (default: 2020)",
    )
    parser.add_argument(
        "--discover-only",
        action="store_true",
        help="Run phases 0-1 only (discover + details, don't download)",
    )
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Run phase 2 only (download previously discovered PDFs)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what would be done without making HTTP requests",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Clear state and start fresh",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable debug logging",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Print state summary and exit",
    )

    return parser.parse_args()


def main():
    args = parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Load or reset state
    if args.reset:
        log.info("Resetting state")
        state = new_state()
        save_state(state)
    else:
        state = load_state()

    # Summary mode
    if args.summary:
        _print_summary(state)
        return

    # Validate start year
    if args.start_year and (args.start_year < 2000 or args.start_year > 2030):
        log.error("Invalid start year: %d", args.start_year)
        sys.exit(1)

    # Initialize session
    client = ArlingtonSession(dry_run=args.dry_run)

    try:
        # Determine which phases to run
        if args.phase:
            phase_num = PHASE_NAMES[args.phase]
            phases_to_run = [phase_num]
        elif args.download_only:
            phases_to_run = [2]
        elif args.discover_only:
            phases_to_run = [0, 1]
        else:
            phases_to_run = [0, 1, 2, 3]

        log.info("Arlington County Meeting Crawler")
        log.info("Phases to run: %s", phases_to_run)
        if args.body:
            log.info("Body filter: %s", args.body)
        if args.start_year:
            log.info("Start year filter: %d", args.start_year)
        if args.dry_run:
            log.info("DRY RUN MODE — no HTTP requests will be made")

        # Execute phases
        for phase in phases_to_run:
            if _shutdown_requested:
                log.warning("Shutdown requested — stopping before phase %d", phase)
                break

            if phase == 0:
                state = phase_0_discover(client, state,
                                         body_filter=args.body,
                                         start_year=args.start_year)
            elif phase == 1:
                state = phase_1_details(client, state,
                                        body_filter=args.body)
            elif phase == 2:
                state = phase_2_download(client, state)
            elif phase == 3:
                state = phase_3_assemble(state)

        # Final save and summary
        save_state(state)
        _print_summary(state)

        if _shutdown_requested:
            log.warning("Crawl interrupted — state saved. Re-run to resume.")
        else:
            log.info("Crawl complete!")

    finally:
        client.close()


if __name__ == "__main__":
    main()
