#!/usr/bin/env python3
"""
Extract Virginia municipality data from build-local-governing-bodies.py.

Reads the hardcoded locality dictionaries and outputs a clean
data/virginia-municipalities.json with metadata for all 133 localities
(38 independent cities + 95 counties).

This becomes the single source of truth for the locality list.
"""
import json
import os
import sys
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(BASE_DIR, 'data')

# Import the build script to get the locality data
sys.path.insert(0, SCRIPT_DIR)
from importlib import util as importutil

def load_build_module():
    """Load build-local-governing-bodies.py as a module."""
    build_path = os.path.join(SCRIPT_DIR, 'build-local-governing-bodies.py')
    spec = importutil.spec_from_file_location("build_lgb", build_path)
    mod = importutil.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def extract_locality(entry):
    """Extract municipality metadata from a governing body entry (strip members)."""
    result = {
        "name": entry["name"],
        "type": entry["type"],
        "governing_body": entry["governing_body"],
        "total_seats": entry["total_seats"],
        "election_method": entry.get("election_method", ""),
    }
    if entry["type"] == "city":
        result["form_of_government"] = entry.get("form_of_government", "")
        result["mayor_selection"] = entry.get("mayor_selection", "")
    return result

def main():
    print("Loading build-local-governing-bodies.py...")
    mod = load_build_module()

    all_localities = []

    # Cities
    cities = mod.build_cities()
    print(f"  Found {len(cities)} cities")
    for c in cities:
        all_localities.append(extract_locality(c))

    # Counties - 5 functions
    county_funcs = [
        'build_counties_ac', 'build_counties_dh', 'build_counties_in',
        'build_counties_or', 'build_counties_sy'
    ]
    county_count = 0
    for func_name in county_funcs:
        func = getattr(mod, func_name, None)
        if func:
            counties = func()
            county_count += len(counties)
            for c in counties:
                all_localities.append(extract_locality(c))

    print(f"  Found {county_count} counties")
    print(f"  Total: {len(all_localities)} localities")

    # Sort alphabetically by name
    all_localities.sort(key=lambda x: x["name"])

    output = {
        "schema": "wecanvote-virginia-municipalities-v1",
        "generated": datetime.now().strftime("%Y-%m-%d"),
        "count": len(all_localities),
        "localities": all_localities,
    }

    out_path = os.path.join(DATA_DIR, 'virginia-municipalities.json')
    with open(out_path, 'w') as f:
        json.dump(output, f, indent=2)
    print(f"\nWrote {out_path} ({os.path.getsize(out_path):,} bytes)")

if __name__ == '__main__':
    main()
