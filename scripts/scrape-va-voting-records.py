#!/usr/bin/env python3
"""Scrape Virginia GA voting records from LIS CSV data.

Data source: Virginia Legislative Information System (LIS)
Legacy URL: https://legacylis.virginia.gov/SiteInformation/csv/{code}/{file}
Blob URL:   https://lis.blob.core.windows.net/lisfiles/{code}/{file}

Session codes:
  Legacy (3-digit): YY + session_type (e.g. 241 = 2024 regular, 242 = 2024 special)
  Blob (5-digit):   YYYY + type (e.g. 20261 = 2026 regular)

CSV files per session: Members.csv, Vote.csv, History.csv, Bills.csv

Vote.csv is wide-format with NO header row:
  "H0101V0001","H0317","Y","H0327","Y",...
  First field = vote reference ID; remaining = alternating (member_no, vote_value) pairs.

Strategy:
  1. Discover sessions that have all 4 CSVs available.
  2. Download and cache CSVs locally.
  3. Parse and cross-reference: votes → bills (via History.csv) → members (via Members.csv).
  4. Build member-centric voting records with summary statistics.
  5. Write output JSON matching WeCanVote conventions.

All CSVs are cached locally so re-runs don't re-download.

Usage:
  python3 scrape-va-voting-records.py                    # full scrape
  python3 scrape-va-voting-records.py --session 241      # one session only
  python3 scrape-va-voting-records.py --list-sessions     # discover available sessions
  python3 scrape-va-voting-records.py --compact           # omit individual vote records
"""

import urllib.request
import urllib.error
import csv
import json
import os
import io
import sys
import ssl
import time
import re
import argparse
from datetime import date

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
LEGACY_BASE = "https://legacylis.virginia.gov/SiteInformation/csv"
BLOB_BASE = "https://lis.blob.core.windows.net/lisfiles"
CACHE_DIR = os.path.expanduser("~/Downloads/WECANVOTE/voting-cache")
OUTPUT_FILE = os.path.expanduser("~/Downloads/WECANVOTE/virginia-ga-voting-records.json")
STAGING_FILE = os.path.join(CACHE_DIR, "_staging.jsonl")
USER_AGENT = "WeCanVote-VA-Voting-Scraper/1.0 (civic data project; polite; cached)"

# Legacy 3-digit codes: regular sessions (YY1) and specials (YY2)
LEGACY_CODES = []
for yy in range(24, 9, -1):  # 24 down to 10
    LEGACY_CODES.append(f"{yy}1")
    LEGACY_CODES.append(f"{yy}2")

# Blob 5-digit codes: YYYY + type
BLOB_CODES = ["20271", "20262", "20261", "20252", "20251"]

CSV_FILES = ["Members.csv", "Vote.csv", "History.csv", "Bills.csv"]

REQUEST_DELAY = 0.5  # seconds between downloads

# Map session code → human-readable year
def session_year(code):
    """Return a human-readable year string for a session code."""
    code = str(code)
    if len(code) == 5:
        year = code[:4]
        stype = "regular" if code[4] == "1" else "special"
        return f"{year} ({stype})"
    elif len(code) == 3:
        yy = int(code[:2])
        year = 2000 + yy
        stype = "regular" if code[2] == "1" else "special"
        return f"{year} ({stype})"
    return code


# ---------------------------------------------------------------------------
# HTTP Helpers
# ---------------------------------------------------------------------------

def _build_opener():
    ctx = ssl.create_default_context()
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))


_opener = _build_opener()


def _fetch_url(url):
    """Fetch a URL. Returns bytes. Raises on error."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    resp = _opener.open(req, timeout=30)
    return resp.read()


# ---------------------------------------------------------------------------
# Download & Cache
# ---------------------------------------------------------------------------

def _cache_path(session_code, filename):
    return os.path.join(CACHE_DIR, str(session_code), filename)


def download_csv(session_code, filename):
    """Download a CSV file for a session. Uses cache. Returns text or None on 404."""
    cp = _cache_path(session_code, filename)
    if os.path.exists(cp):
        with open(cp, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

    # Build URL based on code length
    code = str(session_code)
    if len(code) == 5:
        # Blob storage is case-sensitive. 2025+ sessions use UPPERCASE for
        # Vote.csv, History.csv, Bills.csv but mixed-case for Members.csv.
        # Try the original filename first, then uppercase variant.
        variants = [filename, filename.upper()]
        url = None
        raw = None
        for variant in variants:
            try_url = f"{BLOB_BASE}/{code}/{variant}"
            try:
                raw = _fetch_url(try_url)
                url = try_url
                break
            except urllib.error.HTTPError as e:
                if e.code in (404, 403):
                    continue
                raise
            except urllib.error.URLError:
                continue
        if raw is None:
            return None
    else:
        url = f"{LEGACY_BASE}/{code}/{filename}"
        try:
            raw = _fetch_url(url)
        except urllib.error.HTTPError as e:
            if e.code in (404, 403):
                return None
            raise
        except urllib.error.URLError:
            return None

    # Decode — some CSVs have Windows-1252 chars
    text = raw.decode("utf-8", errors="replace")

    # Cache it
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    with open(cp, "w", encoding="utf-8") as f:
        f.write(text)

    time.sleep(REQUEST_DELAY)
    return text


# ---------------------------------------------------------------------------
# Session Discovery
# ---------------------------------------------------------------------------

def discover_sessions():
    """Probe session codes and return list of codes that have all required CSVs."""
    available = []
    all_codes = BLOB_CODES + LEGACY_CODES

    for code in all_codes:
        sys.stdout.write(f"  Probing session {code} ({session_year(code)})... ")
        sys.stdout.flush()

        # Check if we already have all 4 cached
        all_cached = all(os.path.exists(_cache_path(code, f)) for f in CSV_FILES)
        if all_cached:
            print("cached ✓")
            available.append(code)
            continue

        # Try to download Members.csv first as a quick check
        members = download_csv(code, "Members.csv")
        if members is None:
            print("no data")
            continue

        # Try Vote.csv
        votes = download_csv(code, "Vote.csv")
        if votes is None:
            print("no Vote.csv")
            continue

        # Try History.csv and Bills.csv
        history = download_csv(code, "History.csv")
        bills = download_csv(code, "Bills.csv")
        if history is None or bills is None:
            print("missing files")
            continue

        print("found ✓")
        available.append(code)

    return available


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def parse_members(csv_text):
    """Parse Members.csv → dict: member_no → {name, chamber, member_id}."""
    members = {}
    reader = csv.reader(io.StringIO(csv_text))

    # Has header row
    header = None
    for row in reader:
        if not row:
            continue
        # Detect header
        if header is None:
            cleaned = [c.strip().strip('"') for c in row]
            if "MBR_HOU" in cleaned or "MBR_MBRNO" in cleaned:
                header = cleaned
                continue
            # If first row doesn't look like a header, treat it as data
            header = ["MBR_HOU", "MBR_MBRNO", "MBR_NAME", "MBR_MBRID"]

        if len(row) < 3:
            continue

        hou = row[0].strip()
        mbrno = row[1].strip()
        name = row[2].strip()
        mbrid = row[3].strip() if len(row) > 3 else ""

        chamber = "House" if hou == "H" else "Senate" if hou == "S" else hou
        members[mbrno] = {
            "name": name,
            "chamber": chamber,
            "member_id": mbrid,
        }

    return members


def parse_bills(csv_text):
    """Parse Bills.csv → dict: bill_id → {description, patron_name}."""
    bills = {}
    reader = csv.reader(io.StringIO(csv_text))

    header = None
    col_map = {}
    for row in reader:
        if not row:
            continue
        if header is None:
            header = [c.strip() for c in row]
            for i, h in enumerate(header):
                col_map[h] = i
            continue

        bill_id = row[col_map.get("Bill_id", 0)].strip() if "Bill_id" in col_map else ""
        if not bill_id:
            continue

        desc_idx = col_map.get("Bill_description", col_map.get("Bill_summary", -1))
        description = row[desc_idx].strip() if desc_idx >= 0 and desc_idx < len(row) else ""

        patron_idx = col_map.get("Patron_name", -1)
        patron = row[patron_idx].strip() if patron_idx >= 0 and patron_idx < len(row) else ""

        bills[bill_id] = {
            "description": description,
            "patron_name": patron,
        }

    return bills


def parse_history(csv_text):
    """Parse History.csv → dict: vote_ref_id → {bill_id, date, description}.

    Only rows where History_refid is non-empty (i.e., linked to a roll-call vote).
    """
    history = {}
    reader = csv.reader(io.StringIO(csv_text))

    header = None
    col_map = {}
    for row in reader:
        if not row:
            continue
        if header is None:
            header = [c.strip() for c in row]
            for i, h in enumerate(header):
                col_map[h] = i
            continue

        refid_idx = col_map.get("History_refid", -1)
        if refid_idx < 0 or refid_idx >= len(row):
            continue
        refid = row[refid_idx].strip()
        if not refid:
            continue

        bill_id = row[col_map.get("Bill_id", 0)].strip() if "Bill_id" in col_map else ""
        hist_date = row[col_map.get("History_date", 1)].strip() if "History_date" in col_map else ""
        hist_desc = row[col_map.get("History_description", 2)].strip() if "History_description" in col_map else ""

        # Normalize date from MM/DD/YY to YYYY-MM-DD
        normalized_date = _normalize_date(hist_date)

        history[refid] = {
            "bill_id": bill_id,
            "date": normalized_date,
            "description": hist_desc,
        }

    return history


def _normalize_date(date_str):
    """Convert MM/DD/YY to YYYY-MM-DD. Returns original if parsing fails."""
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", date_str)
    if not m:
        return date_str
    month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if year < 100:
        year += 2000
    try:
        return f"{year:04d}-{month:02d}-{day:02d}"
    except ValueError:
        return date_str


def parse_votes(csv_text):
    """Parse Vote.csv → dict: vote_ref_id → [(member_no, vote_value), ...].

    Wide format with NO header row.
    First field = vote reference ID, remaining = alternating (member_no, vote_value) pairs.
    """
    votes = {}
    reader = csv.reader(io.StringIO(csv_text))

    for row in reader:
        if not row:
            continue

        vote_id = row[0].strip()
        if not vote_id:
            continue

        pairs = []
        # Fields 1,2  3,4  5,6 ... are (member_no, vote_value)
        i = 1
        while i + 1 < len(row):
            member_no = row[i].strip()
            vote_val = row[i + 1].strip()
            if member_no and vote_val:
                pairs.append((member_no, vote_val))
            i += 2

        votes[vote_id] = pairs

    return votes


# ---------------------------------------------------------------------------
# Processing
# ---------------------------------------------------------------------------

def process_session(session_code):
    """Download, parse, and cross-reference all CSVs for a session.

    Returns list of dicts, each representing one member's vote on one roll call:
      {session, vote_ref_id, bill_id, bill_description, date, action, member_no,
       member_name, chamber, vote}
    """
    code = str(session_code)
    print(f"\nProcessing session {code} ({session_year(code)})...")

    members_text = download_csv(code, "Members.csv")
    votes_text = download_csv(code, "Vote.csv")
    history_text = download_csv(code, "History.csv")
    bills_text = download_csv(code, "Bills.csv")

    if not all([members_text, votes_text, history_text, bills_text]):
        print(f"  WARNING: Missing CSV files for session {code}, skipping.")
        return []

    members = parse_members(members_text)
    bills = parse_bills(bills_text)
    history = parse_history(history_text)
    vote_data = parse_votes(votes_text)

    print(f"  Members: {len(members)}")
    print(f"  Bills: {len(bills)}")
    print(f"  History vote refs: {len(history)}")
    print(f"  Vote roll calls: {len(vote_data)}")

    records = []
    matched_votes = 0
    unmatched_votes = 0

    for vote_ref_id, pairs in vote_data.items():
        if not pairs:
            continue  # voice/procedural vote with no individual records

        # Look up bill info via history
        hist = history.get(vote_ref_id)
        bill_id = hist["bill_id"] if hist else ""
        vote_date = hist["date"] if hist else ""
        action = hist["description"] if hist else ""

        bill_info = bills.get(bill_id, {})
        bill_desc = bill_info.get("description", "")

        if hist:
            matched_votes += 1
        else:
            unmatched_votes += 1

        for member_no, vote_val in pairs:
            member = members.get(member_no)
            if member is None:
                # Skip phantom member numbers not in Members.csv
                continue
            records.append({
                "session": code,
                "vote_ref_id": vote_ref_id,
                "bill_id": bill_id,
                "bill_description": bill_desc,
                "date": vote_date,
                "action": action,
                "member_no": member_no,
                "member_name": member.get("name", ""),
                "chamber": member.get("chamber", ""),
                "vote": vote_val,
            })

    print(f"  Individual vote records: {len(records)}")
    print(f"  Roll calls matched to bills: {matched_votes}, unmatched: {unmatched_votes}")

    return records


def build_member_records(all_vote_records, compact=False):
    """Group vote records by member and compute summary statistics.

    Returns list of member dicts for the output JSON.
    """
    # Group by member_no
    by_member = {}
    for rec in all_vote_records:
        key = rec["member_no"]
        if key not in by_member:
            by_member[key] = {
                "member_no": key,
                "name": rec["member_name"],
                "chamber": rec["chamber"],
                "sessions": set(),
                "votes_list": [],
            }
        by_member[key]["sessions"].add(rec["session"])
        # Keep the most informative name (non-empty, longest)
        if rec["member_name"] and len(rec["member_name"]) > len(by_member[key]["name"]):
            by_member[key]["name"] = rec["member_name"]
        if rec["chamber"] and not by_member[key]["chamber"]:
            by_member[key]["chamber"] = rec["chamber"]
        by_member[key]["votes_list"].append(rec)

    members = []
    for key in sorted(by_member.keys()):
        m = by_member[key]
        votes = m["votes_list"]

        # Compute summary
        yea = sum(1 for v in votes if v["vote"] == "Y")
        nay = sum(1 for v in votes if v["vote"] == "N")
        abstain = sum(1 for v in votes if v["vote"] == "X")
        not_voting = sum(1 for v in votes if v["vote"] == "A")
        total = len(votes)
        participating = yea + nay  # votes where member took a position
        participation_rate = round(participating / total * 100, 1) if total > 0 else 0.0

        member_record = {
            "member_no": m["member_no"],
            "name": m["name"],
            "chamber": m["chamber"],
            "sessions": sorted(m["sessions"]),
            "voting_summary": {
                "total_roll_calls": total,
                "yea": yea,
                "nay": nay,
                "abstain": abstain,
                "not_voting": not_voting,
                "participation_rate": participation_rate,
            },
        }

        if not compact:
            # Include individual vote records
            vote_records = []
            for v in sorted(votes, key=lambda x: (x["session"], x["date"], x["vote_ref_id"])):
                vote_records.append({
                    "session": v["session"],
                    "vote_ref_id": v["vote_ref_id"],
                    "bill_id": v["bill_id"],
                    "bill_description": v["bill_description"],
                    "date": v["date"],
                    "action": v["action"],
                    "vote": v["vote"],
                })
            member_record["votes"] = vote_records

        members.append(member_record)

    return members


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def write_staging(session_code, records):
    """Append session records to JSONL staging file."""
    os.makedirs(os.path.dirname(STAGING_FILE), exist_ok=True)
    with open(STAGING_FILE, "a", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"  Staged {len(records)} records for session {session_code}.")


def read_staging():
    """Read all records from the staging file."""
    records = []
    if not os.path.exists(STAGING_FILE):
        return records
    with open(STAGING_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def write_output(members, sessions_covered, total_roll_calls, total_individual_votes):
    """Write the final output JSON."""
    today = date.today().isoformat()

    output = {
        "schema": "wecanvote-va-ga-voting-records-v1",
        "generated": today,
        "state": "Virginia",
        "description": "Virginia General Assembly roll-call voting records scraped from LIS CSV data",
        "data_provenance": {
            "primary_source": "Virginia Legislative Information System (LIS)",
            "source_url": "https://lis.virginia.gov",
            "legacy_source_url": "https://legacylis.virginia.gov",
            "governing_statute": "Virginia Constitution, Article IV",
            "scraped_date": today,
        },
        "sessions_covered": sessions_covered,
        "summary": {
            "total_sessions": len(sessions_covered),
            "total_members": len(members),
            "total_roll_calls": total_roll_calls,
            "total_individual_votes": total_individual_votes,
        },
        "members": members,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    size_mb = os.path.getsize(OUTPUT_FILE) / (1024 * 1024)
    print(f"\nWrote {OUTPUT_FILE}")
    print(f"  Size: {size_mb:.1f} MB")
    print(f"  Members: {len(members)}")
    print(f"  Sessions: {len(sessions_covered)}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Scrape Virginia GA voting records from LIS CSV data."
    )
    parser.add_argument(
        "--session",
        type=str,
        help="Scrape only this session code (e.g. 241)",
    )
    parser.add_argument(
        "--list-sessions",
        action="store_true",
        help="Just discover and list available sessions, don't scrape.",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Omit individual vote records, keep only summaries.",
    )
    args = parser.parse_args()

    os.makedirs(CACHE_DIR, exist_ok=True)

    print("=" * 60)
    print("Virginia GA Voting Records Scraper")
    print("=" * 60)

    # --- Step 1: Discover sessions ---
    if args.session:
        # User specified a single session
        code = args.session
        print(f"\nChecking session {code}...")
        members_text = download_csv(code, "Members.csv")
        if members_text is None:
            print(f"ERROR: No data found for session {code}.")
            sys.exit(1)
        # Verify we can get the other files too
        for f in ["Vote.csv", "History.csv", "Bills.csv"]:
            if download_csv(code, f) is None:
                print(f"ERROR: {f} not found for session {code}.")
                sys.exit(1)
        sessions = [code]
        print(f"Session {code} ({session_year(code)}) is available.")
    else:
        print("\nDiscovering available sessions...")
        sessions = discover_sessions()

    if not sessions:
        print("\nNo sessions with complete CSV data found.")
        sys.exit(1)

    print(f"\nAvailable sessions ({len(sessions)}):")
    for s in sessions:
        print(f"  {s}: {session_year(s)}")

    if args.list_sessions:
        sys.exit(0)

    # --- Step 2-3: Download and process each session ---
    # Clear staging file for fresh run
    if os.path.exists(STAGING_FILE):
        os.remove(STAGING_FILE)

    total_roll_calls = 0
    for code in sessions:
        records = process_session(code)
        if records:
            # Count unique roll calls in this session
            roll_calls_this = len(set(r["vote_ref_id"] for r in records))
            total_roll_calls += roll_calls_this
            write_staging(code, records)

    # --- Step 4: Build member records ---
    print("\nBuilding member-centric voting records...")
    all_records = read_staging()
    total_individual_votes = len(all_records)

    if not all_records:
        print("No vote records found across all sessions.")
        sys.exit(1)

    members = build_member_records(all_records, compact=args.compact)

    # Sessions covered as human-readable list
    sessions_covered = [session_year(s) for s in sessions]

    # --- Step 5: Write output ---
    write_output(members, sessions_covered, total_roll_calls, total_individual_votes)

    # Clean up staging file
    if os.path.exists(STAGING_FILE):
        os.remove(STAGING_FILE)

    print("\nDone.")


if __name__ == "__main__":
    main()
