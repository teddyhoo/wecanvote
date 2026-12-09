#!/usr/bin/env python3
"""
WECANVOTE Data Audit & Report Script

Walks the entire WECANVOTE directory tree and produces a structured report:
- Per-state document counts and categories
- Coverage gaps (states with no budget/pension data)
- Opportunities for acquiring more documents
- Ontology locations and descriptions
- Crawler configuration summary
"""

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

# ── Paths ───────────────────────────────────────────────────────────────────

ROOT = Path(__file__).resolve().parent.parent
CRAWL_RESULTS = ROOT / "crawl-results"
ZONING_CRAWL = CRAWL_RESULTS / "zoning-crawl"
MUNI_CACHE = ROOT / "municipality-cache"
CAMPAIGN_FINANCE = ROOT / "campaign-finance"
DATA_DIR = ROOT / "data"
BUDGET_EXTRACTS = ROOT / "budget-table-extracts"
LOBBYIST_CACHE = ROOT / "lobbyist-cache"
VOTING_CACHE = ROOT / "voting-cache"

# US states + DC
ALL_STATES = [
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL",
    "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME",
    "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH",
    "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI",
    "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI",
    "WY",
]


def fmt_size(nbytes):
    """Human-readable file size."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(nbytes) < 1024:
            return f"{nbytes:.1f} {unit}"
        nbytes /= 1024
    return f"{nbytes:.1f} PB"


def dir_stats(path):
    """Return (file_count, total_bytes, format_counts) for a directory tree."""
    total = 0
    count = 0
    formats = defaultdict(int)
    if not path.exists():
        return 0, 0, {}
    for f in path.rglob("*"):
        if f.is_file() and not f.is_symlink():
            try:
                size = f.stat().st_size
            except OSError:
                continue
            total += size
            count += 1
            ext = f.suffix.lower() or "(no ext)"
            formats[ext] += 1
    return count, total, dict(formats)


def load_json_safe(path):
    """Load JSON or return None on failure."""
    try:
        with open(path) as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError, OSError):
        return None


# ── Section: Data Inventory ─────────────────────────────────────────────────

def report_data_inventory():
    print("=" * 78)
    print("SECTION 1: DATA INVENTORY")
    print("=" * 78)

    dirs = [
        ("crawl-results/", CRAWL_RESULTS),
        ("municipality-cache/", MUNI_CACHE),
        ("campaign-finance/", CAMPAIGN_FINANCE),
        ("data/", DATA_DIR),
        ("budget-table-extracts/", BUDGET_EXTRACTS),
        ("lobbyist-cache/", LOBBYIST_CACHE),
        ("voting-cache/", VOTING_CACHE),
    ]

    grand_files = 0
    grand_bytes = 0

    for label, path in dirs:
        count, total, formats = dir_stats(path)
        grand_files += count
        grand_bytes += total
        print(f"\n  {label}")
        print(f"    Files: {count:,}    Size: {fmt_size(total)}")
        if formats:
            top = sorted(formats.items(), key=lambda x: -x[1])[:10]
            fmt_str = ", ".join(f"{ext}: {n}" for ext, n in top)
            print(f"    Top formats: {fmt_str}")

    # Top-level files
    tl_count = 0
    tl_bytes = 0
    tl_formats = defaultdict(int)
    for f in ROOT.iterdir():
        if f.is_file():
            try:
                size = f.stat().st_size
            except OSError:
                continue
            tl_count += 1
            tl_bytes += size
            tl_formats[f.suffix.lower() or "(no ext)"] += 1
    grand_files += tl_count
    grand_bytes += tl_bytes
    print(f"\n  Top-level files")
    print(f"    Files: {tl_count:,}    Size: {fmt_size(tl_bytes)}")
    if tl_formats:
        top = sorted(tl_formats.items(), key=lambda x: -x[1])[:10]
        fmt_str = ", ".join(f"{ext}: {n}" for ext, n in top)
        print(f"    Top formats: {fmt_str}")

    # Top-level scripts
    scripts = sorted(ROOT.glob("*.py"))
    print(f"\n  Top-level Python scripts: {len(scripts)}")
    for s in scripts:
        print(f"    - {s.name}")

    print(f"\n  GRAND TOTAL: {grand_files:,} files, {fmt_size(grand_bytes)}")


# ── Section: State Coverage Matrix ──────────────────────────────────────────

def get_state_coverage():
    """Build a dict of state -> { zoning, budget, debt, pension, other }."""
    coverage = {st: {"zoning": False, "budget": False, "debt": False,
                     "pension": False, "other": False} for st in ALL_STATES}

    # Zoning: check zoning-crawl directories
    if ZONING_CRAWL.is_dir():
        for d in ZONING_CRAWL.iterdir():
            if d.is_dir() and d.name != "parsed":
                st = d.name.upper()
                # Check it has at least one entity subdir
                entities = [e for e in d.iterdir() if e.is_dir()]
                if entities and st in coverage:
                    coverage[st]["zoning"] = True

    # Budget/debt from crawl-results/{STATE}.json
    for st in ALL_STATES:
        state_json = CRAWL_RESULTS / f"{st}.json"
        data = load_json_safe(state_json)
        if data and "entities" in data:
            for ent in data["entities"]:
                bf = ent.get("budget_finance", {})
                if bf.get("annual_budget", {}).get("available"):
                    coverage[st]["budget"] = True
                if bf.get("cafr_acfr", {}).get("available"):
                    coverage[st]["budget"] = True
                if bf.get("transparency_portal", {}).get("available"):
                    coverage[st]["budget"] = True
                # Check for open data
                od = ent.get("open_data", {})
                if od.get("portal_url"):
                    coverage[st]["other"] = True
                # Check legislative docs
                ld = ent.get("legislative_documents", {})
                if ld.get("meeting_minutes", {}).get("available"):
                    coverage[st]["other"] = True

    # VA-specific: all_financials.json for budget/debt
    fin = load_json_safe(MUNI_CACHE / "all_financials.json")
    if fin and "metadata" in fin:
        cats = fin["metadata"].get("category_totals", {})
        if any(cats.get(c, 0) > 0 for c in ["budget_overview", "revenue_taxes", "capital_improvement"]):
            coverage["VA"]["budget"] = True
        if cats.get("bonds_debt", 0) > 0:
            coverage["VA"]["debt"] = True

    # Pension from public-pension-systems.json
    pensions = load_json_safe(ROOT / "public-pension-systems.json")
    if pensions and "by_state" in pensions:
        for st, count in pensions["by_state"].items():
            if st in coverage and count > 0:
                coverage[st]["pension"] = True

    # VA other: campaign finance, voting, lobbyist
    if CAMPAIGN_FINANCE.is_dir():
        coverage["VA"]["other"] = True

    return coverage


def report_state_coverage():
    print("\n" + "=" * 78)
    print("SECTION 2: STATE COVERAGE MATRIX")
    print("=" * 78)

    coverage = get_state_coverage()

    header = f"  {'State':<6} {'Zoning':<9} {'Budget':<9} {'Debt':<9} {'Pension':<9} {'Other':<9}"
    print(header)
    print("  " + "-" * 50)

    totals = {"zoning": 0, "budget": 0, "debt": 0, "pension": 0, "other": 0}
    for st in ALL_STATES:
        c = coverage[st]
        row = f"  {st:<6}"
        for cat in ["zoning", "budget", "debt", "pension", "other"]:
            mark = "YES" if c[cat] else "---"
            row += f" {mark:<9}"
            if c[cat]:
                totals[cat] += 1
        print(row)

    print("  " + "-" * 50)
    row = f"  {'TOTAL':<6}"
    for cat in ["zoning", "budget", "debt", "pension", "other"]:
        row += f" {totals[cat]:<9}"
    print(row)
    print(f"\n  States with zero data categories: ", end="")
    zero_states = [st for st in ALL_STATES
                   if not any(coverage[st].values())]
    print(", ".join(zero_states) if zero_states else "None")


# ── Section: Zoning Document Classification ─────────────────────────────────

def report_zoning_classification():
    print("\n" + "=" * 78)
    print("SECTION 3: ZONING DOCUMENT CLASSIFICATION DISTRIBUTION")
    print("=" * 78)

    # Load crawl manifest
    manifest = load_json_safe(ZONING_CRAWL / "crawl-manifest.json")
    if manifest:
        print(f"\n  Total entities crawled: {manifest.get('total_entities', 'N/A')}")
        print(f"  Successful: {manifest.get('successful', 'N/A')}")
        print(f"  Total documents found: {manifest.get('total_documents', 'N/A'):,}")
        print(f"  Total downloaded: {manifest.get('total_downloaded', 'N/A'):,}")
        total_bytes = manifest.get("total_bytes", 0)
        print(f"  Total size: {fmt_size(total_bytes)}")

        by_state = manifest.get("by_state", {})
        if by_state:
            print(f"\n  Per-state breakdown:")
            print(f"  {'State':<6} {'Entities':<10} {'Docs Found':<12} {'Downloaded':<12}")
            print("  " + "-" * 40)
            for st_code, info in sorted(by_state.items()):
                print(f"  {st_code:<6} {info.get('entities', 0):<10} "
                      f"{info.get('documents', 0):<12} {info.get('downloaded', 0):<12}")

    # Count entity-level manifests and their document types
    doc_types = defaultdict(int)
    entity_count = 0
    if ZONING_CRAWL.is_dir():
        for state_dir in sorted(ZONING_CRAWL.iterdir()):
            if state_dir.is_dir() and state_dir.name != "parsed":
                for entity_dir in sorted(state_dir.iterdir()):
                    if entity_dir.is_dir():
                        entity_count += 1
                        m = load_json_safe(entity_dir / "manifest.json")
                        if m and "documents" in m:
                            for doc in m["documents"]:
                                dtype = doc.get("classification") or doc.get("type") or "unclassified"
                                doc_types[dtype] += 1

    if doc_types:
        print(f"\n  Document classification distribution ({entity_count} entities):")
        for dtype, count in sorted(doc_types.items(), key=lambda x: -x[1]):
            print(f"    {dtype:<40} {count:>6}")


# ── Section: VA Municipality Coverage ───────────────────────────────────────

def report_va_coverage():
    print("\n" + "=" * 78)
    print("SECTION 4: VA MUNICIPALITY COVERAGE")
    print("=" * 78)

    # List municipality-cache directories
    munis = []
    if MUNI_CACHE.is_dir():
        for d in sorted(MUNI_CACHE.iterdir()):
            if d.is_dir():
                munis.append(d.name)

    print(f"\n  Total municipality directories in cache: {len(munis)}")

    # Check which have PDFs, meeting-pdfs, pages
    has_pdfs = []
    has_meeting_pdfs = []
    has_pages = []
    for m in munis:
        mdir = MUNI_CACHE / m
        if (mdir / "pdfs").is_dir():
            pdf_count = sum(1 for f in (mdir / "pdfs").iterdir() if f.suffix.lower() == ".pdf")
            if pdf_count > 0:
                has_pdfs.append((m, pdf_count))
        if (mdir / "meeting-pdfs").is_dir():
            mp_count = sum(1 for f in (mdir / "meeting-pdfs").iterdir() if f.suffix.lower() == ".pdf")
            if mp_count > 0:
                has_meeting_pdfs.append((m, mp_count))
        if (mdir / "pages").is_dir():
            pg_count = sum(1 for f in (mdir / "pages").iterdir() if f.is_file())
            if pg_count > 0:
                has_pages.append((m, pg_count))

    print(f"  With budget/agenda PDFs: {len(has_pdfs)}")
    print(f"  With meeting PDFs: {len(has_meeting_pdfs)}")
    print(f"  With crawled pages: {len(has_pages)}")

    # all_financials.json breakdown
    fin = load_json_safe(MUNI_CACHE / "all_financials.json")
    if fin:
        meta = fin.get("metadata", {})
        print(f"\n  all_financials.json:")
        print(f"    Municipalities covered: {meta.get('total_municipalities', 'N/A')}")
        print(f"    Files processed: {meta.get('total_files_processed', 'N/A'):,}")
        print(f"    Files skipped: {meta.get('total_files_skipped', 'N/A'):,}")
        cats = meta.get("category_totals", {})
        if cats:
            print(f"    Category breakdown:")
            for cat, count in sorted(cats.items(), key=lambda x: -x[1]):
                print(f"      {cat:<25} {count:>5}")

    # Budget table extracts
    if BUDGET_EXTRACTS.is_dir():
        extract_munis = set()
        for f in BUDGET_EXTRACTS.iterdir():
            if f.name.endswith("-tables-normalized.json"):
                name = f.name.replace("-tables-normalized.json", "")
                extract_munis.add(name)
        print(f"\n  Budget table extracts: {len(extract_munis)} municipalities")

    # Municipalities with zero data
    zero_data = []
    for m in munis:
        mdir = MUNI_CACHE / m
        has_any = False
        for sub in ["pdfs", "meeting-pdfs", "pages"]:
            sd = mdir / sub
            if sd.is_dir() and any(sd.iterdir()):
                has_any = True
                break
        # Also check for JSON files
        if not has_any:
            jsons = [f for f in mdir.iterdir() if f.suffix == ".json"]
            if jsons:
                has_any = True
        if not has_any:
            zero_data.append(m)

    if zero_data:
        print(f"\n  Municipalities with zero data: {len(zero_data)}")
        for m in zero_data[:20]:
            print(f"    - {m}")
        if len(zero_data) > 20:
            print(f"    ... and {len(zero_data) - 20} more")


# ── Section: Gaps ───────────────────────────────────────────────────────────

def report_gaps():
    print("\n" + "=" * 78)
    print("SECTION 5: COVERAGE GAPS")
    print("=" * 78)

    coverage = get_state_coverage()

    # States with no budget data
    no_budget = [st for st in ALL_STATES if not coverage[st]["budget"]]
    print(f"\n  States with NO budget/ACFR data: {len(no_budget)}")
    if no_budget:
        print(f"    {', '.join(no_budget)}")

    # States with no pension data
    no_pension = [st for st in ALL_STATES if not coverage[st]["pension"]]
    print(f"\n  States with NO pension data: {len(no_pension)}")
    if no_pension:
        print(f"    {', '.join(no_pension)}")

    # States with no zoning data
    no_zoning = [st for st in ALL_STATES if not coverage[st]["zoning"]]
    print(f"\n  States with NO zoning documents: {len(no_zoning)}")
    if no_zoning:
        print(f"    {', '.join(no_zoning)}")

    # Zoning states with zero downloads
    manifest = load_json_safe(ZONING_CRAWL / "crawl-manifest.json")
    if manifest and "by_state" in manifest:
        zero_dl = []
        for st, info in manifest["by_state"].items():
            if info.get("documents", 0) > 0 and info.get("downloaded", 0) == 0:
                zero_dl.append((st, info["documents"]))
        if zero_dl:
            print(f"\n  States with documents found but ZERO downloaded:")
            for st, docs in sorted(zero_dl):
                print(f"    {st}: {docs} documents found, 0 downloaded")


# ── Section: Opportunities ──────────────────────────────────────────────────

def report_opportunities():
    print("\n" + "=" * 78)
    print("SECTION 6: DATA ACQUISITION OPPORTUNITIES")
    print("=" * 78)

    # States with crawl-results JSON but no downloaded zoning docs
    state_jsons = sorted(CRAWL_RESULTS.glob("*.json"))
    states_with_json = {f.stem for f in state_jsons}

    manifest = load_json_safe(ZONING_CRAWL / "crawl-manifest.json")
    states_with_downloads = set()
    if manifest and "by_state" in manifest:
        for st, info in manifest["by_state"].items():
            if info.get("downloaded", 0) > 0:
                states_with_downloads.add(st)

    # States with JSON but no zoning downloads
    json_no_zoning = states_with_json - states_with_downloads
    if json_no_zoning:
        print(f"\n  States with crawl-results JSON but no zoning PDFs ({len(json_no_zoning)}):")
        for st in sorted(json_no_zoning):
            print(f"    - {st}")

    # Entities with budget URLs but no budget PDFs (from state JSONs)
    budget_url_count = 0
    budget_url_examples = []
    for jf in state_jsons:
        data = load_json_safe(jf)
        if not data or "entities" not in data:
            continue
        for ent in data["entities"]:
            bf = ent.get("budget_finance", {})
            has_budget_url = False
            for field in ["annual_budget", "cafr_acfr", "transparency_portal"]:
                if bf.get(field, {}).get("available") and bf.get(field, {}).get("url"):
                    has_budget_url = True
            if has_budget_url:
                budget_url_count += 1
                if len(budget_url_examples) < 10:
                    budget_url_examples.append(
                        f"{jf.stem} - {ent.get('name', 'unknown')}"
                    )

    print(f"\n  Entities with budget/ACFR URLs available: {budget_url_count}")
    print(f"  (Budget PDFs have not been downloaded for most of these)")
    if budget_url_examples:
        print(f"  Examples:")
        for ex in budget_url_examples:
            print(f"    - {ex}")

    # Pension systems with websites (could be crawled)
    pensions = load_json_safe(ROOT / "public-pension-systems.json")
    if pensions:
        total = pensions.get("total_systems", 0)
        with_web = pensions.get("systems_with_websites", 0)
        print(f"\n  Pension systems nationwide: {total:,}")
        print(f"  With websites (crawlable): {with_web}")
        print(f"  Without websites: {total - with_web}")


# ── Section: Ontologies ─────────────────────────────────────────────────────

def report_ontologies():
    print("\n" + "=" * 78)
    print("SECTION 7: ONTOLOGIES & SCHEMAS")
    print("=" * 78)

    ontologies = [
        (MUNI_CACHE / "zoning-ontology.json", "Zoning Document Ontology",
         "Canonical zoning document types (32 types) for 50-state classification"),
        (ROOT / "budget-ontology.json", "Budget Ontology",
         "Department/revenue/expense terminology, aliases, hierarchies, table patterns"),
        (ROOT / "municipal-crawl-schema.json", "Municipal Crawl Schema",
         "JSON Schema for municipal crawl results structure"),
        (ROOT / "virginia-office-taxonomy.json", "Virginia Office Taxonomy",
         "Classification hierarchy for Virginia government offices"),
        (DATA_DIR / "office-taxonomy.json", "Office Taxonomy (data/)",
         "Office type/classification hierarchy"),
    ]

    for path, name, desc in ontologies:
        exists = path.exists()
        size = fmt_size(path.stat().st_size) if exists else "N/A"
        status = "EXISTS" if exists else "MISSING"
        print(f"\n  {name}")
        print(f"    Path: {path.relative_to(ROOT)}")
        print(f"    Status: {status}  Size: {size}")
        print(f"    Purpose: {desc}")

        if exists:
            data = load_json_safe(path)
            if data and isinstance(data, dict):
                version = data.get("version", "N/A")
                print(f"    Version: {version}")


# ── Section: Crawler Configurations ─────────────────────────────────────────

def report_crawler_configs():
    print("\n" + "=" * 78)
    print("SECTION 8: CRAWLER CONFIGURATIONS & SCRIPTS")
    print("=" * 78)

    # Organized scripts (under scripts/ subdirectories)
    SCRIPTS_DIR = ROOT / "scripts"
    scripts_info = [
        ("crawler/crawl-va-municipalities.py", "Main Virginia municipality crawler - crawls gov websites for budget/meeting docs"),
        ("crawler/crawl-candidate-site.py", "Crawls candidate campaign websites for metadata extraction"),
        ("crawler/deep-crawl-gov-resources.py", "BFS deep crawling of VA municipality government websites"),
        ("crawler/probe-national-acfr.py", "Probes national ACFR availability across states"),
        ("crawler/scrape-va-campaign-finance.py", "Scrapes Virginia campaign finance records from SBE"),
        ("crawler/scrape-va-lobbyists.py", "Scrapes Virginia lobbyist registrations"),
        ("crawler/scrape-va-school-boards.py", "Scrapes Virginia school board information"),
        ("crawler/scrape-va-voting-records.py", "Scrapes Virginia General Assembly voting records"),
        ("crawler/pull-aipac-fec-data.py", "Pulls AIPAC FEC campaign contribution data"),
        ("budget/extract-budget-tables.py", "Extracts budget tables from crawled PDFs using LLM"),
        ("budget/extract-revenue-tables.py", "Extracts revenue-specific tables from financial PDFs"),
        ("budget/normalize-budget-tables.py", "Normalizes extracted budget table data"),
        ("budget/consolidate-acfr-pages.py", "Consolidates ACFR pages from multiple sources"),
        ("budget/organize-budget-html.py", "Organizes budget data into HTML reports"),
        ("budget/add-pdf-links.py", "Adds PDF source links to budget table extracts"),
        ("budget/analyze-budget-trends.py", "Analyzes budget trends from extracted table data"),
        ("budget/acfr-comparison.py", "Compares ACFR data across municipalities"),
        ("budget/budget-fiscal-report.py", "Generates fiscal reports from budget data"),
        ("budget/generate-revenue-report.py", "Generates revenue comparison reports"),
        ("budget/gt-revenue-report.py", "Generates GT revenue reports"),
        ("data-build/build-municipality-seed.py", "Builds initial municipality seed/target list"),
        ("data-build/build-local-governing-bodies-json.py", "Builds local governing bodies JSON from scraped data"),
        ("data-build/build-local-officers-json.py", "Builds local officers JSON from scraped data"),
        ("data-build/build-school-boards-json.py", "Builds school boards JSON from scraped data"),
        ("data-build/build-special-districts-json.py", "Builds special districts JSON from scraped data"),
        ("data-build/build-donor-network-data.py", "Builds donor network visualization data"),
        ("data-build/merge-crawl-targets.py", "Merges crawl target lists from multiple tiers"),
        ("extraction/extract-org-charts.py", "Extracts organizational chart data from municipality websites"),
        ("extraction/extract-va-departments.py", "Extracts department listings from VA municipality sites"),
        ("extraction/wecanvote-extract-elect-info.py", "Extracts election information"),
        ("analytics/precompute-notable-votes.py", "Precomputes notable/significant vote analytics"),
        ("analytics/audit_checks.py", "Runs audit checks on data quality"),
        ("diagnostics/diagnose-extraction.py", "Diagnoses budget extraction issues"),
        ("diagnostics/diagnose-real-tables.py", "Diagnoses real table detection in PDFs"),
        ("diagnostics/diagnose-table-titles.py", "Diagnoses table title extraction"),
        ("diagnostics/find-table-pages.py", "Finds pages with tabular content in PDFs"),
    ]

    print("\n  Organized scripts (scripts/{category}/):")
    for name, desc in scripts_info:
        exists = (SCRIPTS_DIR / name).exists()
        mark = "✓" if exists else "✗"
        print(f"    [{mark}] scripts/{name}")
        print(f"        {desc}")

    # Crawler framework
    crawler_dir = ROOT / "wecanvote-crawler"
    if crawler_dir.is_dir():
        print(f"\n  Crawler framework: wecanvote-crawler/")
        print(f"    CLI: crawler/cli.py")
        print(f"    Config: crawler/config.py")

        # Count adapters
        adapters_dir = crawler_dir / "crawler" / "adapters"
        if adapters_dir.is_dir():
            adapters = [f.stem for f in adapters_dir.glob("*.py") if f.stem != "__init__"]
            print(f"    Platform adapters ({len(adapters)}): {', '.join(sorted(adapters))}")

        # Zoning crawl CLI
        zc_cli = crawler_dir / "zoning_crawl_cli.py"
        if zc_cli.exists():
            print(f"    Zoning crawl CLI: zoning_crawl_cli.py")

    # scripts/ directory
    scripts_dir = ROOT / "scripts"
    if scripts_dir.is_dir():
        utility_scripts = sorted(f.name for f in scripts_dir.glob("*.py") if f.name != "__pycache__")
        if utility_scripts:
            print(f"\n  Utility scripts (scripts/ root):")
            for s in utility_scripts:
                print(f"    - {s}")

        # Subdirectories
        subdirs = ["crawler", "budget", "data-build", "extraction", "analytics", "diagnostics"]
        for subdir in subdirs:
            sd = scripts_dir / subdir
            if sd.is_dir():
                sub_scripts = sorted(f.name for f in sd.glob("*.py"))
                if sub_scripts:
                    print(f"\n  scripts/{subdir}/ ({len(sub_scripts)} scripts):")
                    for s in sub_scripts:
                        print(f"    - {s}")


# ── Main ────────────────────────────────────────────────────────────────────

def main():
    print("WECANVOTE DATA AUDIT REPORT")
    print(f"Generated from: {ROOT}")
    print(f"{'=' * 78}\n")

    report_data_inventory()
    report_state_coverage()
    report_zoning_classification()
    report_va_coverage()
    report_gaps()
    report_opportunities()
    report_ontologies()
    report_crawler_configs()

    print("\n" + "=" * 78)
    print("END OF AUDIT REPORT")
    print("=" * 78)


if __name__ == "__main__":
    main()
