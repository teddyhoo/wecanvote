#!/usr/bin/env python3.14
"""
Generate multi-category revenue comparison report from batch PDFs.

Extracts multiple local tax revenue categories from consolidated batch PDFs,
finds consensus values across multiple readings per category, and produces
an HTML table with per-category columns and totals.
"""

import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent.parent

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BATCH_DIR = str(ROOT)
BATCH_FILES = [f'acfr-revenue-schedules-batch{i}.pdf' for i in range(1, 7)]
OUTPUT_HTML = os.path.join(BATCH_DIR, 'revenue-comparison-report.html')

# ---------------------------------------------------------------------------
# Revenue categories
# ---------------------------------------------------------------------------

CATEGORIES = [
    {
        'id': 'real_estate',
        'name': 'Real Estate Tax',
        'short': 'Real Estate',
        'color': '#0d47a1',
        'bg': '#e3f2fd',
        'patterns': [
            re.compile(r'real\s+estate\s+(?:property\s+)?tax', re.I),
            re.compile(r'real\s+property\s+tax', re.I),
            re.compile(r'general\s+real\s+property\s+tax', re.I),
        ],
        'anti_context': [],
        'min_amount': 100_000,
    },
    {
        'id': 'personal_property',
        'name': 'Personal Property Tax',
        'short': 'Pers. Prop.',
        'color': '#1b5e20',
        'bg': '#e8f5e9',
        'patterns': [
            re.compile(r'personal\s+property\s+tax', re.I),
        ],
        'anti_context': [
            re.compile(r'real\s+and\s+personal', re.I),
        ],
        'min_amount': 50_000,
    },
    {
        'id': 'sales_tax',
        'name': 'Local Sales Tax',
        'short': 'Sales Tax',
        'color': '#e65100',
        'bg': '#fff3e0',
        'patterns': [
            re.compile(r'(?:local\s+)?sales\s+(?:and\s+use\s+)?tax', re.I),
        ],
        'anti_context': [],
        'min_amount': 10_000,
    },
    {
        'id': 'business_license',
        'name': 'Business License Tax',
        'short': 'BPOL',
        'color': '#4a148c',
        'bg': '#f3e5f5',
        'patterns': [
            re.compile(r'business\s+(?:license|professional)\s+tax', re.I),
            re.compile(r'bpol\b', re.I),
        ],
        'anti_context': [],
        'min_amount': 10_000,
    },
    {
        'id': 'meals_tax',
        'name': 'Meals Tax',
        'short': 'Meals',
        'color': '#bf360c',
        'bg': '#fbe9e7',
        'patterns': [
            re.compile(r'meals?\s+tax', re.I),
            re.compile(r'food\s+(?:and\s+)?beverage\s+tax', re.I),
        ],
        'anti_context': [],
        'min_amount': 10_000,
    },
    {
        'id': 'transient_occupancy',
        'name': 'Transient Occupancy Tax',
        'short': 'TOT',
        'color': '#006064',
        'bg': '#e0f7fa',
        'patterns': [
            re.compile(r'transient\s+occupancy\s+tax', re.I),
            re.compile(r'lodging\s+tax', re.I),
            re.compile(r'hotel(?:\s*/\s*motel)?\s+tax', re.I),
        ],
        'anti_context': [],
        'min_amount': 10_000,
    },
    {
        'id': 'utility_tax',
        'name': 'Consumer Utility Tax',
        'short': 'Utility',
        'color': '#33691e',
        'bg': '#f1f8e9',
        'patterns': [
            re.compile(r"consumer.?s?\s*['\u2019]?\s*utility\s+tax", re.I),
        ],
        'anti_context': [],
        'min_amount': 10_000,
    },
    {
        'id': 'motor_vehicle',
        'name': 'Motor Vehicle License',
        'short': 'MV Lic.',
        'color': '#3e2723',
        'bg': '#efebe9',
        'patterns': [
            re.compile(r'motor\s+vehicle\s+licens', re.I),
        ],
        'anti_context': [],
        'min_amount': 10_000,
    },
]

CAT_IDS = [c['id'] for c in CATEGORIES]
CAT_MAP = {c['id']: c for c in CATEGORIES}

# ---------------------------------------------------------------------------
# Regexes
# ---------------------------------------------------------------------------

NUMBER_RE = re.compile(r'(\d{1,3}(?:,\d{3})+)')
PAREN_NUMBER_RE = re.compile(r'\([\d,.\s$]+\)')

FY_PATTERNS = [
    re.compile(r'year\s+ended\s+\w+\s+\d+,?\s+(\d{4})', re.I),
    re.compile(r'FY\s*[-/]?\s*(\d{4})', re.I),
    re.compile(r'fiscal\s+year\s+\d{4}\s*[-–]\s*(\d{4})', re.I),
    re.compile(r'(\d{4})\s*[-–]\s*\d{4}\s+(?:budget|adopted|proposed)', re.I),
]

# ---------------------------------------------------------------------------
# TOC-based page mapping
# ---------------------------------------------------------------------------

def build_page_map(toc, total_pages):
    """Map each page (1-indexed) to (municipality, source_label, fiscal_year)."""
    l1 = []
    l2 = []

    for level, title, page in toc:
        if level == 1:
            l1.append((page, title))
        elif level == 2:
            fy = ''
            m = re.search(r'FY(\d{4})', title)
            if m:
                fy = m.group(1)
            l2.append((page, title, fy))

    page_map = {}
    for p in range(1, total_pages + 1):
        muni = ''
        for bp, m in reversed(l1):
            if bp <= p:
                muni = m
                break
        source, fy = '', ''
        for bp, s, f in reversed(l2):
            if bp <= p:
                source, fy = s, f
                break
        page_map[p] = (muni, source, fy)

    return page_map


# ---------------------------------------------------------------------------
# Revenue figure extraction
# ---------------------------------------------------------------------------

def extract_fy_from_text(text):
    """Try to extract fiscal year from page text."""
    for pat in FY_PATTERNS:
        m = pat.search(text)
        if m:
            return m.group(1)
    return ''


def extract_category_readings(text, category):
    """Extract dollar amounts for one revenue category from page text.

    Returns list of amounts (ints). Uses proximity-based matching:
    for each keyword match, finds qualifying numbers in a window after
    the match position.
    """
    cleaned = PAREN_NUMBER_RE.sub('', text)
    amounts = []
    seen = set()

    for pattern in category['patterns']:
        for m in pattern.finditer(cleaned):
            pos = m.start()

            # Skip subtotal lines — check if "total" precedes the keyword
            pre = cleaned[max(0, pos - 30):pos].lower()
            if 'total' in pre:
                continue

            # Check anti-context patterns in a window around the match
            context_start = max(0, pos - 50)
            context_end = min(len(cleaned), m.end() + 50)
            context = cleaned[context_start:context_end]
            skip = False
            for anti in category.get('anti_context', []):
                if anti.search(context):
                    skip = True
                    break
            if skip:
                continue

            # Search for numbers after the keyword (200 char window)
            win_end = min(len(cleaned), m.end() + 200)
            window = cleaned[m.start():win_end]

            candidates = []
            for nm in NUMBER_RE.finditer(window):
                val = int(nm.group(1).replace(',', ''))
                if val < category['min_amount'] or val > 50_000_000_000:
                    continue
                dist = nm.start()  # distance from start of keyword
                candidates.append((val, dist))

            # Sort by distance — nearest is most likely correct
            candidates.sort(key=lambda x: x[1])

            for val, dist in candidates:
                if val not in seen:
                    seen.add(val)
                    amounts.append(val)

    return amounts


def process_batch_pdf(filepath):
    """Process one batch PDF, return list of reading dicts for all categories."""
    basename = os.path.basename(filepath)
    if not os.path.isfile(filepath):
        print(f"  Skipping {basename}: not found")
        return []

    doc = pymupdf.Document(filepath)
    toc = doc.get_toc()
    total_pages = len(doc)
    page_map = build_page_map(toc, total_pages)

    readings = []
    for pg1 in range(1, total_pages + 1):
        muni, source_label, toc_fy = page_map.get(pg1, ('', '', ''))
        if not muni:
            continue

        text = doc[pg1 - 1].get_text()

        # Skip separator pages
        if 'Revenue Schedules' in text[:200] or 'Revenue Tables' in text[:200]:
            if 'source document' in text[:400]:
                continue

        page_fy = extract_fy_from_text(text)
        fy = page_fy or toc_fy

        for cat in CATEGORIES:
            cat_amounts = extract_category_readings(text, cat)
            for amount in cat_amounts:
                readings.append({
                    'municipality': muni,
                    'fy': fy,
                    'category': cat['id'],
                    'amount': amount,
                    'batch_file': basename,
                    'page': pg1,
                    'source': source_label,
                })

    doc.close()
    print(f"  {basename}: {len(readings)} readings from {total_pages} pages")
    return readings


# ---------------------------------------------------------------------------
# Consensus logic
# ---------------------------------------------------------------------------

def find_consensus(readings):
    """Find the consensus amount from a list of readings for one category.

    Returns dict with amount, count, total_readings, pages, alternates.
    """
    if not readings:
        return None

    counts = defaultdict(lambda: {'count': 0, 'pages': []})
    for r in readings:
        key = r['amount']
        counts[key]['count'] += 1
        counts[key]['pages'].append(f"{r['batch_file']}#page={r['page']}")

    ranked = sorted(counts.items(), key=lambda x: (-x[1]['count'], -x[0]))

    best_amount = ranked[0][0]
    best_info = ranked[0][1]

    alternates = []
    for amt, info in ranked[1:]:
        alternates.append({
            'amount': amt,
            'count': info['count'],
            'pages': info['pages'][:3],
        })

    return {
        'amount': best_amount,
        'count': best_info['count'],
        'total_readings': len(readings),
        'pages': best_info['pages'],
        'alternates': alternates,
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


def generate_html(grouped, output_path):
    """Generate multi-category HTML comparison report.

    grouped: dict mapping (municipality, fy, category_id) → list of readings
    """
    # Build pivot: (muni, fy) → {cat_id: consensus_dict}
    pivot = defaultdict(dict)
    for (muni, fy, cat_id), readings in grouped.items():
        consensus = find_consensus(readings)
        if consensus:
            pivot[(muni, fy)][cat_id] = consensus

    # Sort: municipality alpha, then FY descending
    sorted_keys = sorted(
        pivot.keys(),
        key=lambda k: (k[0].lower(), -(int(k[1]) if k[1] else 0))
    )

    # Stats
    munis = sorted(set(k[0] for k in sorted_keys))
    fys = sorted(set(k[1] for k in sorted_keys if k[1]))
    total_readings = sum(len(v) for v in grouped.values())

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Revenue Comparison — Virginia Municipalities</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
         margin: 1.5rem; color: #1a1a2e; background: #fafbfc; font-size: 14px; }}
  h1 {{ color: #16213e; margin-bottom: 0.3rem; font-size: 1.4rem; }}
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
  /* Tooltips */
  .tt {{ position: relative; cursor: help; }}
  .tt .tp {{ display: none; position: absolute; bottom: calc(100% + 6px); right: 0;
             background: #2a2a3e; color: #eee; padding: 8px 12px; border-radius: 5px;
             font-size: 0.78rem; white-space: pre-line; text-align: left;
             min-width: 220px; z-index: 20; box-shadow: 0 4px 12px rgba(0,0,0,0.3);
             line-height: 1.5; }}
  .tt .tp::after {{ content: ''; position: absolute; top: 100%; right: 20px;
                    border: 6px solid transparent; border-top-color: #2a2a3e; }}
  .tt:hover .tp {{ display: block; }}
  .tp a {{ color: #7cb3ff; text-decoration: none; }}
  .tp a:hover {{ text-decoration: underline; }}
  .sup {{ font-size: 0.6rem; color: #999; vertical-align: super; margin-left: 1px; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 0.8rem 1.5rem; margin-bottom: 1rem;
             font-size: 0.8rem; }}
  .legend-item {{ display: flex; align-items: center; gap: 4px; }}
  .legend-swatch {{ width: 10px; height: 10px; border-radius: 2px; display: inline-block; }}
  .footer {{ font-size: 0.75rem; color: #999; margin-top: 1.5rem; line-height: 1.6; }}
</style>
</head>
<body>
<h1>Local Tax Revenue Comparison — Virginia Municipalities</h1>
<p class="subtitle">Extracted from ACFR, CAFR, and budget documents &middot;
Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>

<div class="summary">
  <strong>{len(sorted_keys)}</strong> municipality-FY rows across
  <strong>{len(munis)}</strong> municipalities and
  <strong>{len(fys)}</strong> fiscal years
  ({total_readings:,} total readings).
  Each cell shows the consensus value (most frequent reading). Hover for details.
  <strong>Total</strong> = sum of extracted categories for that row.
</div>

<div class="legend">
"""
    for cat in CATEGORIES:
        html += (f'  <div class="legend-item">'
                 f'<span class="legend-swatch" style="background:{cat["color"]}"></span>'
                 f'{cat["name"]}</div>\n')

    html += '</div>\n\n<div class="table-wrap">\n<table>\n<thead>\n<tr>\n'
    html += '  <th class="col-muni">Municipality</th>\n'
    html += '  <th class="col-fy">FY</th>\n'
    for cat in CATEGORIES:
        html += f'  <th>{html_escape(cat["short"])}</th>\n'
    html += '  <th class="col-total">Total</th>\n'
    html += '</tr>\n</thead>\n<tbody>\n'

    prev_muni = ''
    for muni, fy in sorted_keys:
        row_data = pivot[(muni, fy)]

        is_first = muni != prev_muni
        row_class = ' class="muni-first"' if is_first else ''
        muni_cell = html_escape(muni) if is_first else ''
        prev_muni = muni

        fy_display = f'FY {fy}' if fy else '?'

        html += f'<tr{row_class}>\n'
        html += f'  <td class="col-muni">{muni_cell}</td>\n'
        html += f'  <td class="col-fy">{fy_display}</td>\n'

        row_total = 0
        for cat in CATEGORIES:
            cid = cat['id']
            if cid in row_data:
                c = row_data[cid]
                row_total += c['amount']
                display = fmt_compact(c['amount'])

                # Build tooltip content
                tip_lines = [fmt_full(c['amount'])]
                tip_lines.append(f"{c['count']} of {c['total_readings']} readings agree")
                # Source page links
                for pref in c['pages'][:3]:
                    fname, _, frag = pref.partition('#')
                    short_name = fname.replace('acfr-revenue-schedules-', '')
                    pg = frag.replace('page=', 'p.')
                    tip_lines.append(f'<a href="{pref}">{short_name} {pg}</a>')
                # Alternates
                for alt in c['alternates'][:3]:
                    alt_pages = []
                    for pr in alt['pages'][:2]:
                        _, _, frag = pr.partition('#')
                        alt_pages.append(frag.replace('page=', 'p.'))
                    tip_lines.append(
                        f"Alt: {fmt_full(alt['amount'])} "
                        f"({alt['count']}x, {', '.join(alt_pages)})")
                tip_html = '\n'.join(tip_lines)

                # Superscript reading count
                sup = ''
                if c['total_readings'] > 1:
                    sup = f'<span class="sup">{c["count"]}/{c["total_readings"]}</span>'

                html += (f'  <td class="tt">'
                         f'<span style="color:{cat["color"]}">{display}</span>{sup}'
                         f'<span class="tp">{tip_html}</span></td>\n')
            else:
                html += '  <td class="no-data">&mdash;</td>\n'

        # Total column
        if row_total > 0:
            html += f'  <td class="col-total tt">{fmt_compact(row_total)}<span class="tp">{fmt_full(row_total)}</span></td>\n'
        else:
            html += '  <td class="col-total no-data">&mdash;</td>\n'

        html += '</tr>\n'

    html += """</tbody>
</table>
</div>

<div class="footer">
<p><strong>Methodology:</strong> Revenue figures are extracted from consolidated
batch PDFs using keyword proximity matching. For each municipality / FY / category
combination, the most frequently occurring value across all source documents is
shown as the consensus. Hover over any cell for the full dollar amount, reading
agreement, source page links, and alternate values.</p>
<p><strong>Categories:</strong> Real Estate Tax matches "real property tax" and
"general real property tax" line items. Personal Property Tax excludes "real and
personal public service corporation" entries. Total is the arithmetic sum of all
extracted category consensus values &mdash; it may undercount if some categories
were not found in the source documents.</p>
</div>
</body>
</html>
"""

    with open(output_path, 'w') as f:
        f.write(html)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("Extracting multi-category revenue figures from batch PDFs ...\n")

    all_readings = []
    for bf in BATCH_FILES:
        path = os.path.join(BATCH_DIR, bf)
        all_readings.extend(process_batch_pdf(path))

    print(f"\nTotal readings: {len(all_readings)}")

    # Group by (municipality, FY, category)
    grouped = defaultdict(list)
    for r in all_readings:
        key = (r['municipality'], r['fy'], r['category'])
        grouped[key].append(r)

    munis = len(set(k[0] for k in grouped))
    fys = len(set(k[1] for k in grouped if k[1]))
    cats_found = len(set(k[2] for k in grouped))
    print(f"Grouped into {len(grouped)} municipality-FY-category combinations "
          f"({munis} municipalities, {fys} fiscal years, {cats_found} categories)\n")

    # Category breakdown
    for cat in CATEGORIES:
        groups = sum(1 for k in grouped if k[2] == cat['id'])
        rcount = sum(len(v) for k, v in grouped.items() if k[2] == cat['id'])
        if groups > 0:
            print(f"  {cat['name']:30s}  {groups:4d} groups  {rcount:6d} readings")

    generate_html(grouped, OUTPUT_HTML)
    print(f"\nReport: {OUTPUT_HTML}")


if __name__ == '__main__':
    main()
