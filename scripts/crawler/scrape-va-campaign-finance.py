#!/usr/bin/env python3
"""Virginia Campaign Finance Data Pipeline.

Downloads and parses ALL Virginia campaign finance data from the State Board
of Elections (SBE) nightly CSV bulk data dumps, organized by year and office
type with incremental nightly sync support.

Data source: Virginia State Board of Elections
URL: https://apps.elections.virginia.gov/SBE_CSV/CF/
Coverage: All candidates — federal, state, and local/municipal races

Five phases:
  1. Discovery    — Parse IIS directory listing for YYYY_MM/ directories
  2. Download     — Fetch CSV files to raw/ cache (skip if cached)
  3. Parse/Classify — Parse CSVs, classify committees by office type
  4. Organize     — Write classified records to by-year/{YYYY}/{category}/
  5. Donor Assembly — Build deduplicated donor index from ScheduleA

Also includes a VPAP headless scraping module (VPAPClient) for cross-referencing.

Usage:
  python3 scrape-va-campaign-finance.py --full           # download all ~190 dirs
  python3 scrape-va-campaign-finance.py --sync           # incremental nightly sync
  python3 scrape-va-campaign-finance.py --year 2024      # specific year only
  python3 scrape-va-campaign-finance.py --locality arlington  # filter to locality
  python3 scrape-va-campaign-finance.py --vpap-only      # VPAP scraping only
  python3 scrape-va-campaign-finance.py --donors-only    # donor assembly only
  python3 scrape-va-campaign-finance.py --phase 1        # run specific phase
  python3 scrape-va-campaign-finance.py --dry-run        # preview without download
  python3 scrape-va-campaign-finance.py --verbose        # verbose logging
"""

import argparse
import csv
import io
import json
import os
import random
import re
import signal
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths & Constants
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent.parent
BASE_DIR = str(ROOT / "campaign-finance")
RAW_DIR = os.path.join(BASE_DIR, "raw")
BY_YEAR_DIR = os.path.join(BASE_DIR, "by-year")
DONORS_DIR = os.path.join(BASE_DIR, "donors")
VPAP_DIR = os.path.join(BASE_DIR, "vpap")
STATE_FILE = os.path.join(BASE_DIR, "state.json")

SBE_BASE_URL = "https://apps.elections.virginia.gov/SBE_CSV/CF/"

# CSV files expected in each monthly directory
SBE_CSV_FILES = [
    "Report.csv",
    "ScheduleA.csv",
    "ScheduleB.csv",
    "ScheduleC.csv",
    "ScheduleD.csv",
    "ScheduleE.csv",
    "ScheduleF.csv",
    "ScheduleG.csv",
    "ScheduleH.csv",
    "ScheduleI.csv",
]

FETCH_DELAY = 0.75  # seconds between SBE requests
VPAP_DELAY_MIN = 3.0
VPAP_DELAY_MAX = 7.0
MAX_RETRIES = 3

TODAY = date.today().isoformat()

VERBOSE = False

# ---------------------------------------------------------------------------
# User-Agent Pool (realistic browser UAs for Akamai CDN bypass)
# ---------------------------------------------------------------------------

USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 OPR/114.0.0.0",
]


def _random_ua():
    return random.choice(USER_AGENTS)


# ---------------------------------------------------------------------------
# Office Classification
# ---------------------------------------------------------------------------

OFFICE_PATTERNS = [
    (re.compile(r"Governor", re.IGNORECASE), "statewide"),
    (re.compile(r"Lieutenant\s+Governor", re.IGNORECASE), "statewide"),
    (re.compile(r"Attorney\s+General", re.IGNORECASE), "statewide"),
    (re.compile(r"United\s+States\s+Senator", re.IGNORECASE), "federal"),
    (re.compile(r"Member.*Congress", re.IGNORECASE), "federal"),
    (re.compile(r"U\.?S\.?\s+(?:House|Rep)", re.IGNORECASE), "federal"),
    (re.compile(r"Member\s+House\s+of\s+Delegates", re.IGNORECASE), "state-legislature"),
    (re.compile(r"House\s+of\s+Delegates", re.IGNORECASE), "state-legislature"),
    (re.compile(r"State\s+Senat(?:e|or)", re.IGNORECASE), "state-legislature"),
    (re.compile(r"Board\s+of\s+Supervisors", re.IGNORECASE), "county"),
    (re.compile(r"County\s+(?:Board|Chair|Executive|Administrator)", re.IGNORECASE), "county"),
    (re.compile(r"Commonwealth.?s?\s+Attorney", re.IGNORECASE), "county"),
    (re.compile(r"Sheriff", re.IGNORECASE), "county"),
    (re.compile(r"Clerk\s+of\s+(?:the\s+)?(?:Circuit\s+)?Court", re.IGNORECASE), "county"),
    (re.compile(r"Commissioner\s+of\s+(?:the\s+)?Revenue", re.IGNORECASE), "county"),
    (re.compile(r"Treasurer", re.IGNORECASE), "county"),
    (re.compile(r"City\s+Council", re.IGNORECASE), "city"),
    (re.compile(r"Mayor", re.IGNORECASE), "city"),
    (re.compile(r"Vice\s+Mayor", re.IGNORECASE), "city"),
    (re.compile(r"Town\s+Council", re.IGNORECASE), "city"),
    (re.compile(r"School\s+Board", re.IGNORECASE), "school-board"),
    (re.compile(r"Soil\s+and\s+Water", re.IGNORECASE), "special-district"),
    (re.compile(r"Conservation\s+District", re.IGNORECASE), "special-district"),
]


def classify_office(office_sought, is_local="", is_statewide="", is_ga=""):
    """Classify an office into a category.

    Uses OfficeSought text and boolean flag fields from Report.csv.
    """
    if not office_sought:
        # Fall back to boolean fields
        if is_statewide and is_statewide.upper() in ("TRUE", "Y", "1", "YES"):
            return "statewide"
        if is_ga and is_ga.upper() in ("TRUE", "Y", "1", "YES"):
            return "state-legislature"
        if is_local and is_local.upper() in ("TRUE", "Y", "1", "YES"):
            return "other"
        return "other"

    for pattern, category in OFFICE_PATTERNS:
        if pattern.search(office_sought):
            return category

    # Fall back to boolean fields
    if is_statewide and is_statewide.upper() in ("TRUE", "Y", "1", "YES"):
        return "statewide"
    if is_ga and is_ga.upper() in ("TRUE", "Y", "1", "YES"):
        return "state-legislature"
    if is_local and is_local.upper() in ("TRUE", "Y", "1", "YES"):
        return "other"

    return "other"


SBE_DIR_RE = re.compile(r"^\d{4}(?:_\d{2})?$")


def _is_sbe_dir(name):
    """Check if a name matches YYYY or YYYY_MM format."""
    return bool(SBE_DIR_RE.match(name))


def _dir_year(dirname):
    """Extract the year from a directory name (YYYY or YYYY_MM)."""
    return dirname[:4]


def _dir_matches_year(dirname, year):
    """Check if a directory name belongs to a year."""
    return dirname == year or dirname.startswith(year + "_")


def _list_raw_dirs(year_filter=None):
    """List all raw directories, optionally filtered by year."""
    if not os.path.isdir(RAW_DIR):
        return []
    dirs = sorted([d for d in os.listdir(RAW_DIR)
                   if os.path.isdir(os.path.join(RAW_DIR, d)) and _is_sbe_dir(d)])
    if year_filter:
        dirs = [d for d in dirs if _dir_matches_year(d, year_filter)]
    return dirs


def normalize_locality(city_field, office_sought=""):
    """Extract and normalize a locality name for directory organization."""
    name = ""
    if city_field:
        name = city_field.strip()
    if not name and office_sought:
        # Try to extract locality from office text, e.g. "Board of Supervisors - Arlington"
        m = re.search(r"[-–—]\s*(.+?)(?:\s*County|\s*City)?\s*$", office_sought)
        if m:
            name = m.group(1).strip()

    if not name:
        return ""

    # Normalize to filesystem-safe slug
    slug = name.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def log(msg, level="INFO"):
    """Print a log message."""
    if level == "DEBUG" and not VERBOSE:
        return
    print(msg, flush=True)


# ---------------------------------------------------------------------------
# Signal Handling & Atomic State
# ---------------------------------------------------------------------------

_shutting_down = False
_current_state = None


def _signal_handler(signum, frame):
    """Handle SIGINT/SIGTERM: save state and exit gracefully."""
    global _shutting_down
    if _shutting_down:
        log("Force quit", "WARN")
        sys.exit(1)
    _shutting_down = True
    log("\nInterrupted — saving state...")
    if _current_state is not None:
        save_state(_current_state)
    log("State saved. Exiting.")
    sys.exit(0)


def save_state(state):
    """Atomic state save: write to .tmp then os.replace()."""
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    tmp_path = STATE_FILE + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, default=str)
        os.replace(tmp_path, STATE_FILE)
    except Exception as e:
        log("  Error saving state: %s" % e, "ERROR")


def load_state():
    """Load sync state from disk."""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            log("  Warning: corrupt state file, starting fresh")
    return {}


# ---------------------------------------------------------------------------
# HTTP Helpers
# ---------------------------------------------------------------------------

SSL_CTX = ssl.create_default_context()


def _build_opener():
    return urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=SSL_CTX)
    )


_opener = _build_opener()


def fetch_url(url, decode="latin-1", timeout=30):
    """Fetch a URL with browser UA. Returns decoded text.

    Implements exponential backoff on 429/503.
    """
    for attempt in range(MAX_RETRIES):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": _random_ua(),
                "Accept": "text/html,application/xhtml+xml,*/*",
                "Accept-Language": "en-US,en;q=0.9",
            })
            resp = _opener.open(req, timeout=timeout)
            raw = resp.read()
            # Try requested encoding first, fall back to utf-8
            try:
                return raw.decode(decode)
            except (UnicodeDecodeError, LookupError):
                return raw.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and attempt < MAX_RETRIES - 1:
                wait = (2 ** attempt)
                log("  HTTP %d, retrying in %ds..." % (e.code, wait), "DEBUG")
                time.sleep(wait)
                continue
            raise
        except (urllib.error.URLError, OSError) as e:
            if attempt < MAX_RETRIES - 1:
                wait = (2 ** attempt)
                log("  Network error (%s), retrying in %ds..." % (e, wait), "DEBUG")
                time.sleep(wait)
                continue
            raise
    return None


def download_file(url, local_path, decode=None, timeout=60):
    """Download a file to local_path. Atomic: download to .tmp, rename on success.

    If decode is set, decode and write as text. Otherwise write as bytes.
    Returns file size on success, None on failure.
    """
    tmp_path = local_path + ".tmp"
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": _random_ua(),
            "Accept": "*/*",
        })
        resp = _opener.open(req, timeout=timeout)
        raw = resp.read()

        os.makedirs(os.path.dirname(local_path), exist_ok=True)

        if decode:
            try:
                text = raw.decode(decode)
            except (UnicodeDecodeError, LookupError):
                text = raw.decode("utf-8", errors="replace")
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(text)
        else:
            with open(tmp_path, "wb") as f:
                f.write(raw)

        os.replace(tmp_path, local_path)
        return len(raw)

    except Exception as e:
        log("  Download error: %s -> %s" % (url[:80], e), "DEBUG")
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        return None


# ---------------------------------------------------------------------------
# IIS Directory Listing Parser
# ---------------------------------------------------------------------------

class IISDirectoryParser(HTMLParser):
    """Parse an IIS directory listing page to extract directory/file links."""

    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            d = dict(attrs)
            href = d.get("href", "")
            if href:
                self.links.append(href)


def parse_directory_listing(html):
    """Parse IIS directory listing HTML. Returns list of directory names.

    Handles two formats found on the SBE site:
    - Absolute paths: /SBE_CSV/CF/2024_01/ -> 2024_01
    - Relative paths: 2024_01/ -> 2024_01
    - Yearly dirs (1999-2011): /SBE_CSV/CF/2005/ -> 2005
    """
    parser = IISDirectoryParser()
    parser.feed(html)

    directories = []
    for link in parser.links:
        # Strip trailing slash
        link = link.rstrip("/")

        # Extract the last path component from absolute paths
        if "/" in link:
            link = link.rsplit("/", 1)[-1]

        # Skip parent directory and empty links
        if not link or link.startswith("?") or link == "SBE_CSV":
            continue

        # Match YYYY_MM (monthly) or YYYY (yearly) patterns
        if re.match(r"^\d{4}_\d{2}$", link) or re.match(r"^\d{4}$", link):
            directories.append(link)

    return sorted(directories)


# ---------------------------------------------------------------------------
# Phase 1: Discovery
# ---------------------------------------------------------------------------

def phase_discovery(state, year_filter=None, dry_run=False):
    """Discover available monthly directories on the SBE CSV site."""
    log("=" * 60)
    log("PHASE 1: Discovery")
    log("  Source: %s" % SBE_BASE_URL)
    log("=" * 60)

    html = fetch_url(SBE_BASE_URL, decode="utf-8")
    if not html:
        log("  ERROR: Could not fetch directory listing from SBE")
        return []

    directories = parse_directory_listing(html)

    if year_filter:
        # Match both YYYY and YYYY_MM formats
        directories = [d for d in directories
                       if d == year_filter or d.startswith(year_filter + "_")]

    log("  Found %d monthly directories" % len(directories))
    if directories:
        log("  Range: %s to %s" % (directories[0], directories[-1]))

    if dry_run:
        log("\n  [DRY RUN] Directories that would be processed:")
        for d in directories:
            cached = os.path.exists(os.path.join(RAW_DIR, d))
            status = "cached" if cached else "NEW"
            log("    %s [%s]" % (d, status))

    return directories


# ---------------------------------------------------------------------------
# Phase 2: Download
# ---------------------------------------------------------------------------

def phase_download(directories, state, dry_run=False):
    """Download CSV files for each directory to raw/ cache."""
    log("")
    log("=" * 60)
    log("PHASE 2: Download")
    log("=" * 60)

    total_downloaded = 0
    total_skipped = 0
    total_errors = 0

    for i, dirname in enumerate(directories):
        if _shutting_down:
            break

        dir_path = os.path.join(RAW_DIR, dirname)
        dir_url = SBE_BASE_URL + dirname + "/"

        # Check if fully cached
        all_cached = True
        for csv_name in SBE_CSV_FILES:
            fpath = os.path.join(dir_path, csv_name)
            if not os.path.exists(fpath) or os.path.getsize(fpath) == 0:
                all_cached = False
                break

        if all_cached and dirname in state:
            log("  [%d/%d] %s — cached" % (i + 1, len(directories), dirname), "DEBUG")
            total_skipped += 1
            continue

        log("  [%d/%d] %s" % (i + 1, len(directories), dirname))
        os.makedirs(dir_path, exist_ok=True)

        dir_files = {}
        for csv_name in SBE_CSV_FILES:
            fpath = os.path.join(dir_path, csv_name)
            if os.path.exists(fpath) and os.path.getsize(fpath) > 0:
                dir_files[csv_name] = os.path.getsize(fpath)
                log("    %s — cached (%d bytes)" % (csv_name, dir_files[csv_name]), "DEBUG")
                continue

            if dry_run:
                log("    %s — would download" % csv_name)
                continue

            csv_url = dir_url + csv_name
            size = download_file(csv_url, fpath, decode="latin-1")

            if size is not None:
                dir_files[csv_name] = size
                total_downloaded += 1
                log("    %s — %d bytes" % (csv_name, size), "DEBUG")
            else:
                # Some months may not have all schedule types
                log("    %s — not available" % csv_name, "DEBUG")
                total_errors += 1

            time.sleep(FETCH_DELAY)

        # Update state
        state[dirname] = {
            "last_downloaded": datetime.now().isoformat(),
            "file_sizes": dir_files,
        }
        save_state(state)

    log("\n  Download complete: %d new files, %d cached, %d errors" %
        (total_downloaded, total_skipped, total_errors))


# ---------------------------------------------------------------------------
# Phase 3: Parse & Classify
# ---------------------------------------------------------------------------

def _read_csv(filepath):
    """Read a CSV file with DictReader. Handles latin-1 encoded SBE CSVs.

    Returns list of dicts (rows). Returns empty list on error.
    """
    if not os.path.exists(filepath):
        return []
    try:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        # Clean BOM if present
        if text.startswith("\ufeff"):
            text = text[1:]
        reader = csv.DictReader(io.StringIO(text))
        rows = []
        for row in reader:
            rows.append(dict(row))
        return rows
    except Exception as e:
        log("  Warning: error reading %s: %s" % (filepath, e))
        return []


def _get(row, *keys, default=""):
    """Get the first non-empty value from a row dict, trying multiple key names."""
    for key in keys:
        val = row.get(key, "")
        if val and str(val).strip():
            return str(val).strip()
        # Try case-insensitive match
        for k, v in row.items():
            if k is not None and k.lower() == key.lower() and v and str(v).strip():
                return str(v).strip()
    return default


def phase_parse(directories, locality_filter=None, dry_run=False):
    """Parse CSVs and classify committees by office type.

    Returns a dict: {committee_code: committee_record} with all schedule data attached.
    """
    log("")
    log("=" * 60)
    log("PHASE 3: Parse & Classify")
    log("=" * 60)

    committees = {}  # committee_code -> record
    total_reports = 0
    total_schedule_a = 0
    total_schedule_d = 0

    for dirname in directories:
        dir_path = os.path.join(RAW_DIR, dirname)
        if not os.path.isdir(dir_path):
            continue

        # Parse Report.csv (committee/candidate master)
        # Also builds ReportId -> CommitteeCode lookup for schedule files
        report_path = os.path.join(dir_path, "Report.csv")
        reports = _read_csv(report_path)
        report_to_committee = {}  # ReportId -> CommitteeCode

        for row in reports:
            code = _get(row, "CommitteeCode", "Committee_Code", "committeecode")
            if not code:
                continue

            report_id = _get(row, "ReportId", "Report_Id", "reportid")
            if report_id:
                report_to_committee[report_id] = code

            candidate = _get(row, "CandidateName", "Candidate_Name", "candidatename")
            committee_name = _get(row, "CommitteeName", "Committee_Name", "committeename")
            office = _get(row, "OfficeSought", "Office_Sought", "officesought")
            is_local = _get(row, "IsLocal", "Is_Local", "islocal")
            is_statewide = _get(row, "IsStateWide", "Is_StateWide", "isstatewide")
            is_ga = _get(row, "IsGeneralAssembly", "Is_GeneralAssembly", "isgeneralassembly")
            city = _get(row, "City", "city")
            report_year = _get(row, "ReportYear", "Report_Year", "reportyear")
            filing_date = _get(row, "FilingDate", "Filing_Date", "filingdate")

            category = classify_office(office, is_local, is_statewide, is_ga)
            locality = normalize_locality(city, office)

            if locality_filter and locality and locality != locality_filter:
                continue

            # Year from dirname (YYYY or YYYY_MM)
            year = _dir_year(dirname)

            if code not in committees:
                committees[code] = {
                    "committee_code": code,
                    "candidate_name": candidate,
                    "committee_name": committee_name,
                    "office_sought": office,
                    "category": category,
                    "locality": locality,
                    "city": city,
                    "is_local": is_local,
                    "is_statewide": is_statewide,
                    "is_general_assembly": is_ga,
                    "years": set(),
                    "source_dirs": [],
                    "reports": [],
                    "schedule_a": [],  # contributions
                    "schedule_b": [],  # in-kind
                    "schedule_c": [],  # other receipts
                    "schedule_d": [],  # expenditures
                    "schedule_e": [],  # loans
                    "schedule_f": [],  # debts
                }

            committees[code]["years"].add(year)
            committees[code]["source_dirs"].append(dirname)
            committees[code]["reports"].append({
                "source_dir": dirname,
                "report_year": report_year,
                "filing_date": filing_date,
                **{k: v for k, v in row.items() if v and k is not None},
            })
            total_reports += 1

        # Parse schedule files and attach to committees via ReportId lookup
        schedule_map = {
            "ScheduleA.csv": "schedule_a",
            "ScheduleB.csv": "schedule_b",
            "ScheduleC.csv": "schedule_c",
            "ScheduleD.csv": "schedule_d",
            "ScheduleE.csv": "schedule_e",
            "ScheduleF.csv": "schedule_f",
        }

        for csv_name, field_name in schedule_map.items():
            sched_path = os.path.join(dir_path, csv_name)
            rows = _read_csv(sched_path)
            for row in rows:
                # Schedule files use ReportId as foreign key to Report.csv
                report_id = _get(row, "ReportId", "Report_Id", "reportid")
                code = report_to_committee.get(report_id, "")
                if not code or code not in committees:
                    continue
                if locality_filter:
                    loc = committees[code].get("locality", "")
                    if loc and loc != locality_filter:
                        continue
                record = {"source_dir": dirname}
                record.update({k: v for k, v in row.items() if v and k is not None})
                committees[code][field_name].append(record)

                if field_name == "schedule_a":
                    total_schedule_a += 1
                elif field_name == "schedule_d":
                    total_schedule_d += 1

    # Convert sets to lists for JSON serialization
    for code, comm in committees.items():
        comm["years"] = sorted(comm["years"])
        # Deduplicate source dirs
        comm["source_dirs"] = sorted(set(comm["source_dirs"]))

    # Category summary
    by_category = {}
    for code, comm in committees.items():
        cat = comm["category"]
        by_category[cat] = by_category.get(cat, 0) + 1

    log("\n  Parsed %d committees from %d report records" %
        (len(committees), total_reports))
    log("  Contributions (ScheduleA): %d" % total_schedule_a)
    log("  Expenditures (ScheduleD): %d" % total_schedule_d)
    log("\n  By category:")
    for cat in sorted(by_category.keys()):
        log("    %-20s %d" % (cat, by_category[cat]))

    return committees


# ---------------------------------------------------------------------------
# Phase 4: Organize
# ---------------------------------------------------------------------------

def phase_organize(committees, dry_run=False):
    """Write classified records to by-year/{YYYY}/{category}/ as JSON."""
    log("")
    log("=" * 60)
    log("PHASE 4: Organize")
    log("=" * 60)

    files_written = 0

    for code, comm in committees.items():
        if _shutting_down:
            break

        category = comm["category"]
        locality = comm.get("locality", "")

        for year in comm["years"]:
            # Build output path
            if locality:
                out_dir = os.path.join(BY_YEAR_DIR, year, category, locality)
            else:
                out_dir = os.path.join(BY_YEAR_DIR, year, category)

            if dry_run:
                log("  Would write: %s/%s.json" % (out_dir, code), "DEBUG")
                continue

            os.makedirs(out_dir, exist_ok=True)

            # Filter records to this year (handles both YYYY and YYYY_MM dirs)
            def _in_year(r):
                return _dir_matches_year(r.get("source_dir", ""), year)

            record = {
                "committee_code": comm["committee_code"],
                "candidate_name": comm["candidate_name"],
                "committee_name": comm["committee_name"],
                "office_sought": comm["office_sought"],
                "category": category,
                "locality": locality,
                "city": comm.get("city", ""),
                "year": year,
                "reports": [r for r in comm["reports"] if _in_year(r)],
                "contributions": [r for r in comm["schedule_a"] if _in_year(r)],
                "in_kind": [r for r in comm["schedule_b"] if _in_year(r)],
                "other_receipts": [r for r in comm["schedule_c"] if _in_year(r)],
                "expenditures": [r for r in comm["schedule_d"] if _in_year(r)],
                "loans": [r for r in comm["schedule_e"] if _in_year(r)],
                "debts": [r for r in comm["schedule_f"] if _in_year(r)],
            }

            # Compute summary stats
            total_contributions = 0.0
            total_expenditures = 0.0
            for c in record["contributions"]:
                try:
                    amt = float(re.sub(r"[^\d.]", "", _get(c, "Amount", "amount", default="0")))
                    total_contributions += amt
                except (ValueError, TypeError):
                    pass
            for e in record["expenditures"]:
                try:
                    amt = float(re.sub(r"[^\d.]", "", _get(e, "Amount", "amount", default="0")))
                    total_expenditures += amt
                except (ValueError, TypeError):
                    pass

            record["summary"] = {
                "total_contributions": round(total_contributions, 2),
                "total_expenditures": round(total_expenditures, 2),
                "num_contributions": len(record["contributions"]),
                "num_expenditures": len(record["expenditures"]),
            }

            # Write JSON
            out_path = os.path.join(out_dir, "%s.json" % code)
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(record, f, indent=2, ensure_ascii=False)
            files_written += 1

    log("  Wrote %d committee JSON files" % files_written)


# ---------------------------------------------------------------------------
# Phase 5: Donor Assembly
# ---------------------------------------------------------------------------

def phase_donors(committees, dry_run=False):
    """Build deduplicated donor index from ScheduleA records."""
    log("")
    log("=" * 60)
    log("PHASE 5: Donor Assembly")
    log("=" * 60)

    donors = {}  # dedup_key -> donor record

    for code, comm in committees.items():
        for contribution in comm.get("schedule_a", []):
            last_name = _get(contribution, "LastOrCompanyName", "Last_Name",
                             "LastName", "lastorcompanyname", default="").strip()
            first_name = _get(contribution, "FirstName", "First_Name",
                              "firstname", default="").strip()
            zip_code = _get(contribution, "Zip", "ZipCode", "zip",
                            "Zip5", default="").strip()[:5]
            employer = _get(contribution, "NameOfEmployer", "Employer",
                            "nameofemployer", default="")
            amount_str = _get(contribution, "Amount", "amount", default="0")
            trans_date = _get(contribution, "TransactionDate", "Transaction_Date",
                              "transactiondate", default="")

            if not last_name:
                continue

            # Build dedup key: normalized(last + first + zip5)
            key_parts = []
            key_parts.append(re.sub(r"[^a-z]", "", last_name.lower()))
            key_parts.append(re.sub(r"[^a-z]", "", first_name.lower()))
            key_parts.append(zip_code)
            dedup_key = "|".join(key_parts)

            try:
                amount = float(re.sub(r"[^\d.]", "", amount_str))
            except (ValueError, TypeError):
                amount = 0.0

            if dedup_key not in donors:
                donors[dedup_key] = {
                    "last_name": last_name,
                    "first_name": first_name,
                    "zip": zip_code,
                    "employer": employer,
                    "total_given": 0.0,
                    "num_contributions": 0,
                    "recipients": {},
                    "transaction_dates": [],
                }

            d = donors[dedup_key]
            d["total_given"] += amount
            d["num_contributions"] += 1
            if trans_date:
                d["transaction_dates"].append(trans_date)
            if employer and not d["employer"]:
                d["employer"] = employer

            # Track recipients
            recipient_key = comm.get("candidate_name", "") or comm.get("committee_name", "")
            if recipient_key:
                if recipient_key not in d["recipients"]:
                    d["recipients"][recipient_key] = {
                        "committee_code": code,
                        "total": 0.0,
                        "count": 0,
                    }
                d["recipients"][recipient_key]["total"] += amount
                d["recipients"][recipient_key]["count"] += 1

    # Round totals and limit transaction dates
    for key, d in donors.items():
        d["total_given"] = round(d["total_given"], 2)
        # Sort and deduplicate dates
        d["transaction_dates"] = sorted(set(d["transaction_dates"]))
        # Convert recipients dict to list
        d["recipients"] = sorted(
            [{"name": name, **info} for name, info in d["recipients"].items()],
            key=lambda x: -x["total"]
        )
        for r in d["recipients"]:
            r["total"] = round(r["total"], 2)

    # Sort donors by total given (descending)
    donor_list = sorted(donors.values(), key=lambda x: -x["total_given"])

    log("  Unique donors: %d" % len(donor_list))
    if donor_list:
        top = donor_list[:5]
        log("  Top 5 donors:")
        for d in top:
            log("    %s, %s — $%s (%d contributions)" %
                (d["last_name"], d["first_name"],
                 "{:,.2f}".format(d["total_given"]), d["num_contributions"]))

    if not dry_run:
        os.makedirs(DONORS_DIR, exist_ok=True)
        donor_index = {
            "schema": "wecanvote-va-donor-index-v1",
            "generated": TODAY,
            "total_donors": len(donor_list),
            "donors": donor_list,
        }
        out_path = os.path.join(DONORS_DIR, "donor-index.json")
        tmp_path = out_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(donor_index, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, out_path)
        log("  Wrote %s" % out_path)

    return donor_list


# ---------------------------------------------------------------------------
# VPAP Client (Headless Module)
# ---------------------------------------------------------------------------

class VPAPClient:
    """VPAP scraping client using curl subprocess with rotating UAs.

    VPAP returns 403 on urllib/requests due to WAF. Uses curl with
    cookie persistence and realistic headers to bypass.
    """

    VPAP_BASE = "https://www.vpap.org"

    def __init__(self, cache_dir=None):
        self.cache_dir = cache_dir or os.path.join(VPAP_DIR, "raw")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.cookie_jar = os.path.join(self.cache_dir, "_cookies.txt")
        self.request_count = 0

    def fetch(self, path, cache_name=None):
        """Fetch a VPAP page via curl. Returns HTML text or None.

        Args:
            path: URL path (e.g., "/committees/") or full URL
            cache_name: optional filename for caching (e.g., "committees.html")
        """
        if path.startswith("http"):
            url = path
        else:
            url = self.VPAP_BASE + path

        # Check cache
        if cache_name:
            cache_path = os.path.join(self.cache_dir, cache_name)
            if os.path.exists(cache_path):
                with open(cache_path, "r", encoding="utf-8", errors="replace") as f:
                    return f.read()

        # Rate limit
        delay = random.uniform(VPAP_DELAY_MIN, VPAP_DELAY_MAX)
        if self.request_count > 0:
            time.sleep(delay)

        self.request_count += 1
        ua = _random_ua()

        try:
            result = subprocess.run(
                [
                    "curl", "-s", "-L",
                    "-b", self.cookie_jar,
                    "-c", self.cookie_jar,
                    "-H", "User-Agent: %s" % ua,
                    "-H", "Accept: text/html,application/xhtml+xml,*/*",
                    "-H", "Accept-Language: en-US,en;q=0.9",
                    "-H", "Referer: https://www.vpap.org/",
                    "--max-time", "30",
                    url,
                ],
                capture_output=True,
                text=True,
                timeout=45,
            )

            if result.returncode != 0:
                log("  VPAP curl error (exit %d): %s" % (result.returncode, url[:80]))
                return None

            html = result.stdout
            if not html or len(html) < 200:
                log("  VPAP: empty response for %s" % url[:80])
                return None

            if "403 Forbidden" in html[:500] or "Access Denied" in html[:500]:
                log("  VPAP: 403 for %s" % url[:80])
                return None

            # Cache successful response
            if cache_name:
                cache_path = os.path.join(self.cache_dir, cache_name)
                with open(cache_path, "w", encoding="utf-8") as f:
                    f.write(html)

            return html

        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            log("  VPAP fetch error: %s" % e)
            return None

    def fetch_committees(self):
        """Fetch VPAP committee listing page."""
        return self.fetch("/committees/", cache_name="committees.html")

    def fetch_candidate(self, candidate_path):
        """Fetch a VPAP candidate profile page."""
        safe_name = re.sub(r"[^a-z0-9-]", "_", candidate_path.strip("/").lower())
        return self.fetch(candidate_path, cache_name="candidate_%s.html" % safe_name)

    def fetch_donor_search(self, name):
        """Fetch VPAP donor search results."""
        encoded = urllib.parse.quote_plus(name)
        path = "/donors/?q=%s" % encoded
        safe_name = re.sub(r"[^a-z0-9]", "_", name.lower())[:50]
        return self.fetch(path, cache_name="donor_search_%s.html" % safe_name)


def phase_vpap(dry_run=False):
    """Run VPAP scraping module."""
    log("")
    log("=" * 60)
    log("VPAP Scraping Module")
    log("=" * 60)

    client = VPAPClient()

    if dry_run:
        log("  [DRY RUN] Would fetch VPAP committee listing")
        log("  [DRY RUN] Would fetch candidate profiles")
        return

    # Fetch committee listing
    log("  Fetching committee listing...")
    html = client.fetch_committees()
    if html:
        log("  Got committee listing (%d bytes)" % len(html))
    else:
        log("  Could not fetch committee listing (403 expected without headless browser)")
        log("  Tip: VPAP blocks automated access. Results are cached when successful.")

    # Try a donor search as a test
    log("  Testing donor search...")
    html = client.fetch_donor_search("AIPAC")
    if html:
        log("  Got donor search results (%d bytes)" % len(html))
    else:
        log("  Could not fetch donor search")


# ---------------------------------------------------------------------------
# Incremental Sync
# ---------------------------------------------------------------------------

def get_sync_directories(all_directories, state):
    """Determine which directories need downloading in sync mode.

    Rules:
    - Always re-download the last 2 months (late filings get amended)
    - Download any new directories not in state
    """
    to_download = []

    # Find the 2 most recent directories
    if len(all_directories) >= 2:
        recent = all_directories[-2:]
    else:
        recent = all_directories[:]

    for dirname in all_directories:
        if dirname in recent:
            to_download.append(dirname)
        elif dirname not in state:
            to_download.append(dirname)

    return sorted(set(to_download))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    global VERBOSE, _current_state

    parser = argparse.ArgumentParser(
        description="Virginia Campaign Finance Data Pipeline — SBE CSV bulk data"
    )
    parser.add_argument("--full", action="store_true",
                        help="Full download of all directories")
    parser.add_argument("--sync", action="store_true",
                        help="Incremental sync (re-check last 2 months + new)")
    parser.add_argument("--year", type=str, default=None,
                        help="Download specific year only (e.g., 2024)")
    parser.add_argument("--locality", type=str, default=None,
                        help="Filter to specific locality (e.g., arlington)")
    parser.add_argument("--vpap-only", action="store_true",
                        help="Run only the VPAP scraping module")
    parser.add_argument("--donors-only", action="store_true",
                        help="Run only the donor deduplication/assembly phase")
    parser.add_argument("--phase", type=int, default=None, choices=[1, 2, 3, 4, 5],
                        help="Run specific phase (1-5)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would be downloaded without downloading")
    parser.add_argument("--verbose", action="store_true",
                        help="Verbose logging")
    args = parser.parse_args()

    VERBOSE = args.verbose

    # Install signal handlers
    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    log("=" * 60)
    log("Virginia Campaign Finance Data Pipeline")
    log("Source: Virginia State Board of Elections (SBE)")
    log("URL: %s" % SBE_BASE_URL)
    log("Date: %s" % TODAY)
    log("=" * 60)

    # Ensure base directories exist
    os.makedirs(BASE_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)

    # Load state
    state = load_state()
    _current_state = state

    # VPAP-only mode
    if args.vpap_only:
        phase_vpap(dry_run=args.dry_run)
        log("\nDone.")
        return

    # Donors-only mode: re-parse existing raw data and build donor index
    if args.donors_only:
        log("\nDonors-only mode: parsing existing cached data...")
        directories = _list_raw_dirs(year_filter=args.year)
        locality = args.locality.lower().strip() if args.locality else None
        committees = phase_parse(directories, locality_filter=locality, dry_run=args.dry_run)
        phase_donors(committees, dry_run=args.dry_run)
        log("\nDone.")
        return

    # Phase 1: Discovery
    if args.phase is None or args.phase == 1:
        all_directories = phase_discovery(state, year_filter=args.year, dry_run=args.dry_run)
    else:
        # Load from cached raw directories
        all_directories = _list_raw_dirs(year_filter=args.year)

    if not all_directories:
        log("\nNo directories found. Run with --full to download all data.")
        return

    # Determine download set
    if args.sync:
        directories = get_sync_directories(all_directories, state)
        log("\n  Sync mode: %d directories to process (%d total available)" %
            (len(directories), len(all_directories)))
    elif args.full or args.year:
        directories = all_directories
    else:
        # Default: only new/uncached
        directories = [d for d in all_directories if d not in state]
        if not directories:
            directories = all_directories  # all cached, process anyway

    # Phase 2: Download
    if args.phase is None or args.phase == 2:
        phase_download(directories, state, dry_run=args.dry_run)

    # For phases 3-5, use all cached directories (not just what was downloaded)
    if args.phase is None or args.phase >= 3:
        cached_dirs = _list_raw_dirs(year_filter=args.year)
    else:
        cached_dirs = directories

    # Phase 3: Parse & Classify
    if args.phase is None or args.phase == 3:
        locality = args.locality.lower().strip() if args.locality else None
        committees = phase_parse(cached_dirs, locality_filter=locality, dry_run=args.dry_run)
    else:
        committees = {}

    # Phase 4: Organize
    if (args.phase is None or args.phase == 4) and committees:
        phase_organize(committees, dry_run=args.dry_run)

    # Phase 5: Donor Assembly
    if (args.phase is None or args.phase == 5) and committees:
        phase_donors(committees, dry_run=args.dry_run)

    # Final summary
    log("")
    log("=" * 60)
    log("Pipeline Complete")
    log("  Output: %s" % BASE_DIR)
    log("  Raw data: %s" % RAW_DIR)
    log("  By year: %s" % BY_YEAR_DIR)
    log("  Donors: %s" % DONORS_DIR)
    log("  State: %s" % STATE_FILE)
    log("=" * 60)


if __name__ == "__main__":
    main()
