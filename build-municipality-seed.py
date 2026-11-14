#!/usr/bin/env python3
"""Build Virginia Municipality Seed URLs.

Reads virginia-local-governing-bodies.json (133 localities) and produces
virginia-municipalities.json with curated official website URLs for each
city and county.

Usage:
  python3 build-municipality-seed.py              # generate seed file
  python3 build-municipality-seed.py --verify      # HEAD-check all URLs
  python3 build-municipality-seed.py --stats       # print coverage stats
"""

import argparse
import json
import os
import ssl
import sys
import time
import urllib.request
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_FILE = os.path.join(SCRIPT_DIR, "virginia-local-governing-bodies.json")
OUTPUT_FILE = os.path.join(SCRIPT_DIR, "virginia-municipalities.json")
TODAY = datetime.now().strftime("%Y-%m-%d")

USER_AGENT = "WeCanVote-VA-Municipality-Crawler/1.0 (civic data project; polite; cached)"


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------------------
# Hand-researched seed URLs for all 133 Virginia localities
# ---------------------------------------------------------------------------

SEED_URLS = {
    # === 38 Independent Cities ===
    "Alexandria": "https://www.alexandriava.gov",
    "Bristol": "https://www.bristolva.org",
    "Buena Vista": "https://www.bvcity.org",
    "Charlottesville": "https://www.charlottesville.gov",
    "Chesapeake": "https://www.cityofchesapeake.net",
    "Colonial Heights": "https://www.colonialheightsva.gov",
    "Covington": "https://www.covington.va.us",
    "Danville": "https://www.danvilleva.gov",
    "Emporia": "https://www.emporiava.com",
    "Fairfax City": "https://www.fairfaxva.gov",
    "Falls Church": "https://www.fallschurchva.gov",
    "Franklin City": "https://www.franklinva.com",
    "Fredericksburg": "https://www.fredericksburgva.gov",
    "Galax": "https://www.galaxva.com",
    "Hampton": "https://www.hampton.gov",
    "Harrisonburg": "https://www.harrisonburgva.gov",
    "Hopewell": "https://www.hopewellva.gov",
    "Lexington": "https://www.lexingtonva.gov",
    "Lynchburg": "https://www.lynchburgva.gov",
    "Manassas": "https://www.manassasva.gov",
    "Manassas Park": "https://www.manassasparkva.gov",
    "Martinsville": "https://www.martinsville-va.gov",
    "Newport News": "https://www.nnva.gov",
    "Norfolk": "https://www.norfolk.gov",
    "Norton": "https://www.nortonva.org",
    "Petersburg": "https://www.petersburgva.gov",
    "Poquoson": "https://www.poquoson-va.gov",
    "Portsmouth": "https://www.portsmouthva.gov",
    "Radford": "https://www.radfordva.gov",
    "Richmond": "https://www.rva.gov",
    "Roanoke": "https://www.roanokeva.gov",
    "Salem": "https://www.salemva.gov",
    "Staunton": "https://www.staunton.us",
    "Suffolk": "https://www.suffolkva.us",
    "Virginia Beach": "https://www.virginiabeach.gov",
    "Waynesboro": "https://www.waynesboro.va.us",
    "Williamsburg": "https://www.williamsburgva.gov",
    "Winchester": "https://www.winchesterva.gov",

    # === 95 Counties ===
    "Accomack": "https://www.co.accomack.va.us",
    "Albemarle": "https://www.albemarle.org",
    "Alleghany": "https://www.co.alleghany.va.us",
    "Amelia": "https://www.ameliacova.com",
    "Amherst": "https://www.countyofamherst.com",
    "Appomattox": "https://www.appomattoxcountyva.gov",
    "Arlington": "https://www.arlingtonva.us",
    "Augusta": "https://www.co.augusta.va.us",
    "Bath": "https://www.bathcountyva.org",
    "Bedford": "https://www.bedfordcountyva.gov",
    "Bland": "https://www.bland.org",
    "Botetourt": "https://www.botetourtva.gov",
    "Brunswick": "https://www.brunswickco.com",
    "Buchanan": "https://www.buchanancounty.com",
    "Buckingham": "https://www.buckinghamcounty.virginia.gov",
    "Campbell": "https://www.co.campbell.va.us",
    "Caroline": "https://www.co.caroline.va.us",
    "Carroll": "https://www.carrollcountyva.gov",
    "Charles City": "https://www.co.charles-city.va.us",
    "Charlotte": "https://www.charlottecountyva.gov",
    "Chesterfield": "https://www.chesterfield.gov",
    "Clarke": "https://www.clarkecounty.gov",
    "Craig": "https://www.craigcountyva.gov",
    "Culpeper": "https://www.culpepercounty.gov",
    "Cumberland": "https://www.cumberlandcounty.virginia.gov",
    "Dickenson": "https://www.dickensoncounty.com",
    "Dinwiddie": "https://www.dinwiddieva.us",
    "Essex": "https://www.essex-virginia.org",
    "Fairfax": "https://www.fairfaxcounty.gov",
    "Fauquier": "https://www.fauquiercounty.gov",
    "Floyd": "https://www.floydcova.org",
    "Fluvanna": "https://www.fluvannacounty.org",
    "Franklin County": "https://www.franklincountyva.gov",
    "Frederick": "https://www.fcva.us",
    "Giles": "https://www.gilescounty.org",
    "Gloucester": "https://www.gloucesterva.info",
    "Goochland": "https://www.goochlandva.us",
    "Grayson": "https://www.graysoncountyva.com",
    "Greene": "https://www.greenecountyva.gov",
    "Greensville": "https://www.greensvillecountyva.gov",
    "Halifax": "https://www.halifaxcountyva.gov",
    "Hanover": "https://www.hanovercounty.gov",
    "Henrico": "https://www.henrico.us",
    "Henry": "https://www.martinsville-henry.com",
    "Highland": "https://www.highlandcova.org",
    "Isle of Wight": "https://www.co.isle-of-wight.va.us",
    "James City": "https://www.jamescitycountyva.gov",
    "King and Queen": "https://www.kingandqueenco.net",
    "King George": "https://www.king-george.va.us",
    "King William": "https://www.kingwilliamcounty.us",
    "Lancaster": "https://www.lancova.com",
    "Lee": "https://www.leecountyva.gov",
    "Loudoun": "https://www.loudoun.gov",
    "Louisa": "https://www.louisacounty.gov",
    "Lunenburg": "https://www.lunenburgva.org",
    "Madison": "https://www.madisonco.virginia.gov",
    "Mathews": "https://www.mathewscountyva.gov",
    "Mecklenburg": "https://www.maborova.us",
    "Middlesex": "https://www.co.middlesex.va.us",
    "Montgomery": "https://www.montgomerycountyva.gov",
    "Nelson": "https://www.nelsoncounty.com",
    "New Kent": "https://www.co.new-kent.va.us",
    "Northampton": "https://www.co.northampton.va.us",
    "Northumberland": "https://www.northumberland-county.com",
    "Nottoway": "https://www.nottowayva.org",
    "Orange": "https://www.orangecountyva.gov",
    "Page": "https://www.pagecounty.virginia.gov",
    "Patrick": "https://www.co.patrick.va.us",
    "Pittsylvania": "https://www.pittsylvaniacountyva.gov",
    "Powhatan": "https://www.powhatanva.gov",
    "Prince Edward": "https://www.co.prince-edward.va.us",
    "Prince George": "https://www.princegeorgecountyva.gov",
    "Prince William": "https://www.pwcva.gov",
    "Pulaski": "https://www.pulaskicounty.org",
    "Rappahannock": "https://www.rappahannockcountyva.gov",
    "Richmond County": "https://www.co.richmond.va.us",
    "Roanoke County": "https://www.roanokecountyva.gov",
    "Rockbridge": "https://www.rockbridgecountyva.gov",
    "Rockingham": "https://www.rockinghamcountyva.gov",
    "Russell": "https://www.russellcountyva.us",
    "Scott": "https://www.scottcountyva.com",
    "Shenandoah": "https://www.shenandoahcountyva.us",
    "Smyth": "https://www.smythcounty.org",
    "Southampton": "https://www.southamptoncounty.org",
    "Spotsylvania": "https://www.spotsylvania.va.us",
    "Stafford": "https://www.staffordcountyva.gov",
    "Surry": "https://www.surrycountyva.gov",
    "Sussex": "https://www.sussexcountyva.gov",
    "Tazewell": "https://www.tazewellcounty.org",
    "Warren": "https://www.warrencountyva.net",
    "Washington": "https://www.washcova.com",
    "Westmoreland": "https://www.westmoreland-county.org",
    "Wise": "https://www.wisecounty.org",
    "Wythe": "https://www.wytheco.org",
    "York": "https://www.yorkcounty.gov",
}


def make_slug(name):
    """Convert locality name to filesystem-safe slug."""
    return name.lower().replace(" ", "-").replace(".", "")


def build_seed_file():
    """Read governing bodies JSON and produce municipalities JSON with seed URLs."""
    if not os.path.exists(INPUT_FILE):
        log("ERROR: %s not found" % INPUT_FILE)
        sys.exit(1)

    with open(INPUT_FILE, "r") as f:
        source = json.load(f)

    localities = []
    found = 0
    missing = 0

    for loc in source["localities"]:
        name = loc["name"]
        loc_type = loc["type"]
        slug = make_slug(name)

        url = SEED_URLS.get(name)
        if url:
            website_source = "seed"
            found += 1
        else:
            website_source = "unknown"
            missing += 1
            log("  WARNING: No seed URL for %s (%s)" % (name, loc_type))

        record = {
            "name": name,
            "type": loc_type,
            "slug": slug,
            "governing_body": loc.get("governing_body", ""),
            "form_of_government": loc.get("form_of_government", ""),
            "total_seats": loc.get("total_seats", 0),
            "website_url": url or "",
            "website_source": website_source,
            "crawl_status": "pending",
        }
        localities.append(record)

    output = {
        "schema": "wecanvote-va-municipalities-v1",
        "generated": TODAY,
        "state": "Virginia",
        "description": "Virginia municipality official website URLs for web crawling",
        "summary": {
            "total_localities": len(localities),
            "cities": sum(1 for l in localities if l["type"] == "city"),
            "counties": sum(1 for l in localities if l["type"] == "county"),
            "urls_from_seed": found,
            "urls_missing": missing,
        },
        "localities": localities,
    }

    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    log("Wrote %s" % OUTPUT_FILE)
    log("  %d localities, %d with seed URLs, %d missing" % (len(localities), found, missing))
    return output


def verify_urls(data):
    """HEAD-check all seed URLs and report reachability."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    reachable = 0
    unreachable = 0
    total = 0

    for loc in data["localities"]:
        url = loc.get("website_url")
        if not url:
            continue
        total += 1
        name = loc["name"]

        try:
            req = urllib.request.Request(url, method="HEAD", headers={
                "User-Agent": USER_AGENT,
            })
            resp = urllib.request.urlopen(req, timeout=15, context=ctx)
            code = resp.getcode()
            if code < 400:
                log("  OK  (%d) %s -> %s" % (code, name, url))
                reachable += 1
            else:
                log("  WARN (%d) %s -> %s" % (code, name, url))
                unreachable += 1
        except Exception as e:
            # Some servers reject HEAD; try GET
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": USER_AGENT,
                })
                resp = urllib.request.urlopen(req, timeout=15, context=ctx)
                code = resp.getcode()
                if code < 400:
                    log("  OK  (%d, GET fallback) %s -> %s" % (code, name, url))
                    reachable += 1
                else:
                    log("  WARN (%d) %s -> %s" % (code, name, url))
                    unreachable += 1
            except Exception as e2:
                log("  FAIL %s -> %s : %s" % (name, url, e2))
                unreachable += 1

        time.sleep(0.5)

    log("\nVerification complete: %d/%d reachable, %d unreachable"
        % (reachable, total, unreachable))


def print_stats(data):
    """Print coverage statistics."""
    localities = data["localities"]
    total = len(localities)
    cities = [l for l in localities if l["type"] == "city"]
    counties = [l for l in localities if l["type"] == "county"]

    with_url = [l for l in localities if l.get("website_url")]
    without_url = [l for l in localities if not l.get("website_url")]

    cities_with = [l for l in cities if l.get("website_url")]
    counties_with = [l for l in counties if l.get("website_url")]

    log("=" * 60)
    log("Virginia Municipality Seed URL Coverage")
    log("=" * 60)
    log("Total localities:  %d" % total)
    log("  Cities:          %d (%d with URLs)" % (len(cities), len(cities_with)))
    log("  Counties:        %d (%d with URLs)" % (len(counties), len(counties_with)))
    log("")
    log("URL coverage:      %d / %d (%.1f%%)" % (len(with_url), total,
        100.0 * len(with_url) / total if total else 0))
    log("")

    if without_url:
        log("Missing URLs (%d):" % len(without_url))
        for l in without_url:
            log("  - %s (%s)" % (l["name"], l["type"]))

    # Domain breakdown
    domains = {}
    for l in with_url:
        url = l["website_url"]
        # Extract domain suffix
        for suffix in [".gov", ".us", ".org", ".com", ".net", ".info"]:
            if suffix in url:
                domains[suffix] = domains.get(suffix, 0) + 1
                break

    log("\nDomain suffixes:")
    for suffix, count in sorted(domains.items(), key=lambda x: -x[1]):
        log("  %s: %d" % (suffix, count))

    # Crawl status breakdown
    statuses = {}
    for l in localities:
        s = l.get("crawl_status", "unknown")
        statuses[s] = statuses.get(s, 0) + 1

    log("\nCrawl status:")
    for s, count in sorted(statuses.items(), key=lambda x: -x[1]):
        log("  %s: %d" % (s, count))


def main():
    parser = argparse.ArgumentParser(
        description="Build Virginia municipality seed URLs file")
    parser.add_argument("--verify", action="store_true",
                        help="HEAD-check all seed URLs")
    parser.add_argument("--stats", action="store_true",
                        help="Print coverage statistics")
    args = parser.parse_args()

    if args.stats:
        if os.path.exists(OUTPUT_FILE):
            with open(OUTPUT_FILE, "r") as f:
                data = json.load(f)
            print_stats(data)
        else:
            log("No output file found, building first...")
            data = build_seed_file()
            print_stats(data)
        return

    data = build_seed_file()

    if args.verify:
        log("\nVerifying URLs...")
        verify_urls(data)

    if not args.verify:
        print_stats(data)


if __name__ == "__main__":
    main()
