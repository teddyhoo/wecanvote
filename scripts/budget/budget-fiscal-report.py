#!/usr/bin/env python3
"""
Budget Fiscal Report Generator — Virginia Municipalities
Reads per-municipality -trends.json files (including fiscal_facts) and generates
a comprehensive standalone HTML report with revenue/cost summaries and fiscal context.

Usage:
    python budget-fiscal-report.py \
        --input-dir budget-table-extracts/budget-trend-analysis/ \
        --output budget-table-extracts/budget-trend-analysis/fiscal-report.html \
        [--municipality NAME]
"""

import argparse
import json
import os
import sys
from datetime import datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def h(s):
    return escape(str(s)) if s else ""


def _source_link(source_file, page, output_dir):
    """Return an HTML <a> tag linking to the source PDF, or empty string."""
    if not source_file:
        return ""
    fname = os.path.basename(source_file)
    # Build relative path from output_dir to the PDF
    try:
        rel = os.path.relpath(source_file, output_dir)
    except ValueError:
        rel = source_file
    page_s = f" p.{page}" if page else ""
    label = f"{fname}{page_s}"
    return (f'<a href="{rel}" target="_blank" title="{h(fname)}{page_s}" '
            f'style="font-size:0.7rem;color:var(--muted);text-decoration:underline dotted;">'
            f'{h(label)}</a>')


def _best_reading_source(readings_map, key):
    """Find the source_file and page of the reading closest to consensus for a given key.

    Returns (source_file, page) or ("", 0).
    """
    rs = readings_map.get(key)
    if not rs:
        return "", 0
    readings = rs.get("readings", [])
    if not readings:
        return "", 0
    consensus = rs.get("consensus_value", 0)
    # Pick the reading whose amount is closest to consensus
    best = min(readings, key=lambda r: abs(r.get("amount", 0) - consensus))
    return best.get("source_file", ""), best.get("page", 0)


def fmt_dollar(val):
    if val is None:
        return "N/A"
    if abs(val) >= 1_000_000_000:
        return f"${val / 1e9:,.2f}B"
    if abs(val) >= 1_000_000:
        return f"${val / 1e6:,.1f}M"
    if abs(val) >= 1_000:
        return f"${val / 1e3:,.0f}K"
    return f"${val:,.0f}"


def sparkline_svg(values, width=120, height=30, color="#3b82f6"):
    if not values or len(values) < 2:
        return ""
    min_v = min(values)
    max_v = max(values)
    rng = max_v - min_v if max_v != min_v else 1
    padding = 2
    points = []
    for i, v in enumerate(values):
        x = padding + (i / (len(values) - 1)) * (width - 2 * padding)
        y = height - padding - ((v - min_v) / rng) * (height - 2 * padding)
        points.append(f"{x:.1f},{y:.1f}")
    polyline = " ".join(points)
    area_points = (f"{padding},{height - padding} " + polyline +
                   f" {width - padding},{height - padding}")
    return (
        f'<svg width="{width}" height="{height}" '
        f'style="vertical-align:middle;" viewBox="0 0 {width} {height}">'
        f'<polygon points="{area_points}" fill="{color}" opacity="0.15"/>'
        f'<polyline points="{polyline}" fill="none" stroke="{color}" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{points[-1].split(",")[0]}" '
        f'cy="{points[-1].split(",")[1]}" r="3" fill="{color}"/>'
        f'</svg>'
    )


def load_trends(input_dir, municipality_filter=None):
    """Load all *-trends.json files from input_dir."""
    results = []
    target = None
    if municipality_filter:
        target = set(m.strip().lower() for m in municipality_filter.split(","))

    for fname in sorted(os.listdir(input_dir)):
        if not fname.endswith("-trends.json"):
            continue
        if fname == "budget-trends-summary.json":
            continue
        muni = fname.replace("-trends.json", "")
        if target and muni not in target:
            continue
        path = os.path.join(input_dir, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            results.append(data)
        except (json.JSONDecodeError, IOError) as e:
            print(f"  Warning: could not load {fname}: {e}")
    return results


def generate_report(municipalities, output_path, input_dir):
    """Generate the standalone HTML fiscal report."""
    output_dir = os.path.dirname(os.path.abspath(output_path))
    html = []
    w = html.append

    # Compute summary stats
    total_facts = sum(len(m.get("fiscal_facts", [])) for m in municipalities)
    all_years = set()
    for m in municipalities:
        for yt in m.get("total_expenditures", []):
            if isinstance(yt, dict):
                all_years.add(yt["fiscal_year"])
        for yt in m.get("revenue_trends", []):
            if isinstance(yt, dict):
                all_years.add(yt["fiscal_year"])
    year_range = f"FY{min(all_years)}-FY{max(all_years)}" if all_years else "N/A"

    w("<!DOCTYPE html>")
    w('<html lang="en">')
    w("<head>")
    w('<meta charset="UTF-8">')
    w('<meta name="viewport" content="width=device-width, initial-scale=1.0">')
    w("<title>Virginia Budget Fiscal Report</title>")
    w("<style>")
    w("""
:root {
    --bg: #f8fafc; --card: #ffffff; --border: #e2e8f0; --text: #1e293b;
    --muted: #64748b; --accent: #1e40af; --green: #059669; --red: #dc2626;
    --blue: #3b82f6; --amber: #d97706; --purple: #7c3aed;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5; padding: 2rem 1rem;
}
.container { max-width: 1500px; margin: 0 auto; }
h1 { font-size: 1.75rem; color: var(--accent); margin-bottom: 0.25rem; }
h2 { font-size: 1.35rem; color: var(--accent); margin: 2rem 0 1rem;
     padding-bottom: 0.5rem; border-bottom: 2px solid var(--border); }
h3 { font-size: 1.1rem; color: var(--text); margin: 1rem 0 0.5rem; }
.subtitle { color: var(--muted); font-size: 0.9rem; margin-bottom: 1.5rem; }
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
         gap: 1rem; margin: 1.5rem 0; }
.stat-card {
    background: var(--card); border: 1px solid var(--border); border-radius: 8px;
    padding: 1.25rem; text-align: center;
}
.stat-card .number { font-size: 1.75rem; font-weight: 700; color: var(--accent); }
.stat-card .label { font-size: 0.8rem; color: var(--muted); text-transform: uppercase;
                    letter-spacing: 0.05em; margin-top: 0.25rem; }
table {
    width: 100%; border-collapse: collapse; background: var(--card);
    border: 1px solid var(--border); border-radius: 8px; overflow: hidden;
    font-size: 0.85rem; margin-bottom: 1.5rem;
}
th {
    background: #f1f5f9; padding: 0.6rem 0.75rem; text-align: left;
    font-weight: 600; color: var(--text); border-bottom: 2px solid var(--border);
    position: sticky; top: 0; cursor: pointer; white-space: nowrap; user-select: none;
}
th:hover { background: #e2e8f0; }
th.num, td.num { text-align: right; }
td { padding: 0.5rem 0.75rem; border-bottom: 1px solid var(--border); white-space: nowrap; }
tr:hover td { background: #f8fafc; }
.na { color: #94a3b8; font-style: italic; }
details { margin: 0.75rem 0; border: 1px solid var(--border);
          border-radius: 8px; background: var(--card); }
details summary {
    cursor: pointer; padding: 0.75rem 1rem; font-weight: 600;
    color: var(--accent); font-size: 0.95rem;
}
details summary:hover { background: #f1f5f9; }
details[open] summary { border-bottom: 1px solid var(--border); }
.detail-body { padding: 1rem; }
.trend-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
              gap: 1rem; margin: 1rem 0; }
.trend-card {
    background: var(--bg); border: 1px solid var(--border); border-radius: 6px;
    padding: 1rem;
}
.trend-card h4 { font-size: 0.9rem; color: var(--accent); margin-bottom: 0.5rem; }
.bar-chart { margin: 0.5rem 0; }
.bar-row { display: flex; align-items: center; margin: 3px 0; font-size: 0.8rem; }
.bar-label { width: 60px; text-align: right; padding-right: 8px; color: var(--muted); }
.bar-fill { height: 20px; border-radius: 3px; min-width: 2px;
            display: flex; align-items: center; padding-left: 6px;
            font-size: 0.75rem; font-weight: 600; color: white; }
.bar-amount { margin-left: 8px; font-size: 0.8rem; color: var(--text); }
.fact-card {
    font-size: 0.82rem; margin: 0.3rem 0; padding: 0.5rem 0.6rem;
    background: var(--card); border: 1px solid var(--border); border-radius: 4px;
}
.fact-value { font-weight: 600; color: var(--accent); }
.fact-source { font-size: 0.75rem; color: var(--muted); margin-top: 0.15rem; }
.fact-source a { color: var(--blue); text-decoration: none; }
.fact-source a:hover { text-decoration: underline; }
.section-note { color: var(--muted); font-size: 0.85rem; margin: 0.5rem 0 1rem; }
footer { margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--border);
         color: var(--muted); font-size: 0.8rem; }
@media (max-width: 900px) {
    table { font-size: 0.75rem; }
    td, th { padding: 0.4rem 0.5rem; }
    .trend-grid { grid-template-columns: 1fr; }
}
""")
    w("</style>")
    w("</head><body>")
    w('<div class="container">')

    # Header
    w("<h1>Virginia Budget Fiscal Report</h1>")
    w(f'<div class="subtitle">'
      f'Generated {datetime.now().strftime("%B %d, %Y")} &middot; '
      f'Revenue, Cost &amp; Fiscal Context Analysis &middot; {year_range}'
      f'</div>')

    # Summary cards
    munis_with_facts = sum(1 for m in municipalities if m.get("fiscal_facts"))
    w('<div class="stats">')
    w(f'<div class="stat-card"><div class="number">{len(municipalities)}</div>'
      f'<div class="label">Municipalities</div></div>')
    w(f'<div class="stat-card"><div class="number">{total_facts}</div>'
      f'<div class="label">Fiscal Facts</div></div>')
    w(f'<div class="stat-card"><div class="number">{munis_with_facts}</div>'
      f'<div class="label">With Fiscal Context</div></div>')
    w(f'<div class="stat-card"><div class="number">{year_range}</div>'
      f'<div class="label">FY Range</div></div>')
    w("</div>")

    # === Section 2: Cross-municipality comparison table ===
    w("<h2>Cross-Municipality Revenue &amp; Cost Comparison</h2>")
    w('<p class="section-note">Click any column header to sort. '
      'Amounts from most recent available fiscal year.</p>')
    w('<table id="compTable"><thead><tr>')
    w('<th>Municipality</th>')
    w('<th class="num" data-type="num">Population</th>')
    w('<th class="num" data-type="num">Total Revenue</th>')
    w('<th class="num" data-type="num">Total Expenditure</th>')
    w('<th class="num" data-type="num">Real Estate Tax</th>')
    w('<th class="num" data-type="num">Tax Rate (/$100)</th>')
    w('<th class="num" data-type="num">Assessed Value</th>')
    w('<th class="num" data-type="num">Rev/Capita</th>')
    w("</tr></thead><tbody>")

    for m in sorted(municipalities, key=lambda x: -x.get("population", 0)):
        pop = m.get("population", 0)
        highlights = m.get("highlights", {})

        # Latest revenue
        rev = highlights.get("latest_revenue")
        rev_s = fmt_dollar(rev) if rev else '<span class="na">-</span>'

        # Latest expenditure
        exp = highlights.get("latest_expenditure")
        exp_s = fmt_dollar(exp) if exp else '<span class="na">-</span>'

        # Real estate tax (latest year from revenue_by_type)
        re_tax = 0
        re_tax_data = m.get("revenue_by_type", {}).get("Real Estate Tax", [])
        if not re_tax_data:
            re_tax_data = m.get("revenue_by_type", {}).get("Property Tax", [])
        if re_tax_data:
            latest_re = max(re_tax_data, key=lambda x: x.get("fiscal_year", 0))
            re_tax = latest_re.get("amount", 0)
        re_tax_s = fmt_dollar(re_tax) if re_tax else '<span class="na">-</span>'

        # Tax rate and assessed value from fiscal_facts
        tax_rate = 0
        assessed_val = 0
        for ff in m.get("fiscal_facts", []):
            if ff.get("fact_type") == "tax_rate" and ff.get("value", 0) > tax_rate:
                tax_rate = ff["value"]
            if ff.get("fact_type") == "assessed_value" and ff.get("value", 0) > assessed_val:
                assessed_val = ff["value"]

        tax_rate_s = f"${tax_rate:.3f}" if tax_rate else '<span class="na">-</span>'
        assessed_s = fmt_dollar(assessed_val) if assessed_val else '<span class="na">-</span>'

        # Revenue per capita
        rev_pc = round(rev / pop) if rev and pop else 0
        rev_pc_s = f"${rev_pc:,}" if rev_pc else '<span class="na">-</span>'

        w(f'<tr>'
          f'<td style="font-weight:600;">{h(m.get("municipality", "").title())}</td>'
          f'<td class="num" data-val="{pop}">{pop:,}</td>'
          f'<td class="num" data-val="{rev or 0}">{rev_s}</td>'
          f'<td class="num" data-val="{exp or 0}">{exp_s}</td>'
          f'<td class="num" data-val="{re_tax}">{re_tax_s}</td>'
          f'<td class="num" data-val="{tax_rate}">{tax_rate_s}</td>'
          f'<td class="num" data-val="{assessed_val}">{assessed_s}</td>'
          f'<td class="num" data-val="{rev_pc}">{rev_pc_s}</td>'
          f'</tr>')
    w("</tbody></table>")

    # === Section 3: Per-municipality detail sections ===
    w("<h2>Per-Municipality Details</h2>")
    w('<p class="section-note">Click to expand revenue breakdown, '
      'cost breakdown, and fiscal context for each municipality.</p>')

    for m in sorted(municipalities, key=lambda x: -x.get("population", 0)):
        muni_name = m.get("municipality", "unknown").title()
        pop = m.get("population", 0)
        highlights = m.get("highlights", {})
        exp_s = fmt_dollar(highlights.get("latest_expenditure"))
        rev_s = fmt_dollar(highlights.get("latest_revenue"))
        n_facts = len(m.get("fiscal_facts", []))
        facts_badge = f" &middot; {n_facts} fiscal facts" if n_facts else ""

        w("<details>")
        w(f'<summary>{h(muni_name)} &mdash; '
          f'pop. {pop:,} &middot; exp {exp_s} &middot; rev {rev_s}'
          f'{facts_badge}</summary>')
        w('<div class="detail-body">')
        w('<div class="trend-grid">')

        # Revenue breakdown card
        rev_by_type = m.get("revenue_by_type", {})
        if rev_by_type:
            w('<div class="trend-card">')
            w("<h4>Revenue by Source (Latest Year)</h4>")
            rev_latest = {}
            rev_latest_fy = {}
            for rtype, years_list in rev_by_type.items():
                if years_list:
                    latest = max(years_list, key=lambda x: x.get("fiscal_year", 0))
                    if latest.get("amount"):
                        rev_latest[rtype] = latest["amount"]
                        rev_latest_fy[rtype] = latest.get("fiscal_year", 0)
            if rev_latest:
                max_rev = max(rev_latest.values())
                readings_map = m.get("metric_readings", {})
                for rtype, amt in sorted(rev_latest.items(), key=lambda x: -x[1]):
                    pct = (amt / max_rev * 100) if max_rev else 0
                    badge = ""
                    rkey = f"revenue_by_type|{rtype}|{rev_latest_fy.get(rtype, 0)}"
                    rs = readings_map.get(rkey)
                    if rs and rs.get("method") == "ground_truth":
                        badge = '<span style="font-size:0.7rem;color:var(--green);margin-left:6px;">&#10003; CAFR verified</span>'
                    elif rs and rs.get("n_readings", 0) > 1:
                        n_r = rs["n_readings"]
                        apct = rs.get("agreement_pct", 0)
                        bcolor = "var(--green)" if apct >= 50 else "var(--red)" if apct < 30 else "var(--amber)"
                        badge = (f'<span style="font-size:0.7rem;color:{bcolor};'
                                 f'margin-left:6px;">({n_r} readings, {apct:.0f}% agree)</span>')
                    src_f, src_p = _best_reading_source(readings_map, rkey)
                    src_link = _source_link(src_f, src_p, output_dir)
                    w(f'<div class="bar-row">'
                      f'<span class="bar-label" style="width:140px;">{h(rtype)}</span>'
                      f'<div class="bar-fill" style="width:{pct:.0f}%;'
                      f'background:var(--green);">{fmt_dollar(amt)}</div>'
                      f'{badge}'
                      f'</div>')
                    if src_link:
                        w(f'<div style="margin-left:148px;margin-bottom:2px;">{src_link}</div>')
            w("</div>")

        # Expenditure/department breakdown card
        dept_spending = m.get("department_spending", {})
        if dept_spending:
            w('<div class="trend-card">')
            w("<h4>Department Spending (Latest Year)</h4>")
            dept_latest = {}
            dept_latest_fy = {}
            for dept, years_list in dept_spending.items():
                if years_list:
                    latest = max(years_list, key=lambda x: x.get("fiscal_year", 0))
                    if latest.get("amount"):
                        dept_latest[dept] = latest["amount"]
                        dept_latest_fy[dept] = latest.get("fiscal_year", 0)
            if dept_latest:
                max_dept = max(dept_latest.values())
                readings_map = m.get("metric_readings", {})
                for dept, amt in sorted(dept_latest.items(), key=lambda x: -x[1]):
                    pct = (amt / max_dept * 100) if max_dept else 0
                    badge = ""
                    rkey = f"department_spending|{dept}|{dept_latest_fy.get(dept, 0)}"
                    rs = readings_map.get(rkey)
                    if rs and rs.get("method") == "ground_truth":
                        badge = '<span style="font-size:0.7rem;color:var(--green);margin-left:6px;">&#10003; CAFR verified</span>'
                    elif rs and rs.get("n_readings", 0) > 1:
                        n_r = rs["n_readings"]
                        apct = rs.get("agreement_pct", 0)
                        bcolor = "var(--green)" if apct >= 50 else "var(--red)" if apct < 30 else "var(--amber)"
                        badge = (f'<span style="font-size:0.7rem;color:{bcolor};'
                                 f'margin-left:6px;">({n_r} readings, {apct:.0f}% agree)</span>')
                    src_f, src_p = _best_reading_source(readings_map, rkey)
                    src_link = _source_link(src_f, src_p, output_dir)
                    w(f'<div class="bar-row">'
                      f'<span class="bar-label" style="width:120px;">{h(dept)}</span>'
                      f'<div class="bar-fill" style="width:{pct:.0f}%;'
                      f'background:var(--purple);">{fmt_dollar(amt)}</div>'
                      f'{badge}'
                      f'</div>')
                    if src_link:
                        w(f'<div style="margin-left:128px;margin-bottom:2px;">{src_link}</div>')
            w("</div>")

        # Expenditure trend sparkline card
        total_exp = m.get("total_expenditures", [])
        if total_exp:
            w('<div class="trend-card">')
            w("<h4>Total Expenditures Trend</h4>")
            sorted_exp = sorted(total_exp, key=lambda x: x.get("fiscal_year", 0))
            max_amt = max((yt.get("amount", 0) for yt in sorted_exp), default=1)
            exp_readings = m.get("metric_readings", {})
            w('<div class="bar-chart">')
            for yt in sorted_exp:
                yr = yt.get("fiscal_year", 0)
                amt = yt.get("amount", 0)
                pct = (amt / max_amt * 100) if max_amt else 0
                yoy = yt.get("yoy_pct")
                yoy_s = f" ({yoy:+.1f}%)" if yoy is not None else ""
                exp_rkey = f"total_expenditures|All Funds|{yr}"
                src_f, src_p = _best_reading_source(exp_readings, exp_rkey)
                src_link = _source_link(src_f, src_p, output_dir)
                w(f'<div class="bar-row">'
                  f'<span class="bar-label">FY{yr}</span>'
                  f'<div class="bar-fill" style="width:{pct:.0f}%;'
                  f'background:var(--blue);">{fmt_dollar(amt)}</div>'
                  f'<span class="bar-amount">{yoy_s}</span>'
                  f'{" " + src_link if src_link else ""}'
                  f'</div>')
            w("</div>")
            w("</div>")

        # Total Revenue trend card
        total_rev = m.get("revenue_trends", [])
        if total_rev:
            w('<div class="trend-card">')
            w("<h4>Total Revenue Trend</h4>")
            sorted_rev = sorted(total_rev, key=lambda x: x.get("fiscal_year", 0))
            max_amt = max((yt.get("amount", 0) for yt in sorted_rev), default=1)
            rev_readings = m.get("metric_readings", {})
            w('<div class="bar-chart">')
            for yt in sorted_rev:
                yr = yt.get("fiscal_year", 0)
                amt = yt.get("amount", 0)
                pct = (amt / max_amt * 100) if max_amt else 0
                yoy = yt.get("yoy_pct")
                yoy_s = f" ({yoy:+.1f}%)" if yoy is not None else ""
                rev_rkey = f"total_revenue|All Sources|{yr}"
                src_f, src_p = _best_reading_source(rev_readings, rev_rkey)
                src_link = _source_link(src_f, src_p, output_dir)
                w(f'<div class="bar-row">'
                  f'<span class="bar-label">FY{yr}</span>'
                  f'<div class="bar-fill" style="width:{pct:.0f}%;'
                  f'background:var(--green);">{fmt_dollar(amt)}</div>'
                  f'<span class="bar-amount">{yoy_s}</span>'
                  f'{" " + src_link if src_link else ""}'
                  f'</div>')
            w("</div>")
            w("</div>")

        w("</div>")  # trend-grid

        # Fiscal facts panel
        fiscal_facts = m.get("fiscal_facts", [])
        if fiscal_facts:
            w('<div style="margin-top:1rem;">')
            w('<div class="trend-card" style="border-left:3px solid var(--amber);">')
            w('<h4 style="color:var(--amber);">Fiscal Context (Extracted from Budget Documents)</h4>')

            # Group by fact_type
            fact_groups = {}
            for ff in fiscal_facts:
                ft = ff.get("fact_type", "")
                fact_groups.setdefault(ft, []).append(ff)

            type_labels = {
                "assessed_value": "Assessed Values",
                "tax_rate": "Tax Rates",
                "revenue_share": "Revenue Composition",
                "budget_total": "Budget Totals",
            }

            for ft in ("assessed_value", "tax_rate", "revenue_share", "budget_total"):
                group = fact_groups.get(ft, [])
                if not group:
                    continue
                label = type_labels.get(ft, ft)
                w(f'<div style="margin:0.75rem 0;">')
                w(f'<div style="font-weight:600;font-size:0.85rem;color:var(--text);'
                  f'margin-bottom:0.25rem;">{h(label)}</div>')
                for ff in group:
                    text = ff.get("text", "")
                    val = ff.get("value", 0)
                    unit = ff.get("unit", "")
                    year = ff.get("year", 0)
                    src_file = ff.get("source_file", "")
                    src_page = ff.get("source_page", 0)

                    if unit == "dollars":
                        val_s = fmt_dollar(val)
                    elif unit == "percent":
                        val_s = f"{val:.1f}%"
                    elif unit == "rate_per_100":
                        val_s = f"${val:.3f}/100"
                    else:
                        val_s = str(val)
                    yr_s = f" ({year})" if year else ""

                    src_link = _source_link(src_file, src_page, output_dir)

                    w(f'<div class="fact-card">')
                    w(f'<span class="fact-value">{val_s}{yr_s}</span> '
                      f'&mdash; {h(text)}')
                    if src_link:
                        w(f'<div class="fact-source">Source: {src_link}</div>')
                    w("</div>")
                w("</div>")
            w("</div></div>")

        w("</div></details>")

    # Footer
    w("<footer>")
    w(f'<p>Generated {datetime.now().strftime("%Y-%m-%d %H:%M:%S")} from '
      f'{len(municipalities)} municipality trend analysis files. '
      f'{total_facts} fiscal facts extracted via NLP/regex from budget document text.</p>')
    w("<p>Population: 2020 US Census. Per-capita figures are approximate. "
      "Data extracted from publicly reported budget documents; "
      "verify critical figures against source PDFs.</p>")
    w("</footer>")

    # Sort JS
    w("""
<script>
document.querySelectorAll('#compTable th').forEach((th, colIdx) => {
    th.addEventListener('click', () => {
        const table = th.closest('table');
        const tbody = table.querySelector('tbody');
        const rowsArr = Array.from(tbody.querySelectorAll('tr'));
        const isNum = th.dataset.type === 'num';
        const asc = th.dataset.sort !== 'asc';
        table.querySelectorAll('th').forEach(t => delete t.dataset.sort);
        th.dataset.sort = asc ? 'asc' : 'desc';
        rowsArr.sort((a, b) => {
            let va, vb;
            if (isNum) {
                va = parseFloat(a.children[colIdx].dataset.val) || 0;
                vb = parseFloat(b.children[colIdx].dataset.val) || 0;
            } else {
                va = a.children[colIdx].textContent.trim();
                vb = b.children[colIdx].textContent.trim();
            }
            if (va < vb) return asc ? -1 : 1;
            if (va > vb) return asc ? 1 : -1;
            return 0;
        });
        rowsArr.forEach(r => tbody.appendChild(r));
    });
});
</script>
""")

    w("</div></body></html>")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(html))
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="Generate a standalone fiscal report from budget trend data")
    parser.add_argument("--input-dir",
                        default=str(ROOT / "budget-table-extracts" / "budget-trend-analysis"),
                        help="Directory containing *-trends.json files")
    parser.add_argument("--output",
                        default=str(ROOT / "budget-table-extracts" / "budget-trend-analysis" / "fiscal-report.html"),
                        help="Output HTML file path")
    parser.add_argument("--municipality", default=None,
                        help="Only include this municipality (comma-separated for multiple)")
    args = parser.parse_args()

    input_dir = args.input_dir
    output_path = args.output

    if not os.path.isdir(input_dir):
        print(f"Error: input directory not found: {input_dir}")
        sys.exit(1)

    print(f"Loading trends from {input_dir}")
    municipalities = load_trends(input_dir, args.municipality)

    if not municipalities:
        print("No trends files found.")
        sys.exit(1)

    print(f"Loaded {len(municipalities)} municipalities")
    total_facts = sum(len(m.get("fiscal_facts", [])) for m in municipalities)
    print(f"Total fiscal facts: {total_facts}")

    report_path = generate_report(municipalities, output_path, input_dir)

    size_kb = os.path.getsize(report_path) / 1024
    print(f"\nFiscal report generated: {report_path}")
    print(f"Report size: {size_kb:.0f} KB")
    print(f"Municipalities: {len(municipalities)}")
    print(f"Fiscal facts: {total_facts}")


if __name__ == "__main__":
    main()
