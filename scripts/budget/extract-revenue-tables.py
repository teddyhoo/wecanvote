#!/usr/bin/env python3.14
"""
Extract Revenue & Expenditure Tables from Municipal PDFs

Opens source PDFs directly from municipality-cache/<muni>/pdfs/, identifies
revenue/expenditure schedule tables by title pattern matching, gates on
Real Estate Tax presence, extracts multi-category values using the budget
ontology, copies matching pages to a filtered PDF, and produces an HTML
report with Total Revenue by year and consensus validation icons.

Usage:
    python3.14 extract-revenue-tables.py
    python3.14 extract-revenue-tables.py --municipality amelia -v
    python3.14 extract-revenue-tables.py --municipality arlington --output-pdf arlington-rev.pdf
"""

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote

import pymupdf

ROOT = Path(__file__).resolve().parent.parent.parent

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class Reading:
    municipality: str
    category_name: str        # canonical name from ontology
    category_type: str        # "revenue" or "expenditure"
    amount: int
    source_file: str
    page: int                 # 0-indexed
    fiscal_year: str
    table_title: str
    scale_factor: int = 1


# ---------------------------------------------------------------------------
# Regexes
# ---------------------------------------------------------------------------

SCHEDULE_TITLE_RE = re.compile(
    r'(?:combining\s+)?(?:schedule|statement)\s+of\s+revenues',
    re.IGNORECASE)

REVENUE_CONTEXT_RE = re.compile(
    r'revenue\s+(?:budget|summary|estimates?|sources?|detail|projections?)|'
    r'revenues?\s+(?:and\s+)?expenditures?|'
    r'revenue\s+from\s+(?:local|county|city|town)\s+sources|'
    r'(?:local\s+)?tax\s+(?:funding\s+)?revenue|'
    r'revenue\s+by\s+source|'
    r'budgetary\s+comparison\s+schedule|'
    r'principal\s+revenue\s+sources',
    re.IGNORECASE)

BALANCE_SHEET_RE = re.compile(
    r'statement\s+of\s+net\s+(?:position|assets)|'
    r'balance\s+sheet|'
    r'statement\s+of\s+(?:financial\s+)?(?:condition|position)',
    re.IGNORECASE)

SCHOOL_RE = re.compile(
    r'school\s+(?:fund|board|district|operating)|public\s+school',
    re.IGNORECASE)

CONTINUATION_RE = re.compile(
    r'\(continued\)|page\s+\d+\s+of\s+\d+',
    re.IGNORECASE)

PAGE_OF_RE = re.compile(r'page\s+(\d+)\s+of\s+(\d+)', re.IGNORECASE)

FY_RE = re.compile(
    r'(?:for\s+the\s+)?(?:fiscal\s+)?year\s+ended\s+\w+\s+\d+,?\s+(\d{4})|'
    r'fiscal\s+year\s+(\d{4})\s*[-\u2013]\s*(\d{4})|'
    r'FY\s*[-/]?\s*(\d{4})',
    re.IGNORECASE)

FINANCIAL_RE = re.compile(r'\$\s*[\d,]+|\d{1,3}(?:,\d{3}){2,}')

NUMBER_RE = re.compile(r'\d{1,3}(?:,\d{3})+')

PAREN_NUMBER_RE = re.compile(r'\([\d,.\s$]+\)')

SCALE_THOUSANDS_RE = re.compile(r'\(in\s+thousands\)', re.IGNORECASE)
SCALE_MILLIONS_RE = re.compile(r'\(in\s+millions\)', re.IGNORECASE)

TAX_KEYWORDS = [
    r'real\s+estate', r'personal\s+property', r'sales\s+(?:and\s+use\s+)?tax',
    r'business.*license', r'meals?\s+tax', r'transient.*tax',
    r'motor\s+vehicle', r'permits?\s*,?\s*fees?', r'fines?\s+and\s+forfeit',
    r'intergovernmental', r'charges?\s+for\s+services?',
]

# ---------------------------------------------------------------------------
# Revenue category display order
# ---------------------------------------------------------------------------

REVENUE_DISPLAY_ORDER = [
    "Real Estate Tax", "Property Tax", "Personal Property Tax",
    "Sales Tax", "Business License Tax", "Meals Tax",
    "Lodging Tax", "Utility Tax", "Motor Vehicle License",
    "Recordation Tax", "Cigarette Tax", "Other Local Taxes",
    "Permits & Fees", "Interest Income", "State/Commonwealth Revenue",
    "Federal Revenue", "Intergovernmental", "Other Revenue", "Transfers In",
]

EXPENDITURE_DISPLAY_ORDER = [
    "General Government", "Public Safety", "Public Works",
    "Health & Welfare", "Education", "Parks & Recreation",
    "Community Development", "Judicial", "Debt Service",
    "Capital Outlay", "Transfers Out",
]

# ---------------------------------------------------------------------------
# Hardcoded functional expenditure categories
# ---------------------------------------------------------------------------

FUNCTIONAL_EXPENDITURE_CATEGORIES = {
    "General Government": [
        "general government", "general government administration",
        "general and financial administration", "legislative",
        "board of supervisors", "town council", "city council",
    ],
    "Public Safety": [
        "public safety", "police", "fire", "fire and rescue",
        "fire & rescue", "sheriff", "law enforcement",
        "emergency services", "emergency management",
        "corrections", "jail", "regional jail",
    ],
    "Public Works": [
        "public works", "highways", "streets", "roads",
        "highway maintenance", "street maintenance",
        "sanitation", "solid waste", "refuse collection",
    ],
    "Health & Welfare": [
        "health and welfare", "health & welfare",
        "social services", "public health", "welfare",
        "human services", "mental health",
        "health and human services",
    ],
    "Education": [
        "education", "public schools", "school board",
        "school division",
    ],
    "Parks & Recreation": [
        "parks and recreation", "parks & recreation",
        "parks recreation and cultural activities",
        "recreation", "culture and recreation",
    ],
    "Community Development": [
        "community development", "planning",
        "planning and development", "planning & development",
        "economic development", "development services",
    ],
    "Judicial": [
        "judicial", "judicial administration",
        "courts", "circuit court", "court services",
    ],
    "Debt Service": [
        "debt service", "principal and interest",
        "debt service payment",
    ],
    "Capital Outlay": [
        "capital outlay", "capital expenditures",
        "capital projects", "capital improvements",
    ],
    "Transfers Out": [
        "transfers out", "transfer out",
        "operating transfers out", "interfund transfers out",
    ],
}


# ---------------------------------------------------------------------------
# Ontology loading
# ---------------------------------------------------------------------------

def load_ontology(path):
    """Load budget-ontology.json and return the parsed dict."""
    with open(path) as f:
        return json.load(f)


def build_alias_map(ontology):
    """Build a flat dict[lowercase_alias] -> (canonical_name, category_type).

    Sources:
      - ontology["revenue_types"]     -> category_type="revenue"
      - ontology["expenditure_categories"] -> category_type="expenditure"
      - Hardcoded functional expenditure categories
    """
    alias_map = {}

    # Revenue types from ontology
    for canonical, aliases in ontology.get("revenue_types", {}).items():
        for alias in aliases:
            low = alias.strip().lower()
            if len(low) >= 4:
                alias_map[low] = (canonical, "revenue")
        # Also add the canonical name itself
        low = canonical.strip().lower()
        if len(low) >= 4:
            alias_map[low] = (canonical, "revenue")

    # Expenditure categories from ontology
    for canonical, aliases in ontology.get("expenditure_categories", {}).items():
        for alias in aliases:
            low = alias.strip().lower()
            if len(low) >= 4:
                alias_map[low] = (canonical, "expenditure")
        low = canonical.strip().lower()
        if len(low) >= 4:
            alias_map[low] = (canonical, "expenditure")

    # Hardcoded functional expenditure categories
    for canonical, aliases in FUNCTIONAL_EXPENDITURE_CATEGORIES.items():
        for alias in aliases:
            low = alias.strip().lower()
            if len(low) >= 4:
                alias_map[low] = (canonical, "expenditure")
        low = canonical.strip().lower()
        if len(low) >= 4:
            alias_map[low] = (canonical, "expenditure")

    return alias_map


def sorted_aliases(alias_map):
    """Return alias keys sorted longest-first for greedy matching."""
    return sorted(alias_map.keys(), key=lambda x: -len(x))


# ---------------------------------------------------------------------------
# Tax line-item detection (from consolidate-acfr-pages.py)
# ---------------------------------------------------------------------------

def has_real_estate_tax(text):
    """Check if page text contains a Real Estate Tax / Property Tax line item."""
    text_lower = text.lower()

    if re.search(r'real\s+estate', text_lower):
        return True

    if re.search(r'property\s+tax', text_lower):
        cleaned = re.sub(r'personal\s+property\s+tax\w*', '', text_lower)
        if re.search(r'property\s+tax', cleaned):
            return True

    return False


def has_financial_data(text):
    """Check if page has tabular financial data (dollar amounts / large numbers)."""
    return len(FINANCIAL_RE.findall(text)) >= 3


# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------

def extract_fiscal_year(text):
    """Extract a fiscal year string from page text."""
    m = FY_RE.search(text)
    if not m:
        return ''
    if m.group(1):
        return m.group(1)
    if m.group(2) and m.group(3):
        return m.group(3)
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
        if ln.startswith('$') or len(FINANCIAL_RE.findall(ln)) >= 2:
            break
        title_parts.append(ln)
        if len(title_parts) >= 3:
            break
    title = ' \u2014 '.join(title_parts) if title_parts else 'Revenue Table'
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

    title = ' \u2014 '.join(title_parts) if title_parts else 'Revenue Schedule'
    if len(title) > 120:
        title = title[:117] + '...'
    return title


def detect_scale_factor(text):
    """Detect scale factor from page text: (in thousands) or (in millions)."""
    if SCALE_MILLIONS_RE.search(text):
        return 1_000_000
    if SCALE_THOUSANDS_RE.search(text):
        return 1_000
    return 1


# ---------------------------------------------------------------------------
# Two-pass page scanner
# ---------------------------------------------------------------------------

def find_schedule_pages(pdf_path, verbose=False):
    """Two-pass scanner: strict header match, then content fallback.

    Returns list of (page_0indexed, title, fiscal_year, is_first).
    """
    basename = os.path.basename(pdf_path)

    if not os.path.isfile(pdf_path):
        if verbose:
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

    matched_pages = set()
    result = []

    # --- Pass 1: Strict header matching ---
    header_pages = []
    for i, text in enumerate(page_texts):
        top_text = text[:2000]

        # Balance sheet exclusion
        if BALANCE_SHEET_RE.search(text[:800]):
            if verbose:
                print(f"    SKIP balance sheet: p.{i+1}  {basename}")
            continue

        m = SCHEDULE_TITLE_RE.search(top_text)
        if not m:
            continue

        # Skip continuation pages (page N of M where N > 1)
        pm = PAGE_OF_RE.search(text[:500])
        if pm and int(pm.group(1)) > 1:
            continue
        if re.search(r'\(continued\)', text[:500], re.IGNORECASE):
            continue

        # Skip school fund pages
        if SCHOOL_RE.search(text[:800]):
            if verbose:
                print(f"    SKIP school fund: p.{i+1}  {basename}")
            continue

        title = extract_schedule_title(text, m)
        fy = extract_fiscal_year(text)
        header_pages.append((i, title, fy))

    # Group header pages into schedules with continuation pages
    for idx, (hp, title, fy) in enumerate(header_pages):
        boundary = header_pages[idx + 1][0] if idx + 1 < len(header_pages) else n_pages
        pages_in_group = [hp]
        for p in range(hp + 1, min(boundary, hp + 15)):
            pt = page_texts[p]
            if has_financial_data(pt) or CONTINUATION_RE.search(pt[:500]):
                pages_in_group.append(p)
            else:
                break

        # Gate: require real estate tax on at least one page
        found_tax = any(has_real_estate_tax(page_texts[p]) for p in pages_in_group)
        if not found_tax:
            if verbose:
                print(f"    SKIP no RE tax: pp.{hp+1}-{pages_in_group[-1]+1}  {title}  {basename}")
            continue

        if verbose:
            print(f"    MATCH(strict) pp.{hp+1}-{pages_in_group[-1]+1} "
                  f"({len(pages_in_group)} pgs)  FY{fy}  {title}  {basename}")

        for pi, p in enumerate(pages_in_group):
            if p not in matched_pages:
                matched_pages.add(p)
                result.append((p, title, fy, pi == 0))

    # --- Pass 2: Content fallback ---
    for i, text in enumerate(page_texts):
        if i in matched_pages:
            continue

        # Balance sheet exclusion
        if BALANCE_SHEET_RE.search(text[:800]):
            continue

        # School exclusion
        if SCHOOL_RE.search(text[:800]):
            continue

        if not has_real_estate_tax(text):
            continue
        if not has_financial_data(text):
            continue

        # Need revenue context OR 3+ distinct tax keywords
        has_context = bool(REVENUE_CONTEXT_RE.search(text))
        if not has_context:
            text_lower = text.lower()
            tax_count = sum(1 for pat in TAX_KEYWORDS if re.search(pat, text_lower))
            has_context = tax_count >= 3

        if not has_context:
            continue

        # Found a content match — extend forward
        m = REVENUE_CONTEXT_RE.search(text)
        if m:
            title = extract_schedule_title(text, m)
        else:
            title = extract_page_title(text)
        fy = extract_fiscal_year(text)

        pages_in_group = [i]
        for p in range(i + 1, min(n_pages, i + 15)):
            if p in matched_pages:
                break
            pt = page_texts[p]
            if BALANCE_SHEET_RE.search(pt[:800]):
                break
            if has_financial_data(pt) or CONTINUATION_RE.search(pt[:500]):
                pages_in_group.append(p)
            else:
                break

        if verbose:
            print(f"    MATCH(content) pp.{pages_in_group[0]+1}-{pages_in_group[-1]+1} "
                  f"({len(pages_in_group)} pgs)  FY{fy}  {title}  {basename}")

        for pi, p in enumerate(pages_in_group):
            if p not in matched_pages:
                matched_pages.add(p)
                result.append((p, title, fy, pi == 0))

    # Sort by page number
    result.sort(key=lambda x: x[0])
    return result


# ---------------------------------------------------------------------------
# Value extraction
# ---------------------------------------------------------------------------

def extract_readings_from_page(text, municipality, source_file, page_idx,
                               fiscal_year, table_title, alias_keys, alias_map):
    """Extract category readings from a single page.

    Returns list of Reading objects.
    """
    scale_factor = detect_scale_factor(text)

    # Remove parenthesized negative numbers
    cleaned = PAREN_NUMBER_RE.sub('', text)

    lines = cleaned.split('\n')
    readings = []
    seen = set()  # (category_name, amount) to avoid duplicates within a page

    for line_idx, line in enumerate(lines):
        line_lower = line.lower().strip()
        if not line_lower:
            continue

        # Try each alias (longest-first)
        for alias in alias_keys:
            pos = line_lower.find(alias)
            if pos == -1:
                continue

            # Skip if "total" precedes the alias on this line
            pre_text = line_lower[:pos].strip()
            if pre_text.endswith('total') or 'total ' in pre_text:
                continue

            canonical, cat_type = alias_map[alias]

            # Gather numbers from this line + next 2 lines
            search_text = line
            for offset in range(1, 3):
                if line_idx + offset < len(lines):
                    search_text += ' ' + lines[line_idx + offset]

            numbers = NUMBER_RE.findall(search_text)
            for num_str in numbers:
                val = int(num_str.replace(',', ''))
                if val < 100:  # Too small to be a budget figure
                    continue
                val *= scale_factor

                key = (canonical, val)
                if key in seen:
                    continue
                seen.add(key)

                readings.append(Reading(
                    municipality=municipality,
                    category_name=canonical,
                    category_type=cat_type,
                    amount=val,
                    source_file=source_file,
                    page=page_idx,
                    fiscal_year=fiscal_year,
                    table_title=table_title,
                    scale_factor=scale_factor,
                ))

            # Only match first (longest) alias per line position
            break

    return readings


# ---------------------------------------------------------------------------
# PDF discovery
# ---------------------------------------------------------------------------

def discover_pdfs(input_dir, muni_filter=None):
    """Find all PDFs in municipality-cache/<muni>/pdfs/ directories.

    Returns dict[municipality_name] -> list of pdf paths.
    """
    muni_pdfs = {}
    cache_dir = Path(input_dir)

    if not cache_dir.is_dir():
        print(f"Input directory not found: {input_dir}")
        return {}

    for muni_dir in sorted(cache_dir.iterdir()):
        if not muni_dir.is_dir():
            continue
        # Skip hidden dirs and non-municipality entries
        name = muni_dir.name
        if name.startswith('.') or name.startswith('_'):
            continue

        if muni_filter and name not in muni_filter:
            continue

        pdf_dir = muni_dir / 'pdfs'
        if not pdf_dir.is_dir():
            continue

        pdfs = sorted(str(p) for p in pdf_dir.glob('*.pdf'))
        if pdfs:
            muni_pdfs[name] = pdfs

    return muni_pdfs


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
        "Revenue & Expenditure Tables",
        fontname="helv", fontsize=16, color=(0.3, 0.3, 0.3))
    stats = (f"{source_count} source document{'s' if source_count != 1 else ''}"
             f"  \u2022  {page_count} pages")
    page.insert_text(
        pymupdf.Point(72, 385), stats,
        fontname="helv", fontsize=14, color=(0.4, 0.4, 0.4))


def build_filtered_pdf(muni_pdfs, output_path, alias_keys, alias_map, verbose=False):
    """Scan PDFs, extract readings, build filtered PDF with bookmarks.

    Returns (all_readings, total_matched_pages, total_scanned_pdfs).
    """
    out_doc = pymupdf.Document()
    toc = []
    all_readings = []
    total_matched = 0
    total_scanned = 0

    for muni in sorted(muni_pdfs):
        pdfs = muni_pdfs[muni]
        display_name = muni.replace('-', ' ').title()
        print(f"\n{display_name}: scanning {len(pdfs)} PDFs ...")

        muni_matches = {}  # pdf_path -> list of (page, title, fy, is_first)
        muni_readings = []

        for pdf_path in pdfs:
            total_scanned += 1
            matches = find_schedule_pages(pdf_path, verbose=verbose)
            if not matches:
                continue

            muni_matches[pdf_path] = matches

            # Extract readings from matched pages
            try:
                doc = pymupdf.Document(pdf_path)
            except Exception as e:
                print(f"    WARNING: cannot reopen {os.path.basename(pdf_path)}: {e}")
                continue

            for page_0, title, fy, is_first in matches:
                try:
                    text = doc[page_0].get_text()
                except Exception:
                    continue

                page_readings = extract_readings_from_page(
                    text, muni, os.path.abspath(pdf_path),
                    page_0, fy, title, alias_keys, alias_map)
                muni_readings.extend(page_readings)

            doc.close()

        muni_page_count = sum(len(m) for m in muni_matches.values())
        total_matched += muni_page_count

        if muni_page_count == 0:
            print(f"  No matching pages found")
            continue

        print(f"  Found {muni_page_count} pages across {len(muni_matches)} PDFs, "
              f"{len(muni_readings)} readings")
        all_readings.extend(muni_readings)

        # Build PDF section for this municipality
        insert_separator_page(out_doc, muni, len(muni_matches), muni_page_count)
        toc.append([1, display_name, len(out_doc)])

        for pdf_path, matches in sorted(muni_matches.items()):
            basename = os.path.basename(pdf_path)

            try:
                src_doc = pymupdf.Document(pdf_path)
            except Exception as e:
                print(f"    WARNING: cannot reopen {basename}: {e}")
                continue

            src_page_count = len(src_doc)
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
                    bm_text = f"p.{page_0+1} \u2014 {schedule_title[:90]}"
                else:
                    bm_text = f"p.{page_0+1} (cont.)"
                toc.append([3, bm_text, output_page])

            src_doc.close()
            if copied and verbose:
                print(f"    {basename} \u2014 {copied} pages")

    # Save output PDF
    if len(out_doc) == 0:
        print("\nNo matching pages found. No PDF output.")
        out_doc.close()
        return all_readings, total_matched, total_scanned

    out_doc.set_toc(toc)
    print(f"\nSaving {output_path} ({len(out_doc)} pages) ...")
    out_doc.save(output_path, deflate=True, garbage=4)

    file_size = os.path.getsize(output_path)
    size_str = f"{file_size / 1_000_000:.1f} MB" if file_size > 1_000_000 else f"{file_size / 1_000:.0f} KB"
    print(f"PDF: {output_path} \u2014 {len(out_doc)} pages, {len(toc)} bookmarks, {size_str}")
    out_doc.close()

    return all_readings, total_matched, total_scanned


# ---------------------------------------------------------------------------
# Value selection & consensus logic
# ---------------------------------------------------------------------------

def select_value(readings):
    """Select the display value for a group of readings.

    Rule: display the LARGEST reading value, but if it is 2.5x or more
    greater than the next-largest, reject it as an outlier (e.g. assessed
    property valuations instead of tax revenue) and use the next value.
    """
    if not readings:
        return None

    # Count occurrences of each amount
    counts = defaultdict(lambda: {'count': 0, 'pages': []})
    for r in readings:
        counts[r.amount]['count'] += 1
        file_url = 'file://' + quote(r.source_file, safe='/:@')
        counts[r.amount]['pages'].append(
            f"{file_url}#page={r.page + 1}")

    # Find the best value: largest, but reject outliers.
    # Assessed property valuations (billions) can land on the same pages as
    # actual tax revenue (millions).  Strategy: find the most-populated
    # order-of-magnitude bucket (by reading count), then pick the largest
    # value that is within 2.5x of the top of that bucket's range.
    import math
    mag_counts = defaultdict(int)  # log10 magnitude -> reading count
    mag_amounts = defaultdict(list)
    for amt, info in counts.items():
        if amt > 0:
            mag = int(math.log10(amt))
            mag_counts[mag] += info['count']
            mag_amounts[mag].append(amt)

    if mag_counts:
        # Most-populated magnitude bucket
        peak_mag = max(mag_counts, key=lambda m: mag_counts[m])
        # Allow values in peak bucket and one above (e.g. 10^8 peak allows 10^9)
        allowed_mags = {peak_mag, peak_mag + 1}
        # Ceiling: 2.5x the largest value in the peak bucket
        peak_max = max(mag_amounts[peak_mag])
        ceiling = peak_max * 2.5

        sorted_amounts = sorted(counts.keys(), reverse=True)
        best = sorted_amounts[-1]  # fallback
        for amt in sorted_amounts:
            if amt <= ceiling:
                best = amt
                break
    else:
        best = max(counts.keys())

    largest = best
    largest_info = counts[largest]

    total = sum(info['count'] for info in counts.values())
    agreement_ratio = largest_info['count'] / total if total > 0 else 0

    # Icon rules
    if agreement_ratio >= 0.80:
        icon = '\u2713'   # green check
        icon_class = 'icon-ok'
    elif agreement_ratio < 0.50:
        icon = '\u26a0'   # yellow caution
        icon_class = 'icon-warn'
    else:
        icon = ''
        icon_class = ''

    # Alternates (all values except the largest, sorted by count desc)
    alternates = []
    for amt in sorted(counts.keys(), key=lambda a: -counts[a]['count']):
        if amt == largest:
            continue
        info = counts[amt]
        alternates.append({
            'amount': amt,
            'count': info['count'],
            'pages': info['pages'][:3],
        })

    return {
        'amount': largest,
        'count': largest_info['count'],
        'total_readings': total,
        'agreement_ratio': agreement_ratio,
        'icon': icon,
        'icon_class': icon_class,
        'pages': largest_info['pages'],
        'alternates': alternates[:5],
    }


# ---------------------------------------------------------------------------
# HTML generation
# ---------------------------------------------------------------------------

def fmt_compact(val):
    """Format amount in compact form ($1.23M, $456K)."""
    if val >= 1_000_000_000:
        return f"${val / 1e9:,.2f}B"
    elif val >= 10_000_000:
        return f"${val / 1e6:,.1f}M"
    elif val >= 1_000_000:
        return f"${val / 1e6:,.2f}M"
    elif val >= 100_000:
        return f"${val / 1e3:,.0f}K"
    elif val >= 10_000:
        return f"${val / 1e3:,.1f}K"
    else:
        return f"${val:,.0f}"


def fmt_full(val):
    """Format amount with full precision."""
    return f"${val:,.0f}"


def html_escape(s):
    """Minimal HTML escaping."""
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def generate_html_report(all_readings, output_path):
    """Generate HTML report with Revenue and Expenditure tables."""

    # Group readings by (municipality, fiscal_year, category_name, category_type)
    grouped = defaultdict(list)
    for r in all_readings:
        key = (r.municipality, r.fiscal_year, r.category_name, r.category_type)
        grouped[key].append(r)

    # Build pivot tables: (muni, fy) -> {category_name: value_dict}
    rev_pivot = defaultdict(dict)
    exp_pivot = defaultdict(dict)

    for (muni, fy, cat_name, cat_type), readings in grouped.items():
        val = select_value(readings)
        if val:
            if cat_type == "revenue":
                rev_pivot[(muni, fy)][cat_name] = val
            else:
                exp_pivot[(muni, fy)][cat_name] = val

    # Collect actual categories present in data
    rev_cats_present = set()
    for row in rev_pivot.values():
        rev_cats_present.update(row.keys())
    exp_cats_present = set()
    for row in exp_pivot.values():
        exp_cats_present.update(row.keys())

    # Order categories: use display order, keeping only those present
    rev_cols = [c for c in REVENUE_DISPLAY_ORDER if c in rev_cats_present]
    # Add any remaining categories not in the display order
    for c in sorted(rev_cats_present):
        if c not in rev_cols:
            rev_cols.append(c)

    exp_cols = [c for c in EXPENDITURE_DISPLAY_ORDER if c in exp_cats_present]
    for c in sorted(exp_cats_present):
        if c not in exp_cols:
            exp_cols.append(c)

    # Sort rows
    rev_keys = sorted(rev_pivot.keys(),
                      key=lambda k: (k[0].lower(), -(int(k[1]) if k[1] else 0)))
    exp_keys = sorted(exp_pivot.keys(),
                      key=lambda k: (k[0].lower(), -(int(k[1]) if k[1] else 0)))

    # Stats
    all_munis = sorted(set(k[0] for k in list(rev_pivot.keys()) + list(exp_pivot.keys())))
    all_fys = sorted(set(k[1] for k in list(rev_pivot.keys()) + list(exp_pivot.keys()) if k[1]))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Revenue &amp; Expenditure Report — Virginia Municipalities</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
         margin: 1.5rem; color: #1a1a2e; background: #fafbfc; font-size: 14px; }}
  h1 {{ color: #16213e; margin-bottom: 0.3rem; font-size: 1.4rem; }}
  h2 {{ color: #16213e; margin-top: 2rem; margin-bottom: 0.5rem; font-size: 1.1rem;
       border-bottom: 2px solid #16213e; padding-bottom: 0.3rem; }}
  .subtitle {{ color: #666; margin-bottom: 1rem; font-size: 0.85rem; }}
  .summary {{ background: #f8f9fa; padding: 0.8rem 1.2rem; border-radius: 6px;
              margin-bottom: 1rem; font-size: 0.85rem; color: #444; line-height: 1.6; }}
  .table-wrap {{ overflow-x: auto; margin-bottom: 1.5rem; }}
  table {{ border-collapse: collapse; white-space: nowrap; background: #fff;
           box-shadow: 0 1px 3px rgba(0,0,0,0.1); font-size: 0.82rem; }}
  th {{ background: #16213e; color: #fff; padding: 7px 10px; text-align: right;
       font-weight: 600; font-size: 0.72rem; text-transform: uppercase;
       letter-spacing: 0.03em; position: sticky; top: 0; z-index: 2;
       border-right: 1px solid #2a3a5e; }}
  th.col-muni, th.col-fy {{ text-align: left; }}
  th.col-total {{ background: #0d2137; border-left: 2px solid #4a6fa5; }}
  td {{ padding: 5px 10px; border-bottom: 1px solid #eaeaea; text-align: right;
       font-variant-numeric: tabular-nums; vertical-align: middle; }}
  td.col-muni {{ text-align: left; font-weight: 600; position: sticky; left: 0;
                 background: inherit; z-index: 1; min-width: 130px; }}
  td.col-fy {{ text-align: left; white-space: nowrap; }}
  td.col-total {{ font-weight: 700; border-left: 2px solid #ccc; }}
  tr:nth-child(even) {{ background: #fcfcfc; }}
  tr:hover td {{ background: #f0f4ff !important; }}
  tr.muni-first td {{ border-top: 2px solid #bbb; }}
  .no-data {{ color: #d0d0d0; font-weight: normal; }}
  .tt {{ position: relative; cursor: help; }}
  .tt .tp {{ display: none; position: absolute; bottom: calc(100% + 6px); right: 0;
             background: #2a2a3e; color: #eee; padding: 8px 12px; border-radius: 5px;
             font-size: 0.78rem; white-space: pre-line; text-align: left;
             min-width: 240px; z-index: 20; box-shadow: 0 4px 12px rgba(0,0,0,0.3);
             line-height: 1.5; }}
  .tt .tp::after {{ content: ''; position: absolute; top: 100%; right: 20px;
                    border: 6px solid transparent; border-top-color: #2a2a3e; }}
  .tt:hover .tp {{ display: block; }}
  .tp a {{ color: #7cb3ff; text-decoration: none; }}
  .tp a:hover {{ text-decoration: underline; }}
  .sup {{ font-size: 0.6rem; color: #999; vertical-align: super; margin-left: 1px; }}
  .icon-ok {{ color: #2e7d32; font-weight: bold; margin-left: 2px; }}
  .icon-warn {{ color: #f9a825; font-weight: bold; margin-left: 2px; }}
  .footer {{ font-size: 0.75rem; color: #999; margin-top: 1.5rem; line-height: 1.6; }}
</style>
</head>
<body>
<h1>Revenue &amp; Expenditure Report — Virginia Municipalities</h1>
<p class="subtitle">Extracted from source PDFs &middot;
Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>

<div class="summary">
  <strong>{len(all_munis)}</strong> municipalities,
  <strong>{len(all_fys)}</strong> fiscal years,
  <strong>{len(all_readings):,}</strong> total readings.
  Each cell shows the <strong>largest</strong> reading value.
  <span class="icon-ok">&#10003;</span> = 80%+ readings agree &nbsp;
  <span class="icon-warn">&#9888;</span> = &lt;50% agree on largest.
  Hover for details.
</div>
"""

    # --- Revenue Table ---
    if rev_keys:
        html += '<h2>Revenue</h2>\n'
        html += _build_section_table(rev_keys, rev_pivot, rev_cols, "revenue")

    # --- Expenditure Table ---
    if exp_keys:
        html += '<h2>Expenditures</h2>\n'
        html += _build_section_table(exp_keys, exp_pivot, exp_cols, "expenditure")

    html += """
<div class="footer">
<p><strong>Methodology:</strong> Revenue and expenditure figures are extracted directly
from source PDFs using ontology-based alias matching. For each municipality / FY / category
combination, the <em>largest</em> reading value is displayed. Icons indicate reading
agreement level: &#10003; (80%+ agree), &#9888; (&lt;50% agree on largest).
Total is the arithmetic sum of displayed category values.</p>
</div>
</body>
</html>
"""

    with open(output_path, 'w') as f:
        f.write(html)

    print(f"HTML: {output_path}")


def _build_section_table(sorted_keys, pivot, columns, section_type):
    """Build one HTML table section (revenue or expenditure)."""
    html = '<div class="table-wrap">\n<table>\n<thead>\n<tr>\n'
    html += '  <th class="col-muni">Municipality</th>\n'
    html += '  <th class="col-fy">FY</th>\n'
    for col in columns:
        short = col
        # Shorten some long names for headers
        if len(short) > 18:
            short = short[:16] + '..'
        html += f'  <th>{html_escape(short)}</th>\n'
    html += '  <th class="col-total">Total</th>\n'
    html += '</tr>\n</thead>\n<tbody>\n'

    prev_muni = ''
    for muni, fy in sorted_keys:
        row_data = pivot[(muni, fy)]
        display_name = muni.replace('-', ' ').title()

        is_first = muni != prev_muni
        row_class = ' class="muni-first"' if is_first else ''
        muni_cell = html_escape(display_name) if is_first else ''
        prev_muni = muni

        fy_display = f'FY {fy}' if fy else '?'

        html += f'<tr{row_class}>\n'
        html += f'  <td class="col-muni">{muni_cell}</td>\n'
        html += f'  <td class="col-fy">{fy_display}</td>\n'

        row_total = 0
        for col in columns:
            if col in row_data:
                c = row_data[col]
                row_total += c['amount']
                display = fmt_compact(c['amount'])

                # Icon
                icon_html = ''
                if c['icon']:
                    icon_html = f'<span class="{c["icon_class"]}">{c["icon"]}</span>'

                # Tooltip
                tip_lines = [fmt_full(c['amount'])]
                ratio_pct = int(c['agreement_ratio'] * 100)
                tip_lines.append(
                    f"{c['count']} of {c['total_readings']} readings = largest "
                    f"({ratio_pct}% agreement)")
                for pref in c['pages'][:3]:
                    url, _, frag = pref.partition('#')
                    pg = frag.replace('page=', 'p.')
                    display_fname = url.rsplit('/', 1)[-1]
                    display_fname = unquote(display_fname)
                    tip_lines.append(f'<a href="{pref}">{display_fname} {pg}</a>')
                for alt in c['alternates'][:3]:
                    alt_pages = []
                    for pr in alt['pages'][:2]:
                        _, _, frag = pr.partition('#')
                        alt_pages.append(frag.replace('page=', 'p.'))
                    tip_lines.append(
                        f"Alt: {fmt_full(alt['amount'])} "
                        f"({alt['count']}x, {', '.join(alt_pages)})")
                tip_html = '\n'.join(tip_lines)

                # Superscript
                sup = ''
                if c['total_readings'] > 1:
                    sup = f'<span class="sup">{c["total_readings"]}</span>'

                html += (f'  <td class="tt">'
                         f'{display}{icon_html}{sup}'
                         f'<span class="tp">{tip_html}</span></td>\n')
            else:
                html += '  <td class="no-data">&mdash;</td>\n'

        # Total column
        if row_total > 0:
            html += (f'  <td class="col-total tt">{fmt_compact(row_total)}'
                     f'<span class="tp">{fmt_full(row_total)}</span></td>\n')
        else:
            html += '  <td class="col-total no-data">&mdash;</td>\n'

        html += '</tr>\n'

    html += '</tbody>\n</table>\n</div>\n\n'
    return html


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args():
    p = argparse.ArgumentParser(
        description='Extract revenue & expenditure tables from municipal PDFs. '
                    'Identifies schedule pages by title pattern matching, gates on '
                    'Real Estate Tax presence, extracts values using budget ontology.')
    p.add_argument('--municipality', default=None,
                   help='Comma-separated list of municipalities to include (default: all)')
    p.add_argument('--output-pdf', default=str(ROOT / 'revenue-tables-extracted.pdf'),
                   help='Output PDF path (default: revenue-tables-extracted.pdf)')
    p.add_argument('--output-html', default=str(ROOT / 'revenue-report.html'),
                   help='Output HTML path (default: revenue-report.html)')
    p.add_argument('--input-dir', default=str(ROOT / 'municipality-cache'),
                   help='Base directory with municipality subdirectories (default: municipality-cache/)')
    p.add_argument('--ontology', default=str(ROOT / 'budget-ontology.json'),
                   help='Path to budget-ontology.json (default: budget-ontology.json)')
    p.add_argument('--verbose', '-v', action='store_true',
                   help='Show match/skip decisions for each page')
    return p.parse_args()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    args = parse_args()

    # Load ontology
    if not os.path.isfile(args.ontology):
        print(f"ERROR: Ontology file not found: {args.ontology}")
        sys.exit(1)

    print(f"Loading ontology: {args.ontology}")
    ontology = load_ontology(args.ontology)
    alias_map = build_alias_map(ontology)
    alias_keys = sorted_aliases(alias_map)
    print(f"  {len(alias_map)} aliases mapped to "
          f"{len(set(v[0] for v in alias_map.values()))} canonical categories")

    # Discover PDFs
    muni_filter = None
    if args.municipality:
        muni_filter = set(m.strip().lower() for m in args.municipality.split(','))

    muni_pdfs = discover_pdfs(args.input_dir, muni_filter)
    total_pdfs = sum(len(v) for v in muni_pdfs.values())
    print(f"\nFound {total_pdfs} PDFs across {len(muni_pdfs)} municipalities")

    if not muni_pdfs:
        print("No PDFs found. Nothing to do.")
        sys.exit(0)

    # Scan and extract
    print(f"\nScanning for revenue/expenditure tables ...")
    all_readings, total_matched, total_scanned = build_filtered_pdf(
        muni_pdfs, args.output_pdf, alias_keys, alias_map, verbose=args.verbose)

    print(f"\nScanned {total_scanned} PDFs, matched {total_matched} pages, "
          f"extracted {len(all_readings)} readings")

    if not all_readings:
        print("No readings extracted. No HTML report generated.")
        sys.exit(0)

    # Summarize by category type
    rev_count = sum(1 for r in all_readings if r.category_type == "revenue")
    exp_count = sum(1 for r in all_readings if r.category_type == "expenditure")
    print(f"  Revenue readings: {rev_count}")
    print(f"  Expenditure readings: {exp_count}")

    # Generate HTML report
    generate_html_report(all_readings, args.output_html)

    print("\nDone.")


if __name__ == '__main__':
    main()
