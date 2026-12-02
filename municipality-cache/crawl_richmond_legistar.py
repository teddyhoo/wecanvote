#!/usr/bin/env python3
"""Richmond VA Legistar Deep Crawler

Crawls Richmond VA's Granicus Legistar REST API to collect meetings, agenda
items, ordinances/resolutions, PDF attachments (staff reports, amended
ordinances, public comments, letters), and action history.

Data flow:  Calendar → Meeting Detail → Legislation Detail → PDFs + Actions

Six-phase pipeline:
  Phase 0 — Bootstrap lookup tables (bodies, matter types, persons)
  Phase 1 — Enumerate events (meetings) per body
  Phase 2 — Fetch event items (agenda items), collect matter IDs
  Phase 3 — Fetch matter details, attachments, histories, sponsors
  Phase 4 — Download discovered PDFs
  Phase 5 — Assemble structured output JSON

Usage:
  python3 crawl_richmond_legistar.py                          # all phases, all bodies
  python3 crawl_richmond_legistar.py --phase events           # single phase
  python3 crawl_richmond_legistar.py --body-id 206            # Board of Zoning Appeals only
  python3 crawl_richmond_legistar.py --start-date 2024-01-01  # recent events only
  python3 crawl_richmond_legistar.py --matter-type Ordinance  # ordinances only
  python3 crawl_richmond_legistar.py --discover-only          # enumerate without downloading
  python3 crawl_richmond_legistar.py --download-only          # download previously discovered PDFs
  python3 crawl_richmond_legistar.py --dry-run                # preview without fetching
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
from typing import Optional, Dict, List, Any

import requests

# ---------------------------------------------------------------------------
# Import shared infrastructure from crawl_meeting_minutes
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
from crawl_meeting_minutes import RequestLogger, HttpClient

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

API_BASE = "https://webapi.legistar.com/v1/richmondva"
MUNICIPALITY = "richmond"
STATE_FILE = BASE_DIR / "_richmond_legistar_state.json"
OUTPUT_FILE = BASE_DIR / MUNICIPALITY / "richmond-legistar-data.json"
PDF_DIR = BASE_DIR / MUNICIPALITY / "legistar-pdfs"

# Rate limiting — be polite to the public API
API_DELAY = 0.5          # seconds between API calls
DOWNLOAD_DELAY = 1.0     # seconds between PDF downloads
REQUEST_TIMEOUT = 60     # seconds for API calls
DOWNLOAD_TIMEOUT = 300   # seconds for PDF downloads (some are 20MB+)

# PDF validation
MIN_PDF_SIZE = 1024      # 1 KB minimum
BACKOFF_SCHEDULE = [5, 10, 20]
MAX_RETRIES = 3

# OData pagination
PAGE_SIZE = 1000

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("legistar")

# ---------------------------------------------------------------------------
# Known Richmond VA body IDs (discovered via /bodies endpoint)
# This list is populated by Phase 0 but we keep common ones as reference
# ---------------------------------------------------------------------------

KNOWN_BODIES = {
    138: "City Council",
    154: "Planning Commission",
    206: "Board of Zoning Appeals",
}

# Phase name mapping for CLI
PHASE_NAMES = {
    "bootstrap": 0, "boot": 0,
    "events": 1, "meetings": 1,
    "items": 2, "agenda": 2, "eventitems": 2,
    "matters": 3, "legislation": 3,
    "download": 4, "pdfs": 4,
    "assemble": 5, "output": 5,
}

# ---------------------------------------------------------------------------
# State management
# ---------------------------------------------------------------------------

_shutdown_requested = False


def new_state() -> dict:
    """Return a fresh empty state structure."""
    return {
        "phases_completed": [],
        "lookup_tables": {
            "bodies": {},
            "matter_types": {},
            "persons": {},
        },
        "events": {},
        "event_items": {},
        "matters": {},
        "attachments": {},
        "histories": {},
        "sponsors": {},
        "pdf_downloads": {},
        "stats": {
            "events_fetched": 0,
            "event_items_fetched": 0,
            "matters_fetched": 0,
            "attachments_fetched": 0,
            "histories_fetched": 0,
            "sponsors_fetched": 0,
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
# LegistarAPI — API client wrapper
# ---------------------------------------------------------------------------


class LegistarAPI:
    """Thin wrapper around the Legistar REST API with retry and rate limiting."""

    def __init__(self, dry_run: bool = False):
        self.base = API_BASE
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/json",
            "User-Agent": "WECANVOTE-RichmondCrawler/1.0",
        })
        self.dry_run = dry_run
        self.request_count = 0
        self._logger = None
        try:
            self._logger = RequestLogger(BASE_DIR, municipality=MUNICIPALITY)
        except Exception:
            pass

    def _api_get(self, path: str, params: Optional[dict] = None,
                 retries: int = MAX_RETRIES) -> Optional[dict]:
        """GET an API endpoint with retry and exponential backoff.

        Returns parsed JSON or None on failure.
        """
        if self.dry_run:
            log.info("[DRY RUN] Would GET %s%s", self.base, path)
            return None

        url = f"{self.base}{path}"
        for attempt in range(retries):
            if _shutdown_requested:
                return None
            try:
                time.sleep(API_DELAY)
                self.request_count += 1
                t0 = time.time()
                resp = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)
                duration_ms = int((time.time() - t0) * 1000)

                if self._logger:
                    self._logger.log_request({
                        "timestamp": datetime.now().isoformat(),
                        "method": "GET",
                        "url": url,
                        "status_code": resp.status_code,
                        "duration_ms": duration_ms,
                        "access_tier": 1,
                        "phase": "legistar",
                    })

                if resp.status_code == 200:
                    return resp.json()
                elif resp.status_code == 404:
                    log.debug("404 for %s", path)
                    return None
                elif resp.status_code == 405:
                    log.debug("405 Method Not Allowed for %s", path)
                    return None
                elif resp.status_code == 429:
                    wait = int(resp.headers.get("Retry-After", BACKOFF_SCHEDULE[min(attempt, len(BACKOFF_SCHEDULE) - 1)]))
                    log.warning("Rate limited (429), waiting %ds...", wait)
                    time.sleep(wait)
                    continue
                else:
                    log.warning("HTTP %d for %s (attempt %d/%d)",
                                resp.status_code, path, attempt + 1, retries)
            except requests.RequestException as e:
                log.warning("Request error for %s: %s (attempt %d/%d)",
                            path, e, attempt + 1, retries)

            if attempt < retries - 1:
                wait = BACKOFF_SCHEDULE[min(attempt, len(BACKOFF_SCHEDULE) - 1)]
                log.info("Retrying in %ds...", wait)
                time.sleep(wait)

        log.error("Failed after %d attempts: %s", retries, path)
        return None

    def _paginate_odata(self, path: str, filter_expr: Optional[str] = None,
                        orderby: Optional[str] = None,
                        top: int = PAGE_SIZE) -> List[dict]:
        """Paginate through an OData endpoint, collecting all records."""
        all_records = []
        skip = 0

        while True:
            if _shutdown_requested:
                break

            params = {"$top": str(top), "$skip": str(skip)}
            if filter_expr:
                params["$filter"] = filter_expr
            if orderby:
                params["$orderby"] = orderby

            data = self._api_get(path, params=params)
            if data is None:
                break

            if isinstance(data, list):
                records = data
            else:
                break

            if not records:
                break

            all_records.extend(records)
            log.info("  ... fetched %d records (total: %d)", len(records), len(all_records))

            if len(records) < top:
                break
            skip += top

        return all_records

    def close(self):
        """Clean up resources."""
        self.session.close()
        if self._logger:
            self._logger.close()


# ---------------------------------------------------------------------------
# Phase 0: Bootstrap Lookup Tables
# ---------------------------------------------------------------------------

def phase_0_bootstrap(api: LegistarAPI, state: dict) -> dict:
    """Fetch bodies, matter types, and persons for lookup."""
    log.info("=" * 60)
    log.info("PHASE 0: Bootstrap Lookup Tables")
    log.info("=" * 60)

    if api.dry_run:
        log.info("[DRY RUN] Would fetch /bodies, /mattertypes, /persons")
        return state

    # Bodies
    bodies = api._api_get("/bodies")
    if bodies:
        state["lookup_tables"]["bodies"] = {
            str(b["BodyId"]): {
                "id": b["BodyId"],
                "name": b["BodyName"],
                "type": b.get("BodyTypeName", ""),
                "active": b.get("BodyActiveFlag", 1),
            }
            for b in bodies
        }
        log.info("Fetched %d bodies", len(bodies))
        for b in bodies:
            log.info("  Body %d: %s (%s)", b["BodyId"], b["BodyName"],
                     b.get("BodyTypeName", ""))
    else:
        log.warning("Could not fetch bodies")

    if _shutdown_requested:
        save_state(state)
        return state

    # Matter types
    mtypes = api._api_get("/mattertypes")
    if mtypes:
        state["lookup_tables"]["matter_types"] = {
            str(m["MatterTypeId"]): {
                "id": m["MatterTypeId"],
                "name": m["MatterTypeName"],
            }
            for m in mtypes
        }
        log.info("Fetched %d matter types", len(mtypes))
    else:
        log.warning("Could not fetch matter types")

    if _shutdown_requested:
        save_state(state)
        return state

    # Persons
    persons = api._api_get("/persons")
    if persons:
        state["lookup_tables"]["persons"] = {
            str(p["PersonId"]): {
                "id": p["PersonId"],
                "name": p.get("PersonFullName", ""),
                "active": p.get("PersonActiveFlag", 1),
            }
            for p in persons
        }
        log.info("Fetched %d persons", len(persons))
    else:
        log.warning("Could not fetch persons")

    if 0 not in state["phases_completed"]:
        state["phases_completed"].append(0)
    save_state(state)
    log.info("Phase 0 complete")
    return state


# ---------------------------------------------------------------------------
# Phase 1: Enumerate Events (Meetings)
# ---------------------------------------------------------------------------

def phase_1_events(api: LegistarAPI, state: dict,
                   body_ids: Optional[List[int]] = None,
                   start_date: Optional[str] = None) -> dict:
    """Enumerate meetings for each body via paginated OData queries."""
    log.info("=" * 60)
    log.info("PHASE 1: Enumerate Events (Meetings)")
    log.info("=" * 60)

    # Determine which bodies to crawl
    if body_ids:
        targets = body_ids
    elif state["lookup_tables"]["bodies"]:
        targets = [int(k) for k in state["lookup_tables"]["bodies"].keys()]
    else:
        # Fallback: fetch bodies first
        log.info("No bodies in state — running bootstrap first")
        state = phase_0_bootstrap(api, state)
        targets = [int(k) for k in state["lookup_tables"]["bodies"].keys()]

    if not targets:
        log.error("No body IDs to enumerate")
        return state

    log.info("Enumerating events for %d bodies", len(targets))
    new_events = 0

    for body_id in targets:
        if _shutdown_requested:
            break

        body_name = state["lookup_tables"]["bodies"].get(
            str(body_id), {}
        ).get("name", f"Body {body_id}")
        log.info("--- Body %d: %s ---", body_id, body_name)

        # Build OData filter
        filter_parts = [f"EventBodyId eq {body_id}"]
        if start_date:
            filter_parts.append(f"EventDate ge datetime'{start_date}'")
        filter_expr = " and ".join(filter_parts)

        events = api._paginate_odata(
            "/events",
            filter_expr=filter_expr,
            orderby="EventDate desc",
        )

        for ev in events:
            eid = str(ev.get("EventId", ""))
            if not eid:
                continue
            if eid not in state["events"]:
                state["events"][eid] = {
                    "EventId": ev["EventId"],
                    "EventBodyId": ev.get("EventBodyId"),
                    "EventBodyName": ev.get("EventBodyName", body_name),
                    "EventDate": ev.get("EventDate", ""),
                    "EventTime": ev.get("EventTime", ""),
                    "EventLocation": ev.get("EventLocation", ""),
                    "EventAgendaFile": ev.get("EventAgendaFile", ""),
                    "EventMinutesFile": ev.get("EventMinutesFile", ""),
                    "EventInSiteURL": ev.get("EventInSiteURL", ""),
                    "EventAgendaStatusName": ev.get("EventAgendaStatusName", ""),
                    "EventMinutesStatusName": ev.get("EventMinutesStatusName", ""),
                    "items_fetched": False,
                }
                new_events += 1

                # Register agenda/minutes PDFs for download
                _register_event_pdfs(state, ev, body_name)

        log.info("  %d events found for %s", len(events), body_name)
        save_state(state)

    state["stats"]["events_fetched"] = len(state["events"])
    log.info("Phase 1 complete: %d total events (%d new)",
             len(state["events"]), new_events)

    if 1 not in state["phases_completed"]:
        state["phases_completed"].append(1)
    save_state(state)
    return state


def _register_event_pdfs(state: dict, event: dict, body_name: str):
    """Register agenda and minutes PDFs from an event record."""
    eid = event.get("EventId", "")
    date_str = _parse_date(event.get("EventDate", ""))
    slug = _slugify(body_name)

    for field_name, source_type in [("EventAgendaFile", "agenda"),
                                     ("EventMinutesFile", "minutes")]:
        url = event.get(field_name, "")
        if url and url.strip():
            key = f"event_{eid}_{source_type}"
            if key not in state["pdf_downloads"]:
                filename = f"{slug}_{source_type}_{date_str}.pdf"
                state["pdf_downloads"][key] = {
                    "url": url.strip(),
                    "status": "pending",
                    "filename": _sanitize_filename(filename),
                    "source_type": source_type,
                    "event_id": eid,
                }
                state["stats"]["pdfs_discovered"] = state["stats"].get("pdfs_discovered", 0) + 1


# ---------------------------------------------------------------------------
# Phase 2: Fetch Event Items (Agenda Items)
# ---------------------------------------------------------------------------

def phase_2_items(api: LegistarAPI, state: dict,
                  body_ids: Optional[List[int]] = None) -> dict:
    """Fetch agenda items for each event and collect unique matter IDs."""
    log.info("=" * 60)
    log.info("PHASE 2: Fetch Event Items (Agenda Items)")
    log.info("=" * 60)

    events_to_fetch = []
    for eid, ev in state["events"].items():
        if ev.get("items_fetched"):
            continue
        if body_ids and ev.get("EventBodyId") not in body_ids:
            continue
        events_to_fetch.append(eid)

    log.info("%d events need item fetching", len(events_to_fetch))
    fetched = 0

    for eid in events_to_fetch:
        if _shutdown_requested:
            break

        items = api._api_get(f"/events/{eid}/eventitems")
        if items is None:
            if api.dry_run:
                continue
            items = []

        state["event_items"][eid] = []
        for item in items:
            state["event_items"][eid].append({
                "EventItemId": item.get("EventItemId"),
                "EventItemTitle": item.get("EventItemTitle", ""),
                "EventItemMatterId": item.get("EventItemMatterId"),
                "EventItemMatterFile": item.get("EventItemMatterFile", ""),
                "EventItemMatterName": item.get("EventItemMatterName", ""),
                "EventItemMatterType": item.get("EventItemMatterType", ""),
                "EventItemActionId": item.get("EventItemActionId"),
                "EventItemActionName": item.get("EventItemActionName", ""),
                "EventItemPassedFlagName": item.get("EventItemPassedFlagName", ""),
                "EventItemRollCallFlag": item.get("EventItemRollCallFlag"),
                "EventItemAgendaNote": item.get("EventItemAgendaNote", ""),
                "EventItemMinutesNote": item.get("EventItemMinutesNote", ""),
            })

        state["events"][eid]["items_fetched"] = True
        fetched += 1

        if fetched % 50 == 0:
            save_state(state)
            log.info("  Progress: %d/%d events fetched", fetched, len(events_to_fetch))

    # Count unique matter IDs
    matter_ids = set()
    for eid, items in state["event_items"].items():
        for item in items:
            mid = item.get("EventItemMatterId")
            if mid is not None:
                matter_ids.add(mid)

    state["stats"]["event_items_fetched"] = fetched
    log.info("Phase 2 complete: fetched items for %d events, %d unique matters found",
             fetched, len(matter_ids))

    if 2 not in state["phases_completed"]:
        state["phases_completed"].append(2)
    save_state(state)
    return state


# ---------------------------------------------------------------------------
# Phase 3: Fetch Matter Details, Attachments, Histories, Sponsors
# ---------------------------------------------------------------------------

def phase_3_matters(api: LegistarAPI, state: dict,
                    matter_type_filter: Optional[str] = None) -> dict:
    """Fetch full details for each unique matter referenced in event items."""
    log.info("=" * 60)
    log.info("PHASE 3: Fetch Matter Details")
    log.info("=" * 60)

    # Collect all unique matter IDs from event items
    all_matter_ids = set()
    for eid, items in state["event_items"].items():
        for item in items:
            mid = item.get("EventItemMatterId")
            if mid is not None:
                all_matter_ids.add(mid)

    # Filter to only those not yet fetched
    to_fetch = []
    for mid in all_matter_ids:
        mid_str = str(mid)
        if mid_str in state["matters"] and state["matters"][mid_str].get("details_fetched"):
            continue
        to_fetch.append(mid)

    log.info("%d unique matters, %d need fetching", len(all_matter_ids), len(to_fetch))
    fetched = 0

    for mid in to_fetch:
        if _shutdown_requested:
            break

        mid_str = str(mid)

        # 1. Matter metadata
        matter = api._api_get(f"/matters/{mid}")
        if matter is None:
            if not api.dry_run:
                state["matters"][mid_str] = {"details_fetched": True, "error": "not_found"}
            continue

        # Apply matter type filter if specified
        if matter_type_filter:
            mtype = matter.get("MatterTypeName", "")
            if matter_type_filter.lower() not in mtype.lower():
                state["matters"][mid_str] = {"details_fetched": True, "filtered": True}
                continue

        state["matters"][mid_str] = {
            "MatterId": matter.get("MatterId"),
            "MatterFile": matter.get("MatterFile", ""),
            "MatterName": matter.get("MatterName", ""),
            "MatterTitle": matter.get("MatterTitle", ""),
            "MatterTypeName": matter.get("MatterTypeName", ""),
            "MatterTypeId": matter.get("MatterTypeId"),
            "MatterStatusName": matter.get("MatterStatusName", ""),
            "MatterBodyName": matter.get("MatterBodyName", ""),
            "MatterIntroDate": matter.get("MatterIntroDate", ""),
            "MatterAgendaDate": matter.get("MatterAgendaDate", ""),
            "MatterPassedDate": matter.get("MatterPassedDate", ""),
            "MatterEnactmentDate": matter.get("MatterEnactmentDate", ""),
            "MatterEnactmentNumber": matter.get("MatterEnactmentNumber"),
            "MatterRequester": matter.get("MatterRequester", ""),
            "MatterNotes": matter.get("MatterNotes", ""),
            "MatterVersion": matter.get("MatterVersion", ""),
            "MatterRestrictViewViaWeb": matter.get("MatterRestrictViewViaWeb", 0),
            "details_fetched": False,  # will set True after all sub-fetches
        }

        # 2. Attachments
        attachments = api._api_get(f"/matters/{mid}/attachments")
        if attachments and isinstance(attachments, list):
            state["attachments"][mid_str] = []
            for att in attachments:
                att_record = {
                    "MatterAttachmentId": att.get("MatterAttachmentId"),
                    "MatterAttachmentName": att.get("MatterAttachmentName", ""),
                    "MatterAttachmentHyperlink": att.get("MatterAttachmentHyperlink", ""),
                    "MatterAttachmentFileName": att.get("MatterAttachmentFileName", ""),
                    "MatterAttachmentIsSupportingDocument": att.get("MatterAttachmentIsSupportingDocument"),
                    "MatterAttachmentIsLinkedFromMatterName": att.get("MatterAttachmentIsLinkedFromMatterName"),
                }
                state["attachments"][mid_str].append(att_record)

                # Register PDF for download
                url = att.get("MatterAttachmentHyperlink", "")
                if url and url.strip():
                    matter_file = matter.get("MatterFile", f"matter_{mid}")
                    att_name = att.get("MatterAttachmentName", f"att_{att.get('MatterAttachmentId', 'unknown')}")
                    key = f"matter_{mid}_att_{att.get('MatterAttachmentId', '')}"
                    if key not in state["pdf_downloads"]:
                        filename = f"{_sanitize_filename(matter_file)}_{_sanitize_filename(att_name)}.pdf"
                        state["pdf_downloads"][key] = {
                            "url": url.strip(),
                            "status": "pending",
                            "filename": filename,
                            "source_type": "attachment",
                            "matter_id": mid_str,
                        }
                        state["stats"]["pdfs_discovered"] = state["stats"].get("pdfs_discovered", 0) + 1

            state["stats"]["attachments_fetched"] = state["stats"].get("attachments_fetched", 0) + len(attachments)
        else:
            state["attachments"][mid_str] = []

        if _shutdown_requested:
            save_state(state)
            return state

        # 3. Histories (action details)
        histories = api._api_get(f"/matters/{mid}/histories")
        if histories and isinstance(histories, list):
            state["histories"][mid_str] = [
                {
                    "MatterHistoryId": h.get("MatterHistoryId"),
                    "MatterHistoryActionDate": h.get("MatterHistoryActionDate", ""),
                    "MatterHistoryActionName": h.get("MatterHistoryActionName", ""),
                    "MatterHistoryActionBodyName": h.get("MatterHistoryActionBodyName", ""),
                    "MatterHistoryActionBodyId": h.get("MatterHistoryActionBodyId"),
                    "MatterHistoryPassedFlagName": h.get("MatterHistoryPassedFlagName", ""),
                    "MatterHistoryTally": h.get("MatterHistoryTally", ""),
                    "MatterHistoryActionText": h.get("MatterHistoryActionText", ""),
                }
                for h in histories
            ]
            state["stats"]["histories_fetched"] = state["stats"].get("histories_fetched", 0) + len(histories)
        else:
            state["histories"][mid_str] = []

        if _shutdown_requested:
            save_state(state)
            return state

        # 4. Sponsors
        sponsors = api._api_get(f"/matters/{mid}/sponsors")
        if sponsors and isinstance(sponsors, list):
            state["sponsors"][mid_str] = [
                {
                    "MatterSponsorNameId": s.get("MatterSponsorNameId"),
                    "MatterSponsorName": s.get("MatterSponsorName", ""),
                    "MatterSponsorBodyId": s.get("MatterSponsorBodyId"),
                    "MatterSponsorSequence": s.get("MatterSponsorSequence"),
                }
                for s in sponsors
            ]
            state["stats"]["sponsors_fetched"] = state["stats"].get("sponsors_fetched", 0) + len(sponsors)
        else:
            state["sponsors"][mid_str] = []

        state["matters"][mid_str]["details_fetched"] = True
        fetched += 1

        if fetched % 25 == 0:
            save_state(state)
            log.info("  Progress: %d/%d matters fetched", fetched, len(to_fetch))

    state["stats"]["matters_fetched"] = sum(
        1 for m in state["matters"].values()
        if m.get("details_fetched") and not m.get("error") and not m.get("filtered")
    )
    log.info("Phase 3 complete: %d matters fetched (%d new)",
             state["stats"]["matters_fetched"], fetched)

    if 3 not in state["phases_completed"]:
        state["phases_completed"].append(3)
    save_state(state)
    return state


# ---------------------------------------------------------------------------
# Phase 4: Download PDFs
# ---------------------------------------------------------------------------

def phase_4_download(api: LegistarAPI, state: dict) -> dict:
    """Download all discovered PDFs with validation and retry."""
    log.info("=" * 60)
    log.info("PHASE 4: Download PDFs")
    log.info("=" * 60)

    PDF_DIR.mkdir(parents=True, exist_ok=True)

    pending = {k: v for k, v in state["pdf_downloads"].items()
               if v.get("status") == "pending"}
    log.info("%d PDFs pending download (of %d total discovered)",
             len(pending), len(state["pdf_downloads"]))

    if api.dry_run:
        log.info("[DRY RUN] Would download %d PDFs to %s", len(pending), PDF_DIR)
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
        filepath = PDF_DIR / filename

        if filepath.exists() and filepath.stat().st_size >= MIN_PDF_SIZE:
            state["pdf_downloads"][key]["status"] = "downloaded"
            state["pdf_downloads"][key]["filepath"] = str(filepath)
            state["pdf_downloads"][key]["file_size"] = filepath.stat().st_size
            downloaded += 1
            continue

        success = _download_pdf(api.session, url, filepath)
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

    log.info("Phase 4 complete: %d downloaded, %d failed this run",
             downloaded, failed)
    log.info("  Totals: %d downloaded, %d failed, %d pending",
             state["stats"]["pdfs_downloaded"],
             state["stats"]["pdfs_failed"],
             sum(1 for v in state["pdf_downloads"].values() if v.get("status") == "pending"))

    if 4 not in state["phases_completed"]:
        state["phases_completed"].append(4)
    save_state(state)
    return state


def _download_pdf(session: requests.Session, url: str, filepath: Path) -> bool:
    """Download a single PDF with retry, backoff, and validation.

    Uses chunked streaming to handle large files (some zoning case plans are
    20MB+) and logs progress for files over 1MB.
    Returns True on success, False on failure.
    """
    max_pdf_size = 100 * 1024 * 1024  # 100 MB hard limit

    for attempt in range(MAX_RETRIES):
        if _shutdown_requested:
            return False

        try:
            time.sleep(DOWNLOAD_DELAY)
            # Override Accept header — the API session sets Accept: application/json
            # but the Granicus CDN returns 406 unless Accept includes */* or PDF types
            resp = session.get(url, timeout=(30, DOWNLOAD_TIMEOUT), stream=True,
                               headers={"Accept": "*/*"})

            if resp.status_code == 200:
                # Stream in chunks to avoid blocking on huge files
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
                if content_length and total > 1024 * 1024:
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
# Phase 5: Assemble Output JSON
# ---------------------------------------------------------------------------

def phase_5_assemble(state: dict) -> dict:
    """Compile structured output JSON from collected data."""
    log.info("=" * 60)
    log.info("PHASE 5: Assemble Output JSON")
    log.info("=" * 60)

    output = {
        "metadata": {
            "municipality": "Richmond, VA",
            "source": "Legistar REST API",
            "api_base": API_BASE,
            "generated_at": datetime.now().isoformat(),
            "stats": dict(state["stats"]),
        },
        "bodies": {},
        "events": [],
        "matters": [],
    }

    # Bodies
    for bid, body in state["lookup_tables"].get("bodies", {}).items():
        output["bodies"][bid] = body

    # Events with inline items
    for eid, ev in state["events"].items():
        event_record = dict(ev)
        event_record.pop("items_fetched", None)

        # Attach items
        items = state["event_items"].get(eid, [])
        event_record["items"] = items

        # Attach download info for agenda/minutes
        for source_type in ["agenda", "minutes"]:
            key = f"event_{eid}_{source_type}"
            dl = state["pdf_downloads"].get(key)
            if dl:
                event_record[f"{source_type}_pdf"] = {
                    "url": dl.get("url", ""),
                    "status": dl.get("status", ""),
                    "filename": dl.get("filename", ""),
                    "file_size": dl.get("file_size"),
                }

        output["events"].append(event_record)

    # Sort events by date descending
    output["events"].sort(
        key=lambda e: e.get("EventDate", ""),
        reverse=True,
    )

    # Matters with attachments, histories, sponsors
    for mid, matter in state["matters"].items():
        if matter.get("error") or matter.get("filtered"):
            continue

        matter_record = dict(matter)
        matter_record.pop("details_fetched", None)

        # Attachments with download info
        atts = state["attachments"].get(mid, [])
        enriched_atts = []
        for att in atts:
            att_record = dict(att)
            att_id = att.get("MatterAttachmentId", "")
            key = f"matter_{mid}_att_{att_id}"
            dl = state["pdf_downloads"].get(key)
            if dl:
                att_record["download_status"] = dl.get("status", "")
                att_record["local_filename"] = dl.get("filename", "")
                att_record["file_size"] = dl.get("file_size")
            enriched_atts.append(att_record)

        matter_record["attachments"] = enriched_atts
        matter_record["histories"] = state["histories"].get(mid, [])
        matter_record["sponsors"] = state["sponsors"].get(mid, [])

        output["matters"].append(matter_record)

    # Sort matters by intro date descending
    output["matters"].sort(
        key=lambda m: m.get("MatterIntroDate", "") or "",
        reverse=True,
    )

    # Write output
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2, default=str)

    log.info("Output written to %s", OUTPUT_FILE)
    log.info("  %d bodies, %d events, %d matters",
             len(output["bodies"]),
             len(output["events"]),
             len(output["matters"]))

    if 5 not in state["phases_completed"]:
        state["phases_completed"].append(5)
    save_state(state)
    return state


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
    """Extract YYYY-MM-DD from a Legistar datetime string."""
    if not date_str:
        return "unknown-date"
    # Legistar returns dates like "2024-01-15T00:00:00"
    match = re.match(r"(\d{4}-\d{2}-\d{2})", date_str)
    if match:
        return match.group(1)
    return "unknown-date"


def _print_summary(state: dict):
    """Print a summary of the current state."""
    stats = state["stats"]
    print("\n" + "=" * 60)
    print("RICHMOND VA LEGISTAR CRAWL SUMMARY")
    print("=" * 60)
    print(f"  Bodies:         {len(state['lookup_tables'].get('bodies', {}))}")
    print(f"  Matter Types:   {len(state['lookup_tables'].get('matter_types', {}))}")
    print(f"  Persons:        {len(state['lookup_tables'].get('persons', {}))}")
    print(f"  Events:         {stats.get('events_fetched', len(state['events']))}")
    print(f"  Matters:        {stats.get('matters_fetched', 0)}")
    print(f"  Attachments:    {stats.get('attachments_fetched', 0)}")
    print(f"  Histories:      {stats.get('histories_fetched', 0)}")
    print(f"  Sponsors:       {stats.get('sponsors_fetched', 0)}")
    print(f"  PDFs Discovered:{stats.get('pdfs_discovered', 0)}")
    print(f"  PDFs Downloaded:{stats.get('pdfs_downloaded', 0)}")
    print(f"  PDFs Failed:    {stats.get('pdfs_failed', 0)}")
    pending = sum(1 for v in state["pdf_downloads"].values() if v.get("status") == "pending")
    print(f"  PDFs Pending:   {pending}")
    print(f"  Phases Done:    {sorted(state.get('phases_completed', []))}")
    print(f"  State File:     {STATE_FILE}")
    print(f"  Last Updated:   {stats.get('last_updated', 'never')}")
    print("=" * 60)


# ---------------------------------------------------------------------------
# CLI: argparse, phase dispatch, summary
# ---------------------------------------------------------------------------

def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Richmond VA Legistar Deep Crawler",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                                # all phases, all bodies
  %(prog)s --phase events                 # enumerate meetings only
  %(prog)s --body-id 206                  # Board of Zoning Appeals only
  %(prog)s --start-date 2024-01-01        # recent events only
  %(prog)s --matter-type Ordinance        # ordinances only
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
        "--body-id",
        type=int,
        action="append",
        help="Filter to specific body ID(s) (repeatable)",
    )
    parser.add_argument(
        "--start-date",
        help="Only fetch events on or after this date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--matter-type",
        help="Filter matters by type name (e.g., Ordinance, Resolution)",
    )
    parser.add_argument(
        "--discover-only",
        action="store_true",
        help="Run phases 0-3 only (enumerate, don't download)",
    )
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Run phase 4 only (download previously discovered PDFs)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what would be done without making API calls",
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

    # Validate date format
    if args.start_date:
        try:
            datetime.strptime(args.start_date, "%Y-%m-%d")
        except ValueError:
            log.error("Invalid date format: %s (expected YYYY-MM-DD)", args.start_date)
            sys.exit(1)

    # Initialize API client
    api = LegistarAPI(dry_run=args.dry_run)

    try:
        # Determine which phases to run
        if args.phase:
            phase_num = PHASE_NAMES[args.phase]
            phases_to_run = [phase_num]
        elif args.download_only:
            phases_to_run = [4]
        elif args.discover_only:
            phases_to_run = [0, 1, 2, 3]
        else:
            phases_to_run = [0, 1, 2, 3, 4, 5]

        log.info("Richmond VA Legistar Deep Crawler")
        log.info("Phases to run: %s", phases_to_run)
        if args.body_id:
            log.info("Body filter: %s", args.body_id)
        if args.start_date:
            log.info("Start date filter: %s", args.start_date)
        if args.matter_type:
            log.info("Matter type filter: %s", args.matter_type)
        if args.dry_run:
            log.info("DRY RUN MODE — no API calls will be made")

        # Execute phases
        for phase in phases_to_run:
            if _shutdown_requested:
                log.warning("Shutdown requested — stopping before phase %d", phase)
                break

            if phase == 0:
                state = phase_0_bootstrap(api, state)
            elif phase == 1:
                state = phase_1_events(api, state,
                                       body_ids=args.body_id,
                                       start_date=args.start_date)
            elif phase == 2:
                state = phase_2_items(api, state,
                                      body_ids=args.body_id)
            elif phase == 3:
                state = phase_3_matters(api, state,
                                        matter_type_filter=args.matter_type)
            elif phase == 4:
                state = phase_4_download(api, state)
            elif phase == 5:
                state = phase_5_assemble(state)

        # Final save and summary
        save_state(state)
        _print_summary(state)

        if _shutdown_requested:
            log.warning("Crawl interrupted — state saved. Re-run to resume.")
        else:
            log.info("Crawl complete!")

    finally:
        api.close()


if __name__ == "__main__":
    main()
