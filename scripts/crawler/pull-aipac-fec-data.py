#!/usr/bin/env python3
"""
Pull AIPAC and pro-Israel PAC data from OpenFEC API.
Uses only stdlib (urllib) - no external dependencies.
"""

import os
import json
import sys
import time
import ssl
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
FEC_BASE = "https://api.open.fec.gov/v1"
API_KEY = os.getenv("FEC_API_KEY", "DEMO_KEY")
OUTPUT_DIR = str(ROOT / "data")

# Create SSL context that doesn't verify (for systems with cert issues)
ssl_ctx = ssl.create_default_context()

SEARCH_TERMS = [
    "AIPAC",
    "American Israel Public Affairs",
    "United Democracy Project",
    "Democratic Majority for Israel",
    "DMFI",
    "Pro-Israel",
    "J Street",
    "NORPAC",
    "Christians United for Israel",
]

results = {
    "metadata": {
        "generated": datetime.now().isoformat(),
        "api": "OpenFEC",
        "api_key_type": "DEMO_KEY" if API_KEY == "DEMO_KEY" else "custom",
        "search_terms": SEARCH_TERMS,
        "purpose": "AIPAC and pro-Israel PAC influence analysis for Virginia elections",
    },
    "committees_found": [],
    "committee_details": {},
    "virginia_contributions": [],
    "virginia_independent_expenditures": [],
    "national_totals": {},
    "errors": [],
}


def api_get(endpoint, params=None, retries=3):
    """Make a rate-limited API call with retries."""
    if params is None:
        params = {}
    params["api_key"] = API_KEY
    query = urllib.parse.urlencode(params, doseq=True)
    url = f"{FEC_BASE}{endpoint}?{query}"

    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "WeCanVote/1.0"})
            with urllib.request.urlopen(req, context=ssl_ctx, timeout=30) as resp:
                body = resp.read().decode("utf-8")
                return json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 2 ** (attempt + 1)
                print(f"  Rate limited, waiting {wait}s...")
                time.sleep(wait)
                continue
            elif e.code == 422:
                print(f"  422 Unprocessable: {endpoint} (params may be invalid)")
                return None
            else:
                print(f"  HTTP {e.code}: {e.reason}")
                if attempt < retries - 1:
                    time.sleep(1)
                    continue
                results["errors"].append({"endpoint": endpoint, "error": f"HTTP {e.code}: {e.reason}"})
                return None
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(1)
                continue
            print(f"  ERROR: {e}")
            results["errors"].append({"endpoint": endpoint, "error": str(e)})
            return None
    return None


def search_committees():
    """Search for AIPAC and pro-Israel PACs."""
    print("=" * 60)
    print("PHASE 1: Searching for pro-Israel committees/PACs")
    print("=" * 60)

    all_committees = {}

    for term in SEARCH_TERMS:
        print(f"\n  Searching: '{term}'...")
        data = api_get("/committees/", {
            "q": term,
            "per_page": 100,
            "sort": "-receipts",
        })

        if not data or "results" not in data:
            print(f"    No results or error for '{term}'")
            continue

        count = len(data["results"])
        total = data.get("pagination", {}).get("count", count)
        print(f"    Found {count} committee(s) (total matching: {total})")

        for comm in data["results"]:
            cid = comm.get("committee_id", "")
            if cid not in all_committees:
                all_committees[cid] = {
                    "committee_id": cid,
                    "name": comm.get("name", ""),
                    "designation": comm.get("designation", ""),
                    "designation_full": comm.get("designation_full", ""),
                    "committee_type": comm.get("committee_type", ""),
                    "committee_type_full": comm.get("committee_type_full", ""),
                    "party": comm.get("party", ""),
                    "party_full": comm.get("party_full", ""),
                    "state": comm.get("state", ""),
                    "treasurer_name": comm.get("treasurer_name", ""),
                    "organization_type": comm.get("organization_type", ""),
                    "organization_type_full": comm.get("organization_type_full", ""),
                    "cycles": comm.get("cycles", []),
                    "first_file_date": comm.get("first_file_date", ""),
                    "last_file_date": comm.get("last_file_date", ""),
                    "matched_search_term": term,
                }
                print(f"      + {comm.get('name', 'Unknown')} ({cid}) [{comm.get('committee_type_full', '')}]")

        time.sleep(0.8)

    results["committees_found"] = list(all_committees.values())
    print(f"\n  TOTAL UNIQUE COMMITTEES FOUND: {len(all_committees)}")
    return all_committees


def get_committee_financials(committees):
    """Get financial totals for key committees."""
    print("\n" + "=" * 60)
    print("PHASE 2: Fetching financial totals for key committees")
    print("=" * 60)

    key_terms = ["aipac", "israel", "jewish", "united democracy", "dmfi", "j street",
                 "norpac", "christians united", "pro-israel"]
    key_committees = {
        cid: c for cid, c in committees.items()
        if any(t in c["name"].lower() for t in key_terms)
    }

    print(f"\n  Filtering to {len(key_committees)} key pro-Israel committees...")

    for cid, comm in key_committees.items():
        print(f"\n  Fetching financials: {comm['name']} ({cid})")
        for cycle in [2026, 2024, 2022, 2020]:
            data = api_get(f"/committee/{cid}/totals/", {
                "cycle": cycle,
                "per_page": 1,
            })
            if data and data.get("results"):
                totals = data["results"][0]
                if cid not in results["committee_details"]:
                    results["committee_details"][cid] = {
                        "name": comm["name"],
                        "type": comm.get("committee_type_full", ""),
                        "designation": comm.get("designation_full", ""),
                        "cycles": {},
                    }
                results["committee_details"][cid]["cycles"][str(cycle)] = {
                    "receipts": totals.get("receipts", 0),
                    "disbursements": totals.get("disbursements", 0),
                    "contributions": totals.get("contributions", 0),
                    "independent_expenditures": totals.get("independent_expenditures", 0),
                    "individual_contributions": totals.get("individual_contributions", 0),
                    "other_political_committee_contributions": totals.get("other_political_committee_contributions", 0),
                    "last_cash_on_hand": totals.get("last_cash_on_hand_end_period", 0),
                }
                r = totals.get("receipts", 0) or 0
                d = totals.get("disbursements", 0) or 0
                ie = totals.get("independent_expenditures", 0) or 0
                print(f"    {cycle}: Raised ${r:,.0f} | Spent ${d:,.0f} | IE ${ie:,.0f}")
            time.sleep(0.5)

    return key_committees


def get_virginia_contributions(key_committees):
    """Get contributions from pro-Israel PACs to Virginia candidates."""
    print("\n" + "=" * 60)
    print("PHASE 3: Contributions to Virginia candidates")
    print("=" * 60)

    for cid, comm in key_committees.items():
        print(f"\n  Checking disbursements from: {comm['name']} ({cid})")

        for cycle in [2026, 2024, 2022]:
            data = api_get("/schedules/schedule_b/", {
                "committee_id": cid,
                "recipient_state": "VA",
                "two_year_transaction_period": cycle,
                "per_page": 100,
                "sort": "-disbursement_amount",
            })

            if data and data.get("results"):
                print(f"    {cycle} VA disbursements: {len(data['results'])} found")
                for item in data["results"]:
                    entry = {
                        "cycle": cycle,
                        "source_committee_id": cid,
                        "source_committee_name": comm["name"],
                        "recipient_name": item.get("recipient_name", ""),
                        "recipient_state": item.get("recipient_state", ""),
                        "recipient_city": item.get("recipient_city", ""),
                        "recipient_committee_id": item.get("recipient_committee_id", ""),
                        "disbursement_amount": item.get("disbursement_amount", 0),
                        "disbursement_date": item.get("disbursement_date", ""),
                        "disbursement_description": item.get("disbursement_description", ""),
                        "disbursement_type": item.get("disbursement_type", ""),
                        "disbursement_type_description": item.get("disbursement_type_description", ""),
                        "memo_text": item.get("memo_text", ""),
                    }
                    results["virginia_contributions"].append(entry)
                    amt = item.get("disbursement_amount", 0) or 0
                    recip = item.get("recipient_name", "Unknown")
                    desc = item.get("disbursement_description", "")
                    print(f"      ${amt:,.0f} -> {recip} [{desc}]")
            else:
                print(f"    {cycle} VA disbursements: 0 found")

            time.sleep(0.8)


def get_virginia_independent_expenditures(key_committees):
    """Get independent expenditures in Virginia races."""
    print("\n" + "=" * 60)
    print("PHASE 4: Independent expenditures in Virginia")
    print("=" * 60)

    for cid, comm in key_committees.items():
        print(f"\n  Checking IEs from: {comm['name']} ({cid})")

        for cycle in [2026, 2024, 2022]:
            data = api_get("/schedules/schedule_e/", {
                "committee_id": cid,
                "state": "VA",
                "cycle": cycle,
                "per_page": 100,
                "sort": "-expenditure_amount",
            })

            if data and data.get("results"):
                print(f"    {cycle} VA IEs: {len(data['results'])} found")
                for item in data["results"]:
                    entry = {
                        "cycle": cycle,
                        "source_committee_id": cid,
                        "source_committee_name": comm["name"],
                        "candidate_id": item.get("candidate_id", ""),
                        "candidate_name": item.get("candidate_name", ""),
                        "candidate_office": item.get("candidate_office", ""),
                        "candidate_office_district": item.get("candidate_office_district", ""),
                        "candidate_party": item.get("candidate_party", ""),
                        "expenditure_amount": item.get("expenditure_amount", 0),
                        "expenditure_date": item.get("expenditure_date", ""),
                        "expenditure_description": item.get("expenditure_description", ""),
                        "support_oppose_indicator": item.get("support_oppose_indicator", ""),
                        "payee_name": item.get("payee_name", ""),
                        "memo_text": item.get("memo_text", ""),
                        "office_total_ytd": item.get("office_total_ytd", 0),
                    }
                    results["virginia_independent_expenditures"].append(entry)
                    amt = item.get("expenditure_amount", 0) or 0
                    cand = item.get("candidate_name", "Unknown")
                    soi = item.get("support_oppose_indicator", "?")
                    action = "SUPPORT" if soi == "S" else "OPPOSE" if soi == "O" else soi
                    print(f"      ${amt:,.0f} {action} {cand}")
            else:
                print(f"    {cycle} VA IEs: 0 found")

            time.sleep(0.8)


def get_national_ie_summary(key_committees):
    """Get national IE totals for the biggest spenders (context)."""
    print("\n" + "=" * 60)
    print("PHASE 5: National IE totals for super PACs (context)")
    print("=" * 60)

    # Focus on super PACs (type O = independent expenditure only)
    super_pacs = {
        cid: c for cid, c in key_committees.items()
        if c.get("committee_type", "") in ("O", "U", "V", "W")
    }

    if not super_pacs:
        # Also check committee_details for any that look like super PACs
        print("  No super PACs identified by type. Checking all key committees...")
        super_pacs = key_committees

    for cid, comm in super_pacs.items():
        print(f"\n  National IEs: {comm['name']} ({cid})")

        # Get aggregate IE by candidate
        data = api_get("/schedules/schedule_e/by_candidate/", {
            "committee_id": cid,
            "cycle": 2024,
            "per_page": 50,
            "sort": "-total",
        })

        if data and data.get("results"):
            total_support = 0
            total_oppose = 0
            entries = []
            for item in data["results"]:
                amt = item.get("total", 0) or 0
                cand = item.get("candidate_name", "Unknown")
                soi = item.get("support_oppose_indicator", "?")
                state = item.get("candidate_state", "")
                if soi == "S":
                    total_support += amt
                else:
                    total_oppose += amt
                entries.append({
                    "candidate_name": cand,
                    "candidate_id": item.get("candidate_id", ""),
                    "candidate_state": state,
                    "support_oppose": "SUPPORT" if soi == "S" else "OPPOSE",
                    "total": amt,
                })
                action = "SUPPORT" if soi == "S" else "OPPOSE"
                if amt > 100000:
                    print(f"    ${amt:,.0f} {action} {cand} ({state})")

            results["national_totals"][cid] = {
                "name": comm["name"],
                "cycle": 2024,
                "total_support": total_support,
                "total_oppose": total_oppose,
                "total_ie": total_support + total_oppose,
                "top_candidates": entries[:30],
            }
            print(f"  TOTALS: Support ${total_support:,.0f} | Oppose ${total_oppose:,.0f} | Total ${total_support + total_oppose:,.0f}")
        else:
            print(f"    No national IE data found")

        time.sleep(0.8)


def generate_summary():
    """Generate a human-readable summary."""
    print("\n" + "=" * 60)
    print("FINAL SUMMARY")
    print("=" * 60)

    n_committees = len(results["committees_found"])
    n_key = len(results["committee_details"])
    n_va_contribs = len(results["virginia_contributions"])
    n_va_ies = len(results["virginia_independent_expenditures"])

    total_va_contribs = sum(c.get("disbursement_amount", 0) or 0 for c in results["virginia_contributions"])
    total_va_ies = sum(c.get("expenditure_amount", 0) or 0 for c in results["virginia_independent_expenditures"])

    print(f"\n  Total Israel-related committees found: {n_committees}")
    print(f"  Key committees with financials:        {n_key}")
    print(f"  Virginia contribution records:         {n_va_contribs}")
    print(f"  Virginia IE records:                   {n_va_ies}")
    print(f"  Total VA contributions:                ${total_va_contribs:,.0f}")
    print(f"  Total VA independent expenditures:     ${total_va_ies:,.0f}")

    # Per-committee summary
    print("\n  KEY COMMITTEE FINANCIALS:")
    for cid, detail in sorted(results["committee_details"].items(), key=lambda x: x[1]["name"]):
        print(f"\n    {detail['name']} ({detail.get('type', '')}):")
        for cycle in sorted(detail["cycles"].keys(), reverse=True):
            totals = detail["cycles"][cycle]
            r = totals.get("receipts", 0) or 0
            d = totals.get("disbursements", 0) or 0
            ie = totals.get("independent_expenditures", 0) or 0
            if r > 0 or d > 0:
                print(f"      {cycle}: Raised ${r:,.0f} | Spent ${d:,.0f}" + (f" | IE ${ie:,.0f}" if ie else ""))

    # National IE summary
    if results["national_totals"]:
        print("\n  NATIONAL INDEPENDENT EXPENDITURE SUMMARY:")
        for cid, nat in results["national_totals"].items():
            print(f"\n    {nat['name']} ({nat.get('cycle', '')}):")
            print(f"      Total Support: ${nat.get('total_support', 0):,.0f}")
            print(f"      Total Oppose:  ${nat.get('total_oppose', 0):,.0f}")
            print(f"      Grand Total:   ${nat.get('total_ie', 0):,.0f}")

    results["summary"] = {
        "total_committees_found": n_committees,
        "key_committees_with_financials": n_key,
        "virginia_contribution_records": n_va_contribs,
        "virginia_ie_records": n_va_ies,
        "total_virginia_contributions": total_va_contribs,
        "total_virginia_ies": total_va_ies,
    }


def main():
    print("WeCanVote AIPAC/Pro-Israel FEC Data Pull")
    print(f"API Key: {'DEMO_KEY' if API_KEY == 'DEMO_KEY' else 'Custom key'}")
    print(f"Time: {datetime.now().isoformat()}")
    print()

    all_committees = search_committees()
    key_committees = get_committee_financials(all_committees)
    get_virginia_contributions(key_committees)
    get_virginia_independent_expenditures(key_committees)
    get_national_ie_summary(key_committees)
    generate_summary()

    output_path = os.path.join(OUTPUT_DIR, "aipac-fec-data.json")
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2, default=str)

    print(f"\n  Results saved to: {output_path}")
    print(f"  Total API errors: {len(results['errors'])}")


if __name__ == "__main__":
    main()
