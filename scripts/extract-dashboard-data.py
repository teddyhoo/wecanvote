#!/usr/bin/env python3
"""
One-time extraction script: pulls embedded JavaScript data from the original
virginia-political-dashboard.html into standalone JSON files.

Extracts:
  1. VA_GEO        -> data/va-geo.json
  2. MAP_INFO       -> data/map-info.json
  3. VOTE_DATA      -> data/vote-summaries.json
  4. DEVIANT_DATA   -> data/party-deviations.json
  5. LOBBY_DATA     -> data/lobby-summary.json  (embedded summary subset)
  6. officersBarData -> (computed from local-officers.json at render time)
  7. specialBarData  -> (computed from special-districts.json at render time)
"""
import json
import re
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DASHBOARD_FILE = os.path.join(BASE_DIR, 'archive', 'virginia-political-dashboard.html')
DATA_DIR = os.path.join(BASE_DIR, 'data')

# Fallback: check original location
if not os.path.exists(DASHBOARD_FILE):
    DASHBOARD_FILE = os.path.join(BASE_DIR, 'virginia-political-dashboard.html')

def extract_js_var(html, var_name, var_type='object'):
    """Extract a JavaScript variable assignment from HTML source."""
    if var_type == 'array':
        pattern = rf'var\s+{var_name}\s*=\s*(\[.*?\]);'
    else:
        pattern = rf'var\s+{var_name}\s*=\s*(\{{.*?\}});'

    match = re.search(pattern, html)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError as e:
            print(f"  WARNING: Could not parse {var_name} as JSON: {e}")
            # Try to return raw string for manual inspection
            return None
    return None


def extract_const_var(html, var_name, var_type='object'):
    """Extract a const/let variable assignment."""
    if var_type == 'array':
        pattern = rf'(?:const|let)\s+{var_name}\s*=\s*(\[.*?\]);'
    else:
        pattern = rf'(?:const|let)\s+{var_name}\s*=\s*(\{{.*?\}});'

    match = re.search(pattern, html)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            return None
    return None


def main():
    if not os.path.exists(DASHBOARD_FILE):
        print(f"ERROR: Dashboard file not found at {DASHBOARD_FILE}")
        sys.exit(1)

    print(f"Reading dashboard from {DASHBOARD_FILE}...")
    with open(DASHBOARD_FILE, 'r') as f:
        html = f.read()

    print(f"Dashboard size: {len(html):,} bytes")
    os.makedirs(DATA_DIR, exist_ok=True)

    # 1. VA_GEO (GeoJSON)
    print("\n1. Extracting VA_GEO...")
    geo_match = re.search(r'var\s+VA_GEO\s*=\s*(\{"type":"FeatureCollection".*?\});', html)
    if geo_match:
        try:
            geo_data = json.loads(geo_match.group(1))
            out_path = os.path.join(DATA_DIR, 'va-geo.json')
            with open(out_path, 'w') as f:
                json.dump(geo_data, f)
            print(f"  -> {out_path} ({os.path.getsize(out_path):,} bytes, {len(geo_data.get('features', []))} features)")
        except json.JSONDecodeError as e:
            print(f"  WARNING: Could not parse VA_GEO: {e}")
    else:
        print("  WARNING: VA_GEO not found in dashboard")

    # 2. MAP_INFO
    print("\n2. Extracting MAP_INFO...")
    map_match = re.search(r'var\s+MAP_INFO\s*=\s*(\{.*?\});', html)
    if map_match:
        try:
            map_data = json.loads(map_match.group(1))
            out_path = os.path.join(DATA_DIR, 'map-info.json')
            with open(out_path, 'w') as f:
                json.dump(map_data, f)
            print(f"  -> {out_path} ({os.path.getsize(out_path):,} bytes, {len(map_data)} localities)")
        except json.JSONDecodeError as e:
            print(f"  WARNING: Could not parse MAP_INFO: {e}")
    else:
        print("  WARNING: MAP_INFO not found in dashboard")

    # 3. VOTE_DATA
    print("\n3. Extracting VOTE_DATA...")
    vd_match = re.search(r'var\s+VOTE_DATA\s*=\s*(\[.*?\]);', html)
    if vd_match:
        try:
            vote_data = json.loads(vd_match.group(1))
            out_path = os.path.join(DATA_DIR, 'vote-summaries.json')
            with open(out_path, 'w') as f:
                json.dump(vote_data, f, separators=(',', ':'))
            print(f"  -> {out_path} ({os.path.getsize(out_path):,} bytes, {len(vote_data)} members)")
        except json.JSONDecodeError as e:
            print(f"  WARNING: Could not parse VOTE_DATA: {e}")
    else:
        print("  WARNING: VOTE_DATA not found in dashboard")

    # 4. DEVIANT_DATA
    print("\n4. Extracting DEVIANT_DATA...")
    dd_match = re.search(r'var\s+DEVIANT_DATA\s*=\s*(\{.*?\});', html)
    if dd_match:
        try:
            dev_data = json.loads(dd_match.group(1))
            out_path = os.path.join(DATA_DIR, 'party-deviations.json')
            with open(out_path, 'w') as f:
                json.dump(dev_data, f, separators=(',', ':'))
            stats = dev_data.get('stats', {})
            members = dev_data.get('members', {})
            bills = dev_data.get('bills', [])
            print(f"  -> {out_path} ({os.path.getsize(out_path):,} bytes, {len(members)} members, {len(bills)} bills)")
            print(f"     Party-line votes: {stats.get('total_party_line_votes', '?')}")
        except json.JSONDecodeError as e:
            print(f"  WARNING: Could not parse DEVIANT_DATA: {e}")
    else:
        print("  WARNING: DEVIANT_DATA not found in dashboard")

    # 5. LOBBY_DATA (embedded summary)
    print("\n5. Extracting LOBBY_DATA...")
    lobby_match = re.search(r'var\s+LOBBY_DATA\s*=\s*(\{.*?\});', html)
    if lobby_match:
        try:
            lobby_data = json.loads(lobby_match.group(1))
            out_path = os.path.join(DATA_DIR, 'lobby-summary.json')
            with open(out_path, 'w') as f:
                json.dump(lobby_data, f, separators=(',', ':'))
            print(f"  -> {out_path} ({os.path.getsize(out_path):,} bytes)")
        except json.JSONDecodeError as e:
            print(f"  WARNING: Could not parse LOBBY_DATA: {e}")
    else:
        print("  WARNING: LOBBY_DATA not found (may be loaded at runtime)")

    # 6. BODY_MEMBERS
    print("\n6. Checking BODY_MEMBERS...")
    bm_match = re.search(r'var\s+BODY_MEMBERS\s*=', html)
    if bm_match:
        print("  Found BODY_MEMBERS (data already in local-governing-bodies.json, skipping)")
    else:
        print("  BODY_MEMBERS not found (OK if inline or loaded from JSON)")

    # 7. SCHOOL_MEMBERS
    print("\n7. Checking SCHOOL_MEMBERS...")
    sm_match = re.search(r'var\s+SCHOOL_MEMBERS\s*=', html)
    if sm_match:
        print("  Found SCHOOL_MEMBERS (data already in school-boards.json, skipping)")
    else:
        print("  SCHOOL_MEMBERS not found (OK if inline or loaded from JSON)")

    print("\n--- Extraction complete ---")


if __name__ == '__main__':
    main()
