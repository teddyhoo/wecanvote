#!/usr/bin/env python3
"""
ACFR Comparison Table — Virginia Municipalities
Extracts standardized financial data from ACFR/CAFR tables only,
producing a cross-municipality comparison HTML table.

Columns: Total Revenue, Real Estate Tax Revenue, Other Tax Revenue,
         Total Expenditures, Highest Expenditure Category, 2nd Highest.

Usage:
    python3 acfr-comparison.py \
        --input-dir budget-table-extracts/ \
        --output-dir budget-table-extracts/budget-trend-analysis/
"""

import argparse
import json
import os
import re
import glob
from collections import defaultdict
from datetime import datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
ACFR_RE = re.compile(
    r'(acfr|cafr|annual.comprehensive|financial.report|comprehensive.annual)',
    re.IGNORECASE)

POPULATIONS = {
    "accomack": 33_413, "albemarle": 112_395, "alexandria": 159_467,
    "amelia": 13_145, "arlington": 238_643, "bland": 6_064,
    "buchanan": 20_645, "buckingham": 16_824, "charlotte": 11_529,
    "covington": 5_538, "fairfax": 1_150_309, "fairfax-city": 24_019,
    "falls-church": 14_658, "henrico": 334_389, "king-and-queen": 7_025,
    "lancaster": 10_603, "loudoun": 420_959, "prince-edward": 22_802,
    "prince-william": 482_204, "pulaski": 33_400, "richmond": 226_610,
    "richmond-county": 8_923, "southampton": 17_631, "stafford": 156_927,
    "suffolk": 92_108, "tazewell": 40_595, "winchester": 28_078,
}

# Expenditure category aliases → canonical name
EXPENSE_CATEGORIES = {
    "general government": "General Government",
    "legislative": "General Government",
    "administration": "General Government",
    "finance": "General Government",
    "public safety": "Public Safety",
    "public safety and judiciary": "Public Safety",
    "police": "Public Safety",
    "fire": "Public Safety",
    "judicial administration": "Judicial Administration",
    "judicial": "Judicial Administration",
    "education": "Education",
    "public schools": "Education",
    "school board": "Education",
    "instruction": "Education",
    "public works": "Public Works",
    "environmental services": "Public Works",
    "highway": "Highways & Streets",
    "highways": "Highways & Streets",
    "highway, street": "Highways & Streets",
    "highways, streets": "Highways & Streets",
    "highway, street, sanitation": "Highways & Streets",
    "highways, streets, sanitation": "Highways & Streets",
    "streets": "Highways & Streets",
    "sanitation": "Highways & Streets",
    "health and welfare": "Health & Welfare",
    "health & welfare": "Health & Welfare",
    "human services": "Health & Welfare",
    "social services": "Health & Welfare",
    "welfare": "Health & Welfare",
    "culture and recreation": "Parks & Recreation",
    "parks": "Parks & Recreation",
    "parks and recreation": "Parks & Recreation",
    "parks, recreation": "Parks & Recreation",
    "recreation": "Parks & Recreation",
    "library": "Libraries",
    "libraries": "Libraries",
    "community development": "Community Development",
    "economic development": "Community Development",
    "transportation": "Transportation",
    "transit": "Transit",
    "nondepartmental": "Non-Departmental",
    "non-departmental": "Non-Departmental",
    "debt service": "Debt Service",
    "interest on long-term debt": "Debt Service",
    "interest and fiscal charges": "Debt Service",
    "capital outlay": "Capital Outlay",
    "capital projects": "Capital Outlay",
}


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------
def parse_dollar(text):
    """Parse a dollar value. Returns float or None."""
    if not text:
        return None
    text = str(text).strip()
    if not text or text in ("-", "—", "–", "N/A", "n/a", "--", ""):
        return None

    is_negative = text.startswith("(") or text.startswith("-(") or text.startswith("-$")
    cleaned = text.replace("$", "").replace(",", "").replace(" ", "")
    cleaned = cleaned.strip("()")
    cleaned = cleaned.lstrip("-")

    if not any(c.isdigit() for c in cleaned):
        return None
    try:
        val = float(cleaned)
    except ValueError:
        return None
    if is_negative:
        val = -val
    return val


def detect_scale(table):
    """Detect if amounts are in millions or thousands."""
    for field in ('page_text', 'prev_page_text'):
        text = str(table.get(field, '')).lower()
        if any(p in text for p in ['in millions', '(in millions', 'millions)']):
            return 1_000_000
        if any(p in text for p in ['in thousands', '(in thousands', 'thousands)',
                                    '(000s)', 'in 000']):
            return 1_000
    # Also check raw headers and first few rows
    for row in table.get('raw_headers', []):
        lower = str(row).lower() if row else ''
        if 'million' in lower:
            return 1_000_000
        if 'thousand' in lower or '000' in lower:
            return 1_000
    for row in table.get('raw_rows', [])[:5]:
        text = ' '.join(str(c) for c in row).lower() if row else ''
        if 'in millions' in text or '(in millions' in text:
            return 1_000_000
        if 'in thousands' in text or '000s' in text:
            return 1_000
    return 1


def extract_first_number(cell_text):
    """Extract the first valid number from a cell that may have concatenated values.
    E.g., '529.3 542.2' → 529.3, or '$811,117,306' → 811117306.
    """
    if not cell_text:
        return None
    text = str(cell_text).strip()
    if not text or text in ("-", "—", "–", "N/A", "--"):
        return None

    is_negative = text.startswith("(") or text.startswith("-$") or text.startswith("-")

    # Try parse_dollar first (handles $1,234,567 format)
    val = parse_dollar(text)
    if val is not None:
        return val

    # For concatenated values like "529.3 542.2", split and take first
    cleaned = text.replace("$", "").replace(",", "")
    parts = cleaned.split()
    for part in parts:
        part = part.strip("()")
        try:
            v = float(part)
            return -v if is_negative else v
        except ValueError:
            continue
    return None


def guess_acfr_year(source_file):
    """Try to extract the fiscal year from the ACFR filename."""
    bn = os.path.basename(source_file).lower()
    # FY2024, FY24, fy-2024, fy_2024
    m = re.search(r'fy[_\-\s]?(\d{4})', bn)
    if m:
        return int(m.group(1))
    m = re.search(r'fy[_\-\s]?(\d{2})(?:\D|$)', bn)
    if m:
        yr = int(m.group(1))
        return 2000 + yr if yr < 50 else 1900 + yr
    # Bare year: 2024, 2023
    m = re.search(r'(20[1-3]\d)', bn)
    if m:
        return int(m.group(1))
    return 0


# ---------------------------------------------------------------------------
# ACFR table finders
# ---------------------------------------------------------------------------
def find_revenue_expenditure_tables(tables):
    """Find the best ACFR tables for revenue and expenditure data.

    Priority:
    1. Governmental Funds Statement of Revenues, Expenditures (exact $)
    2. Statement of Activities (govt-wide, may be in millions)
    3. MD&A Summary tables
    """
    candidates = []

    for i, t in enumerate(tables):
        sf = t.get('source_file', '')
        if not ACFR_RE.search(os.path.basename(sf)):
            continue
        if t.get('confidence', 0) < 50:
            continue

        rows = t.get('raw_rows', [])
        if len(rows) < 5:
            continue

        label = str(t.get('label', '')).lower()
        all_text = ' '.join(str(r[0]).lower() for r in rows if r)

        # Score the table
        score = 0
        has_revenue = False
        has_expenses = False
        has_re_tax = False

        # Check for revenue rows
        if any(kw in all_text for kw in ['total revenue', 'total revenues']):
            has_revenue = True
            score += 10
        if any(kw in all_text for kw in ['property tax', 'real estate']):
            has_re_tax = True
            score += 5

        # Check for expense category rows
        expense_count = 0
        for row in rows:
            if not row:
                continue
            r0 = str(row[0]).lower().strip()
            for kw in EXPENSE_CATEGORIES:
                if kw in r0:
                    expense_count += 1
                    break
        if expense_count >= 3:
            has_expenses = True
            score += 10 + expense_count

        # Prefer Governmental Funds statements (exact $)
        if 'governmental fund' in label or 'governmental fund' in all_text:
            score += 20
        # Statement of Revenues, Expenditures
        if 'statement of revenues' in label or 'revenues, expenditures' in label:
            score += 15
        if 'statement of activities' in label or 'schedule of activities' in label:
            score += 10

        # Prefer recent ACFR
        fy = guess_acfr_year(sf)
        score += fy  # newer = higher

        if has_revenue or has_expenses:
            candidates.append((score, fy, i, t))

    if not candidates:
        return None, 0

    candidates.sort(key=lambda x: -x[0])
    best_score, best_fy, best_idx, best_table = candidates[0]
    return best_table, best_fy


def find_tax_detail_table(tables, target_fy):
    """Find ACFR table with tax revenue breakdown (Real Estate vs Other).

    Falls back to the revenue rows in the main table if not found separately.
    """
    candidates = []
    for i, t in enumerate(tables):
        sf = t.get('source_file', '')
        if not ACFR_RE.search(os.path.basename(sf)):
            continue
        if t.get('confidence', 0) < 50:
            continue

        label = str(t.get('label', '')).lower()
        rows = t.get('raw_rows', [])
        all_text = ' '.join(str(r[0]).lower() for r in rows if r)

        # Look for tax revenue by source tables
        if 'tax revenue' in label or 'tax revenues by source' in label:
            has_re = any('real estate' in str(r[0]).lower() for r in rows if r)
            if has_re:
                fy = guess_acfr_year(sf)
                dist = abs(fy - target_fy) if target_fy else 999
                candidates.append((dist, fy, t))

        # Also check for general property tax detail in revenue sections
        if any(kw in all_text for kw in ['real estate property tax',
                                          'real estate tax']):
            fy = guess_acfr_year(sf)
            dist = abs(fy - target_fy) if target_fy else 999
            candidates.append((dist, fy, t))

    if not candidates:
        return None
    candidates.sort(key=lambda x: (x[0], -x[1]))
    return candidates[0][2]


# ---------------------------------------------------------------------------
# Data extraction
# ---------------------------------------------------------------------------
def _get_row_value(row):
    """Extract the first valid numeric value from an ACFR row.

    Handles multiple formats:
    - Separate columns: row[0]="General Government", row[1]="$109,455,944"
    - Concatenated in col0: "General Government $ 109,455,944"
    - Concatenated in col1: "529.3 542.2" (take first)
    - Merged col0+col1: "Education $" + "232.7 220.6"
    """
    # Try data columns first (col 1..4)
    for ci in range(1, min(len(row), 5)):
        val = extract_first_number(str(row[ci]))
        if val is not None and abs(val) > 0:
            return val

    # Try extracting dollar value from row[0] — handles
    # "General Government $ 109,455,944" or "Education $ 232.7"
    r0 = str(row[0])
    m = re.search(r'\$\s*([\d,]+(?:\.\d+)?)', r0)
    if m:
        val = parse_dollar(m.group(1))
        if val is not None:
            return val

    # Try last number-like tokens in row[0]
    tokens = r0.replace('$', '').replace(',', '').split()
    for token in reversed(tokens):
        clean = token.strip('()')
        try:
            v = float(clean)
            if v > 0:
                return v
        except ValueError:
            continue

    return None


def extract_acfr_data(table, municipality):
    """Extract revenue, tax, and expenditure data from an ACFR table."""
    rows = table.get('raw_rows', [])
    scale = detect_scale(table)
    src_file = table.get('source_file', '')  # full path for linking
    src_page = table.get('page', 0)
    result = {
        'total_revenue': None,
        'property_tax': None,
        'real_estate_tax': None,
        'other_tax': None,
        'total_expenditures': None,
        'expense_categories': {},
        'scale': scale,
        'source': src_file,
        'page': src_page,
        # Per-field source tracking: (filename, page)
        'sources': {
            'total_revenue': None,
            'real_estate_tax': None,
            'other_tax': None,
            'total_expenditures': None,
            'top_expense_1': None,
            'top_expense_2': None,
        },
    }

    for row in rows:
        if not row:
            continue
        r0 = str(row[0]).strip()
        lower = r0.lower()

        # Skip rows with no alphabetic content
        if not any(c.isalpha() for c in lower):
            continue

        val = _get_row_value(row)
        if val is None:
            continue

        amount = val * scale

        # Minimum threshold to skip percentages/rates
        if amount < 100 and scale == 1:
            continue

        src_info = (src_file, src_page)

        # --- Revenue rows ---
        if any(kw in lower for kw in ['total revenue', 'total revenues',
                                       'total resources']):
            if result['total_revenue'] is None or amount > result['total_revenue']:
                result['total_revenue'] = amount
                result['sources']['total_revenue'] = src_info

        # Property taxes (combined)
        if ('property tax' in lower and 'personal' not in lower
                and 'other' not in lower and 'total' not in lower
                and 'delinquent' not in lower):
            if 'real estate' in lower or 'real property' in lower:
                if result['real_estate_tax'] is None or amount > result['real_estate_tax']:
                    result['real_estate_tax'] = amount
                    result['sources']['real_estate_tax'] = src_info
            else:
                if result['property_tax'] is None or amount > result['property_tax']:
                    result['property_tax'] = amount

        # Real estate as bare line: "Real Estate $442,158,105"
        if (lower.startswith('real estate') and 'personal' not in lower
                and 'delinquent' not in lower and 'levies' not in lower
                and 'collection' not in lower):
            if result['real_estate_tax'] is None or amount > result['real_estate_tax']:
                result['real_estate_tax'] = amount
                result['sources']['real_estate_tax'] = src_info

        # "General property taxes" line
        if 'general property tax' in lower:
            if result['property_tax'] is None or amount > result['property_tax']:
                result['property_tax'] = amount

        if 'other tax' in lower or 'other local tax' in lower:
            if result['other_tax'] is None or amount > result['other_tax']:
                result['other_tax'] = amount
                result['sources']['other_tax'] = src_info

        # --- Expenditure rows ---
        if any(kw in lower for kw in ['total expenditure', 'total expenses']):
            if 'fund' not in lower and 'balance' not in lower:
                if result['total_expenditures'] is None or amount > result['total_expenditures']:
                    result['total_expenditures'] = amount
                    result['sources']['total_expenditures'] = src_info

        # "Total Expenses $1,066.6" (Statement of Activities)
        if 'total expense' in lower and 'governmental' not in lower:
            if result['total_expenditures'] is None or amount > result['total_expenditures']:
                result['total_expenditures'] = amount
                result['sources']['total_expenditures'] = src_info

        # Individual expense categories
        for kw, canonical in EXPENSE_CATEGORIES.items():
            if kw in lower and amount > 0:
                if 'total' in lower and kw != 'total':
                    continue
                current = result['expense_categories'].get(canonical, 0)
                if amount > current:
                    result['expense_categories'][canonical] = amount
                    result['sources']['_cat_' + canonical] = src_info
                break

    # Compute other_tax = property_tax - real_estate_tax
    if result['other_tax'] is None and result['property_tax'] and result['real_estate_tax']:
        result['other_tax'] = result['property_tax'] - result['real_estate_tax']

    return result


def extract_tax_detail(table, target_fy):
    """Extract real estate tax and other tax from a tax-detail table."""
    rows = table.get('raw_rows', [])
    scale = detect_scale(table)
    result = {'real_estate_tax': None, 'other_taxes_total': 0, 'total_tax': None}

    # Find column for target fiscal year
    # These tables often have years as column headers in a data row
    target_col = None
    for row in rows[:8]:
        if not row:
            continue
        for ci, cell in enumerate(row):
            cs = str(cell).strip()
            if str(target_fy) in cs:
                target_col = ci
                break
        if target_col is not None:
            break

    for row in rows:
        if not row:
            continue
        r0 = str(row[0]).lower().strip()

        if target_col and target_col < len(row):
            val = extract_first_number(row[target_col])
        else:
            # Fallback: first valid number
            val = None
            for ci in range(1, min(len(row), 4)):
                val = extract_first_number(row[ci])
                if val is not None and val != 0:
                    break

        if val is None:
            continue
        amount = val * scale

        if 'real estate' in r0 and amount > 1_000_000:
            if result['real_estate_tax'] is None or amount > result['real_estate_tax']:
                result['real_estate_tax'] = amount
        elif 'total' in r0 and ('tax' in r0 or 'revenue' in r0):
            result['total_tax'] = amount

    if result['total_tax'] and result['real_estate_tax']:
        result['other_taxes_total'] = result['total_tax'] - result['real_estate_tax']

    return result


# ---------------------------------------------------------------------------
# Process municipality
# ---------------------------------------------------------------------------
def process_municipality(municipality, tables):
    """Extract ACFR comparison data for one municipality.

    Tries multiple ACFR tables to fill in gaps — the best single table
    may not have all fields (revenue, taxes, expenditures).
    """
    main_table, fy = find_revenue_expenditure_tables(tables)
    if not main_table:
        return None

    data = extract_acfr_data(main_table, municipality)
    data['fiscal_year'] = fy
    data['municipality'] = municipality
    data['population'] = POPULATIONS.get(municipality, 0)
    pop = data['population']

    # Ensure sources dict exists
    if 'sources' not in data:
        data['sources'] = {}

    # Plausibility check: if total_revenue is implausibly small, clear it
    # so the gap-fill logic can find a better value
    if pop and data['total_revenue'] and data['total_revenue'] < pop * 200:
        data['total_revenue'] = None
        data['sources']['total_revenue'] = None
    if pop and data['total_expenditures'] and data['total_expenditures'] < pop * 200:
        data['total_expenditures'] = None
        data['sources']['total_expenditures'] = None
    # RE tax should be at least pop*50 (or $1M) for any municipality with ACFR
    re_floor = max(pop * 50, 1_000_000) if pop else 1_000_000
    if data['real_estate_tax'] and data['real_estate_tax'] < re_floor:
        data['real_estate_tax'] = None
        data['sources']['real_estate_tax'] = None

    # If main table is missing key fields, scan other ACFR tables to fill gaps
    need_revenue = data['total_revenue'] is None
    need_expenses = data['total_expenditures'] is None
    need_re_tax = data['real_estate_tax'] is None

    if need_revenue or need_expenses or need_re_tax:
        for t in tables:
            sf = t.get('source_file', '')
            if not ACFR_RE.search(os.path.basename(sf)):
                continue
            if t.get('confidence', 0) < 50:
                continue
            if t is main_table:
                continue

            tfy = guess_acfr_year(sf)
            if fy and tfy and abs(tfy - fy) > 2:
                continue  # Only look at tables from similar years

            supp = extract_acfr_data(t, municipality)

            rev_floor = pop * 200 if pop else 1_000_000
            exp_floor = pop * 200 if pop else 1_000_000
            supp_sources = supp.get('sources', {})
            if need_revenue and supp['total_revenue'] and supp['total_revenue'] >= rev_floor:
                if data['total_revenue'] is None or supp['total_revenue'] > data['total_revenue']:
                    data['total_revenue'] = supp['total_revenue']
                    data['sources']['total_revenue'] = supp_sources.get('total_revenue')
                    need_revenue = False
            if need_expenses and supp['total_expenditures'] and supp['total_expenditures'] >= exp_floor:
                if data['total_expenditures'] is None or supp['total_expenditures'] > data['total_expenditures']:
                    data['total_expenditures'] = supp['total_expenditures']
                    data['sources']['total_expenditures'] = supp_sources.get('total_expenditures')
                    need_expenses = False
            if need_re_tax and supp['real_estate_tax'] and supp['real_estate_tax'] >= re_floor:
                if data['real_estate_tax'] is None or supp['real_estate_tax'] > data['real_estate_tax']:
                    data['real_estate_tax'] = supp['real_estate_tax']
                    data['sources']['real_estate_tax'] = supp_sources.get('real_estate_tax')
                    need_re_tax = False

            # Merge expense categories if main table has gaps
            for cat, amt in supp['expense_categories'].items():
                if cat not in data['expense_categories'] or amt > data['expense_categories'][cat]:
                    data['expense_categories'][cat] = amt
                    data['sources']['_cat_' + cat] = supp_sources.get('_cat_' + cat)

            if not need_revenue and not need_expenses and not need_re_tax:
                break

    # Try dedicated tax-detail table for real estate breakdown
    if data['real_estate_tax'] is None:
        tax_table = find_tax_detail_table(tables, fy)
        if tax_table:
            tax_data = extract_tax_detail(tax_table, fy)
            tax_src = (os.path.basename(tax_table.get('source_file', '')),
                       tax_table.get('page', 0))
            if tax_data['real_estate_tax']:
                data['real_estate_tax'] = tax_data['real_estate_tax']
                data['sources']['real_estate_tax'] = tax_src
            if tax_data['other_taxes_total'] and not data['other_tax']:
                data['other_tax'] = tax_data['other_taxes_total']
                data['sources']['other_tax'] = tax_src

    # Compute other_tax = property_tax - real_estate_tax
    if data['other_tax'] is None and data['property_tax'] and data['real_estate_tax']:
        data['other_tax'] = data['property_tax'] - data['real_estate_tax']
        # other_tax is derived, use same source as real_estate_tax or property_tax
        data['sources']['other_tax'] = (data['sources'].get('real_estate_tax')
                                         or data['sources'].get('total_revenue'))

    # Top 2 expense categories
    cats = sorted(data['expense_categories'].items(), key=lambda x: -x[1])
    data['top_expense_1'] = cats[0] if len(cats) > 0 else None
    data['top_expense_2'] = cats[1] if len(cats) > 1 else None
    if data['top_expense_1']:
        data['sources']['top_expense_1'] = data['sources'].get('_cat_' + data['top_expense_1'][0])
    if data['top_expense_2']:
        data['sources']['top_expense_2'] = data['sources'].get('_cat_' + data['top_expense_2'][0])

    return data


# ---------------------------------------------------------------------------
# HTML output
# ---------------------------------------------------------------------------
def fmt_dollar(val):
    if val is None:
        return "—"
    if abs(val) >= 1_000_000_000:
        return "$%.2fB" % (val / 1e9)
    if abs(val) >= 1_000_000:
        return "$%.1fM" % (val / 1e6)
    if abs(val) >= 1_000:
        return "$%dK" % (val / 1e3)
    return "$%d" % val


def fmt_source(src_tuple, municipality):
    """Format a (filepath, page) source tuple as a clickable HTML link.

    Returns HTML like: <br><a class='src' href='file:///path/to.pdf#page=12'>to.pdf p.12</a>
    """
    if not src_tuple:
        return ""
    filepath, page = src_tuple
    if not filepath:
        return ""
    basename = os.path.basename(filepath)
    # Truncate display name for long filenames
    display = basename[:30] + "…" if len(basename) > 30 else basename
    page_s = " p.%d" % page if page else ""
    # Build file:// URL with page fragment for PDF viewers
    from urllib.parse import quote
    file_url = "file://" + quote(filepath, safe="/:")
    if page:
        file_url += "#page=%d" % page
    return "<br><a class='src' href='%s' title='%s'>%s%s</a>" % (
        file_url, escape(basename), escape(display), page_s)


def generate_html(all_data, output_path):
    """Generate the ACFR comparison HTML table."""
    h = escape
    lines = []
    w = lines.append

    w("<!DOCTYPE html>")
    w("<html lang='en'><head><meta charset='utf-8'>")
    w("<title>ACFR Financial Comparison — Virginia Municipalities</title>")
    w("<style>")
    w("""
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
       margin: 2rem; background: #f8fafc; color: #1e293b; }
h1 { font-size: 1.5rem; margin-bottom: 0.5rem; }
.subtitle { color: #64748b; font-size: 0.85rem; margin-bottom: 1.5rem; }
table { border-collapse: collapse; width: 100%; background: white;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1); border-radius: 8px;
        overflow: hidden; font-size: 0.85rem; }
thead { background: #1e293b; color: white; }
th { padding: 10px 12px; text-align: left; font-weight: 600;
     white-space: nowrap; cursor: pointer; user-select: none; }
th:hover { background: #334155; }
th.num, td.num { text-align: right; }
td { padding: 8px 12px; border-bottom: 1px solid #e2e8f0; }
tr:hover td { background: #f1f5f9; }
tr:last-child td { border-bottom: none; }
.cat-name { font-weight: 500; }
.cat-amount { color: #64748b; font-size: 0.8rem; }
.per-capita { color: #94a3b8; font-size: 0.75rem; }
.fy-badge { display: inline-block; background: #e2e8f0; color: #475569;
            padding: 2px 6px; border-radius: 3px; font-size: 0.7rem;
            font-weight: 600; margin-left: 4px; }
.note { font-size: 0.75rem; color: #94a3b8; margin-top: 1rem; }
.scale-note { color: #f59e0b; font-size: 0.7rem; }
a.src { color: #94a3b8; font-size: 0.65rem; display: inline-block;
        max-width: 180px; overflow: hidden; text-overflow: ellipsis;
        white-space: nowrap; vertical-align: top; text-decoration: none; }
a.src:hover { color: #3b82f6; text-decoration: underline; }
""")
    w("</style></head><body>")
    w("<h1>ACFR Financial Comparison</h1>")
    w("<div class='subtitle'>Source: Annual Comprehensive Financial Reports (ACFR/CAFR) — Virginia Municipalities<br>")
    w("Generated: %s</div>" % datetime.now().strftime("%Y-%m-%d %H:%M"))

    w("<table id='comparison'>")
    w("<thead><tr>")
    w("<th onclick='sortTable(0)'>Municipality</th>")
    w("<th onclick='sortTable(1)'>Pop.</th>")
    w("<th onclick='sortTable(2)' class='num'>Total Revenue</th>")
    w("<th onclick='sortTable(3)' class='num'>Real Estate Tax</th>")
    w("<th onclick='sortTable(4)' class='num'>Other Tax Revenue</th>")
    w("<th onclick='sortTable(5)' class='num'>Total Expenditures</th>")
    w("<th onclick='sortTable(6)'>Highest Expenditure</th>")
    w("<th onclick='sortTable(7)'>2nd Highest</th>")
    w("</tr></thead>")
    w("<tbody>")

    for d in sorted(all_data, key=lambda x: -(x.get('population') or 0)):
        muni = d['municipality'].replace('-', ' ').title()
        pop = d.get('population', 0)
        fy = d.get('fiscal_year', 0)
        fy_badge = "<span class='fy-badge'>FY%d</span>" % fy if fy else ""
        sources = d.get('sources', {})
        muni_key = d['municipality']

        rev_s = fmt_dollar(d.get('total_revenue'))
        re_tax_s = fmt_dollar(d.get('real_estate_tax'))
        other_tax_s = fmt_dollar(d.get('other_tax'))
        exp_s = fmt_dollar(d.get('total_expenditures'))

        # Per-field source annotations
        rev_src = fmt_source(sources.get('total_revenue'), muni_key)
        re_tax_src = fmt_source(sources.get('real_estate_tax'), muni_key)
        other_tax_src = fmt_source(sources.get('other_tax'), muni_key)
        exp_src = fmt_source(sources.get('total_expenditures'), muni_key)
        top1_src = fmt_source(sources.get('top_expense_1'), muni_key)
        top2_src = fmt_source(sources.get('top_expense_2'), muni_key)

        # Per capita
        rev_pc = ""
        exp_pc = ""
        if pop and d.get('total_revenue'):
            rev_pc = "<br><span class='per-capita'>$%d/cap</span>" % (d['total_revenue'] / pop)
        if pop and d.get('total_expenditures'):
            exp_pc = "<br><span class='per-capita'>$%d/cap</span>" % (d['total_expenditures'] / pop)

        # Top categories
        top1 = ""
        if d.get('top_expense_1'):
            name, amt = d['top_expense_1']
            top1 = "<span class='cat-name'>%s</span><br><span class='cat-amount'>%s</span>%s" % (
                h(name), fmt_dollar(amt), top1_src)
        top2 = ""
        if d.get('top_expense_2'):
            name, amt = d['top_expense_2']
            top2 = "<span class='cat-name'>%s</span><br><span class='cat-amount'>%s</span>%s" % (
                h(name), fmt_dollar(amt), top2_src)

        w("<tr>")
        w("<td>%s %s</td>" % (h(muni), fy_badge))
        w("<td>%s</td>" % "{:,}".format(pop) if pop else "<td>—</td>")
        w("<td class='num'>%s%s%s</td>" % (rev_s, rev_pc, rev_src))
        w("<td class='num'>%s%s</td>" % (re_tax_s, re_tax_src))
        w("<td class='num'>%s%s</td>" % (other_tax_s, other_tax_src))
        w("<td class='num'>%s%s%s</td>" % (exp_s, exp_pc, exp_src))
        w("<td>%s</td>" % top1)
        w("<td>%s</td>" % top2)
        w("</tr>")

    w("</tbody></table>")

    w("<p class='note'>Only municipalities with ACFR/CAFR data shown. ")
    w("Values from Government-Wide Statement of Activities or Governmental Fund statements. ")
    w("'Real Estate Tax' = real property tax revenue; 'Other Tax' = all other local taxes (personal property, sales, meals, etc.).</p>")

    # Sort script
    w("""<script>
function sortTable(col) {
  var table = document.getElementById('comparison');
  var tbody = table.tBodies[0];
  var rows = Array.from(tbody.rows);
  var asc = table.dataset.sortCol == col && table.dataset.sortDir == 'asc';
  rows.sort(function(a, b) {
    var av = a.cells[col].textContent.replace(/[^0-9.-]/g, '') || '0';
    var bv = b.cells[col].textContent.replace(/[^0-9.-]/g, '') || '0';
    var an = parseFloat(av), bn = parseFloat(bv);
    if (!isNaN(an) && !isNaN(bn)) return asc ? an - bn : bn - an;
    return asc ? av.localeCompare(bv) : bv.localeCompare(av);
  });
  rows.forEach(function(r) { tbody.appendChild(r); });
  table.dataset.sortCol = col;
  table.dataset.sortDir = asc ? 'desc' : 'asc';
}
</script>""")
    w("</body></html>")

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    return output_path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="ACFR comparison table for Virginia municipalities")
    parser.add_argument("--input-dir", default=str(ROOT / "budget-table-extracts"),
                        help="Directory with *-tables-normalized.json files")
    parser.add_argument("--output-dir",
                        default=str(ROOT / "budget-table-extracts" / "budget-trend-analysis"),
                        help="Output directory for HTML")
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    # Find all normalized JSON files (prefer normalized over raw)
    norm_files = glob.glob(os.path.join(args.input_dir, "*-tables-normalized.json"))
    raw_files = glob.glob(os.path.join(args.input_dir, "*-tables.json"))
    # Deduplicate: if normalized exists, skip raw
    norm_munis = set()
    files = []
    for f in sorted(norm_files):
        muni = os.path.basename(f).replace("-tables-normalized.json", "")
        norm_munis.add(muni)
        files.append(f)
    for f in sorted(raw_files):
        muni = os.path.basename(f).replace("-tables.json", "")
        if muni not in norm_munis:
            files.append(f)

    print("Scanning %d municipality files for ACFR data...\n" % len(files))

    all_data = []
    for fpath in files:
        basename = os.path.basename(fpath)
        municipality = basename.replace("-tables-normalized.json", "").replace("-tables.json", "")

        with open(fpath, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        tables = raw.get('tables', raw) if isinstance(raw, dict) else raw
        if not isinstance(tables, list):
            continue

        # Filter to ACFR tables
        acfr_tables = [t for t in tables
                       if ACFR_RE.search(os.path.basename(t.get('source_file', '')))]
        if not acfr_tables:
            print("  %-20s  no ACFR data" % municipality)
            continue

        result = process_municipality(municipality, acfr_tables)
        if result and (result.get('total_revenue') or result.get('total_expenditures')):
            all_data.append(result)
            exp_s = fmt_dollar(result.get('total_expenditures'))
            rev_s = fmt_dollar(result.get('total_revenue'))
            re_s = fmt_dollar(result.get('real_estate_tax'))
            top1 = result.get('top_expense_1', (None,))[0] or '—'
            print("  %-20s  FY%d  rev=%s  RE tax=%s  exp=%s  top=%s" % (
                municipality, result.get('fiscal_year', 0),
                rev_s, re_s, exp_s, top1))
        else:
            print("  %-20s  ACFR tables found but no extractable data" % municipality)

    if not all_data:
        print("\nNo ACFR data extracted from any municipality.")
        return

    output_path = os.path.join(args.output_dir, "acfr-comparison.html")
    generate_html(all_data, output_path)
    print("\n" + "=" * 60)
    print("ACFR Comparison: %d municipalities" % len(all_data))
    print("Output: %s" % output_path)


if __name__ == "__main__":
    main()
