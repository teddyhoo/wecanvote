#!/usr/bin/env python3
"""
Ground Truth Revenue Diagnostic Report

Standalone script that runs the CAFR ground truth revenue extraction pipeline
in isolation. For each municipality, scores tables, detects summary columns,
and prints a detailed row-by-row report showing every revenue line item found
(matched and unmatched), so you can verify the extraction logic directly.

Usage:
    python3 gt-revenue-report.py
    python3 gt-revenue-report.py --municipality alexandria
    python3 gt-revenue-report.py --municipality alexandria,arlington --min-score 40
    python3 gt-revenue-report.py --html gt-failures.html
"""

import argparse
import importlib
import importlib.util
import json
import os
import sys
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent.parent

# ---------------------------------------------------------------------------
# Import functions from analyze-budget-trends.py (hyphenated filename)
# ---------------------------------------------------------------------------
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_ABT_PATH = os.path.join(_SCRIPT_DIR, "analyze-budget-trends.py")

try:
    spec = importlib.util.spec_from_file_location("analyze_budget_trends", _ABT_PATH)
    abt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(abt)

    score_revenue_summary_table = abt.score_revenue_summary_table
    detect_summary_columns = abt.detect_summary_columns
    extract_ground_truth_revenue = abt.extract_ground_truth_revenue
    detect_scale = abt.detect_scale
    parse_dollar = abt.parse_dollar
    _safe_str = abt._safe_str
    TRACKED_REVENUE_TYPES = abt.TRACKED_REVENUE_TYPES
    REVENUE_SECTION_MARKERS = abt.REVENUE_SECTION_MARKERS
    TOTAL_REVENUE_PATTERNS = abt.TOTAL_REVENUE_PATTERNS
    FUND_COLUMN_KEYWORDS = abt.FUND_COLUMN_KEYWORDS
    TOTAL_COLUMN_KEYWORDS = abt.TOTAL_COLUMN_KEYWORDS
except Exception as e:
    print(f"FATAL: Could not import from {_ABT_PATH}: {e}", file=sys.stderr)
    print("Make sure analyze-budget-trends.py is in the same directory.", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def fmt_dollar(val):
    """Format a float as a dollar string with commas."""
    if val is None:
        return "(no value)"
    if val < 0:
        return f"-${abs(val):,.0f}"
    return f"${val:,.0f}"


def build_rev_lookup(ontology):
    """Build lowercase-alias -> canonical revenue type mapping (all types)."""
    lookup = {}
    for canonical, aliases in ontology.get("revenue_types", {}).items():
        lookup[canonical.lower()] = canonical
        for a in aliases:
            lookup[a.lower()] = canonical

    # Add revenue_hierarchy parent names
    hierarchy = ontology.get("revenue_hierarchy", {})
    parent_to_tracked = {}
    for parent_name, parent_info in hierarchy.items():
        children = parent_info.get("children", {})
        for child_name, child_info in children.items():
            maps_to = child_info.get("maps_to", "")
            if maps_to in TRACKED_REVENUE_TYPES:
                parent_to_tracked[parent_name.lower()] = maps_to
                break
    for parent_lower, tracked_type in parent_to_tracked.items():
        if parent_lower not in lookup:
            lookup[parent_lower] = tracked_type

    return lookup


def match_revenue_type(label, rev_lookup):
    """Try to match a row label against the revenue type lookup.

    Returns (canonical_type, is_tracked) or (None, False).
    """
    lower = label.lower()
    for alias, canonical in rev_lookup.items():
        if alias in lower and len(alias) >= 4:
            is_tracked = canonical in TRACKED_REVENUE_TYPES
            return canonical, is_tracked
    return None, False


def is_total_revenue_row(label):
    """Check if a row label matches total revenue patterns."""
    lower = label.lower()
    return any(pat in lower for pat in TOTAL_REVENUE_PATTERNS)


def build_combined_header(rows, header_row_idx, num_cols):
    """Build combined multi-row header strings per column (rows 0..header_row_idx)."""
    combined = [""] * num_cols
    for ri in range(header_row_idx + 1):
        if ri >= len(rows):
            break
        prev_row = [_safe_str(c).strip() for c in rows[ri]]
        for ci in range(min(len(prev_row), num_cols)):
            if prev_row[ci]:
                combined[ci] = (combined[ci] + " " + prev_row[ci]).strip()
    return combined


# ---------------------------------------------------------------------------
# Main report logic
# ---------------------------------------------------------------------------

def analyze_table_rows(table, value_col, data_start, scale, rev_lookup):
    """Walk rows and return structured row analysis list.

    Each entry: {row_idx, label, raw_cell, parsed, scaled, rev_type, is_tracked,
                 is_total, status}
    status: 'matched' | 'unmatched_with_value' | 'total' | 'no_value' | 'stop'
    """
    rows = table.get("raw_rows", [])
    results = []
    for row_idx in range(data_start, len(rows)):
        row = rows[row_idx]
        if not row:
            continue
        row_str = [_safe_str(c) for c in row]
        label_text = row_str[0].strip()
        lower = label_text.lower()
        if not lower:
            continue

        if lower.strip() in ("expenditures", "expenditure"):
            results.append({"row_idx": row_idx, "label": label_text,
                            "status": "stop"})
            break

        raw_cell = row_str[value_col] if value_col < len(row_str) else ""
        parsed = parse_dollar(raw_cell)
        scaled = parsed * scale if parsed is not None else None
        is_total = is_total_revenue_row(label_text)
        rev_type, is_tracked = match_revenue_type(label_text, rev_lookup)

        entry = {"row_idx": row_idx, "label": label_text, "raw_cell": raw_cell,
                 "parsed": parsed, "scaled": scaled, "rev_type": rev_type,
                 "is_tracked": is_tracked, "is_total": is_total}

        if is_total:
            entry["status"] = "total"
            results.append(entry)
            break
        elif rev_type:
            entry["status"] = "matched"
        elif parsed is not None:
            entry["status"] = "unmatched_with_value"
        else:
            entry["status"] = "no_value"
        results.append(entry)
    return results


def report_municipality(muni, tables, ontology, min_score, verbose):
    """Generate the diagnostic report for one municipality.

    Returns (n_scored, n_passed_cols, n_with_gt, failures) where failures is a
    list of dicts describing each failed/problematic table.
    """
    rev_lookup = build_rev_lookup(ontology)

    # Filter to tables with confidence >= 50 (same as main pipeline)
    good_tables = [t for t in tables if t.get("confidence", 0) >= 50]

    # Score every table
    scored = []
    for table in good_tables:
        s = score_revenue_summary_table(table, ontology)
        if s >= min_score:
            scored.append((s, table))
    scored.sort(key=lambda x: -x[0])

    n_scored = len(scored)
    n_passed_cols = 0
    n_with_gt = 0
    failures = []

    print(f"\n{'=' * 70}")
    print(f"=== {muni.upper()} === ({len(good_tables)} tables confidence>=50, "
          f"{n_scored} scored >= {min_score})")
    print(f"{'=' * 70}")

    if not scored:
        print("  (no tables scored above threshold)")
        return n_scored, n_passed_cols, n_with_gt, failures

    pages_seen = set()

    for rank, (gt_score, table) in enumerate(scored[:15], 1):
        tidx = table.get("table_index", "?")
        page = table.get("page", "?")
        source_path = _safe_str(table.get("source_file", ""))
        source = os.path.basename(source_path)
        conf = table.get("confidence", 0)
        label = _safe_str(table.get("label", ""))[:80]
        rows = table.get("raw_rows", [])
        num_cols = max((len(r) for r in rows), default=0) if rows else 0

        print(f"\n  Table {tidx} | page {page} | score={gt_score} | conf={conf} | {source}")
        if label:
            print(f"  Label: {label}")

        # Detect summary columns
        result = detect_summary_columns(table, ontology)
        if result is None:
            print(f"  ** FAILED column detection — skipping row-by-row **")
            preview_rows = []
            if verbose:
                print(f"  First {min(8, len(rows))} rows (up to 6 cols):")
                for ri in range(min(8, len(rows))):
                    cells = [_safe_str(c)[:40] for c in rows[ri][:6]]
                    preview_rows.append(cells)
                    print(f"    row {ri:2d}: {cells}")
            failures.append({
                "municipality": muni, "table_index": tidx, "page": page,
                "score": gt_score, "confidence": conf, "source_file": source_path,
                "source_basename": source, "label": label,
                "failure_type": "column_detection",
                "reason": "detect_summary_columns returned None — no fund-type or phase-type column headers found",
                "preview_rows": preview_rows, "row_analysis": [],
                "gt_item_count": 0, "gt_types": set(), "gt_total": None,
            })
            continue

        value_col, fiscal_year, data_start = result
        n_passed_cols += 1

        page_key = (source_path, page)
        dup_note = ""
        is_dup = page_key in pages_seen
        if is_dup:
            dup_note = "  [DUPLICATE page — would be skipped in main pipeline]"
        pages_seen.add(page_key)

        scale = detect_scale(table)
        scale_label = {1: "1x", 1000: "thousands", 1_000_000: "millions"}.get(scale, f"{scale}x")

        # Build combined column header for the value column
        combined_headers = build_combined_header(rows, max(0, data_start - 1), num_cols)
        val_col_header = combined_headers[value_col] if value_col < len(combined_headers) else "(n/a)"

        print(f"  FY: {fiscal_year} | value_col: {value_col} (\"{val_col_header}\") | "
              f"data_start: row {data_start} | scale: {scale_label}{dup_note}")

        if verbose and combined_headers:
            trimmed = [h[:35] for h in combined_headers]
            print(f"  Column headers (combined row 0-{max(0, data_start-1)}): {trimmed}")

        print(f"  {'-' * 65}")

        # Row-by-row walk
        row_analysis = analyze_table_rows(table, value_col, data_start, scale, rev_lookup)
        matched_count = 0
        unmatched_count = 0
        total_val = None

        for entry in row_analysis:
            st = entry["status"]
            if st == "stop":
                print(f"  Row {entry['row_idx']:3d}: --- EXPENDITURES section (stop) ---")
            elif st == "total":
                total_val = entry.get("scaled")
                marker = " ✓" if total_val and total_val > 0 else ""
                print(f"  Row {entry['row_idx']:3d}: {entry['label']:<45s} → {'TOTAL':<22s} "
                      f"{fmt_dollar(total_val):>18s}{marker}")
            elif st == "matched":
                tracked_flag = "" if entry.get("is_tracked") else " (untracked)"
                print(f"  Row {entry['row_idx']:3d}: {entry['label']:<45s} → {entry['rev_type']:<22s} "
                      f"{fmt_dollar(entry.get('scaled')):>18s}{tracked_flag}")
                matched_count += 1
            elif st == "unmatched_with_value" and verbose:
                print(f"  Row {entry['row_idx']:3d}: {entry['label']:<45s} → {'(no match)':<22s} "
                      f"{fmt_dollar(entry.get('scaled')):>18s}")
                unmatched_count += 1
            elif st == "no_value" and verbose and entry.get("label"):
                raw_preview = entry.get("raw_cell", "")[:20] or "(empty)"
                print(f"  Row {entry['row_idx']:3d}: {entry['label']:<45s}    "
                      f"raw=\"{raw_preview}\"")

        print(f"  {'-' * 65}")
        summary_parts = [f"Matched: {matched_count} categories"]
        if unmatched_count:
            summary_parts.append(f"Unmatched: {unmatched_count} rows")
        if total_val is not None:
            summary_parts.append(f"Total: {fmt_dollar(total_val)}")
        print(f"  {' | '.join(summary_parts)}")

        # Run the actual extract function
        gt_metrics = extract_ground_truth_revenue(
            table, ontology, value_col, fiscal_year, data_start)
        gt_item_count = 0
        gt_types = set()
        gt_total_val = None
        if gt_metrics:
            n_with_gt += 1
            gt_total = [m for m in gt_metrics if m.category == "total_revenue"]
            gt_items = [m for m in gt_metrics if m.category == "revenue_by_type"]
            gt_types = set(m.subcategory for m in gt_items)
            gt_item_count = len(gt_items)
            gt_total_val = gt_total[0].amount if gt_total else None
            gt_total_str = fmt_dollar(gt_total_val) if gt_total else "(none)"
            print(f"  extract_ground_truth_revenue → {gt_item_count} items, "
                  f"types={gt_types}, total={gt_total_str}")
        else:
            print(f"  extract_ground_truth_revenue → (no metrics)")

        # Determine if this table is a failure
        n_unmatched_with_val = sum(1 for e in row_analysis
                                   if e["status"] == "unmatched_with_value")
        n_no_value_matched = sum(1 for e in row_analysis
                                  if e["status"] == "matched" and e.get("scaled") is None)
        is_failure = False
        reason = ""

        if not gt_metrics:
            is_failure = True
            if n_no_value_matched > 0:
                reason = (f"Passed column detection but extracted 0 GT metrics — "
                          f"{n_no_value_matched} revenue rows matched but had no "
                          f"parseable value in col {value_col}")
            else:
                reason = (f"Passed column detection (FY={fiscal_year}, val_col={value_col}) "
                          f"but extracted 0 GT metrics — no revenue rows with values")
        elif n_unmatched_with_val >= 3 and n_unmatched_with_val > matched_count:
            is_failure = True
            reason = (f"More unmatched rows with values ({n_unmatched_with_val}) than "
                      f"matched ({matched_count}) — possible ontology gaps")

        if is_failure and not is_dup:
            failures.append({
                "municipality": muni, "table_index": tidx, "page": page,
                "score": gt_score, "confidence": conf, "source_file": source_path,
                "source_basename": source, "label": label,
                "failure_type": "no_extraction" if not gt_metrics else "low_match_rate",
                "reason": reason,
                "fiscal_year": fiscal_year, "value_col": value_col,
                "val_col_header": val_col_header, "data_start": data_start,
                "scale_label": scale_label,
                "row_analysis": row_analysis, "preview_rows": [],
                "gt_item_count": gt_item_count, "gt_types": gt_types,
                "gt_total": gt_total_val,
                "matched_count": matched_count,
                "unmatched_count": n_unmatched_with_val,
            })

    return n_scored, n_passed_cols, n_with_gt, failures


def pdf_link(source_path, page=None):
    """Build a file:// URL for a local PDF, optionally with #page=N."""
    if not source_path:
        return ""
    url = "file://" + quote(source_path, safe="/:")
    if page is not None:
        url += f"#page={page}"
    return url


def generate_html_report(all_failures, summary, html_path):
    """Write an HTML failure report to disk."""

    # Group failures by municipality
    by_muni = {}
    for f in all_failures:
        m = f["municipality"]
        by_muni.setdefault(m, []).append(f)

    n_col_detect = sum(1 for f in all_failures if f["failure_type"] == "column_detection")
    n_no_extract = sum(1 for f in all_failures if f["failure_type"] == "no_extraction")
    n_low_match = sum(1 for f in all_failures if f["failure_type"] == "low_match_rate")

    html_parts = []
    html_parts.append(f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>GT Revenue Extraction — Failure Report</title>
<style>
  :root {{ --bg: #0d1117; --fg: #c9d1d9; --card: #161b22; --border: #30363d;
           --red: #f85149; --orange: #d29922; --yellow: #e3b341;
           --green: #3fb950; --blue: #58a6ff; --purple: #bc8cff;
           --muted: #8b949e; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: 'SF Mono', 'Fira Code', 'Consolas', monospace;
          font-size: 13px; background: var(--bg); color: var(--fg);
          padding: 24px; line-height: 1.5; }}
  h1 {{ font-size: 20px; margin-bottom: 6px; color: var(--blue); }}
  h2 {{ font-size: 16px; margin: 28px 0 12px 0; color: var(--purple);
        border-bottom: 1px solid var(--border); padding-bottom: 6px; }}
  h3 {{ font-size: 14px; margin: 16px 0 8px 0; color: var(--fg); }}
  .subtitle {{ color: var(--muted); margin-bottom: 20px; }}
  .summary-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
                   gap: 12px; margin-bottom: 24px; }}
  .stat {{ background: var(--card); border: 1px solid var(--border);
           border-radius: 8px; padding: 14px; text-align: center; }}
  .stat .num {{ font-size: 28px; font-weight: bold; }}
  .stat .lbl {{ color: var(--muted); font-size: 11px; margin-top: 2px; }}
  .stat.red .num {{ color: var(--red); }}
  .stat.orange .num {{ color: var(--orange); }}
  .stat.green .num {{ color: var(--green); }}
  .stat.blue .num {{ color: var(--blue); }}
  .card {{ background: var(--card); border: 1px solid var(--border);
           border-radius: 8px; padding: 16px; margin-bottom: 14px; }}
  .card-head {{ display: flex; justify-content: space-between; align-items: baseline;
                margin-bottom: 8px; flex-wrap: wrap; gap: 6px; }}
  .card-head .title {{ font-weight: bold; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 12px;
            font-size: 11px; font-weight: bold; }}
  .badge.col-detect {{ background: #f8514933; color: var(--red); }}
  .badge.no-extract {{ background: #d2992233; color: var(--orange); }}
  .badge.low-match {{ background: #e3b34133; color: var(--yellow); }}
  .meta {{ color: var(--muted); font-size: 12px; margin-bottom: 6px; }}
  .meta a {{ color: var(--blue); text-decoration: none; }}
  .meta a:hover {{ text-decoration: underline; }}
  .reason {{ color: var(--orange); font-style: italic; margin-bottom: 10px; }}
  table.rows {{ width: 100%; border-collapse: collapse; font-size: 12px; margin-top: 8px; }}
  table.rows th {{ text-align: left; color: var(--muted); border-bottom: 1px solid var(--border);
                   padding: 4px 8px; font-weight: normal; }}
  table.rows td {{ padding: 4px 8px; border-bottom: 1px solid #21262d; vertical-align: top; }}
  table.rows tr.matched td {{ color: var(--green); }}
  table.rows tr.unmatched td {{ color: var(--red); }}
  table.rows tr.total td {{ color: var(--blue); font-weight: bold; }}
  table.rows tr.novalue td {{ color: var(--muted); }}
  table.rows tr.stop td {{ color: var(--muted); font-style: italic; }}
  .preview {{ background: #0d1117; border: 1px solid var(--border); border-radius: 4px;
              padding: 10px; overflow-x: auto; white-space: pre; font-size: 11px;
              color: var(--muted); margin-top: 6px; max-height: 220px; }}
  .toc {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px;
          padding: 16px; margin-bottom: 24px; }}
  .toc ul {{ list-style: none; padding-left: 0; columns: 3; column-gap: 24px; }}
  .toc li {{ margin-bottom: 4px; }}
  .toc a {{ color: var(--blue); text-decoration: none; }}
  .toc a:hover {{ text-decoration: underline; }}
  .toc .count {{ color: var(--muted); font-size: 11px; }}
  .legend {{ display: flex; gap: 16px; margin-bottom: 20px; flex-wrap: wrap; }}
  .legend-item {{ display: flex; align-items: center; gap: 4px; font-size: 12px; }}
  .legend-dot {{ width: 10px; height: 10px; border-radius: 50%; }}
</style>
</head>
<body>
<h1>GT Revenue Extraction — Failure Report</h1>
<p class="subtitle">Generated {escape(datetime.now().strftime('%Y-%m-%d %H:%M'))}
 | min-score={summary['min_score']}</p>

<div class="summary-grid">
  <div class="stat blue"><div class="num">{summary['n_munis']}</div><div class="lbl">Municipalities</div></div>
  <div class="stat green"><div class="num">{summary['total_scored']}</div><div class="lbl">Tables scored &ge; {summary['min_score']}</div></div>
  <div class="stat green"><div class="num">{summary['total_passed']}</div><div class="lbl">Passed col detection</div></div>
  <div class="stat green"><div class="num">{summary['total_gt']}</div><div class="lbl">Produced GT metrics</div></div>
  <div class="stat red"><div class="num">{len(all_failures)}</div><div class="lbl">Total failures</div></div>
  <div class="stat red"><div class="num">{n_col_detect}</div><div class="lbl">Column detection fails</div></div>
  <div class="stat orange"><div class="num">{n_no_extract}</div><div class="lbl">No extraction</div></div>
  <div class="stat orange"><div class="num">{n_low_match}</div><div class="lbl">Low match rate</div></div>
</div>

<div class="legend">
  <div class="legend-item"><div class="legend-dot" style="background:var(--red)"></div> Column detection failed</div>
  <div class="legend-item"><div class="legend-dot" style="background:var(--orange)"></div> No GT metrics extracted</div>
  <div class="legend-item"><div class="legend-dot" style="background:var(--yellow)"></div> Low match rate (ontology gaps)</div>
</div>
""")

    # TOC
    if by_muni:
        html_parts.append('<div class="toc"><strong>Municipalities with failures</strong><ul>')
        for m in sorted(by_muni.keys()):
            count = len(by_muni[m])
            html_parts.append(f'<li><a href="#muni-{escape(m)}">{escape(m.upper())}</a> '
                              f'<span class="count">({count})</span></li>')
        html_parts.append('</ul></div>')

    # Per-municipality sections
    for m in sorted(by_muni.keys()):
        flist = by_muni[m]
        html_parts.append(f'<h2 id="muni-{escape(m)}">{escape(m.upper())} '
                          f'<span style="font-weight:normal;color:var(--muted)">'
                          f'— {len(flist)} failure{"s" if len(flist) != 1 else ""}</span></h2>')

        for f in flist:
            ft = f["failure_type"]
            badge_cls = {"column_detection": "col-detect",
                         "no_extraction": "no-extract",
                         "low_match_rate": "low-match"}.get(ft, "")
            badge_text = {"column_detection": "COL DETECT FAIL",
                          "no_extraction": "NO EXTRACTION",
                          "low_match_rate": "LOW MATCH RATE"}.get(ft, ft)

            link = pdf_link(f.get("source_file", ""), f.get("page"))
            source_display = escape(f.get("source_basename", ""))

            html_parts.append(f"""<div class="card">
  <div class="card-head">
    <span class="title">Table {f.get('table_index','?')} &mdash; p.{f.get('page','?')} &mdash; score={f.get('score','?')}</span>
    <span class="badge {badge_cls}">{badge_text}</span>
  </div>
  <div class="meta">
    <a href="{escape(link)}" title="Open PDF">{source_display} (page {f.get('page','?')})</a>
    &nbsp;|&nbsp; confidence={f.get('confidence','')}
    {(' &nbsp;|&nbsp; label: ' + escape(f.get('label',''))) if f.get('label') else ''}
  </div>""")

            if ft != "column_detection":
                fy = f.get("fiscal_year", "?")
                vc = f.get("value_col", "?")
                vch = escape(str(f.get("val_col_header", "")))
                ds = f.get("data_start", "?")
                sl = f.get("scale_label", "?")
                html_parts.append(
                    f'  <div class="meta">FY={fy} | value_col={vc} ("{vch}") '
                    f'| data_start=row {ds} | scale={sl}</div>')

            html_parts.append(f'  <div class="reason">{escape(f.get("reason",""))}</div>')

            # Row analysis table (for extraction failures)
            row_analysis = f.get("row_analysis", [])
            if row_analysis:
                html_parts.append('  <table class="rows"><tr><th>Row</th><th>Label</th>'
                                  '<th>Mapped To</th><th>Value</th><th>Raw Cell</th></tr>')
                for entry in row_analysis:
                    st = entry.get("status", "")
                    row_cls = {"matched": "matched", "unmatched_with_value": "unmatched",
                               "total": "total", "no_value": "novalue",
                               "stop": "stop"}.get(st, "")
                    ri = entry.get("row_idx", "")
                    lbl = escape(entry.get("label", ""))
                    raw = escape(str(entry.get("raw_cell", ""))[:40])
                    scaled = entry.get("scaled")
                    val_str = escape(fmt_dollar(scaled)) if scaled is not None else ""

                    if st == "stop":
                        html_parts.append(
                            f'  <tr class="{row_cls}"><td>{ri}</td>'
                            f'<td colspan="4">--- EXPENDITURES section (stop) ---</td></tr>')
                    elif st == "total":
                        mapped = "TOTAL"
                        html_parts.append(
                            f'  <tr class="{row_cls}"><td>{ri}</td><td>{lbl}</td>'
                            f'<td>{mapped}</td><td>{val_str}</td><td>{raw}</td></tr>')
                    elif st == "matched":
                        mapped = escape(entry.get("rev_type", ""))
                        tracked = "" if entry.get("is_tracked") else ' <span style="color:var(--muted)">(untracked)</span>'
                        html_parts.append(
                            f'  <tr class="{row_cls}"><td>{ri}</td><td>{lbl}</td>'
                            f'<td>{mapped}{tracked}</td><td>{val_str}</td><td>{raw}</td></tr>')
                    elif st == "unmatched_with_value":
                        html_parts.append(
                            f'  <tr class="{row_cls}"><td>{ri}</td><td>{lbl}</td>'
                            f'<td>(no match)</td><td>{val_str}</td><td>{raw}</td></tr>')
                    else:
                        html_parts.append(
                            f'  <tr class="{row_cls}"><td>{ri}</td><td>{lbl}</td>'
                            f'<td></td><td></td><td>{raw}</td></tr>')
                html_parts.append('  </table>')

            # Preview rows (for column detection failures)
            preview_rows = f.get("preview_rows", [])
            if preview_rows:
                html_parts.append('  <div class="preview">')
                for i, cells in enumerate(preview_rows):
                    line = f"row {i:2d}: {[escape(c) for c in cells]}"
                    html_parts.append(line)
                html_parts.append('  </div>')

            html_parts.append('</div>')  # close card

    html_parts.append('</body></html>')

    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(html_parts))


def main():
    parser = argparse.ArgumentParser(
        description="Ground Truth Revenue Diagnostic Report — "
                    "runs the CAFR revenue extraction pipeline in isolation")
    parser.add_argument("--input-dir", default=str(ROOT / "budget-table-extracts"),
                        help="Directory containing *-tables-normalized.json files")
    parser.add_argument("--ontology", default=str(ROOT / "budget-ontology.json"),
                        help="Path to budget-ontology.json")
    parser.add_argument("--municipality", default=None,
                        help="Comma-separated municipality filter (e.g. alexandria,arlington)")
    parser.add_argument("--min-score", type=int, default=50,
                        help="Minimum score threshold for table candidates (default: 50)")
    parser.add_argument("--verbose", action="store_true", default=True,
                        help="Show all rows including unmatched (default: on)")
    parser.add_argument("--quiet", action="store_true", default=False,
                        help="Only show matched rows")
    parser.add_argument("--html", default=None, metavar="PATH",
                        help="Write HTML failure report to this path")
    args = parser.parse_args()

    verbose = not args.quiet

    input_dir = args.input_dir
    ontology_path = args.ontology

    # Load ontology
    if not os.path.exists(ontology_path):
        print(f"Error: ontology file not found: {ontology_path}", file=sys.stderr)
        sys.exit(1)
    with open(ontology_path, "r", encoding="utf-8") as f:
        ontology = json.load(f)
    n_rev_aliases = sum(len(v) for v in ontology.get("revenue_types", {}).values())
    print(f"Loaded ontology: {n_rev_aliases} revenue aliases, "
          f"{len(ontology.get('revenue_hierarchy', {}))} hierarchy parents")

    # Find input files
    if not os.path.isdir(input_dir):
        print(f"Error: input directory not found: {input_dir}", file=sys.stderr)
        sys.exit(1)

    target_munis = None
    if args.municipality:
        target_munis = set(m.strip().lower() for m in args.municipality.split(","))

    input_files = []
    for fname in sorted(os.listdir(input_dir)):
        if fname.endswith("-tables-normalized.json"):
            muni = fname.replace("-tables-normalized.json", "")
            if target_munis and muni not in target_munis:
                continue
            input_files.append((muni, os.path.join(input_dir, fname)))
        elif fname.endswith("-tables.json") and not os.path.exists(
                os.path.join(input_dir, fname.replace("-tables.json",
                                                       "-tables-normalized.json"))):
            muni = fname.replace("-tables.json", "")
            if target_munis and muni not in target_munis:
                continue
            input_files.append((muni, os.path.join(input_dir, fname)))

    if not input_files:
        print("No input files found.", file=sys.stderr)
        sys.exit(1)

    print(f"Processing {len(input_files)} municipalities from {input_dir}")
    print(f"Min score threshold: {args.min_score}")

    # Process each municipality
    total_scored = 0
    total_passed = 0
    total_gt = 0
    all_failures = []

    for muni, filepath in input_files:
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            print(f"\n  {muni}: ERROR loading JSON: {e}")
            continue

        tables = data.get("tables", [])
        n_scored, n_passed, n_gt, failures = report_municipality(
            muni, tables, ontology, args.min_score, verbose)
        total_scored += n_scored
        total_passed += n_passed
        total_gt += n_gt
        all_failures.extend(failures)

    # Final summary
    print(f"\n{'=' * 70}")
    print(f"SUMMARY: {len(input_files)} municipalities, "
          f"{total_scored} tables scored >= {args.min_score}, "
          f"{total_passed} passed column detection, "
          f"{total_gt} produced GT metrics, "
          f"{len(all_failures)} failures")
    print(f"{'=' * 70}")

    # HTML report
    if args.html:
        html_path = args.html
        if not os.path.isabs(html_path):
            html_path = os.path.join(str(ROOT), html_path)
        summary = {
            "n_munis": len(input_files),
            "total_scored": total_scored,
            "total_passed": total_passed,
            "total_gt": total_gt,
            "min_score": args.min_score,
        }
        generate_html_report(all_failures, summary, html_path)
        print(f"HTML failure report written to: {html_path}")


if __name__ == "__main__":
    main()
