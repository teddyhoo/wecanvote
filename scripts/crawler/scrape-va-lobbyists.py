#!/usr/bin/env python3
"""Scrape Virginia lobbyist registrations and disclosures from the Ethics Council database.

Data source: Virginia Conflict of Interest and Ethics Advisory Council
URL: https://ethicssearch.dls.virginia.gov
Governing statute: Code of Virginia §§ 2.2-418 through 2.2-435

Strategy:
  Individual filing pages at ViewFormBinary.aspx?filingid=<ID>&type=LR are publicly
  accessible without CAPTCHA or session. Filing IDs are sequential integers shared
  across all form types (lobbyist registrations, disclosures, and COI filings).

  The scraper enumerates IDs in a known range, fetches each page, skips non-lobbyist
  filings (which return 500 errors or lack lobbyist fields), and parses the rest.

  Results are written incrementally to a JSONL (one record per line) staging file,
  then assembled into the final JSON on completion. This keeps memory low.

All raw HTML is cached locally so re-runs resume without re-fetching.
Non-lobbyist IDs (500 errors) are also cached as small marker files to avoid re-probing.

Usage:
  python3 scrape-va-lobbyists.py                    # full scrape (100000-186708+)
  python3 scrape-va-lobbyists.py --sample 200       # recent 200 IDs
  python3 scrape-va-lobbyists.py --start 170000 --end 175000  # custom range
"""

import urllib.request
import urllib.error
import json
import os
import sys
import time
import re
import ssl
from html.parser import HTMLParser
from datetime import date
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent.parent
BASE_URL = "https://ethicssearch.dls.virginia.gov"
FILING_URL = BASE_URL + "/ViewFormBinary.aspx"
CACHE_DIR = str(ROOT / "lobbyist-cache")
OUTPUT_FILE = str(ROOT / "virginia-lobbyist-registrations.json")
STAGING_FILE = os.path.join(CACHE_DIR, "_results.jsonl")
USER_AGENT = "WeCanVote-VA-Lobbyist-Scraper/1.0 (civic data project; polite; cached)"

DEFAULT_START_ID = 100000
DEFAULT_END_ID = 187000

# Polite delay only for successful fetches (actual page downloads).
# 500 errors and cache hits get no delay — they don't burden the server.
FETCH_DELAY = 0.75

# Marker strings for page classification
LOBBYIST_MARKERS = ("lblLobbyistName", "lblPrincipalName")
DISCLOSURE_MARKER = "lblEntertainment"
EMPTY_PAGE_MARKER = "reLoad();"


# ---------------------------------------------------------------------------
# HTML Parsing
# ---------------------------------------------------------------------------

class FilingParser(HTMLParser):
    """Extract labelled spans and checked radio buttons from a filing detail page."""

    def __init__(self):
        super().__init__()
        self.fields = {}
        self._capture_id = None
        self._capture_text = ""
        self._tag_stack = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        eid = d.get("id", "")

        if tag in ("span", "label", "div") and eid:
            lower = eid.lower()
            if any(lower.startswith(p) for p in ("lbl", "ctl")):
                self._capture_id = eid
                self._capture_text = ""
                self._tag_stack = [tag]
                return

        if tag == "input" and d.get("type") in ("radio", "checkbox"):
            if "checked" in d or d.get("checked") == "checked":
                name = d.get("name", eid)
                val = d.get("value", "on")
                if eid:
                    self.fields[eid] = val
                if name:
                    self.fields[name] = val

        if self._capture_id and tag in ("span", "label", "div", "br", "a", "b", "i", "em", "strong"):
            if tag == "br":
                self._capture_text += "\n"
            else:
                self._tag_stack.append(tag)

    def handle_data(self, data):
        if self._capture_id is not None:
            self._capture_text += data

    def handle_endtag(self, tag):
        if self._capture_id is not None:
            if tag in self._tag_stack:
                self._tag_stack.remove(tag)
            if not self._tag_stack:
                self.fields[self._capture_id] = self._capture_text.strip()
                self._capture_id = None
                self._capture_text = ""


# ---------------------------------------------------------------------------
# HTTP Helpers
# ---------------------------------------------------------------------------

def _build_opener():
    ctx = ssl.create_default_context()
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))


_opener = _build_opener()


def _fetch_url(url):
    """Fetch a URL. No delay — caller is responsible for politeness.
    Returns HTML string. Raises on error."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    resp = _opener.open(req, timeout=15)
    return resp.read().decode("utf-8", errors="replace")


def _cache_path(filing_id, filing_type="LR"):
    return os.path.join(CACHE_DIR, f"filing_{filing_type}_{filing_id}.html")


def _skip_path(filing_id):
    """Path for a small marker file indicating this ID is not a lobbyist filing."""
    return os.path.join(CACHE_DIR, f"skip_{filing_id}")


def fetch_filing(filing_id):
    """Fetch a filing page. Uses cache. Handles 500s efficiently.

    Returns:
        html_text (str) if it's a lobbyist page,
        None if it's a non-lobbyist filing (500 or no markers),
        None if it's an empty/invalid page.
    Also returns from_network (bool) — True if we actually hit the server.
    """
    # Check skip marker first (fast path for known non-lobbyist IDs)
    sp = _skip_path(filing_id)
    if os.path.exists(sp):
        return None, False

    # Check HTML cache
    cp = _cache_path(filing_id, "LR")
    if os.path.exists(cp):
        with open(cp, "r", encoding="utf-8", errors="replace") as f:
            html = f.read()
        if _is_lobbyist(html):
            return html, False
        return None, False

    # Fetch from network
    url = f"{FILING_URL}?filingid={filing_id}&type=LR"
    try:
        html = _fetch_url(url)
    except urllib.error.HTTPError as e:
        if e.code == 500:
            # Mark as skip so we never retry this ID
            with open(sp, "w") as f:
                f.write("500")
            return None, True  # hit network but it's a COI filing
        raise
    except (urllib.error.URLError, OSError):
        return None, True  # transient error; don't create skip marker

    # Cache the HTML
    with open(cp, "w", encoding="utf-8") as f:
        f.write(html)

    if _is_lobbyist(html):
        return html, True

    # Not a lobbyist page — mark as skip
    with open(sp, "w") as f:
        f.write("empty")
    return None, True


def _is_lobbyist(html):
    return any(m in html for m in LOBBYIST_MARKERS)


# ---------------------------------------------------------------------------
# Field Extraction
# ---------------------------------------------------------------------------

def _get_field(fields, *ids, default=None):
    for eid in ids:
        if eid in fields and fields[eid]:
            return fields[eid]
        for k, v in fields.items():
            if k.lower() == eid.lower() and v:
                return v
    return default


def _parse_money(text):
    if not text:
        return 0.0
    cleaned = re.sub(r'[^\d.]', '', text)
    try:
        return float(cleaned)
    except (ValueError, TypeError):
        return 0.0


def _parse_compensation_type(fields):
    for k, v in fields.items():
        k_lower = k.lower()
        if "compensation" not in k_lower and "employed" not in k_lower and "retained" not in k_lower:
            continue
        if "1" in k or "employed" in k_lower:
            return "employed"
        elif "2" in k or "retained" in k_lower:
            return "retained"
        elif "3" in k or "not" in k_lower:
            return "not_compensated"
    return None


def _clean(name):
    return " ".join(name.split()) if name else ""


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def parse_filing(html_text, filing_id):
    """Parse a filing page. Returns (record, type_str)."""
    parser = FilingParser()
    parser.feed(html_text)
    f = parser.fields

    is_disc = DISCLOSURE_MARKER in html_text

    record = {
        "filing_id": filing_id,
        "lobbyist": {
            "name": _clean(_get_field(f, "lblLobbyistName",
                                       "ctl00_ContentPlaceHolder1_lblLobbyistName", default="")),
            "address": _get_field(f, "lblLobbyistAddress",
                                   "ctl00_ContentPlaceHolder1_lblLobbyistAddress", default=""),
            "phone": _get_field(f, "lblLobbyistTelephone",
                                 "ctl00_ContentPlaceHolder1_lblLobbyistTelephone", default=""),
            "email": _get_field(f, "lblLobbyistEmail",
                                 "ctl00_ContentPlaceHolder1_lblLobbyistEmail", default=""),
        },
        "principal": {
            "name": _clean(_get_field(f, "lblPrincipalName",
                                       "ctl00_ContentPlaceHolder1_lblPrincipalName", default="")),
            "business_type": _get_field(f, "lblPrincipalBusinessType",
                                         "ctl00_ContentPlaceHolder1_lblPrincipalBusinessType", default=""),
            "business": _get_field(f, "lblPrincipalbusiness", "lblPrincipalBusiness",
                                    "ctl00_ContentPlaceHolder1_lblPrincipalbusiness", default=""),
            "phone": _get_field(f, "lblprincipalphone", "lblPrincipalPhone",
                                 "ctl00_ContentPlaceHolder1_lblprincipalphone", default=""),
            "officer": _clean(_get_field(f, "lblPrincipalOfficer",
                                          "ctl00_ContentPlaceHolder1_lblPrincipalOfficer", default="")),
            "officer_address": _get_field(f, "lblPrincipalOfficerAddress",
                                           "ctl00_ContentPlaceHolder1_lblPrincipalOfficerAddress", default=""),
            "officer_phone": _get_field(f, "lblPrincipalOfficerTelephone",
                                         "ctl00_ContentPlaceHolder1_lblPrincipalOfficerTelephone", default=""),
            "officer_email": _get_field(f, "lblPrincipalOfficerEmail",
                                         "ctl00_ContentPlaceHolder1_lblPrincipalOfficerEmail", default=""),
        },
        "subject_matter": _get_field(f, "lblLobbyistPurpose",
                                      "ctl00_ContentPlaceHolder1_lblLobbyistPurpose", default=""),
        "compensation_type": _parse_compensation_type(f),
        "job_title": _get_field(f, "lblLobbyistJobTitle",
                                 "ctl00_ContentPlaceHolder1_lblLobbyistJobTitle"),
        "signature_date": _get_field(f, "lblSignatureDate",
                                      "ctl00_ContentPlaceHolder1_lblSignatureDate", default=""),
    }

    ftype = "LR"
    if is_disc:
        ftype = "LD"
        record["expenditures"] = {
            "entertainment": _parse_money(_get_field(f, "lblEntertainment",
                                                      "ctl00_ContentPlaceHolder1_lblEntertainment")),
            "gifts": _parse_money(_get_field(f, "lblGifts",
                                              "ctl00_ContentPlaceHolder1_lblGifts")),
            "communications": _parse_money(_get_field(f, "lblComms",
                                                       "ctl00_ContentPlaceHolder1_lblComms")),
            "reimbursement": _parse_money(_get_field(f, "lblReimb",
                                                      "ctl00_ContentPlaceHolder1_lblReimb")),
            "compensation": _parse_money(_get_field(f, "lblComp",
                                                     "ctl00_ContentPlaceHolder1_lblComp")),
            "honoraria": _parse_money(_get_field(f, "lblHonoraria",
                                                  "ctl00_ContentPlaceHolder1_lblHonoraria")),
            "other": _parse_money(_get_field(f, "lblOther",
                                              "ctl00_ContentPlaceHolder1_lblOther")),
            "total": _parse_money(_get_field(f, "lblTotal",
                                              "ctl00_ContentPlaceHolder1_lblTotal")),
        }
        record["schedules"] = {
            "a_events": _get_field(f, "lblA", "ctl00_ContentPlaceHolder1_lblA", default="None"),
            "b_gifts": _get_field(f, "LblB", "lblB", "ctl00_ContentPlaceHolder1_LblB", default="None"),
            "c_other": _get_field(f, "lblC", "ctl00_ContentPlaceHolder1_lblC", default="None"),
        }

    return record, ftype


# ---------------------------------------------------------------------------
# ID Range Discovery
# ---------------------------------------------------------------------------

def probe_id(filing_id):
    """Quick probe: returns 'lobbyist', 'other', 'empty', or 'error'."""
    html, _ = fetch_filing(filing_id)
    if html is not None:
        return "lobbyist"
    # Distinguish empty from COI
    sp = _skip_path(filing_id)
    if os.path.exists(sp):
        with open(sp) as f:
            marker = f.read().strip()
        if marker == "500":
            return "other"
        return "empty"
    return "empty"


def find_upper_bound(known_high=186705):
    print("  Finding upper bound...", flush=True)
    high = known_high
    step = 100
    while step >= 1:
        test_id = high + step
        result = probe_id(test_id)
        if result in ("lobbyist", "other"):
            high = test_id
            step = min(step * 2, 500)
        else:
            step //= 2
    print(f"    Upper bound: {high}", flush=True)
    return high


# ---------------------------------------------------------------------------
# Main Scraping Loop
# ---------------------------------------------------------------------------

def scrape_filings(start_id, end_id):
    """Enumerate IDs, fetch lobbyist filings, write results incrementally.

    Returns (n_registrations, n_disclosures) counts.
    Records are written to STAGING_FILE as JSONL (one JSON object per line).
    """
    n_lr = 0
    n_ld = 0
    n_skip = 0
    n_empty = 0
    n_err = 0
    total = end_id - start_id + 1

    log(f"  Scanning {total} IDs ({start_id} to {end_id})...")
    log("")

    with open(STAGING_FILE, "w", encoding="utf-8") as out:
        for fid in range(start_id, end_id + 1):
            i = fid - start_id

            # Progress every 1000 IDs
            if i > 0 and i % 1000 == 0:
                pct = i / total * 100
                log(f"  [{pct:5.1f}%] ID {fid} — {n_lr} LR + {n_ld} LD = {n_lr+n_ld} filings, "
                    f"{n_skip} COI, {n_empty} empty, {n_err} err")

            try:
                html, from_network = fetch_filing(fid)
            except Exception:
                n_err += 1
                continue

            # Polite delay only when we actually hit the server for a real page
            if from_network and html is not None:
                time.sleep(FETCH_DELAY)

            if html is None:
                # Check why
                if os.path.exists(_skip_path(fid)):
                    sp_content = ""
                    with open(_skip_path(fid)) as f:
                        sp_content = f.read().strip()
                    if sp_content == "500":
                        n_skip += 1
                    else:
                        n_empty += 1
                else:
                    n_empty += 1
                continue

            # Parse
            try:
                record, ftype = parse_filing(html, fid)
            except Exception as e:
                log(f"  ERROR parsing {fid}: {e}")
                n_err += 1
                continue

            # Write to staging file immediately (low memory)
            record["_type"] = ftype
            out.write(json.dumps(record, ensure_ascii=False) + "\n")

            if ftype == "LD":
                n_ld += 1
            else:
                n_lr += 1

            # Free the HTML from memory
            del html

    log("")
    log(f"  Scan complete: {n_lr} registrations, {n_ld} disclosures")
    log(f"    COI/skipped: {n_skip}, empty: {n_empty}, errors: {n_err}")

    return n_lr, n_ld


def assemble_output():
    """Read the JSONL staging file and assemble final JSON output.

    Streams records to keep memory bounded.
    """
    registrations = []
    disclosures = []
    unique_lobbyists = set()
    unique_principals = set()

    if not os.path.exists(STAGING_FILE):
        return registrations, disclosures

    with open(STAGING_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            ftype = record.pop("_type", "LR")

            lname = record.get("lobbyist", {}).get("name", "")
            pname = record.get("principal", {}).get("name", "")
            if lname:
                unique_lobbyists.add(lname.upper())
            if pname:
                unique_principals.add(pname.upper())

            if ftype == "LD":
                disclosures.append(record)
            else:
                registrations.append(record)

    return registrations, disclosures, unique_lobbyists, unique_principals


def write_final_json(registrations, disclosures, unique_lobbyists, unique_principals):
    """Write the final output JSON."""
    output = {
        "schema": "wecanvote-va-lobbyists-v1",
        "generated": date.today().isoformat(),
        "state": "Virginia",
        "description": "Virginia registered lobbyists, principals, and disclosure data",
        "data_provenance": {
            "primary_source": "Virginia Conflict of Interest and Ethics Advisory Council",
            "source_url": "https://ethicssearch.dls.virginia.gov",
            "governing_statute": "Code of Virginia §§ 2.2-418 through 2.2-435",
            "scraped_date": date.today().isoformat(),
        },
        "summary": {
            "total_registrations": len(registrations),
            "total_disclosures": len(disclosures),
            "unique_lobbyists": len(unique_lobbyists),
            "unique_principals": len(unique_principals),
            "filing_id_range": {
                "min": min((r["filing_id"] for r in registrations + disclosures), default=None),
                "max": max((r["filing_id"] for r in registrations + disclosures), default=None),
            },
        },
        "registrations": registrations,
        "disclosures": disclosures,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    return output


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    os.makedirs(CACHE_DIR, exist_ok=True)

    log("=" * 60)
    log("Virginia Lobbyist Registration & Disclosure Scraper")
    log("Source: ethicssearch.dls.virginia.gov")
    log("=" * 60)
    log("")

    start_id = DEFAULT_START_ID
    end_id = DEFAULT_END_ID

    if "--start" in sys.argv:
        idx = sys.argv.index("--start")
        start_id = int(sys.argv[idx + 1])
    if "--end" in sys.argv:
        idx = sys.argv.index("--end")
        end_id = int(sys.argv[idx + 1])
    if "--sample" in sys.argv:
        idx = sys.argv.index("--sample")
        n = int(sys.argv[idx + 1]) if idx + 1 < len(sys.argv) and sys.argv[idx + 1].isdigit() else 200
        sample_top = 186705
        start_id = sample_top - n + 1
        end_id = sample_top
        log(f"  Sample mode: {n} IDs from {start_id} to {end_id}")
        log("")

    # Probe upper bound unless range was specified
    if "--start" not in sys.argv and "--sample" not in sys.argv:
        log("Probing filing ID range...")
        end_id = find_upper_bound(186705)
        log(f"  Range: {start_id} to {end_id}")
        log("")

    # Scrape
    n_lr, n_ld = scrape_filings(start_id, end_id)

    # Assemble final output from staging file
    log("")
    log("Assembling output JSON...")
    registrations, disclosures, uniq_lob, uniq_princ = assemble_output()
    output = write_final_json(registrations, disclosures, uniq_lob, uniq_princ)

    # Clean up staging file
    if os.path.exists(STAGING_FILE):
        os.remove(STAGING_FILE)

    log("")
    log("=" * 60)
    log(f"Output: {OUTPUT_FILE}")
    log(f"  Registrations:    {output['summary']['total_registrations']}")
    log(f"  Disclosures:      {output['summary']['total_disclosures']}")
    log(f"  Unique lobbyists: {output['summary']['unique_lobbyists']}")
    log(f"  Unique principals:{output['summary']['unique_principals']}")
    log(f"  ID range: {output['summary']['filing_id_range']}")
    log(f"  Cache: {CACHE_DIR}")
    log("=" * 60)


if __name__ == "__main__":
    main()
