#!/usr/bin/env python3
"""Fairfax County VA Meeting Crawler

Crawls Fairfax County's Drupal CMS at fairfaxcounty.gov to collect Board of
Supervisors meetings, committee materials, Planning Commission documents,
budget documents, and associated PDFs.

Data flow:  Schedule Pages → Meeting Details → Committee/Budget Pages → PDFs

Five-phase pipeline:
  Phase 0 — Discover meeting pages from yearly schedules and archives
  Phase 1 — Fetch meeting detail pages, extract PDF links and metadata
  Phase 2 — Crawl committee and budget pages for additional documents
  Phase 3 — Download discovered PDFs
  Phase 4 — Assemble structured output JSON

Usage:
  python3 crawl_fairfax_meetings.py                            # all phases
  python3 crawl_fairfax_meetings.py --phase discover           # discover meeting pages only
  python3 crawl_fairfax_meetings.py --start-year 2024          # recent only
  python3 crawl_fairfax_meetings.py --category budget          # budget docs only
  python3 crawl_fairfax_meetings.py --discover-only
  python3 crawl_fairfax_meetings.py --download-only
  python3 crawl_fairfax_meetings.py --dry-run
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

SITE_BASE = "https://www.fairfaxcounty.gov"
MUNICIPALITY = "fairfax"
STATE_FILE = BASE_DIR / "_fairfax_meetings_state.json"
OUTPUT_FILE = BASE_DIR / MUNICIPALITY / "fairfax-meeting-data.json"
PDF_DIR = BASE_DIR / MUNICIPALITY / "meeting-pdfs"

# Rate limiting
API_DELAY = 1.0          # seconds between page fetches
DOWNLOAD_DELAY = 1.0     # seconds between PDF downloads
REQUEST_TIMEOUT = 60     # seconds for page fetches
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
log = logging.getLogger("fairfax")

# ---------------------------------------------------------------------------
# Known Fairfax entry points
# ---------------------------------------------------------------------------

# Yearly BOS meeting schedule URL patterns
BOS_SCHEDULE_PATTERN = "/boardofsupervisors/{year}-board-meetings"
BOS_ARCHIVE_URL = "/boardofsupervisors/board-supervisors-meetings-archive"
BOS_SUMMARIES_URL = "/boardofsupervisors/board-meeting-summaries"
BOS_COMMITTEES_URL = "/boardofsupervisors/committees"

# Planning Commission
PLANNING_URL = "/planningcommission/"
PLANNING_PDF_PATTERN = "/sites/planningcommission/files/Assets/calendar/{year}/"

# Budget
BUDGET_URL = "/budget/advertised-budget-plan"
BUDGET_COMMITTEE_PATTERN = "/budget/sites/budget/files/Assets/Documents/budget committee meeting/{year}/"

# PDF URL patterns to match
PDF_SITE_PATTERNS = [
    r"/sites/boardofsupervisors/files/Assets/meeting-materials/",
    r"/sites/boardofsupervisors/files/Assets/meeting materials/",
    r"/sites/planningcommission/files/Assets/",
    r"/sites/budget/files/Assets/",
]

# Known standing committees
KNOWN_COMMITTEES = [
    "Audit",
    "Budget Policy",
    "Economic Initiatives",
    "Environmental",
    "Health and Human Services",
    "Housing",
    "Information Technology",
    "Land Use Policy",
    "Legislative",
    "Older Adults",
    "Personnel and Reorganization",
    "Safety and Security",
    "Successful Children and Youth",
    "Transportation",
    "Council for Economic Opportunity",
]

# Categories for organizing PDFs
PDF_CATEGORIES = {
    "board-packages": "Board packages and agendas",
    "summaries": "Meeting summaries",
    "committees": "Committee meeting materials",
    "budget": "Budget documents",
    "planning": "Planning Commission documents",
    "other": "Other meeting documents",
}

# Phase name mapping for CLI
PHASE_NAMES = {
    "discover": 0, "meetings": 0,
    "details": 1, "pages": 1,
    "committees": 2, "budget": 2,
    "download": 3, "pdfs": 3,
    "assemble": 4, "output": 4,
}

# ---------------------------------------------------------------------------
# State management
# ---------------------------------------------------------------------------

_shutdown_requested = False


def new_state() -> dict:
    """Return a fresh empty state structure."""
    return {
        "phases_completed": [],
        "meeting_pages": {},
        "committee_pages": {},
        "budget_pages": {},
        "pdf_downloads": {},
        "stats": {
            "meeting_pages_discovered": 0,
            "meeting_details_fetched": 0,
            "committee_pages_crawled": 0,
            "budget_pages_crawled": 0,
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
    # ISO format
    match = re.match(r"(\d{4}-\d{2}-\d{2})", date_str)
    if match:
        return match.group(1)
    # US format: January 15, 2024 or Jan 15, 2024
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%m/%d/%Y", "%m-%d-%Y"):
        try:
            dt = datetime.strptime(date_str.strip(), fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    # Try to extract date from slug-style text: jan-13-2026-meeting or march-10-2026
    match = re.search(r"([a-z]{3,9})-(\d{1,2})-(\d{4})", date_str.lower())
    if match:
        month_str, day, year = match.groups()
        # Normalize common non-standard abbreviations
        _MONTH_FIXES = {"sept": "sep"}
        month_str = _MONTH_FIXES.get(month_str, month_str)
        for fmt in ("%b-%d-%Y", "%B-%d-%Y"):
            try:
                dt = datetime.strptime(f"{month_str}-{day}-{year}", fmt)
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                continue
    # Also try: month-DD-YYYY with underscores or other separators
    match = re.search(r"([a-z]{3,9})[_\s]+(\d{1,2})[_,\s]+(\d{4})", date_str.lower())
    if match:
        month_str, day, year = match.groups()
        _MONTH_FIXES = {"sept": "sep"}
        month_str = _MONTH_FIXES.get(month_str, month_str)
        for fmt in ("%b %d %Y", "%B %d %Y"):
            try:
                dt = datetime.strptime(f"{month_str} {day} {year}", fmt)
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                continue
    return "unknown-date"


def _categorize_pdf_url(url: str) -> str:
    """Determine the category of a PDF based on its URL path."""
    url_lower = url.lower()
    if "meeting-materials" in url_lower or "meeting materials" in url_lower:
        if "committee" in url_lower:
            return "committees"
        if "summary" in url_lower or "final summary" in url_lower:
            return "summaries"
        return "board-packages"
    if "budget" in url_lower:
        return "budget"
    if "planningcommission" in url_lower:
        return "planning"
    if "committee" in url_lower:
        return "committees"
    if "summary" in url_lower:
        return "summaries"
    return "other"


def _extract_year_from_url(url: str) -> Optional[int]:
    """Try to extract a year from a URL path."""
    match = re.search(r"/(\d{4})/", url)
    if match:
        year = int(match.group(1))
        if 2000 <= year <= 2030:
            return year
    return None


# ---------------------------------------------------------------------------
# HTTP session wrapper
# ---------------------------------------------------------------------------


class FairfaxSession:
    """HTTP session wrapper with rate limiting, retry, and logging."""

    def __init__(self, dry_run: bool = False):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "WECANVOTE-FairfaxCrawler/1.0",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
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

        # Ensure absolute URL
        if url.startswith("/"):
            url = SITE_BASE + url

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
                        "phase": "fairfax",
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

    # Ensure absolute URL
    if url.startswith("/"):
        url = SITE_BASE + url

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
# PDF registration helpers
# ---------------------------------------------------------------------------


def _register_pdf(state: dict, url: str, source_type: str,
                  source_page: str = "", link_text: str = "",
                  category: Optional[str] = None):
    """Register a PDF URL for download."""
    # Ensure absolute URL
    if url.startswith("/"):
        abs_url = SITE_BASE + url
    else:
        abs_url = url

    # Normalize URL — remove fragments, decode spaces
    parsed = urllib.parse.urlparse(abs_url)
    clean_url = urllib.parse.urlunparse(parsed._replace(fragment=""))

    # Create unique key from URL
    url_path = parsed.path
    url_key = _slugify(url_path.replace("/", "_").replace(".pdf", ""))[:80]
    pdf_key = f"pdf_{url_key}"

    if pdf_key in state["pdf_downloads"]:
        return  # Already registered

    # Determine category
    if category is None:
        category = _categorize_pdf_url(clean_url)

    # Build filename from URL path
    path_parts = url_path.rstrip("/").split("/")
    raw_filename = path_parts[-1] if path_parts else "document.pdf"
    # URL-decode the filename
    raw_filename = urllib.parse.unquote(raw_filename)
    if not raw_filename.lower().endswith(".pdf"):
        raw_filename += ".pdf"
    filename = _sanitize_filename(raw_filename)

    # Extract year if present
    year = _extract_year_from_url(clean_url)

    state["pdf_downloads"][pdf_key] = {
        "url": clean_url,
        "status": "pending",
        "filename": filename,
        "source_type": source_type,
        "source_page": source_page,
        "link_text": link_text[:200] if link_text else "",
        "category": category,
        "year": year,
    }
    state["stats"]["pdfs_discovered"] = state["stats"].get("pdfs_discovered", 0) + 1


def _extract_pdf_links(soup: BeautifulSoup, page_url: str) -> list:
    """Extract all PDF links from a parsed HTML page."""
    pdf_links = []
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        # Direct .pdf links
        if href.lower().endswith(".pdf"):
            full_url = urllib.parse.urljoin(page_url, href)
            pdf_links.append({
                "url": full_url,
                "text": a_tag.get_text(strip=True),
            })
        # Links to known PDF asset directories
        elif any(pat in href for pat in ["/files/Assets/", "/files/assets/"]):
            if ".pdf" in href.lower():
                full_url = urllib.parse.urljoin(page_url, href)
                pdf_links.append({
                    "url": full_url,
                    "text": a_tag.get_text(strip=True),
                })
    return pdf_links


# ---------------------------------------------------------------------------
# Phase 0: Discover Meeting Pages
# ---------------------------------------------------------------------------


def phase_0_discover(client: FairfaxSession, state: dict,
                     start_year: Optional[int] = None) -> dict:
    """Discover meeting pages from yearly schedules and archives."""
    log.info("=" * 60)
    log.info("PHASE 0: Discover Meeting Pages")
    log.info("=" * 60)

    current_year = datetime.now().year
    if start_year is None:
        start_year = 2020

    new_pages = 0

    # --- BOS yearly schedule pages ---
    log.info("--- Board of Supervisors Schedule Pages ---")
    for year in range(start_year, current_year + 1):
        if _shutdown_requested:
            break

        schedule_url = BOS_SCHEDULE_PATTERN.format(year=year)
        log.info("  Fetching %d schedule: %s", year, schedule_url)
        html = client.fetch_page(schedule_url)
        if html is None:
            continue

        soup = BeautifulSoup(html, "html.parser")
        new_pages += _discover_meeting_links(soup, schedule_url, state, "bos_schedule", year)

        # Also register any PDFs directly linked on the schedule page
        pdf_links = _extract_pdf_links(soup, SITE_BASE + schedule_url)
        for link in pdf_links:
            _register_pdf(state, link["url"], "schedule_page",
                          source_page=schedule_url, link_text=link["text"])

    if _shutdown_requested:
        save_state(state)
        return state

    # --- BOS archive page ---
    log.info("--- Board of Supervisors Archive ---")
    html = client.fetch_page(BOS_ARCHIVE_URL)
    if html:
        soup = BeautifulSoup(html, "html.parser")
        new_pages += _discover_meeting_links(soup, BOS_ARCHIVE_URL, state,
                                             "bos_archive", start_year)
        pdf_links = _extract_pdf_links(soup, SITE_BASE + BOS_ARCHIVE_URL)
        for link in pdf_links:
            _register_pdf(state, link["url"], "archive_page",
                          source_page=BOS_ARCHIVE_URL, link_text=link["text"])

    if _shutdown_requested:
        save_state(state)
        return state

    # --- BOS meeting summaries page ---
    log.info("--- Board Meeting Summaries ---")
    html = client.fetch_page(BOS_SUMMARIES_URL)
    if html:
        soup = BeautifulSoup(html, "html.parser")
        new_pages += _discover_meeting_links(soup, BOS_SUMMARIES_URL, state,
                                             "bos_summaries", start_year)
        pdf_links = _extract_pdf_links(soup, SITE_BASE + BOS_SUMMARIES_URL)
        for link in pdf_links:
            _register_pdf(state, link["url"], "summaries_page",
                          source_page=BOS_SUMMARIES_URL, link_text=link["text"],
                          category="summaries")

    if _shutdown_requested:
        save_state(state)
        return state

    # --- Committee index page ---
    log.info("--- Committees Index ---")
    html = client.fetch_page(BOS_COMMITTEES_URL)
    if html:
        soup = BeautifulSoup(html, "html.parser")
        _discover_committee_pages(soup, state)

    if _shutdown_requested:
        save_state(state)
        return state

    # --- Planning Commission ---
    log.info("--- Planning Commission ---")
    html = client.fetch_page(PLANNING_URL)
    if html:
        soup = BeautifulSoup(html, "html.parser")
        new_pages += _discover_meeting_links(soup, PLANNING_URL, state, "planning")
        pdf_links = _extract_pdf_links(soup, SITE_BASE + PLANNING_URL)
        for link in pdf_links:
            _register_pdf(state, link["url"], "planning_page",
                          source_page=PLANNING_URL, link_text=link["text"],
                          category="planning")

    if _shutdown_requested:
        save_state(state)
        return state

    # --- Budget pages ---
    log.info("--- Budget Pages ---")
    html = client.fetch_page(BUDGET_URL)
    if html:
        soup = BeautifulSoup(html, "html.parser")
        _discover_budget_pages(soup, state, start_year)
        pdf_links = _extract_pdf_links(soup, SITE_BASE + BUDGET_URL)
        for link in pdf_links:
            _register_pdf(state, link["url"], "budget_page",
                          source_page=BUDGET_URL, link_text=link["text"],
                          category="budget")

    state["stats"]["meeting_pages_discovered"] = len(state["meeting_pages"])
    log.info("Phase 0 complete: %d meeting pages discovered (%d new)",
             len(state["meeting_pages"]), new_pages)
    log.info("  Committee pages: %d", len(state["committee_pages"]))
    log.info("  Budget pages: %d", len(state["budget_pages"]))
    log.info("  PDFs discovered so far: %d", state["stats"].get("pdfs_discovered", 0))

    if 0 not in state["phases_completed"]:
        state["phases_completed"].append(0)
    save_state(state)
    return state


def _discover_meeting_links(soup: BeautifulSoup, source_url: str,
                            state: dict, source_type: str,
                            start_year: Optional[int] = None) -> int:
    """Find meeting detail page links in HTML and register them."""
    new_pages = 0

    # Patterns that indicate non-meeting index/listing pages
    _SKIP_SLUGS = {
        "board-meetings", "archive", "committees", "committee",
        "board-meeting-summaries", "board-supervisors-meetings",
        "board-supervisors-meetings-archive", "about", "contact",
        "members", "clerk", "district", "boardofsupervisors",
    }

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        link_text = a_tag.get_text(strip=True)

        # Match BOS meeting detail pages: /boardofsupervisors/{slug}
        if "/boardofsupervisors/" in href and href != source_url:
            path = urllib.parse.urlparse(href).path.rstrip("/")
            slug = path.split("/")[-1] if path else ""

            if not slug or slug in _SKIP_SLUGS:
                continue

            # Must look like a specific meeting page — require a date
            # pattern in the slug: month-DD-YYYY or month_DD_YYYY
            # Matches: jan-13-2026, feb-10-2026, march-10-2026, etc.
            has_date = bool(re.search(
                r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|"
                r"jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|"
                r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
                r"[-_]\d{1,2}[-_]\d{4}", slug, re.I))

            if not has_date:
                # Also accept slugs with "meeting" that contain a date
                # e.g. "board-supervisors-legislative-committee-meeting-jan-16-2026"
                has_date = bool(re.search(r"\d{1,2}[-_]\d{4}", slug))
                if not (has_date and "meeting" in slug.lower()):
                    continue

            full_url = urllib.parse.urljoin(SITE_BASE + source_url, href)
            parsed_path = urllib.parse.urlparse(full_url).path.rstrip("/")
            page_slug = parsed_path.split("/")[-1]

            if page_slug and page_slug not in state["meeting_pages"]:
                # Extract date from slug
                date_str = _parse_date(page_slug)

                # Year filter — skip pages older than start_year
                if start_year and date_str != "unknown-date":
                    try:
                        page_year = int(date_str[:4])
                        if page_year < start_year:
                            continue
                    except (ValueError, IndexError):
                        pass
                # If we can't parse the date but have a year in the slug,
                # check that too
                elif start_year and date_str == "unknown-date":
                    slug_year_match = re.search(r"(\d{4})", slug)
                    if slug_year_match:
                        slug_year = int(slug_year_match.group(1))
                        if 2000 <= slug_year <= 2030 and slug_year < start_year:
                            continue

                state["meeting_pages"][page_slug] = {
                    "url": parsed_path,
                    "full_url": full_url,
                    "date": date_str,
                    "type": "bos",
                    "body": "Board of Supervisors",
                    "link_text": link_text[:200],
                    "source": source_type,
                    "detail_fetched": False,
                }
                new_pages += 1

        # Also match Planning Commission meeting pages
        elif "/planningcommission/" in href and "meeting" in href.lower():
            full_url = urllib.parse.urljoin(SITE_BASE + source_url, href)
            parsed_path = urllib.parse.urlparse(full_url).path.rstrip("/")
            page_slug = "planning_" + parsed_path.split("/")[-1]

            if page_slug not in state["meeting_pages"]:
                date_str = _parse_date(parsed_path.split("/")[-1])
                # Year filter
                if start_year and date_str != "unknown-date":
                    try:
                        page_year = int(date_str[:4])
                        if page_year < start_year:
                            continue
                    except (ValueError, IndexError):
                        pass
                state["meeting_pages"][page_slug] = {
                    "url": parsed_path,
                    "full_url": full_url,
                    "date": date_str,
                    "type": "planning",
                    "body": "Planning Commission",
                    "link_text": link_text[:200],
                    "source": source_type,
                    "detail_fetched": False,
                }
                new_pages += 1

    return new_pages


def _discover_committee_pages(soup: BeautifulSoup, state: dict):
    """Discover committee pages from the committees index."""
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        link_text = a_tag.get_text(strip=True)

        # Match links to committee subpages
        if "/boardofsupervisors/" in href and "committee" in href.lower():
            full_url = urllib.parse.urljoin(SITE_BASE, href)
            parsed_path = urllib.parse.urlparse(full_url).path.rstrip("/")
            committee_slug = parsed_path.split("/")[-1]

            # Try to match to known committee names
            committee_name = link_text
            for known in KNOWN_COMMITTEES:
                if _slugify(known) in committee_slug.lower():
                    committee_name = known
                    break

            if committee_slug and committee_slug not in state["committee_pages"]:
                state["committee_pages"][committee_slug] = {
                    "url": parsed_path,
                    "full_url": full_url,
                    "name": committee_name,
                    "crawled": False,
                }


def _discover_budget_pages(soup: BeautifulSoup, state: dict,
                           start_year: int):
    """Discover budget document pages."""
    current_year = datetime.now().year

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        link_text = a_tag.get_text(strip=True)

        # Match budget-related pages
        if "/budget/" in href and href.lower().endswith((".pdf", "/")) is False:
            full_url = urllib.parse.urljoin(SITE_BASE, href)
            parsed_path = urllib.parse.urlparse(full_url).path.rstrip("/")
            page_slug = "budget_" + _slugify(parsed_path.split("/")[-1])[:40]

            if page_slug not in state["budget_pages"]:
                year = _extract_year_from_url(full_url)
                if year and year < start_year:
                    continue
                state["budget_pages"][page_slug] = {
                    "url": parsed_path,
                    "full_url": full_url,
                    "name": link_text[:200],
                    "year": year,
                    "crawled": False,
                }

        # Also register direct PDF links from budget page
        if href.lower().endswith(".pdf") and "budget" in href.lower():
            _register_pdf(state, urllib.parse.urljoin(SITE_BASE, href),
                          "budget_index", source_page=BUDGET_URL,
                          link_text=link_text, category="budget")


# ---------------------------------------------------------------------------
# Phase 1: Fetch Meeting Details
# ---------------------------------------------------------------------------


def phase_1_details(client: FairfaxSession, state: dict,
                    category_filter: Optional[str] = None) -> dict:
    """Fetch detail pages for each discovered meeting."""
    log.info("=" * 60)
    log.info("PHASE 1: Fetch Meeting Detail Pages")
    log.info("=" * 60)

    pages_to_fetch = []
    for slug, page in state["meeting_pages"].items():
        if page.get("detail_fetched"):
            continue
        if category_filter:
            page_type = page.get("type", "")
            if category_filter == "budget" and page_type != "budget":
                continue
            if category_filter == "planning" and page_type != "planning":
                continue
        pages_to_fetch.append(slug)

    log.info("%d meeting pages need detail fetching", len(pages_to_fetch))
    fetched = 0

    for slug in pages_to_fetch:
        if _shutdown_requested:
            break

        page = state["meeting_pages"][slug]
        page_url = page.get("full_url") or (SITE_BASE + page["url"])

        log.debug("  Fetching: %s", page_url)
        html = client.fetch_page(page_url)
        if html is None:
            if not client.dry_run:
                state["meeting_pages"][slug]["detail_fetched"] = True
                state["meeting_pages"][slug]["detail_error"] = "fetch_failed"
            continue

        soup = BeautifulSoup(html, "html.parser")

        # Extract meeting metadata
        _extract_fairfax_metadata(soup, state, slug)

        # Extract all PDF links from the detail page
        pdf_links = _extract_pdf_links(soup, page_url)
        page_pdfs = 0
        for link in pdf_links:
            _register_pdf(state, link["url"], "meeting_detail",
                          source_page=page["url"], link_text=link["text"])
            page_pdfs += 1

        state["meeting_pages"][slug]["detail_fetched"] = True
        state["meeting_pages"][slug]["pdfs_found"] = page_pdfs
        fetched += 1

        if fetched % 25 == 0:
            save_state(state)
            log.info("  Progress: %d/%d pages fetched", fetched, len(pages_to_fetch))

    state["stats"]["meeting_details_fetched"] = sum(
        1 for p in state["meeting_pages"].values() if p.get("detail_fetched")
    )
    log.info("Phase 1 complete: fetched %d meeting detail pages", fetched)

    if 1 not in state["phases_completed"]:
        state["phases_completed"].append(1)
    save_state(state)
    return state


def _extract_fairfax_metadata(soup: BeautifulSoup, state: dict, slug: str):
    """Extract meeting metadata from a Fairfax County detail page."""
    # Try to find title
    title = soup.find("h1") or soup.find("h2")
    if title:
        state["meeting_pages"][slug]["title"] = title.get_text(strip=True)

    # Look for structured metadata in the page content
    content_area = soup.find("div", class_=re.compile(r"field|content|body", re.I))
    if content_area:
        text = content_area.get_text()
        # Extract time
        time_match = re.search(r"(\d{1,2}:\d{2}\s*(?:a\.?m\.?|p\.?m\.?))", text, re.I)
        if time_match:
            state["meeting_pages"][slug]["time"] = time_match.group(1).strip()
        # Extract location
        loc_match = re.search(r"(?:Location|Place|Where)[:\s]+(.*?)(?:\n|$)", text, re.I)
        if loc_match:
            state["meeting_pages"][slug]["location"] = loc_match.group(1).strip()[:200]


# ---------------------------------------------------------------------------
# Phase 2: Crawl Committee & Budget Pages
# ---------------------------------------------------------------------------


def phase_2_committees_budget(client: FairfaxSession, state: dict,
                              category_filter: Optional[str] = None) -> dict:
    """Crawl committee and budget pages for additional PDF documents."""
    log.info("=" * 60)
    log.info("PHASE 2: Crawl Committee & Budget Pages")
    log.info("=" * 60)

    # --- Committee pages ---
    if category_filter is None or category_filter == "committees":
        committees_to_crawl = [
            (slug, info) for slug, info in state["committee_pages"].items()
            if not info.get("crawled")
        ]
        log.info("%d committee pages to crawl", len(committees_to_crawl))

        for slug, info in committees_to_crawl:
            if _shutdown_requested:
                break

            page_url = info.get("full_url") or (SITE_BASE + info["url"])
            log.info("  Committee: %s → %s", info.get("name", slug), page_url)

            html = client.fetch_page(page_url)
            if html is None:
                if not client.dry_run:
                    state["committee_pages"][slug]["crawled"] = True
                    state["committee_pages"][slug]["error"] = "fetch_failed"
                continue

            soup = BeautifulSoup(html, "html.parser")

            # Extract PDF links
            pdf_links = _extract_pdf_links(soup, page_url)
            page_pdfs = 0
            for link in pdf_links:
                _register_pdf(state, link["url"], "committee_page",
                              source_page=info["url"], link_text=link["text"],
                              category="committees")
                page_pdfs += 1

            # Look for sub-pages (yearly archives within committee pages)
            for a_tag in soup.find_all("a", href=True):
                href = a_tag["href"]
                if "committee" in href.lower() and ("meeting" in href.lower()
                        or re.search(r"/\d{4}/", href)):
                    sub_url = urllib.parse.urljoin(page_url, href)
                    sub_slug = slug + "_" + _slugify(href.split("/")[-1])[:20]
                    if sub_slug not in state["committee_pages"]:
                        state["committee_pages"][sub_slug] = {
                            "url": urllib.parse.urlparse(sub_url).path,
                            "full_url": sub_url,
                            "name": f"{info.get('name', slug)} - {a_tag.get_text(strip=True)[:50]}",
                            "parent": slug,
                            "crawled": False,
                        }

            state["committee_pages"][slug]["crawled"] = True
            state["committee_pages"][slug]["pdfs_found"] = page_pdfs
            state["stats"]["committee_pages_crawled"] = sum(
                1 for c in state["committee_pages"].values() if c.get("crawled")
            )

        # Crawl newly discovered sub-pages
        sub_pages = [
            (s, i) for s, i in state["committee_pages"].items()
            if not i.get("crawled") and i.get("parent")
        ]
        for slug, info in sub_pages:
            if _shutdown_requested:
                break

            page_url = info.get("full_url") or (SITE_BASE + info["url"])
            html = client.fetch_page(page_url)
            if html is None:
                state["committee_pages"][slug]["crawled"] = True
                continue

            soup = BeautifulSoup(html, "html.parser")
            pdf_links = _extract_pdf_links(soup, page_url)
            for link in pdf_links:
                _register_pdf(state, link["url"], "committee_subpage",
                              source_page=info["url"], link_text=link["text"],
                              category="committees")

            state["committee_pages"][slug]["crawled"] = True
            state["committee_pages"][slug]["pdfs_found"] = len(pdf_links)

    if _shutdown_requested:
        save_state(state)
        return state

    # --- Budget pages ---
    if category_filter is None or category_filter == "budget":
        budget_to_crawl = [
            (slug, info) for slug, info in state["budget_pages"].items()
            if not info.get("crawled")
        ]
        log.info("%d budget pages to crawl", len(budget_to_crawl))

        for slug, info in budget_to_crawl:
            if _shutdown_requested:
                break

            page_url = info.get("full_url") or (SITE_BASE + info["url"])
            log.info("  Budget: %s → %s", info.get("name", slug)[:40], page_url)

            html = client.fetch_page(page_url)
            if html is None:
                if not client.dry_run:
                    state["budget_pages"][slug]["crawled"] = True
                    state["budget_pages"][slug]["error"] = "fetch_failed"
                continue

            soup = BeautifulSoup(html, "html.parser")

            # Extract PDF links
            pdf_links = _extract_pdf_links(soup, page_url)
            page_pdfs = 0
            for link in pdf_links:
                _register_pdf(state, link["url"], "budget_page",
                              source_page=info["url"], link_text=link["text"],
                              category="budget")
                page_pdfs += 1

            state["budget_pages"][slug]["crawled"] = True
            state["budget_pages"][slug]["pdfs_found"] = page_pdfs
            state["stats"]["budget_pages_crawled"] = sum(
                1 for b in state["budget_pages"].values() if b.get("crawled")
            )

    log.info("Phase 2 complete:")
    log.info("  Committee pages crawled: %d", state["stats"].get("committee_pages_crawled", 0))
    log.info("  Budget pages crawled: %d", state["stats"].get("budget_pages_crawled", 0))
    log.info("  Total PDFs discovered: %d", state["stats"].get("pdfs_discovered", 0))

    if 2 not in state["phases_completed"]:
        state["phases_completed"].append(2)
    save_state(state)
    return state


# ---------------------------------------------------------------------------
# Phase 3: Download PDFs
# ---------------------------------------------------------------------------


def phase_3_download(client: FairfaxSession, state: dict,
                     category_filter: Optional[str] = None) -> dict:
    """Download all discovered PDFs with validation and retry."""
    log.info("=" * 60)
    log.info("PHASE 3: Download PDFs")
    log.info("=" * 60)

    PDF_DIR.mkdir(parents=True, exist_ok=True)
    # Create category subdirectories
    for cat in PDF_CATEGORIES:
        (PDF_DIR / cat).mkdir(parents=True, exist_ok=True)

    pending = {}
    for k, v in state["pdf_downloads"].items():
        if v.get("status") != "pending":
            continue
        if category_filter and v.get("category") != category_filter:
            continue
        pending[k] = v

    log.info("%d PDFs pending download (of %d total discovered)",
             len(pending), len(state["pdf_downloads"]))

    if client.dry_run:
        log.info("[DRY RUN] Would download %d PDFs to %s", len(pending), PDF_DIR)
        # Show breakdown by category
        cats = {}
        for info in pending.values():
            cat = info.get("category", "other")
            cats[cat] = cats.get(cat, 0) + 1
        for cat, count in sorted(cats.items()):
            log.info("  %s: %d", cat, count)
        for key, info in list(pending.items())[:10]:
            log.info("  %s → %s", info["filename"], info["url"][:80])
        if len(pending) > 10:
            log.info("  ... and %d more", len(pending) - 10)
        return state

    downloaded = 0
    failed = 0

    for key, info in pending.items():
        if _shutdown_requested:
            break

        url = info["url"]
        filename = info["filename"]
        category = info.get("category", "other")
        filepath = PDF_DIR / category / filename

        # Check if already downloaded
        if filepath.exists() and filepath.stat().st_size >= MIN_PDF_SIZE:
            state["pdf_downloads"][key]["status"] = "downloaded"
            state["pdf_downloads"][key]["filepath"] = str(filepath)
            state["pdf_downloads"][key]["file_size"] = filepath.stat().st_size
            downloaded += 1
            continue

        success = _download_pdf(client.session, url, filepath)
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

        if (downloaded + failed) % 25 == 0:
            save_state(state)
            log.info("  Progress: %d downloaded, %d failed", downloaded, failed)

    state["stats"]["pdfs_downloaded"] = sum(
        1 for v in state["pdf_downloads"].values() if v.get("status") == "downloaded"
    )
    state["stats"]["pdfs_failed"] = sum(
        1 for v in state["pdf_downloads"].values() if v.get("status") == "failed"
    )

    log.info("Phase 3 complete: %d downloaded, %d failed this run",
             downloaded, failed)
    log.info("  Totals: %d downloaded, %d failed, %d pending",
             state["stats"]["pdfs_downloaded"],
             state["stats"]["pdfs_failed"],
             sum(1 for v in state["pdf_downloads"].values() if v.get("status") == "pending"))

    if 3 not in state["phases_completed"]:
        state["phases_completed"].append(3)
    save_state(state)
    return state


# ---------------------------------------------------------------------------
# Phase 4: Assemble Output JSON
# ---------------------------------------------------------------------------


def phase_4_assemble(state: dict) -> dict:
    """Compile structured output JSON from collected data."""
    log.info("=" * 60)
    log.info("PHASE 4: Assemble Output JSON")
    log.info("=" * 60)

    output = {
        "metadata": {
            "municipality": "Fairfax County, VA",
            "source": "fairfaxcounty.gov (Drupal CMS)",
            "site_base": SITE_BASE,
            "generated_at": datetime.now().isoformat(),
            "stats": dict(state["stats"]),
        },
        "meetings": [],
        "committees": [],
        "budget_docs": [],
        "documents_by_category": {},
    }

    # Meetings with download status
    for slug, page in state["meeting_pages"].items():
        meeting_record = dict(page)
        meeting_record.pop("detail_fetched", None)
        meeting_record.pop("detail_error", None)

        # Find associated PDFs
        associated = []
        for pdf_key, pdf_info in state["pdf_downloads"].items():
            if pdf_info.get("source_page") == page.get("url"):
                associated.append({
                    "url": pdf_info.get("url", ""),
                    "filename": pdf_info.get("filename", ""),
                    "status": pdf_info.get("status", ""),
                    "category": pdf_info.get("category", ""),
                    "file_size": pdf_info.get("file_size"),
                    "link_text": pdf_info.get("link_text", ""),
                })
        meeting_record["documents"] = associated
        output["meetings"].append(meeting_record)

    # Sort meetings by date descending
    output["meetings"].sort(
        key=lambda m: m.get("date", ""),
        reverse=True,
    )

    # Committee data
    for slug, info in state["committee_pages"].items():
        if info.get("parent"):
            continue  # Skip sub-pages, include in parent
        committee_record = dict(info)
        committee_record.pop("crawled", None)
        committee_record.pop("error", None)

        # Find sub-pages
        sub_pages = [
            dict(si) for s, si in state["committee_pages"].items()
            if si.get("parent") == slug
        ]
        committee_record["sub_pages"] = len(sub_pages)

        # Count associated PDFs
        associated_pdfs = sum(
            1 for pdf_info in state["pdf_downloads"].values()
            if pdf_info.get("source_page", "").startswith(info.get("url", "___"))
            or pdf_info.get("category") == "committees"
        )
        committee_record["pdf_count"] = associated_pdfs
        output["committees"].append(committee_record)

    # Budget documents
    for slug, info in state["budget_pages"].items():
        budget_record = dict(info)
        budget_record.pop("crawled", None)
        budget_record.pop("error", None)
        output["budget_docs"].append(budget_record)

    # Documents by category summary
    for cat in PDF_CATEGORIES:
        cat_docs = [
            {
                "url": v.get("url", ""),
                "filename": v.get("filename", ""),
                "status": v.get("status", ""),
                "file_size": v.get("file_size"),
            }
            for v in state["pdf_downloads"].values()
            if v.get("category") == cat
        ]
        output["documents_by_category"][cat] = {
            "count": len(cat_docs),
            "downloaded": sum(1 for d in cat_docs if d["status"] == "downloaded"),
            "failed": sum(1 for d in cat_docs if d["status"] == "failed"),
            "pending": sum(1 for d in cat_docs if d["status"] == "pending"),
        }

    # Write output
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2, default=str)

    log.info("Output written to %s", OUTPUT_FILE)
    log.info("  %d meetings, %d committees, %d budget pages",
             len(output["meetings"]),
             len(output["committees"]),
             len(output["budget_docs"]))
    for cat, summary in output["documents_by_category"].items():
        if summary["count"] > 0:
            log.info("  %s: %d total (%d downloaded)",
                     cat, summary["count"], summary["downloaded"])

    if 4 not in state["phases_completed"]:
        state["phases_completed"].append(4)
    save_state(state)
    return state


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------


def _print_summary(state: dict):
    """Print a summary of the current state."""
    stats = state["stats"]
    print("\n" + "=" * 60)
    print("FAIRFAX COUNTY MEETING CRAWL SUMMARY")
    print("=" * 60)
    print(f"  Meeting Pages:      {stats.get('meeting_pages_discovered', len(state['meeting_pages']))}")
    print(f"  Details Fetched:    {stats.get('meeting_details_fetched', 0)}")
    print(f"  Committee Pages:    {len(state['committee_pages'])}")
    print(f"  Budget Pages:       {len(state['budget_pages'])}")
    print(f"  Committees Crawled: {stats.get('committee_pages_crawled', 0)}")
    print(f"  Budget Crawled:     {stats.get('budget_pages_crawled', 0)}")
    print(f"  PDFs Discovered:    {stats.get('pdfs_discovered', 0)}")
    print(f"  PDFs Downloaded:    {stats.get('pdfs_downloaded', 0)}")
    print(f"  PDFs Failed:        {stats.get('pdfs_failed', 0)}")
    pending = sum(1 for v in state["pdf_downloads"].values() if v.get("status") == "pending")
    print(f"  PDFs Pending:       {pending}")

    # Category breakdown
    cats = {}
    for v in state["pdf_downloads"].values():
        cat = v.get("category", "other")
        cats[cat] = cats.get(cat, 0) + 1
    if cats:
        print("  --- By Category ---")
        for cat in sorted(cats):
            print(f"    {cat:20s} {cats[cat]}")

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
        description="Fairfax County VA Meeting Crawler",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                                # all phases
  %(prog)s --phase discover               # discover meeting pages only
  %(prog)s --start-year 2024              # recent only
  %(prog)s --category budget              # budget docs only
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
        "--start-year",
        type=int,
        help="Only discover meetings from this year onward (default: 2020)",
    )
    parser.add_argument(
        "--category",
        choices=list(PDF_CATEGORIES.keys()),
        help="Filter to a specific document category",
    )
    parser.add_argument(
        "--discover-only",
        action="store_true",
        help="Run phases 0-2 only (discover + details + committees, don't download)",
    )
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Run phase 3 only (download previously discovered PDFs)",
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
    client = FairfaxSession(dry_run=args.dry_run)

    try:
        # Determine which phases to run
        if args.phase:
            phase_num = PHASE_NAMES[args.phase]
            phases_to_run = [phase_num]
        elif args.download_only:
            phases_to_run = [3]
        elif args.discover_only:
            phases_to_run = [0, 1, 2]
        else:
            phases_to_run = [0, 1, 2, 3, 4]

        log.info("Fairfax County Meeting Crawler")
        log.info("Phases to run: %s", phases_to_run)
        if args.start_year:
            log.info("Start year filter: %d", args.start_year)
        if args.category:
            log.info("Category filter: %s", args.category)
        if args.dry_run:
            log.info("DRY RUN MODE — no HTTP requests will be made")

        # Execute phases
        for phase in phases_to_run:
            if _shutdown_requested:
                log.warning("Shutdown requested — stopping before phase %d", phase)
                break

            if phase == 0:
                state = phase_0_discover(client, state,
                                         start_year=args.start_year)
            elif phase == 1:
                state = phase_1_details(client, state,
                                        category_filter=args.category)
            elif phase == 2:
                state = phase_2_committees_budget(client, state,
                                                  category_filter=args.category)
            elif phase == 3:
                state = phase_3_download(client, state,
                                         category_filter=args.category)
            elif phase == 4:
                state = phase_4_assemble(state)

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
