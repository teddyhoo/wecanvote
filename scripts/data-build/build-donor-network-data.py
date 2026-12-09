#!/usr/bin/env python3
"""
build-donor-network-data.py
Preprocesses the 990K-donor index + AIPAC crossref into a slim JSON
file for the donor-network-flow.html visualization.

Reads:
  - campaign-finance/donors/donor-index.json  (990K donors, ~532 MB)
  - data/aipac-sbe-crossref-cleaned.json       (AIPAC crossref)
  - data/aipac-virginia-analysis.json           (committee metadata)

Outputs:
  - data/donor-network-viz.json                 (~1-5 MB)
"""

import json
import os
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BASE_DIR = str(ROOT)

# ── Contingent definitions ───────────────────────────────────────────
CONTINGENTS = {
    "aipac": {
        "label": "AIPAC / Pro-Israel",
        "color": "#1565c0",
        "keywords": [
            "AIPAC", "ISRAEL", "ZIONIST", "JEWISH FEDERATION",
            "J STREET", "HADASSAH", "JEWISH COMMUNITY", "JEWISH COUNCIL",
            "PRO-ISRAEL", "NORPAC"
        ],
    },
    "chamber": {
        "label": "Chamber of Commerce",
        "color": "#f57f17",
        "keywords": [
            "CHAMBER OF COMMERCE", "VA CHAMBER", "VIRGINIA CHAMBER",
            "HAMPTON ROADS CHAMBER", "NORTHERN VIRGINIA CHAMBER",
            "NATIONAL CHAMBER", "US CHAMBER"
        ],
    },
    "defense": {
        "label": "Defense / Military",
        "color": "#4a148c",
        "keywords": [
            "NORTHROP", "RAYTHEON", "LOCKHEED", "BOEING",
            "BAE SYSTEMS", "HUNTINGTON INGALLS", "L3HARRIS",
            "GENERAL DYNAMICS", "SAIC", "LEIDOS", "BOOZ ALLEN",
            "CACI", "MANTECH", "SCIENCE APPLICATIONS",
            "PERATON", "KBR", "PARSONS"
        ],
    },
    "energy": {
        "label": "Energy",
        "color": "#e65100",
        "keywords": [
            "DOMINION ENERGY", "APPALACHIAN POWER", "VIRGINIA ELECTRIC",
            "ELECTRIC COOP", "AES", "DUKE ENERGY",
            "VIRGINIA NATURAL GAS", "COLUMBIA GAS", "ATMOS ENERGY",
            "PIEDMONT NATURAL GAS"
        ],
    },
    "realestate": {
        "label": "Real Estate",
        "color": "#1b5e20",
        "keywords": [
            "REALTOR", "REAL ESTATE", "REALTY", "HOMEBUILDER",
            "LONG & FOSTER", "KELLER WILLIAMS", "RE/MAX",
            "COLDWELL BANKER", "CENTURY 21", "WEICHERT",
            "NVR INC", "RYAN HOMES", "TOLL BROTHERS"
        ],
    },
    "labor": {
        "label": "Labor / Unions",
        "color": "#b71c1c",
        "keywords": [
            "AFL-CIO", "A.F.L.", "IBEW", "SEIU", "AFSCME",
            "TEAMSTER", "UAW", "LABORERS", "UFCW",
            "PIPE FITTERS", "PLUMBERS", "IRONWORKER",
            "SHEET METAL", "OPERATING ENGINEERS",
            "CARPENTERS", "BRICKLAYERS"
        ],
    },
}


def load_json(path):
    """Load a JSON file relative to BASE_DIR."""
    full = os.path.join(BASE_DIR, path)
    print(f"  Loading {path} ...", end=" ", flush=True)
    with open(full) as f:
        data = json.load(f)
    print("done")
    return data


def employer_matches(employer, keywords):
    """Check if an employer string matches any keyword (case-insensitive)."""
    if not employer:
        return False
    emp_upper = employer.upper()
    return any(kw in emp_upper for kw in keywords)


def classify_office(office_str):
    """Map an SBE office string to a broad category."""
    if not office_str:
        return "Other"
    o = office_str.lower()
    if "governor" in o:
        return "Governor"
    if "lieutenant" in o:
        return "Lt. Governor"
    if "attorney general" in o:
        return "Attorney General"
    if "delegate" in o or "house of delegates" in o:
        return "Delegate"
    if "senate" in o and "senate of virginia" in o.lower():
        return "State Senate"
    if "senate" in o:
        return "State Senate"
    if "school board" in o:
        return "School Board"
    if "council" in o:
        return "City Council"
    if "supervisor" in o:
        return "Board of Supervisors"
    if "mayor" in o:
        return "Mayor"
    if "clerk" in o or "commissioner" in o or "treasurer" in o or "sheriff" in o:
        return "Local Office"
    if "commonwealth" in o:
        return "Local Office"
    return "Other"


def build_aipac_contingent(crossref, analysis):
    """Build the AIPAC contingent from the pre-computed crossref data."""
    result = {
        "label": CONTINGENTS["aipac"]["label"],
        "color": CONTINGENTS["aipac"]["color"],
    }

    # ── PAC-to-Candidate flows (from part1) ──────────────────────────
    pac_flows = []
    part1 = crossref["part1_fec_virginia_recipients"]["records"]

    # Map committee IDs to short names
    committees = analysis.get("committees_identified", {}).get("key_committees_tracked", {})
    short_names = {}
    for cid, info in committees.items():
        name = info["name"]
        # Shorten known names
        if "UNITED DEMOCRACY PROJECT" in name:
            short_names[name] = "UDP"
        elif "AMERICAN ISRAEL PUBLIC AFFAIRS" in name:
            short_names[name] = "AIPAC PAC"
        elif "DMFI" in name:
            short_names[name] = "DMFI PAC"
        elif "NORPAC" in name:
            short_names[name] = "NORPAC"
        elif "REPUBLICAN JEWISH COALITION" in name:
            short_names[name] = "RJC PAC"
        elif "J STREET" in name:
            short_names[name] = "J Street"
        elif "PRO-ISRAEL AMERICA" in name:
            short_names[name] = "Pro-Israel America"
        elif "US ISRAEL PAC" in name:
            short_names[name] = "US Israel PAC"
        else:
            short_names[name] = name

    # Map FEC recipient names to canonical surnames (matching the crossref surnames)
    # so Sankey nodes connect properly between PAC→Candidate→Category
    recipient_to_surname = {
        "SPANBERGER FOR CONGRESS": "Spanberger",
        "KIGGANS FOR CONGRESS": "Kiggans",
        "KAINE FOR VIRGINIA": "Kaine",
        "ROB WITTMAN FOR CONGRESS": "Wittman",
        "CAROL FOR CONGRESS": "Carol",  # filtered out in cleaning
        "FRIENDS OF MARK WARNER": "Warner",
        "RUDY FOR INDIANA": "Rudy",  # not VA
        "MORGAN GRIFFITH FOR CONGRESS": "Griffith",
        "BRANDON GILL FOR TEXAS": "Gill",  # not VA
        "MIKE JOHNSON FOR LOUISIANA": "Johnson",  # not VA
        "BEN CLINE FOR CONGRESS, INC.": "Cline",
        "MCCLELLAN FOR CONGRESS": "McClellan",
        "MCGUIRE FOR VIRGINIA": "McGuire",
        "ALME FOR SENATE": "Alme",
        "DERRICK ANDERSON FOR VA, INC.": "Anderson",
        "HUNG CAO FOR VIRGINIA": "Cao",
        "ELAINE LURIA FOR CONGRESS": "Luria",
        "SUHAS FOR VIRGINIA": "Subramanyam",
    }

    # Virginia candidate surnames (from crossref cleaning)
    va_surnames = {
        "ANDERSON", "BEYER", "CAO", "CLINE", "CONNOLLY", "GRIFFITH",
        "KAINE", "KIGGANS", "LURIA", "MCCLELLAN", "MCGUIRE",
        "SPANBERGER", "SUBRAMANYAM", "WARNER", "WEXTON", "WITTMAN"
    }

    # Identify actual candidate committees (filter out vendor payments)
    candidate_keywords = [
        "FOR CONGRESS", "FOR VIRGINIA", "FOR SENATE",
        "FOR INDIANA", "FOR TEXAS", "FOR LOUISIANA",
    ]

    # Map recipients to cleaner names and filter
    candidate_recipients = []
    vendor_recipients = []
    for rec in part1:
        name = rec["recipient"]
        total = rec["total_from_pro_israel_pacs"]
        if total <= 0:
            continue
        is_candidate = any(kw in name.upper() for kw in candidate_keywords)
        if is_candidate:
            candidate_recipients.append(rec)
        else:
            vendor_recipients.append(rec)

    # Build PAC → Candidate flows (using surname as node name)
    for rec in candidate_recipients:
        for source, amount in rec["by_source"].items():
            if amount <= 0:
                continue
            short_source = short_names.get(source, source)
            # Use canonical surname if available
            rname = recipient_to_surname.get(rec["recipient"])
            if not rname:
                # Fallback: clean the name
                rname = rec["recipient"]
                for suffix in [" FOR CONGRESS", " FOR VIRGINIA", ", INC.", " FOR SENATE",
                               " FOR INDIANA", " FOR TEXAS", " FOR LOUISIANA"]:
                    rname = rname.replace(suffix, "").replace(suffix.lower(), "")
                rname = rname.strip().title()
            pac_flows.append({
                "source": short_source,
                "target": rname,
                "value": round(amount, 2),
                "type": "direct"
            })

    # Build PAC → Vendor flows (independent expenditures)
    for rec in vendor_recipients:
        for source, amount in rec["by_source"].items():
            if amount <= 0:
                continue
            short_source = short_names.get(source, source)
            pac_flows.append({
                "source": short_source,
                "target": rec["recipient"].title(),
                "value": round(amount, 2),
                "type": "ie_vendor"
            })

    result["pac_to_candidate_flows"] = pac_flows

    # ── Candidate → Category flows (from part4 + part5) ─────────────
    cand_cat_flows = defaultdict(lambda: defaultdict(float))
    part4 = crossref["part4_federal_recipients_in_state_races"]["records"]
    for rec in part4:
        surname = rec["fec_surname_match"]
        cat = classify_office(rec.get("sbe_office", ""))
        total = rec.get("sbe_total_raised", 0)
        if total > 0:
            cand_cat_flows[surname][cat] += total

    # Also use candidate_summary for overlap donor money by candidate
    cand_summary = crossref["part5_donor_overlap"]["candidate_summary"]["records"]
    cand_to_cat = []

    # Aggregate by surname for overlap money
    surname_totals = defaultdict(float)
    surname_donors = defaultdict(int)
    for cs in cand_summary:
        surname_totals[cs["surname"]] += cs["total_from_overlap_donors"]
        surname_donors[cs["surname"]] = max(surname_donors[cs["surname"]], cs["num_overlap_donors"])

    # Determine category for each surname from part4
    surname_category = {}
    for rec in part4:
        s = rec["fec_surname_match"]
        cat = classify_office(rec.get("sbe_office", ""))
        # Pick the highest-level office
        priority = {
            "Governor": 0, "Lt. Governor": 1, "Attorney General": 2,
            "State Senate": 3, "Delegate": 4, "Board of Supervisors": 5,
            "City Council": 6, "Mayor": 7, "School Board": 8,
            "Local Office": 9, "Other": 10
        }
        if s not in surname_category or priority.get(cat, 99) < priority.get(surname_category[s], 99):
            surname_category[s] = cat

    # Proper capitalization for surnames (title() doesn't handle Mc/Mac)
    surname_display = {
        "SPANBERGER": "Spanberger", "ANDERSON": "Anderson", "MCCLELLAN": "McClellan",
        "KIGGANS": "Kiggans", "MCGUIRE": "McGuire", "WEXTON": "Wexton",
        "SUBRAMANYAM": "Subramanyam", "CLINE": "Cline", "WITTMAN": "Wittman",
        "WARNER": "Warner", "GRIFFITH": "Griffith", "CONNOLLY": "Connolly",
        "KAINE": "Kaine", "LURIA": "Luria", "BEYER": "Beyer", "CAO": "Cao",
    }

    for surname, total in surname_totals.items():
        cat = surname_category.get(surname, "Other")
        display = surname_display.get(surname, surname.title())
        cand_to_cat.append({
            "source": display,
            "target": cat,
            "value": round(total, 2)
        })

    result["candidate_to_category_flows"] = cand_to_cat

    # ── Top donors (from overlap data) ───────────────────────────────
    top100 = crossref["part5_donor_overlap"]["cross_system_overlap"]["top_100"]
    top_donors = []
    for d in top100[:50]:
        recipients = []
        for m in d.get("top_aipac_matches", []):
            recipients.append(m["committee"])
        for m in d.get("top_state_local", []):
            recipients.append(m["committee"])
        top_donors.append({
            "name": d["name"],
            "employer": d.get("employer", ""),
            "total": round(d["total_given_all"], 2),
            "aipac_total": round(d.get("aipac_total", 0), 2),
            "recipients": recipients[:5],
        })

    result["top_donors"] = top_donors
    result["total_donors"] = crossref["part5_donor_overlap"]["cross_system_overlap"]["count"]
    result["israel_connected_donors"] = crossref["part5_donor_overlap"]["israel_connected_donors"]["count"]

    # ── Candidates list ──────────────────────────────────────────────
    candidates = []
    seen = set()
    for cs in sorted(cand_summary, key=lambda x: -x["total_from_overlap_donors"]):
        # De-duplicate by surname (take the largest)
        key = cs["surname"]
        if key in seen:
            continue
        seen.add(key)
        # Look up party from FEC data - approximate from committee name
        party = "?"
        name = cs["candidate_committee"]
        # Simple heuristics based on known VA candidates
        dem_names = ["SPANBERGER", "MCCLELLAN", "WEXTON", "CONNOLLY", "BEYER",
                     "SUBRAMANYAM", "LURIA", "KAINE", "WARNER"]
        rep_names = ["KIGGANS", "CLINE", "WITTMAN", "GRIFFITH", "MCGUIRE",
                     "ANDERSON", "CAO"]
        if cs["surname"] in dem_names:
            party = "D"
        elif cs["surname"] in rep_names:
            party = "R"

        office = surname_category.get(cs["surname"], "Federal")
        display = surname_display.get(cs["surname"], cs["surname"].title())
        candidates.append({
            "name": name,
            "display_name": display,
            "surname": cs["surname"],
            "party": party,
            "office": office,
            "overlap_total": round(cs["total_from_overlap_donors"], 2),
            "num_overlap_donors": cs["num_overlap_donors"],
        })

    result["candidates"] = candidates

    # ── Summary stats ────────────────────────────────────────────────
    total_pac = sum(f["value"] for f in pac_flows)
    total_overlap = sum(cs["total_from_overlap_donors"] for cs in cand_summary)
    result["total_pac_money"] = round(total_pac, 2)
    result["total_overlap_money"] = round(total_overlap, 2)

    return result


def build_employer_contingent(key, config, donors):
    """Build a contingent from the donor index by employer keyword matching."""
    keywords = [kw.upper() for kw in config["keywords"]]
    result = {
        "label": config["label"],
        "color": config["color"],
    }

    matched_donors = []
    for donor in donors:
        emp = donor.get("employer", "")
        if employer_matches(emp, keywords):
            matched_donors.append(donor)

    # Sort by total given descending
    matched_donors.sort(key=lambda x: -(x.get("total_given", 0) or 0))

    result["total_donors"] = len(matched_donors)
    result["total_given"] = round(sum(d.get("total_given", 0) or 0 for d in matched_donors), 2)

    # Build donor → recipient flows
    # Aggregate: for each top donor, track their top recipients
    recipient_totals = defaultdict(float)
    recipient_donors = defaultdict(int)

    top_donors = []
    for d in matched_donors[:100]:
        recs = d.get("recipients", [])
        recip_names = []
        for r in recs[:5]:
            recip_names.append(r["name"])
            recipient_totals[r["name"]] += r.get("total", 0) or 0
            recipient_donors[r["name"]] += 1

        top_donors.append({
            "name": f"{d.get('first_name', '')} {d.get('last_name', '')}".strip(),
            "employer": d.get("employer", ""),
            "total": round(d.get("total_given", 0) or 0, 2),
            "recipients": recip_names,
        })

    result["top_donors"] = top_donors[:50]

    # Top recipients (by total from this contingent)
    top_recips = sorted(recipient_totals.items(), key=lambda x: -x[1])[:30]
    result["top_recipients"] = [
        {
            "name": name,
            "total_from_contingent": round(total, 2),
            "num_donors": recipient_donors[name]
        }
        for name, total in top_recips
    ]

    # Build Sankey-style flows: Employer Category → Recipient
    # Group donors by employer for the left column
    employer_groups = defaultdict(float)
    for d in matched_donors:
        emp = d.get("employer", "Unknown")
        if not emp:
            emp = "Unknown"
        # Normalize employer to shorter form
        emp_upper = emp.upper()
        matched_kw = None
        for kw in keywords:
            if kw in emp_upper:
                matched_kw = kw
                break
        group_name = matched_kw.title() if matched_kw else emp[:30]
        employer_groups[group_name] += d.get("total_given", 0) or 0

    # Top employer groups for Sankey left column
    top_groups = sorted(employer_groups.items(), key=lambda x: -x[1])[:10]

    # Build flows: employer group → top recipient
    flows = []
    for d in matched_donors:
        emp = d.get("employer", "")
        emp_upper = (emp or "").upper()
        matched_kw = None
        for kw in keywords:
            if kw in emp_upper:
                matched_kw = kw
                break
        group_name = matched_kw.title() if matched_kw else None
        if not group_name:
            continue

        # Only include flows from top groups
        top_group_names = {g[0] for g in top_groups}
        if group_name not in top_group_names:
            continue

        for r in d.get("recipients", [])[:3]:
            rname = r["name"]
            rtotal = r.get("total", 0) or 0
            if rtotal > 0:
                flows.append((group_name, rname, rtotal))

    # Aggregate flows
    flow_agg = defaultdict(float)
    for src, tgt, val in flows:
        flow_agg[(src, tgt)] += val

    # Keep top flows
    top_flows = sorted(flow_agg.items(), key=lambda x: -x[1])[:50]
    result["pac_to_candidate_flows"] = [
        {"source": src, "target": tgt, "value": round(val, 2)}
        for (src, tgt), val in top_flows
    ]

    # Build candidate → category flows (approximate from recipient names)
    # We'll classify recipients as best we can
    cat_totals = defaultdict(float)
    for name, total in top_recips:
        n = name.lower()
        if "delegate" in n or "house" in n:
            cat = "Delegate"
        elif "senate" in n:
            cat = "State Senate"
        elif "governor" in n:
            cat = "Governor"
        elif "pac" in n or "committee" in n or "caucus" in n:
            cat = "PAC/Committee"
        elif "party" in n or "democratic" in n or "republican" in n:
            cat = "Party Committee"
        else:
            cat = "Candidate"
        cat_totals[cat] += total

    result["candidate_to_category_flows"] = [
        {"source": name, "target": "Candidate", "value": round(total, 2)}
        for name, total in top_recips[:15]
    ]

    # Candidates list (from top recipients)
    result["candidates"] = [
        {
            "name": name,
            "party": "?",
            "office": "Various",
            "total_from_contingent": round(total, 2),
            "num_donors": recipient_donors[name]
        }
        for name, total in top_recips[:20]
    ]

    return result


def main():
    print("=" * 60)
    print("Building donor network visualization data")
    print("=" * 60)
    print()

    # ── Load source data ─────────────────────────────────────────────
    print("Loading source data:")
    crossref = load_json("data/aipac-sbe-crossref-cleaned.json")
    analysis = load_json("data/aipac-virginia-analysis.json")
    donor_index = load_json("campaign-finance/donors/donor-index.json")
    donors = donor_index["donors"]
    print(f"  Donor index: {len(donors):,} donors")
    print()

    output = {
        "generated": datetime.now().strftime("%Y-%m-%d"),
        "contingents": {}
    }

    # ── Build AIPAC contingent (from crossref) ───────────────────────
    print("Building AIPAC contingent from crossref data...")
    output["contingents"]["aipac"] = build_aipac_contingent(crossref, analysis)
    aipac = output["contingents"]["aipac"]
    print(f"  PAC flows: {len(aipac['pac_to_candidate_flows'])}")
    print(f"  Candidate→Category flows: {len(aipac['candidate_to_category_flows'])}")
    print(f"  Top donors: {len(aipac['top_donors'])}")
    print(f"  Candidates: {len(aipac['candidates'])}")
    print(f"  Total PAC money: ${aipac['total_pac_money']:,.0f}")
    print(f"  Total overlap money: ${aipac['total_overlap_money']:,.0f}")
    print()

    # ── Build employer-based contingents ─────────────────────────────
    for key, config in CONTINGENTS.items():
        if key == "aipac":
            continue
        print(f"Building {config['label']} contingent...")
        output["contingents"][key] = build_employer_contingent(key, config, donors)
        c = output["contingents"][key]
        print(f"  Matched donors: {c['total_donors']:,}")
        print(f"  Total given: ${c['total_given']:,.0f}")
        print(f"  Top recipients: {len(c['top_recipients'])}")
        print()

    # ── Also add employer-matched donors count to AIPAC ──────────────
    aipac_emp = [d for d in donors if employer_matches(
        d.get("employer", ""), [kw.upper() for kw in CONTINGENTS["aipac"]["keywords"]]
    )]
    output["contingents"]["aipac"]["employer_matched_donors"] = len(aipac_emp)

    # ── Write output ─────────────────────────────────────────────────
    out_path = os.path.join(BASE_DIR, "data", "donor-network-viz.json")
    print(f"Writing {out_path} ...")
    with open(out_path, "w") as f:
        json.dump(output, f, indent=2)

    size_mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"  Output size: {size_mb:.1f} MB")
    print()
    print("Done!")


if __name__ == "__main__":
    main()
