#!/usr/bin/env python3.14
"""
Consolidate Revenue Schedule Pages into a Single PDF

Scans PDFs for pages containing revenue tables that itemize Real Estate Tax /
Property Tax. Works with both formal ACFR/CAFR documents and informal budget
documents (adopted budgets, budget summaries, audit reports, etc.).

Two modes:
  Default (ACFR only): scans only ACFR/CAFR-named PDFs, matches formal
                        "Schedule/Statement of Revenues" headers.
  --all-sources:        scans ALL PDFs from every municipality, uses broad
                        content-based matching (any page with itemized revenue
                        and Real Estate / Property Tax).

Usage:
    python3.14 consolidate-acfr-pages.py
    python3.14 consolidate-acfr-pages.py --all-sources --municipality bland,loudoun
    python3.14 consolidate-acfr-pages.py --all-sources --exclude-municipality alexandria,arlington
"""

import argparse
import glob
import json
import os
import re
import sys
from collections import defaultdict, OrderedDict

from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent.parent

# ---------------------------------------------------------------------------
# Regexes
# ---------------------------------------------------------------------------

# Identify ACFR/CAFR source PDFs by filename
ACFR_RE = re.compile(
    r'(acfr|cafr|annual.comprehensive|financial.report|comprehensive.annual)',
    re.IGNORECASE)

# --- Strict mode (ACFR) ---
# Formal revenue schedule headers
SCHEDULE_RE = re.compile(
    r'(?:combining\s+)?(?:schedule|statement)\s+of\s+revenues',
    re.IGNORECASE)

# --- Broad mode (all sources) ---
# Any revenue-related header or section title on a page
REVENUE_CONTEXT_RE = re.compile(
    r'(?:combining\s+)?(?:schedule|statement)\s+of\s+revenues|'
    r'revenue\s+(?:budget|summary|estimates?|sources?|detail|projections?|category)|'
    r'revenues?\s+(?:and\s+)?expenditures?|'
    r'revenue\s+from\s+(?:local|county|city|town)\s+sources|'
    r'revenue\s+expenditure|'
    r'(?:local\s+)?tax\s+(?:funding\s+)?revenue|'
    r'tax\s+levy\b|'
    r'(?:^|\n)\s*revenues?\s*\n',
    re.IGNORECASE | re.MULTILINE)

# Continuation markers on multi-page schedules
CONTINUATION_RE = re.compile(
    r'\(continued\)|page\s+\d+\s+of\s+\d+',
    re.IGNORECASE)

# "Page X of Y" — to detect continuation pages vs new headers
PAGE_OF_RE = re.compile(r'page\s+(\d+)\s+of\s+(\d+)', re.IGNORECASE)

# School-specific fund references (checked in header area only)
SCHOOL_RE = re.compile(
    r'school\s+(?:fund|board|district|operating)|public\s+school',
    re.IGNORECASE)

# Fiscal year extraction — multiple patterns
FY_RE = re.compile(
    r'(?:for\s+the\s+)?(?:fiscal\s+)?year\s+ended\s+\w+\s+\d+,?\s+(\d{4})|'
    r'fiscal\s+year\s+(\d{4})\s*-\s*(\d{4})|'
    r'FY\s*[-/]?\s*(\d{4})',
    re.IGNORECASE)

# Financial data pattern — dollar amounts or numbers with commas
FINANCIAL_RE = re.compile(r'\$\s*[\d,]+|\d{1,3}(?:,\d{3}){2,}')


# ---------------------------------------------------------------------------
# Tax line-item detection
# ---------------------------------------------------------------------------

def has_real_estate_tax(text):
    """Check if page text contains a Real Estate Tax / Property Tax line item.

    Matches (case-insensitive):
      - "Real estate tax(es)" / "Real estate property tax(es)"
      - "Real property tax(es)"
      - "Real estate" as a standalone revenue line item
      - "Property tax(es)" / "General property tax(es)" — but NOT only
        "Personal property tax(es)" (that's a different revenue source)
    """
    text_lower = text.lower()

    # Direct "real estate" match — always a hit on a revenue page
    if re.search(r'real\s+estate', text_lower):
        return True

    # "property tax" — but exclude pages where the ONLY property tax reference
    # is "personal property tax"
    if re.search(r'property\s+tax', text_lower):
        cleaned = re.sub(r'personal\s+property\s+tax\w*', '', text_lower)
        if re.search(r'property\s+tax', cleaned):
            return True

    return False


# ---------------------------------------------------------------------------
# PDF page scanning — shared utilities
# ---------------------------------------------------------------------------

def has_financial_data(text):
    """Check if page has tabular financial data (dollar amounts / large numbers)."""
    return len(FINANCIAL_RE.findall(text)) >= 3


def extract_fiscal_year(text):
    """Extract a fiscal year string from page text."""
    m = FY_RE.search(text)
    if not m:
        return ''
    # Try each capture group
    if m.group(1):
        return m.group(1)
    if m.group(2) and m.group(3):
        return m.group(3)  # Use end year of range
    if m.group(4):
        return m.group(4)
    return ''


def extract_page_title(text):
    """Extract a descriptive title from the first non-empty lines of a page."""
    lines = text.split('\n')
    title_parts = []
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        # Stop at data rows
        if ln.startswith('$') or len(FINANCIAL_RE.findall(ln)) >= 2:
            break
        title_parts.append(ln)
        if len(title_parts) >= 3:
            break
    title = ' — '.join(title_parts) if title_parts else 'Revenue Table'
    if len(title) > 120:
        title = title[:117] + '...'
    return title


def extract_schedule_title(text, match):
    """Extract a clean schedule title from the page text around a regex match."""
    line_start = text.rfind('\n', 0, match.start())
    line_start = 0 if line_start == -1 else line_start + 1

    lines_after = text[line_start:].split('\n')
    title_parts = []
    for ln in lines_after:
        ln = ln.strip()
        if not ln:
            continue
        if ln.startswith('$') or len(FINANCIAL_RE.findall(ln)) >= 2:
            break
        title_parts.append(ln)
        if len(title_parts) >= 4:
            break

    title = ' — '.join(title_parts) if title_parts else 'Revenue Schedule'
    if len(title) > 120:
        title = title[:117] + '...'
    return title


# ---------------------------------------------------------------------------
# Strict mode scanning (ACFR — header-based)
# ---------------------------------------------------------------------------

def find_revenue_schedule_pages(pdf_path, verbose=False):
    """Scan an ACFR PDF for revenue schedule pages with RE / Property Tax.

    Uses header-based detection: finds "Schedule/Statement of Revenues" headers,
    groups with continuation pages, filters by tax line items.

    Returns list of (page_0indexed, title, fiscal_year, is_first).
    """
    basename = os.path.basename(pdf_path)

    if not os.path.isfile(pdf_path):
        print(f"  WARNING: not found: {basename}")
        return []

    try:
        doc = pymupdf.Document(pdf_path)
    except Exception as e:
        print(f"  WARNING: cannot open {basename}: {e}")
        return []

    n_pages = len(doc)
    page_texts = []
    for i in range(n_pages):
        try:
            page_texts.append(doc[i].get_text())
        except Exception:
            page_texts.append('')
    doc.close()

    # Phase 1: Find schedule header pages
    header_pages = []
    for i, text in enumerate(page_texts):
        m = SCHEDULE_RE.search(text)
        if not m:
            continue
        top_text = text[:500]
        pm = PAGE_OF_RE.search(top_text)
        if pm and int(pm.group(1)) > 1:
            continue
        if re.search(r'\(continued\)', top_text, re.IGNORECASE):
            continue

        title = extract_schedule_title(text, m)
        is_school = bool(SCHOOL_RE.search(text[:800]))
        fiscal_year = extract_fiscal_year(text)
        header_pages.append((i, is_school, title, fiscal_year))

    # Phase 2: Group into schedules
    schedules = []
    for idx, (hp, is_school, title, fy) in enumerate(header_pages):
        boundary = header_pages[idx + 1][0] if idx + 1 < len(header_pages) else n_pages
        end_page = hp
        for p in range(hp + 1, min(boundary, hp + 15)):
            if has_financial_data(page_texts[p]) or CONTINUATION_RE.search(page_texts[p][:500]):
                end_page = p
            else:
                break
        schedules.append((hp, end_page, is_school, title, fy))

    # Phase 3: Filter
    matching = []
    seen_pages = set()
    for start, end, is_school, title, fy in schedules:
        if is_school:
            if verbose:
                print(f"    SKIP school: pp.{start+1}-{end+1}  {title}")
            continue
        found_tax = any(has_real_estate_tax(page_texts[p]) for p in range(start, end + 1))
        if not found_tax:
            if verbose:
                print(f"    SKIP no RE/property tax: pp.{start+1}-{end+1}  {title}")
            continue
        has_data = any(has_financial_data(page_texts[p]) for p in range(start, end + 1))
        if not has_data:
            if verbose:
                print(f"    SKIP no financial data: pp.{start+1}-{end+1}  {title}")
            continue
        if verbose:
            print(f"    MATCH pp.{start+1}-{end+1} ({end-start+1} pgs)  FY{fy}  {title}")
        for p in range(start, end + 1):
            if p not in seen_pages:
                seen_pages.add(p)
                matching.append((p, title, fy, p == start))

    return matching


# ---------------------------------------------------------------------------
# Broad mode scanning (all sources — content-based)
# ---------------------------------------------------------------------------

def find_revenue_pages_broad(pdf_path, verbose=False):
    """Scan ANY PDF for pages showing itemized revenue with RE / Property Tax.

    Content-based detection: a page qualifies if it has Real Estate / Property
    Tax line items, financial data, and revenue context. Consecutive qualifying
    pages are grouped, and "bridge" pages with financial data between two
    qualifying pages are also included.

    Returns list of (page_0indexed, title, fiscal_year, is_first).
    """
    basename = os.path.basename(pdf_path)

    if not os.path.isfile(pdf_path):
        print(f"  WARNING: not found: {basename}")
        return []

    try:
        doc = pymupdf.Document(pdf_path)
    except Exception as e:
        print(f"  WARNING: cannot open {basename}: {e}")
        return []

    n_pages = len(doc)
    page_texts = []
    for i in range(n_pages):
        try:
            page_texts.append(doc[i].get_text())
        except Exception:
            page_texts.append('')
    doc.close()

    # Phase 1: Find candidate pages (RE tax + financial data + revenue context)
    candidates = set()
    page_meta = {}  # page_0 -> (title, fy)
    for i, text in enumerate(page_texts):
        # School exclusion
        if SCHOOL_RE.search(text[:800]):
            continue

        if not has_real_estate_tax(text):
            continue
        if not has_financial_data(text):
            continue

        # Revenue context: check this page AND the page before it
        # (header might be on a preceding page)
        has_context = bool(REVENUE_CONTEXT_RE.search(text))
        if not has_context and i > 0:
            has_context = bool(REVENUE_CONTEXT_RE.search(page_texts[i - 1]))

        if not has_context:
            # Fallback: if page has multiple distinct revenue line items
            # (Real Estate Tax + at least one other tax category), it's a revenue table
            tax_cats = 0
            text_lower = text.lower()
            for pattern in [r'real\s+estate', r'personal\s+property',
                            r'sales\s+(?:and\s+use\s+)?tax', r'business.*license',
                            r'meals?\s+tax', r'transient.*tax', r'motor\s+vehicle',
                            r'permits?\s*,?\s*fees?', r'fines?\s+and\s+forfeit',
                            r'intergovernmental', r'charges?\s+for\s+services?']:
                if re.search(pattern, text_lower):
                    tax_cats += 1
            has_context = tax_cats >= 3

        if not has_context:
            if verbose:
                print(f"    SKIP no revenue context: p.{i+1}  {basename}")
            continue

        candidates.add(i)
        # Extract title: prefer a revenue-specific header, fall back to page title
        m = REVENUE_CONTEXT_RE.search(text)
        if m:
            title = extract_schedule_title(text, m)
        else:
            title = extract_page_title(text)
        fy = extract_fiscal_year(text)
        page_meta[i] = (title, fy)

    if not candidates:
        return []

    # Phase 2: Extend — include bridge pages between candidates
    # If page i and page j both match, include pages between them that have
    # financial data (they're likely continuation of the same table)
    extended = set(candidates)
    sorted_cands = sorted(candidates)
    for ci in range(len(sorted_cands) - 1):
        a = sorted_cands[ci]
        b = sorted_cands[ci + 1]
        if b - a <= 6:  # Close enough to be same table
            for k in range(a + 1, b):
                if has_financial_data(page_texts[k]):
                    extended.add(k)
                    if k not in page_meta:
                        page_meta[k] = (page_meta[a][0], page_meta[a][1])

    # Phase 3: Also extend each candidate forward through continuation pages
    for c in sorted(candidates):
        for p in range(c + 1, min(c + 8, n_pages)):
            if p in extended:
                break  # Already included
            if has_financial_data(page_texts[p]) or CONTINUATION_RE.search(page_texts[p][:500]):
                extended.add(p)
                if p not in page_meta:
                    page_meta[p] = (page_meta[c][0], page_meta[c][1])
            else:
                break

    # Phase 4: Build result, grouping consecutive pages
    result = []
    sorted_pages = sorted(extended)
    prev = -99
    group_title = ''
    group_fy = ''
    for p in sorted_pages:
        if p != prev + 1:
            # New group
            group_title, group_fy = page_meta.get(p, ('Revenue Table', ''))
            is_first = True
        else:
            is_first = False
        result.append((p, group_title, group_fy, is_first))
        prev = p

    if verbose and result:
        # Summarize groups
        groups = []
        for p, t, fy, is_first in result:
            if is_first:
                groups.append([p, p, t, fy])
            else:
                groups[-1][1] = p
        for start, end, t, fy in groups:
            print(f"    MATCH pp.{start+1}-{end+1} ({end-start+1} pgs)  "
                  f"FY{fy}  {t}")

    return result


# ---------------------------------------------------------------------------
# PDF discovery (from JSON table metadata)
# ---------------------------------------------------------------------------

def find_pdfs(input_dir, muni_filter, acfr_only=True):
    """Get PDF paths from table JSON files, grouped by municipality.

    If acfr_only=True, only returns ACFR/CAFR-named PDFs.
    If acfr_only=False, returns ALL PDFs referenced in the JSON.
    """
    json_files = sorted(glob.glob(os.path.join(input_dir, '*-tables-normalized.json')))
    if not json_files:
        print(f"No *-tables-normalized.json files found in {input_dir}")
        return {}

    muni_pdfs = defaultdict(set)
    for jf in json_files:
        with open(jf) as f:
            data = json.load(f)
        for t in data.get('tables', []):
            source = t.get('source_file', '')
            muni = t.get('municipality', '')
            if muni_filter and muni not in muni_filter:
                continue
            if acfr_only and not ACFR_RE.search(os.path.basename(source)):
                continue
            muni_pdfs[muni].add(source)

    result = {}
    for muni in sorted(muni_pdfs):
        result[muni] = sorted(muni_pdfs[muni], key=lambda s: os.path.basename(s))

    total_pdfs = sum(len(v) for v in result.values())
    label = "ACFR/CAFR" if acfr_only else "all source"
    print(f"Found {total_pdfs} {label} PDFs across {len(result)} municipalities")
    return result


# ---------------------------------------------------------------------------
# PDF output
# ---------------------------------------------------------------------------

def insert_separator_page(out_doc, muni, source_count, page_count):
    """Insert a title/separator page for a municipality section."""
    page = out_doc.new_page(width=612, height=792)
    display_name = muni.replace('-', ' ').title()

    page.insert_text(
        pymupdf.Point(72, 300), display_name,
        fontname="helv", fontsize=36, color=(0.1, 0.1, 0.4))
    page.insert_text(
        pymupdf.Point(72, 350),
        "Revenue Tables — Real Estate / Property Tax",
        fontname="helv", fontsize=16, color=(0.3, 0.3, 0.3))
    stats = (f"{source_count} source document{'s' if source_count != 1 else ''}"
             f"  •  {page_count} pages")
    page.insert_text(
        pymupdf.Point(72, 385), stats,
        fontname="helv", fontsize=14, color=(0.4, 0.4, 0.4))


def build_pdf(muni_pdfs, args):
    """Scan PDFs for revenue pages, build consolidated PDF."""
    out_doc = pymupdf.Document()
    toc = []
    total_matched = 0
    total_scanned = 0

    scan_fn = find_revenue_pages_broad if args.all_sources else find_revenue_schedule_pages

    for muni in sorted(muni_pdfs):
        pdfs = muni_pdfs[muni]
        display_name = muni.replace('-', ' ').title()
        print(f"\n{display_name}: scanning {len(pdfs)} PDFs ...")

        # First pass: find matching pages
        pdf_matches = OrderedDict()
        for pdf_path in pdfs:
            matches = scan_fn(pdf_path, verbose=args.verbose)
            if matches:
                pdf_matches[pdf_path] = matches

        muni_page_count = sum(len(m) for m in pdf_matches.values())
        total_matched += muni_page_count
        total_scanned += len(pdfs)

        if muni_page_count == 0:
            print(f"  No matching revenue pages found")
            continue

        print(f"  Found {muni_page_count} pages across {len(pdf_matches)} PDFs")

        # Separator page
        if not args.no_separator_pages:
            insert_separator_page(out_doc, muni, len(pdf_matches), muni_page_count)
            toc.append([1, display_name, len(out_doc)])
        else:
            toc.append([1, display_name, len(out_doc) + 1])

        # Second pass: copy pages
        for pdf_path, matches in pdf_matches.items():
            basename = os.path.basename(pdf_path)

            try:
                src_doc = pymupdf.Document(pdf_path)
            except Exception as e:
                print(f"    WARNING: cannot reopen {basename}: {e}")
                continue

            src_page_count = len(src_doc)

            # Harvest source TOC
            try:
                src_toc = src_doc.get_toc(simple=True)
            except Exception:
                src_toc = []
            src_toc_by_page = defaultdict(list)
            for level, title, pg1 in src_toc:
                if pg1 >= 1:
                    src_toc_by_page[pg1 - 1].append((level, title))

            # L2 bookmark
            first_fy = matches[0][2]
            source_label = f"{basename} (FY{first_fy})" if first_fy else basename
            first_output_page = len(out_doc) + 1
            toc.append([2, source_label, first_output_page])

            copied = 0
            for page_0, schedule_title, fy, is_first in matches:
                if page_0 < 0 or page_0 >= src_page_count:
                    print(f"    WARNING: page {page_0+1} out of range in {basename}")
                    continue

                output_page = len(out_doc) + 1
                try:
                    out_doc.insert_pdf(src_doc, from_page=page_0, to_page=page_0)
                except Exception as e:
                    print(f"    WARNING: cannot copy page {page_0+1} from {basename}: {e}")
                    continue
                copied += 1

                if is_first:
                    bm_text = f"p.{page_0+1} — {schedule_title[:90]}"
                else:
                    bm_text = f"p.{page_0+1} (cont.)"
                toc.append([3, bm_text, output_page])

                for src_level, src_title in src_toc_by_page.get(page_0, []):
                    toc.append([4, src_title, output_page])

            src_doc.close()
            if copied:
                print(f"    {basename} — {copied} pages")

    return out_doc, toc, total_matched, total_scanned


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args():
    p = argparse.ArgumentParser(
        description='Extract revenue table pages with Real Estate / Property Tax '
                    'from municipal PDFs into a single consolidated PDF')
    p.add_argument('--input-dir', default=str(ROOT / 'budget-table-extracts'),
                   help='Directory with *-tables-normalized.json files')
    p.add_argument('--output', default=str(ROOT / 'acfr-revenue-schedules.pdf'),
                   help='Output PDF path')
    p.add_argument('--municipality', default=None,
                   help='Comma-separated list of municipalities to include')
    p.add_argument('--exclude-municipality', default=None,
                   help='Comma-separated list of municipalities to exclude')
    p.add_argument('--all-sources', action='store_true',
                   help='Scan ALL source PDFs, not just ACFR/CAFR-named ones. '
                        'Uses broader content-based page matching.')
    p.add_argument('--no-separator-pages', action='store_true',
                   help='Omit title pages between municipalities')
    p.add_argument('--verbose', '-v', action='store_true',
                   help='Show detailed match/skip decisions')
    return p.parse_args()


def main():
    args = parse_args()

    muni_filter = None
    if args.municipality:
        muni_filter = set(m.strip().lower() for m in args.municipality.split(','))

    muni_exclude = set()
    if args.exclude_municipality:
        muni_exclude = set(m.strip().lower() for m in args.exclude_municipality.split(','))

    label = "all source" if args.all_sources else "ACFR/CAFR"
    print(f"Discovering {label} PDFs from {args.input_dir} ...")
    muni_pdfs = find_pdfs(args.input_dir, muni_filter, acfr_only=not args.all_sources)

    # Apply exclusions
    if muni_exclude:
        muni_pdfs = {m: v for m, v in muni_pdfs.items() if m not in muni_exclude}
        print(f"After exclusions: {sum(len(v) for v in muni_pdfs.values())} PDFs "
              f"across {len(muni_pdfs)} municipalities")

    if not muni_pdfs:
        print("No PDFs found matching criteria. Nothing to do.")
        sys.exit(0)

    print(f"\nScanning for revenue tables with Real Estate / Property Tax ...")
    out_doc, toc, total_matched, total_scanned = build_pdf(muni_pdfs, args)

    if len(out_doc) == 0:
        print("\nNo matching pages found. Nothing to output.")
        sys.exit(0)

    out_doc.set_toc(toc)

    page_count = len(out_doc)
    print(f"\nSaving {args.output} ({page_count} pages) ...")
    out_doc.save(args.output, deflate=True, garbage=4)
    out_doc.close()

    file_size = os.path.getsize(args.output)
    size_str = f"{file_size / 1_000_000:.1f} MB" if file_size > 1_000_000 else f"{file_size / 1_000:.0f} KB"
    print(f"Done: {args.output} — {page_count} pages, {len(toc)} bookmarks, {size_str}")
    print(f"Scanned {total_scanned} PDFs, matched {total_matched} pages")


if __name__ == '__main__':
    main()
