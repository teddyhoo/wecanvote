#!/usr/bin/env python3
"""
Extract budget tables from municipal financial disclosure PDFs.

Walks all subdirectories under WECANVOTE, finds financial/budget PDFs,
extracts tables with surrounding page context, and writes per-municipality
HTML output files.

Usage:
    python extract-budget-tables.py [--output-dir OUTPUT] [--max-pages MAX]
                                     [--municipality NAME] [--include-toplevel]
"""

import argparse
import json
import logging
import multiprocessing
import os
import re
import signal
import sys
import time
import traceback
import warnings
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

# Suppress noisy PDF parsing warnings
warnings.filterwarnings("ignore", message=".*FontBBox.*")
logging.getLogger("pdfminer").setLevel(logging.ERROR)
logging.getLogger("pdfplumber").setLevel(logging.ERROR)

import html as html_mod

import pdfplumber

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent.parent
BASE_DIR = ROOT
MUNICIPALITY_CACHE = ROOT / "municipality-cache"
DEFAULT_OUTPUT_DIR = ROOT / "budget-table-extracts"

# ---------------------------------------------------------------------------
# HTML template
# ---------------------------------------------------------------------------

HTML_HEAD = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{
    --bg: #f8f9fa; --fg: #1a1a2e; --accent: #2563eb; --border: #d1d5db;
    --tbl-head: #1e3a5f; --tbl-head-fg: #fff; --tbl-stripe: #eef2f7;
    --tbl-hover: #dbeafe; --card-bg: #fff; --code-bg: #f1f3f5;
  }}
  *, *::before, *::after {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background: var(--bg); color: var(--fg); margin: 0; padding: 0;
    line-height: 1.5;
  }}
  .wrap {{ max-width: 1400px; margin: 0 auto; padding: 1rem 1.5rem; }}
  h1 {{ color: var(--tbl-head); border-bottom: 3px solid var(--accent); padding-bottom: .4rem; }}
  h2 {{ color: var(--tbl-head); margin-top: 2.5rem; border-bottom: 2px solid var(--border); padding-bottom: .3rem; }}
  h3 {{ margin-top: 2rem; }}
  .stats {{ display: flex; gap: 1.5rem; flex-wrap: wrap; margin: 1rem 0; }}
  .stat {{ background: var(--card-bg); border: 1px solid var(--border); border-radius: 8px;
           padding: .6rem 1.2rem; font-size: .95rem; }}
  .stat b {{ color: var(--accent); font-size: 1.3rem; }}

  /* TOC */
  .toc {{ column-count: 2; column-gap: 2rem; font-size: .85rem; margin: 1rem 0 2rem; }}
  @media (max-width: 800px) {{ .toc {{ column-count: 1; }} }}
  .toc a {{ color: var(--accent); text-decoration: none; }}
  .toc a:hover {{ text-decoration: underline; }}
  .toc li {{ margin-bottom: .15rem; break-inside: avoid; }}

  /* Tables */
  .table-card {{
    background: var(--card-bg); border: 1px solid var(--border); border-radius: 8px;
    padding: 1rem 1.25rem; margin: 1.25rem 0; overflow-x: auto;
  }}
  table {{ border-collapse: collapse; width: 100%; font-size: .85rem; }}
  th, td {{ padding: 6px 10px; border: 1px solid var(--border); text-align: left;
            white-space: nowrap; }}
  th {{ background: var(--tbl-head); color: var(--tbl-head-fg); font-weight: 600;
       position: sticky; top: 0; }}
  tr:nth-child(even) {{ background: var(--tbl-stripe); }}
  tr:hover {{ background: var(--tbl-hover); }}
  td:last-child, th:last-child {{ border-right: none; }}
  td:first-child, th:first-child {{ border-left: none; }}

  /* Right-align cells that look numeric */
  td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}

  /* Context blocks */
  details {{ margin: .5rem 0; }}
  summary {{ cursor: pointer; color: var(--accent); font-weight: 500; font-size: .9rem; }}
  details pre {{
    background: var(--code-bg); padding: .75rem 1rem; border-radius: 6px;
    font-size: .8rem; overflow-x: auto; white-space: pre-wrap;
    word-wrap: break-word; max-height: 400px; overflow-y: auto;
  }}
  .label {{ font-weight: 600; color: var(--tbl-head); margin-bottom: .3rem; }}
  .page-ref {{ color: #6b7280; font-size: .8rem; }}

  /* Confidence badges */
  .badge {{
    display: inline-block; padding: 2px 8px; border-radius: 4px;
    font-size: .75rem; font-weight: 600; margin-left: .5rem; vertical-align: middle;
  }}
  .badge-high {{ background: #dcfce7; color: #166534; }}
  .badge-medium {{ background: #fef9c3; color: #854d0e; }}
  .badge-low {{ background: #fee2e2; color: #991b1b; }}
  .strategy-label {{
    display: inline-block; padding: 2px 8px; border-radius: 4px;
    font-size: .72rem; background: #e0e7ff; color: #3730a3;
    margin-left: .4rem; vertical-align: middle;
  }}
  hr {{ border: none; border-top: 1px solid var(--border); margin: 2rem 0; }}

  /* File header */
  .file-header {{
    background: linear-gradient(135deg, #1e3a5f 0%, #2563eb 100%);
    color: #fff; padding: .8rem 1.2rem; border-radius: 8px 8px 0 0;
    margin-top: 2.5rem;
  }}
  .file-header h2 {{ color: #fff; border: none; margin: 0; padding: 0; font-size: 1.1rem; }}
  .file-meta {{ font-size: .8rem; color: #cbd5e1; margin-top: .2rem; }}
</style>
</head>
<body>
<div class="wrap">
"""

HTML_FOOT = """\
</div>
</body>
</html>
"""

# Filename patterns that indicate financial/budget documents
FINANCIAL_PATTERNS = re.compile(
    r"budget|financ|revenue|expenditure|fiscal|adopted.*plan|"
    r"annual.*report|cafr|acfr|appropriation|tax.*rate|"
    r"capital.*improvement|cip|comprehensive.*annual|fund.*balance|"
    r"audit(?!orium)",  # audit but not auditorium
    re.IGNORECASE,
)

# Directories / path segments to skip
SKIP_DIRS = {"meeting-minutes", "text", "__pycache__", ".git", ".venv", "node_modules"}

# Max file size to process (skip very large scanned-image PDFs)
MAX_FILE_SIZE_MB = 200

# Table-detection heuristics — pdfplumber settings
TABLE_SETTINGS = {
    "vertical_strategy": "lines_strict",
    "horizontal_strategy": "lines_strict",
    "snap_tolerance": 5,
    "join_tolerance": 5,
    "min_words_vertical": 2,
    "min_words_horizontal": 2,
}

# Fallback with looser settings for PDFs that use whitespace alignment
TABLE_SETTINGS_LOOSE = {
    "vertical_strategy": "text",
    "horizontal_strategy": "text",
    "snap_tolerance": 5,
    "join_tolerance": 5,
    "min_words_vertical": 2,
    "min_words_horizontal": 2,
}

# Budget-related keywords to look for in table content or surrounding text
# Page classification types
PAGE_FULL_GRID = "FULL_GRID"
PAGE_PARTIAL_GRID = "PARTIAL_GRID"
PAGE_WHITESPACE_TABLE = "WHITESPACE_TABLE"
PAGE_PROSE = "PROSE"

# Pattern for numbers that look like budget/financial figures.
# Must be convincingly financial: requires $ prefix, comma formatting,
# parentheses (accounting negative), or 4+ digits.  Avoids matching
# bare 2-3 digit numbers like "19" or page numbers that appear in prose.
_COMMA_NUM_RE = re.compile(
    r"\$\s*[\d,]+\.?\d*"           # Dollar amounts: $1,234 or $50
    r"|[\d,]*\d{4,}\.?\d*"         # 4+ digit numbers: 2025, 12345, 1,234,567
    r"|\([\d,]+\.?\d*\)"           # Accounting negatives: (500), (1,234)
    r"|[\d,]+\.\d{2}"              # Decimal with 2 places: 45.67, 1,234.56
    r"|\d{1,3}(?:,\d{3})+"         # Comma-formatted: 1,234 or 12,345,678
)

# ---------------------------------------------------------------------------
# Page classification
# ---------------------------------------------------------------------------


def _count_line_elements(page):
    """Count horizontal and vertical ruled lines on a page."""
    h_lines = 0
    v_lines = 0
    try:
        for line in (page.lines or []):
            x0, y0, x1, y1 = line["x0"], line["top"], line["x1"], line["bottom"]
            if abs(y1 - y0) < 2 and abs(x1 - x0) > 20:
                h_lines += 1
            elif abs(x1 - x0) < 2 and abs(y1 - y0) > 20:
                v_lines += 1
        # Also count rect edges that act as lines
        for rect in (page.rects or []):
            w = rect["x1"] - rect["x0"]
            h = rect["bottom"] - rect["top"]
            if h < 2 and w > 20:
                h_lines += 1
            elif w < 2 and h > 20:
                v_lines += 1
    except Exception:
        pass
    return h_lines, v_lines


def _analyze_text_lines(page):
    """Analyze extracted text to count tabular vs. prose lines."""
    text = extract_page_text(page)
    if not text:
        return 0, 0, text
    tabular_lines = 0
    prose_lines = 0
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        num_matches = _COMMA_NUM_RE.findall(line)
        if len(num_matches) >= 2:
            tabular_lines += 1
        elif len(line) > 80 and len(num_matches) < 1:
            prose_lines += 1
    return tabular_lines, prose_lines, text


def classify_page(page):
    """
    Classify a page as FULL_GRID, PARTIAL_GRID, WHITESPACE_TABLE, or PROSE.

    Returns (classification, h_lines, v_lines, tabular_lines, prose_lines).
    """
    h_lines, v_lines = _count_line_elements(page)
    tabular_lines, prose_lines, _text = _analyze_text_lines(page)

    # Full grid: enough ruled lines to form a complete grid
    if h_lines >= 5 and v_lines >= 3:
        # Verify lines_strict actually yields a decent table
        try:
            tables = page.extract_tables(TABLE_SETTINGS)
            if tables:
                largest = max(tables, key=len)
                if len(largest) >= 5:
                    # Check the table covers a meaningful portion of the page
                    return (PAGE_FULL_GRID, h_lines, v_lines,
                            tabular_lines, prose_lines)
        except Exception:
            pass
        # Lines exist but strict extraction failed — partial grid
        if tabular_lines >= 3:
            return (PAGE_PARTIAL_GRID, h_lines, v_lines,
                    tabular_lines, prose_lines)

    # Partial grid: vertical lines exist with tabular data
    if v_lines >= 3 and tabular_lines >= 3:
        return (PAGE_PARTIAL_GRID, h_lines, v_lines,
                tabular_lines, prose_lines)

    # Whitespace table: columnar numeric data, no ruled lines
    # Relaxed: only need 3+ tabular lines and tabular content must dominate prose
    if tabular_lines >= 3 and tabular_lines >= prose_lines:
        return (PAGE_WHITESPACE_TABLE, h_lines, v_lines,
                tabular_lines, prose_lines)

    # Even with more prose than tabular lines, if there's meaningful tabular
    # content (3+ lines), still try extraction — the filter will reject garbage
    if tabular_lines >= 3:
        return (PAGE_WHITESPACE_TABLE, h_lines, v_lines,
                tabular_lines, prose_lines)

    # Everything else is prose
    return (PAGE_PROSE, h_lines, v_lines, tabular_lines, prose_lines)


# ---------------------------------------------------------------------------
# Column boundary auto-detection
# ---------------------------------------------------------------------------


def _cluster_values(values, tolerance, min_cluster_size=0):
    """Cluster a sorted list of floats within tolerance.

    Returns the max value of each cluster (useful for right-aligned columns)
    if min_cluster_size > 0, drops clusters smaller than that threshold.
    """
    if not values:
        return []
    values = sorted(values)
    clusters = [[values[0]]]
    for v in values[1:]:
        if v - clusters[-1][-1] <= tolerance:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    # Filter out tiny clusters (outliers like page footers, single-word anomalies)
    if min_cluster_size > 0:
        clusters = [cl for cl in clusters if len(cl) >= min_cluster_size]
    # Return max of each cluster — for right-aligned numbers, the max is the
    # true column edge (shorter numbers right-align at the same position)
    return [max(cl) for cl in clusters]


def detect_column_boundaries(page):
    """
    Auto-detect column boundary x-positions from word geometry.

    Clusters numeric word right-edges (x1) and text word left-edges (x0)
    to infer column positions for pdfplumber's explicit_vertical_lines.

    Returns sorted list of x-coordinates, or empty list if detection fails.
    """
    try:
        words = page.extract_words(
            x_tolerance=3, y_tolerance=3,
            keep_blank_chars=False, use_text_flow=False
        )
    except Exception:
        return []

    if not words:
        return []

    numeric_right_edges = []
    numeric_left_edges = []
    text_left_edges = []

    for w in words:
        text = w.get("text", "").strip()
        if not text:
            continue
        # Classify as numeric if it matches currency/number pattern
        cleaned = text.replace(",", "").replace("$", "").replace("(", "").replace(")", "").replace("%", "").strip()
        if re.match(r"^\d+\.?\d*$", cleaned) and len(text) >= 2:
            numeric_right_edges.append(w["x1"])
            numeric_left_edges.append(w["x0"])
        elif len(text) >= 2 and not cleaned.replace(".", "").isdigit():
            text_left_edges.append(w["x0"])

    if len(numeric_right_edges) < 3:
        return []

    # Cluster numeric right-edges (numbers right-align within columns).
    # Use wider tolerance (15pt) because column headers (short year numbers
    # like "2022") right-align earlier than longer data values ("14,313,100"),
    # creating a ~10pt gap within the same logical column.
    # Require min 3 members per cluster to filter out page footers/outliers.
    num_clusters = _cluster_values(numeric_right_edges, tolerance=15, min_cluster_size=3)
    # Cluster text left-edges
    text_clusters = _cluster_values(text_left_edges, tolerance=5)

    if len(num_clusters) < 2:
        return []

    # For each numeric cluster, find the minimum left edge (x0) of numbers
    # in that cluster.  This tells us where numbers start (left-most digit).
    sorted_re = sorted(numeric_right_edges)
    num_cluster_left_edges = []
    for cluster_right in num_clusters:
        # Find left edges of numbers whose right edge falls near this cluster
        lefts = [
            numeric_left_edges[j]
            for j, re_val in enumerate(numeric_right_edges)
            if abs(re_val - cluster_right) <= 15
        ]
        num_cluster_left_edges.append(min(lefts) if lefts else cluster_right - 50)

    # Build column boundaries:
    # 1. Left edge of page (leftmost text position)
    # 2. Boundary before first numeric column: midpoint between rightmost
    #    text-only region and leftmost numeric left edge
    # 3. Boundaries between numeric columns: midpoint between right edge
    #    of col N and left edge of col N+1
    # 4. Right edge past last numeric column
    boundaries = []

    # Left boundary: leftmost text position
    if text_clusters:
        boundaries.append(text_clusters[0] - 2)

    # Boundary between description and first numeric column
    first_num_left = num_cluster_left_edges[0]
    # Find rightmost text that's to the left of the first numeric column
    desc_right_edges = [w["x1"] for w in words
                        if w["x1"] < first_num_left + 5
                        and not w.get("text", "").strip().replace(",", "").replace("$", "").replace("(", "").replace(")", "").replace("%", "").strip().replace(".", "").isdigit()]
    if desc_right_edges:
        desc_right = max(desc_right_edges)
        boundaries.append((desc_right + first_num_left) / 2)

    # Boundaries between adjacent numeric columns
    for i in range(len(num_clusters) - 1):
        right_of_current = num_clusters[i]
        left_of_next = num_cluster_left_edges[i + 1]
        boundaries.append((right_of_current + left_of_next) / 2)

    # Right boundary past last numeric column — extend to page edge so
    # pdfplumber doesn't clip the last column
    page_width = float(page.width) if hasattr(page, "width") else 612
    boundaries.append(min(num_clusters[-1] + 30, page_width))

    # Filter out boundaries too close together (< 40pt — roughly 0.5 inch,
    # the minimum useful column width for numeric data like "$1,234,567")
    if boundaries:
        filtered = [boundaries[0]]
        for b in boundaries[1:]:
            if b - filtered[-1] >= 40:
                filtered.append(b)
        boundaries = filtered

    # Cap at 8 columns max (most budget tables have 4-7 columns).
    # If too many boundaries, re-cluster with wider tolerance to merge.
    MAX_COLS = 8
    while len(boundaries) > MAX_COLS + 1 and len(boundaries) > 3:
        # Find the smallest gap between adjacent boundaries and merge
        min_gap = float("inf")
        min_idx = -1
        # Don't merge the first boundary (left edge) or last (right edge)
        for i in range(1, len(boundaries) - 1):
            gap = boundaries[i + 1] - boundaries[i] if i + 1 < len(boundaries) else float("inf")
            gap_left = boundaries[i] - boundaries[i - 1]
            smallest = min(gap, gap_left)
            if smallest < min_gap:
                min_gap = smallest
                min_idx = i
        if min_idx >= 0:
            boundaries.pop(min_idx)
        else:
            break

    return sorted(boundaries)


# ---------------------------------------------------------------------------
# Multi-line row joining
# ---------------------------------------------------------------------------


def join_multiline_rows(table):
    """
    Merge continuation rows into the previous row's description cell.

    A continuation row has text only in column 0 with all other columns
    empty, and the previous row has numeric data.
    """
    if not table or len(table) < 2:
        return table

    result = [table[0]]  # Keep header

    for row in table[1:]:
        if not row:
            result.append(row)
            continue

        # Check if this is a continuation row: text in col 0, rest empty
        has_text_col0 = bool(row[0] and str(row[0]).strip())
        rest_empty = all(
            not cell or not str(cell).strip()
            for cell in row[1:]
        )

        if has_text_col0 and rest_empty and len(result) >= 2:
            prev_row = result[-1]
            # Check the previous row has numeric data
            prev_has_numbers = any(
                cell and _is_numeric_cell(str(cell).strip())
                for cell in prev_row[1:]
            )

            continuation_text = str(row[0]).strip()

            # Guard rails: don't merge section headers or numbered items
            is_section_header = (continuation_text == continuation_text.upper()
                                 and len(continuation_text) > 3
                                 and not any(c.isdigit() for c in continuation_text))
            is_numbered = bool(re.match(r"^(\d+\.|[A-Z]\.)\s", continuation_text))

            if prev_has_numbers and not is_section_header and not is_numbered:
                # Merge into previous row's description
                prev_text = str(prev_row[0] or "").strip()
                prev_row[0] = prev_text + " " + continuation_text
                continue

        result.append(row)

    return result


# ---------------------------------------------------------------------------
# Adaptive table extraction
# ---------------------------------------------------------------------------


def _extract_table_by_words(page, col_boundaries):
    """Extract a table by grouping words into lines and assigning to columns.

    This avoids pdfplumber's table-finding heuristic (which can clip columns)
    by directly reading word positions and placing them into the column grid
    defined by *col_boundaries*.

    Returns a list of rows (each row a list of strings), or empty list.
    """
    try:
        words = page.extract_words(
            x_tolerance=3, y_tolerance=3,
            keep_blank_chars=False, use_text_flow=False,
        )
    except Exception:
        return []

    if not words:
        return []

    n_cols = len(col_boundaries) - 1

    # Group words by line using y-position clustering (tolerance 3pt)
    # Simple rounding loses words on the same visual line with slight y offsets
    # (e.g. subscripts, slight font baseline shifts: 142.3 vs 143.8)
    LINE_Y_TOLERANCE = 3
    sorted_words = sorted(words, key=lambda w: w["top"])
    lines: dict[float, list] = {}
    line_keys: list[float] = []
    for w in sorted_words:
        y = w["top"]
        # Find if this word belongs to an existing line
        placed = False
        for lk in reversed(line_keys[-5:]):  # check recent lines
            if abs(y - lk) <= LINE_Y_TOLERANCE:
                lines[lk].append(w)
                placed = True
                break
        if not placed:
            lines[y] = [w]
            line_keys.append(y)

    table = []
    for _y, line_words in sorted(lines.items()):
        row = [""] * n_cols
        for w in sorted(line_words, key=lambda x: x["x0"]):
            mid_x = (w["x0"] + w["x1"]) / 2
            placed = False
            for ci in range(n_cols):
                if col_boundaries[ci] <= mid_x < col_boundaries[ci + 1]:
                    row[ci] = (row[ci] + " " + w["text"]).strip()
                    placed = True
                    break
            if not placed and mid_x >= col_boundaries[-1]:
                row[-1] = (row[-1] + " " + w["text"]).strip()

        # Keep rows that have at least one non-empty cell
        if any(cell for cell in row):
            table.append(row)

    return table


def extract_tables_adaptive(page, classification):
    """
    Extract tables from a page using a strategy matched to its classification.

    Returns (tables, strategy_used) where strategy_used is a string label.
    """
    page_type = classification[0]

    if page_type == PAGE_FULL_GRID:
        try:
            tables = page.extract_tables(TABLE_SETTINGS)
            if tables:
                return tables, "lines_strict"
        except Exception:
            pass
        return [], "lines_strict"

    if page_type in (PAGE_PARTIAL_GRID, PAGE_WHITESPACE_TABLE):
        # Use line-by-line word extraction with auto-detected column boundaries.
        # This avoids pdfplumber's table-finding heuristic which can clip columns.
        boundaries = detect_column_boundaries(page)
        if boundaries and len(boundaries) >= 3:
            table = _extract_table_by_words(page, boundaries)
            if table and len(table) >= 3:
                return [table], "explicit_columns"

        # Fallback: text-based extraction
        try:
            tables = page.extract_tables(TABLE_SETTINGS_LOOSE)
            if tables:
                return tables, "text_fallback"
        except Exception:
            pass
        return [], "text_fallback"

    # PROSE — skip entirely
    return [], "skipped_prose"


# ---------------------------------------------------------------------------
# Confidence scoring
# ---------------------------------------------------------------------------


def compute_table_confidence(table, strategy):
    """
    Compute a confidence score (0-100) for an extracted table.

    Deductions:
    - Ragged columns (varying column count): -20
    - >40% empty cells: -15
    - <15% numeric density: -15
    - Few rows (<5): -10
    - Text-only strategy: -10
    """
    score = 100
    if not table or len(table) < 2:
        return 0

    # Check column consistency
    col_counts = [len(row) for row in table if row]
    if col_counts:

        count_freq = Counter(col_counts)
        most_common_count, most_common_freq = count_freq.most_common(1)[0]
        consistency = most_common_freq / len(col_counts)
        if consistency < 0.70:
            score -= 20

    # Check empty cell ratio
    total_cells = 0
    empty_cells = 0
    numeric_cells = 0
    for row in table:
        for cell in (row or []):
            total_cells += 1
            text = str(cell).strip() if cell else ""
            if not text:
                empty_cells += 1
            elif _is_numeric_cell(text):
                numeric_cells += 1

    if total_cells > 0:
        if empty_cells / total_cells > 0.40:
            score -= 15
        non_empty = total_cells - empty_cells
        if non_empty > 0 and numeric_cells / non_empty < 0.15:
            score -= 15

    # Few rows
    if len(table) < 5:
        score -= 10

    # Text-only strategy penalty
    if strategy in ("text_fallback",):
        score -= 10

    return max(0, score)


def confidence_label(score):
    """Return HIGH/MEDIUM/LOW label for a confidence score."""
    if score >= 80:
        return "HIGH"
    elif score >= 55:
        return "MEDIUM"
    else:
        return "LOW"


BUDGET_KEYWORDS = re.compile(
    r"revenue|expenditure|appropriat|budget|fund|fiscal|"
    r"general fund|enterprise|capital|debt service|"
    r"property tax|sales tax|transfer|total|balance|"
    r"adopted|proposed|actual|estimated|variance|"
    r"department|salary|personnel|operating|"
    r"beginning balance|ending balance|"
    r"receipts|disbursements|levy|assessment|"
    r"\$\s*[\d,]+",
    re.IGNORECASE,
)


def is_financial_pdf(filepath: Path) -> bool:
    """Check if a PDF filename suggests financial/budget content."""
    return bool(FINANCIAL_PATTERNS.search(filepath.stem))


def should_skip_path(filepath: Path) -> bool:
    """Check if the file is in a directory we should skip."""
    parts = set(filepath.parts)
    return bool(parts & SKIP_DIRS)


_NUM_RE = re.compile(r"^[\s$()]*[\d,]+\.?\d*%?\s*[)]?$")


def _is_numeric_cell(text: str) -> bool:
    """Return True if the cell value looks numeric / currency."""
    return bool(_NUM_RE.match(text.replace(",", "").replace(" ", "")))


def format_table_as_html(table: list[list], table_num: int, label: str = "") -> str:
    """Convert a pdfplumber table (list of lists) to an HTML <table>."""
    if not table or not any(any(cell for cell in row) for row in table):
        return ""

    # Clean cells
    cleaned = []
    for row in table:
        cleaned_row = []
        for cell in row:
            if cell is None:
                cleaned_row.append("")
            else:
                text = re.sub(r"\s+", " ", str(cell)).strip()
                cleaned_row.append(text)
        cleaned.append(cleaned_row)

    if not cleaned:
        return ""

    max_cols = max(len(row) for row in cleaned)
    for row in cleaned:
        while len(row) < max_cols:
            row.append("")

    lines = ["<table>"]

    # Header row
    lines.append("<thead><tr>")
    for cell in cleaned[0]:
        lines.append(f"<th>{html_mod.escape(cell)}</th>")
    lines.append("</tr></thead>")

    # Body rows
    lines.append("<tbody>")
    for row in cleaned[1:]:
        lines.append("<tr>")
        for cell in row:
            cls = ' class="num"' if _is_numeric_cell(cell) else ""
            lines.append(f"<td{cls}>{html_mod.escape(cell)}</td>")
        lines.append("</tr>")
    lines.append("</tbody></table>")

    return "\n".join(lines)


def looks_like_budget_table(table: list[list], page_text: str) -> bool:
    """Heuristic: does the table or its page look budget-related?"""
    if len(table) < 3:
        return False  # Need at least header + separator-ish + data

    # Flatten table text
    table_text = " ".join(
        str(cell) for row in table for cell in row if cell
    )

    # Reject if too text-heavy — prose paragraphs masquerading as tables.
    # Real budget tables have short cells; paragraphs have long ones.
    long_cells = 0
    total_cells = 0
    empty_cells = 0
    numeric_cells = 0
    total_cell_len = 0
    col_counts = []
    for row in table:
        row_non_empty = sum(1 for cell in row if cell and str(cell).strip())
        col_counts.append(len(row))
        for cell in row:
            if cell:
                total_cells += 1
                text = str(cell).strip()
                total_cell_len += len(text)
                if len(text) > 60:
                    long_cells += 1
                # Check for numeric / dollar values
                if re.search(r"^\$?\s*[\d,]+\.?\d*%?$", text.replace(",", "").replace(" ", "")):
                    numeric_cells += 1
                elif re.search(r"\$\s*[\d,]+", text):
                    numeric_cells += 1
            else:
                empty_cells += 1

    if total_cells == 0:
        return False

    # -- Shredded prose detection --
    # If average cell length is very short and there are many columns,
    # this is likely prose split into fake columns.
    # Exception: if numeric density is high (>= 30% of non-empty cells),
    # it's likely a real budget table with imperfect column splitting.
    avg_cell_len = total_cell_len / total_cells if total_cells else 0
    max_cols = max(col_counts) if col_counts else 0
    numeric_density = numeric_cells / total_cells if total_cells else 0
    if avg_cell_len < 12 and max_cols > 6 and numeric_density < 0.30:
        return False

    # If more than 20% of non-empty cells are long text, it's probably prose
    if total_cells > 0 and long_cells / total_cells > 0.20:
        return False

    # -- Minimum numeric density --
    # Require >= 10% of non-empty cells to be numeric
    if total_cells > 0 and numeric_cells / total_cells < 0.10:
        return False

    # Need at least some numeric content in the table itself
    if numeric_cells < 2:
        return False

    # -- Column consistency --
    # Require >= 70% of rows to have the same column count
    if col_counts:

        count_freq = Counter(col_counts)
        _most_common_count, most_common_freq = count_freq.most_common(1)[0]
        if most_common_freq / len(col_counts) < 0.70:
            return False

    combined = table_text + " " + (page_text or "")
    matches = BUDGET_KEYWORDS.findall(combined)
    return len(matches) >= 2


def extract_page_text(page) -> str:
    """Extract text from a pdfplumber page, return empty string on failure."""
    try:
        text = page.extract_text() or ""
        return text.strip()
    except Exception:
        return ""


def find_table_label(page_text: str, table_bbox: tuple | None) -> str:
    """Try to find a label/title for the table from surrounding text."""
    if not page_text:
        return ""

    # Common patterns for table titles in budget documents
    label_patterns = [
        r"(?:Table|Exhibit|Schedule|Figure|Statement)\s+[\dA-Z][\w.-]*[:\s]+([^\n]+)",
        r"(?:SCHEDULE|TABLE|EXHIBIT)\s+[\dA-Z][\w.-]*\s*[-–—:]\s*([^\n]+)",
        r"^([A-Z][A-Z\s&/,()-]{5,80})$",  # All-caps headings
    ]
    for pattern in label_patterns:
        m = re.search(pattern, page_text, re.MULTILINE)
        if m:
            label = m.group(0).strip() if m.lastindex == 0 else m.group(0).strip()
            if len(label) < 120:
                return label

    return ""


PDF_TIMEOUT_SECONDS = 360  # 6 minutes per PDF
MAX_PAGES_HARD_CAP = 800   # never scan more than this many pages


class _PdfTimeout(Exception):
    pass


def _timeout_handler(signum, frame):
    raise _PdfTimeout("PDF processing timed out")


def process_pdf(pdf_path: Path, max_pages: int = 0) -> dict:
    """
    Process a single PDF and extract budget tables.

    Returns a dict with:
        - file: str path
        - municipality: str
        - tables: list of table dicts
        - audit: list of per-page audit dicts
        - error: str or None
    """
    result = {
        "file": str(pdf_path),
        "municipality": "",
        "tables": [],
        "audit": [],
        "error": None,
        "pages_scanned": 0,
    }

    # Determine municipality from path
    try:
        rel = pdf_path.relative_to(MUNICIPALITY_CACHE)
        result["municipality"] = rel.parts[0] if rel.parts else "unknown"
    except ValueError:
        # Top-level file
        result["municipality"] = "top-level"

    # Set a per-PDF alarm timeout (Unix only)
    old_handler = None
    try:
        old_handler = signal.signal(signal.SIGALRM, _timeout_handler)
        signal.alarm(PDF_TIMEOUT_SECONDS)
    except (OSError, AttributeError):
        pass  # Windows or non-main-thread — skip alarm

    try:
        pdf = pdfplumber.open(str(pdf_path))
    except _PdfTimeout:
        result["error"] = f"Timed out opening PDF ({PDF_TIMEOUT_SECONDS}s)"
        return result
    except Exception as e:
        result["error"] = f"Failed to open: {e}"
        return result

    try:
        pages = pdf.pages
        total_pages = len(pages)
        if max_pages > 0:
            pages = pages[:max_pages]
        # Hard cap to prevent extremely long runs
        if len(pages) > MAX_PAGES_HARD_CAP:
            pages = pages[:MAX_PAGES_HARD_CAP]

        result["pages_scanned"] = len(pages)

        for i, page in enumerate(pages):
            page_num = i + 1  # 1-indexed

            # Classify the page
            classification = classify_page(page)
            page_type = classification[0]

            # Build per-page audit record
            page_audit = {
                "page": page_num,
                "classification": page_type,
                "h_lines": classification[1],
                "v_lines": classification[2],
                "tabular_lines": classification[3],
                "prose_lines": classification[4],
                "strategy": "none",
                "tables_found": 0,
                "tables_kept": 0,
                "column_boundaries": [],
                "confidence_scores": [],
                "anomalies": [],
            }

            # Use adaptive extraction
            tables, strategy = extract_tables_adaptive(page, classification)
            page_audit["strategy"] = strategy

            # Record column boundaries if detected
            if page_type in (PAGE_PARTIAL_GRID, PAGE_WHITESPACE_TABLE):
                page_audit["column_boundaries"] = detect_column_boundaries(page)

            if not tables:
                # Flag pages with numeric content but no tables extracted
                if classification[3] >= 3 and page_type != PAGE_PROSE:
                    page_audit["anomalies"].append(
                        "numeric_content_no_tables"
                    )
                result["audit"].append(page_audit)
                continue

            page_audit["tables_found"] = len(tables)
            page_text = extract_page_text(page)

            for t_idx, table in enumerate(tables):
                if not table or len(table) < 2:
                    continue  # Skip single-row "tables"

                # Apply multi-line row joining
                table = join_multiline_rows(table)

                # Compute confidence
                conf_score = compute_table_confidence(table, strategy)
                conf_lbl = confidence_label(conf_score)

                # Check if it looks budget-related
                if not looks_like_budget_table(table, page_text):
                    page_audit["anomalies"].append(
                        f"table_{t_idx+1}_rejected_by_filter"
                    )
                    continue

                page_audit["tables_kept"] += 1
                page_audit["confidence_scores"].append(conf_score)

                # Get context: page before and page after
                prev_text = ""
                next_text = ""
                if i > 0:
                    try:
                        prev_text = extract_page_text(pdf.pages[i - 1])
                    except Exception:
                        pass
                if i + 1 < total_pages:
                    try:
                        next_text = extract_page_text(pdf.pages[i + 1])
                    except Exception:
                        pass

                label = find_table_label(page_text, None)

                table_html = format_table_as_html(
                    table, t_idx + 1, label=""
                )
                if not table_html:
                    continue

                result["tables"].append({
                    "page": page_num,
                    "total_pages": total_pages,
                    "table_index": t_idx + 1,
                    "label": label,
                    "table_html": table_html,
                    "page_text": page_text[:3000],  # Truncate very long pages
                    "prev_page_text": prev_text[:3000],
                    "next_page_text": next_text[:3000],
                    "strategy": strategy,
                    "confidence": conf_score,
                    "confidence_label": conf_lbl,
                    "raw_headers": table[0] if table else [],
                    "raw_rows": table[1:] if len(table) > 1 else [],
                })

            result["audit"].append(page_audit)

    except _PdfTimeout:
        result["error"] = f"Timed out after {PDF_TIMEOUT_SECONDS}s ({result['pages_scanned']} pages scanned before timeout)"
    except Exception as e:
        result["error"] = f"Error processing: {e}"
    finally:
        pdf.close()
        # Cancel alarm and restore handler
        try:
            signal.alarm(0)
            if old_handler is not None:
                signal.signal(signal.SIGALRM, old_handler)
        except (OSError, AttributeError):
            pass

    return result


def collect_pdfs(base: Path, municipality: str = None, include_toplevel: bool = False) -> list[Path]:
    """Collect all financial/budget PDFs to process."""
    pdfs = []

    # Municipality cache PDFs
    if municipality:
        search_dirs = [MUNICIPALITY_CACHE / municipality]
    else:
        search_dirs = [d for d in MUNICIPALITY_CACHE.iterdir() if d.is_dir()] if MUNICIPALITY_CACHE.exists() else []

    for muni_dir in search_dirs:
        for root, dirs, files in os.walk(muni_dir):
            root_path = Path(root)
            # Skip unwanted directories
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]

            for f in files:
                if not f.lower().endswith(".pdf"):
                    continue
                fp = root_path / f
                if is_financial_pdf(fp):
                    # Check file size
                    try:
                        size_mb = fp.stat().st_size / (1024 * 1024)
                        if size_mb <= MAX_FILE_SIZE_MB:
                            pdfs.append(fp)
                    except OSError:
                        pass

    # Top-level PDFs
    if include_toplevel:
        for f in base.iterdir():
            if f.is_file() and f.suffix.lower() == ".pdf" and is_financial_pdf(f):
                try:
                    size_mb = f.stat().st_size / (1024 * 1024)
                    if size_mb <= MAX_FILE_SIZE_MB:
                        pdfs.append(f)
                except OSError:
                    pass

    return sorted(pdfs)


def write_municipality_html(
    municipality: str, results: list[dict], output_dir: Path
) -> Path:
    """Write all extracted tables for a municipality to an HTML file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{municipality}-budget-tables.html"

    muni_title = municipality.replace("-", " ").title()
    total_tables = sum(len(r["tables"]) for r in results)
    files_with_tables = sum(1 for r in results if r["tables"])
    files_with_errors = sum(1 for r in results if r["error"])
    esc = html_mod.escape

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(HTML_HEAD.format(title=f"Budget Tables — {muni_title}"))

        f.write(f"<h1>Budget Table Extractions: {esc(muni_title)}</h1>\n")
        f.write('<div class="stats">\n')
        f.write(f'  <div class="stat">Extraction date<br><b>{time.strftime("%Y-%m-%d %H:%M")}</b></div>\n')
        f.write(f'  <div class="stat">Files scanned<br><b>{len(results)}</b></div>\n')
        f.write(f'  <div class="stat">Files with tables<br><b>{files_with_tables}</b></div>\n')
        f.write(f'  <div class="stat">Tables extracted<br><b>{total_tables:,}</b></div>\n')
        if files_with_errors:
            f.write(f'  <div class="stat">Errors<br><b>{files_with_errors}</b></div>\n')
        f.write('</div>\n<hr>\n')

        # Table of contents
        if total_tables > 0:
            f.write("<h2>Table of Contents</h2>\n")
            f.write('<ol class="toc">\n')
            toc_idx = 0
            for result in results:
                if not result["tables"]:
                    continue
                filename = esc(Path(result["file"]).name)
                for tbl in result["tables"]:
                    toc_idx += 1
                    label = esc(tbl["label"] or f"Table {tbl['table_index']}")
                    f.write(
                        f'<li><a href="#table-{toc_idx}">{filename} — p.{tbl["page"]} — {label}</a></li>\n'
                    )
            f.write("</ol>\n<hr>\n")

        # Each file's tables
        toc_idx = 0
        for result in results:
            if not result["tables"]:
                continue

            filename = esc(Path(result["file"]).name)
            rel_path = esc(result["file"])
            # Build a relative link from the output dir to the original PDF
            try:
                pdf_rel = os.path.relpath(result["file"], str(output_dir))
            except ValueError:
                pdf_rel = result["file"]
            pdf_link = html_mod.escape(pdf_rel).replace(" ", "%20")

            f.write('<div class="file-header">\n')
            f.write(f'  <h2>Source: <a href="{pdf_link}" style="color:#fff;text-decoration:underline">{filename}</a></h2>\n')
            f.write(f'  <div class="file-meta">{rel_path} &mdash; {result["pages_scanned"]} pages scanned</div>\n')
            f.write("</div>\n")

            for tbl in result["tables"]:
                toc_idx += 1
                label = esc(tbl["label"] or f"Table {tbl['table_index']}")
                page_link = f'{pdf_link}#page={tbl["page"]}'

                f.write(f'<h3 id="table-{toc_idx}"><a href="{page_link}">Page {tbl["page"]}/{tbl["total_pages"]}</a> &mdash; {label}</h3>\n')

                # Previous page context
                if tbl["prev_page_text"]:
                    f.write(f'<details><summary>Context: Previous page text (p.{tbl["page"] - 1})</summary>\n')
                    f.write(f"<pre>{esc(tbl['prev_page_text'])}</pre>\n</details>\n")

                # The table itself — with confidence badge and strategy label
                conf_lbl = tbl.get("confidence_label", "")
                conf_score = tbl.get("confidence", 0)
                strategy = tbl.get("strategy", "")
                badge_cls = {"HIGH": "badge-high", "MEDIUM": "badge-medium", "LOW": "badge-low"}.get(conf_lbl, "badge-low")
                badge_html = f'<span class="badge {badge_cls}">{conf_lbl} ({conf_score})</span>' if conf_lbl else ""
                strat_html = f'<span class="strategy-label">{esc(strategy)}</span>' if strategy else ""

                f.write(f'<div class="table-card">\n')
                f.write(f'<div class="label">Page {tbl["page"]} table {badge_html} {strat_html}</div>\n')
                f.write(tbl["table_html"])
                f.write("\n</div>\n")

                # Current page text
                if tbl["page_text"]:
                    f.write(f'<details><summary>Full page text (p.{tbl["page"]})</summary>\n')
                    f.write(f"<pre>{esc(tbl['page_text'])}</pre>\n</details>\n")

                # Next page context
                if tbl["next_page_text"]:
                    f.write(f'<details><summary>Context: Next page text (p.{tbl["page"] + 1})</summary>\n')
                    f.write(f"<pre>{esc(tbl['next_page_text'])}</pre>\n</details>\n")

                f.write("<hr>\n")

        # Error summary
        errors = [r for r in results if r["error"]]
        if errors:
            f.write("<h2>Errors</h2>\n<ul>\n")
            for r in errors:
                f.write(f"<li><code>{esc(Path(r['file']).name)}</code>: {esc(r['error'])}</li>\n")
            f.write("</ul>\n")

        f.write(HTML_FOOT)

    return out_path


def write_municipality_json(
    municipality: str, results: list[dict], output_dir: Path
) -> Path:
    """Write structured JSON for a municipality's extracted tables.

    Emits a JSON file with raw table data (headers + rows) suitable for
    downstream normalization and analysis. HTML rendering is stripped;
    only structured cell data is kept.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{municipality}-tables.json"

    json_tables = []
    for result in results:
        for tbl in result["tables"]:
            json_tables.append({
                "source_file": result["file"],
                "municipality": municipality,
                "page": tbl["page"],
                "total_pages": tbl["total_pages"],
                "table_index": tbl["table_index"],
                "label": tbl["label"],
                "strategy": tbl["strategy"],
                "confidence": tbl["confidence"],
                "confidence_label": tbl["confidence_label"],
                "raw_headers": tbl.get("raw_headers", []),
                "raw_rows": tbl.get("raw_rows", []),
                "page_text": tbl.get("page_text", ""),
                "prev_page_text": tbl.get("prev_page_text", ""),
                "next_page_text": tbl.get("next_page_text", ""),
            })

    output_data = {
        "municipality": municipality,
        "extraction_date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "files_scanned": len(results),
        "files_with_tables": sum(1 for r in results if r["tables"]),
        "total_tables": len(json_tables),
        "errors": [
            {"file": r["file"], "error": r["error"]}
            for r in results if r["error"]
        ],
        "tables": json_tables,
    }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    return out_path


def write_audit_html(
    municipality: str, results: list[dict], output_dir: Path
) -> Path:
    """Write a diagnostic audit report for a municipality."""
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{municipality}-budget-tables-audit.html"

    muni_title = municipality.replace("-", " ").title()
    esc = html_mod.escape

    # Aggregate audit data across all PDFs
    all_audits = []
    for r in results:
        for a in r.get("audit", []):
            a["file"] = Path(r["file"]).name
            all_audits.append(a)

    # Count page classifications
    from collections import Counter
    type_counts = Counter(a["classification"] for a in all_audits)
    strategy_counts = Counter(a["strategy"] for a in all_audits)

    # Anomalies
    anomaly_pages = []
    for a in all_audits:
        for anom in a.get("anomalies", []):
            anomaly_pages.append((a["file"], a["page"], anom))

    # Pages with numeric content but no tables
    missed_pages = [
        (a["file"], a["page"], a["tabular_lines"])
        for a in all_audits
        if "numeric_content_no_tables" in a.get("anomalies", [])
    ]

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(HTML_HEAD.format(title=f"Audit Report — {muni_title}"))

        f.write(f"<h1>Extraction Audit: {esc(muni_title)}</h1>\n")
        f.write(f'<p>Generated: {time.strftime("%Y-%m-%d %H:%M")}</p>\n')

        # Page type distribution
        f.write("<h2>Page Classification Distribution</h2>\n")
        f.write('<div class="table-card"><table>\n')
        f.write("<thead><tr><th>Page Type</th><th>Count</th><th>%</th></tr></thead>\n<tbody>\n")
        total_audited = len(all_audits) or 1
        for ptype in [PAGE_FULL_GRID, PAGE_PARTIAL_GRID, PAGE_WHITESPACE_TABLE, PAGE_PROSE]:
            cnt = type_counts.get(ptype, 0)
            pct = cnt / total_audited * 100
            f.write(f'<tr><td>{esc(ptype)}</td><td class="num">{cnt}</td>'
                    f'<td class="num">{pct:.1f}%</td></tr>\n')
        f.write("</tbody></table></div>\n")

        # Strategy distribution
        f.write("<h2>Extraction Strategy Distribution</h2>\n")
        f.write('<div class="table-card"><table>\n')
        f.write("<thead><tr><th>Strategy</th><th>Count</th><th>%</th></tr></thead>\n<tbody>\n")
        for strat, cnt in strategy_counts.most_common():
            pct = cnt / total_audited * 100
            f.write(f'<tr><td>{esc(strat)}</td><td class="num">{cnt}</td>'
                    f'<td class="num">{pct:.1f}%</td></tr>\n')
        f.write("</tbody></table></div>\n")

        # Anomalies
        if anomaly_pages:
            f.write(f"<h2>Flagged Anomalies ({len(anomaly_pages)})</h2>\n")
            f.write('<div class="table-card"><table>\n')
            f.write("<thead><tr><th>File</th><th>Page</th><th>Anomaly</th></tr></thead>\n<tbody>\n")
            for fname, pg, anom in anomaly_pages:
                f.write(f'<tr><td>{esc(fname)}</td><td class="num">{pg}</td>'
                        f'<td>{esc(anom)}</td></tr>\n')
            f.write("</tbody></table></div>\n")

        # Potential misses
        if missed_pages:
            f.write(f"<h2>Potential Missed Tables ({len(missed_pages)} pages)</h2>\n")
            f.write("<p>Pages with numeric content but no tables extracted:</p>\n")
            f.write('<div class="table-card"><table>\n')
            f.write("<thead><tr><th>File</th><th>Page</th><th>Tabular Lines</th></tr></thead>\n<tbody>\n")
            for fname, pg, tl in missed_pages:
                f.write(f'<tr><td>{esc(fname)}</td><td class="num">{pg}</td>'
                        f'<td class="num">{tl}</td></tr>\n')
            f.write("</tbody></table></div>\n")

        # Detailed per-page log (collapsible)
        f.write("<h2>Detailed Page Log</h2>\n")
        f.write("<details><summary>Show all page classifications</summary>\n")
        f.write('<div class="table-card"><table>\n')
        f.write("<thead><tr><th>File</th><th>Page</th><th>Type</th><th>Strategy</th>"
                "<th>H-Lines</th><th>V-Lines</th><th>Tab Lines</th>"
                "<th>Found</th><th>Kept</th><th>Confidence</th></tr></thead>\n<tbody>\n")
        for a in all_audits:
            confs = ", ".join(str(s) for s in a.get("confidence_scores", []))
            f.write(
                f'<tr><td>{esc(a.get("file", ""))}</td>'
                f'<td class="num">{a["page"]}</td>'
                f'<td>{esc(a["classification"])}</td>'
                f'<td>{esc(a["strategy"])}</td>'
                f'<td class="num">{a["h_lines"]}</td>'
                f'<td class="num">{a["v_lines"]}</td>'
                f'<td class="num">{a["tabular_lines"]}</td>'
                f'<td class="num">{a["tables_found"]}</td>'
                f'<td class="num">{a["tables_kept"]}</td>'
                f'<td>{esc(confs)}</td></tr>\n'
            )
        f.write("</tbody></table></div>\n</details>\n")

        f.write(HTML_FOOT)

    return out_path


def _worker_fn(pdf_path, max_pages, result_file):
    """Target function for subprocess — runs process_pdf and writes result to a temp file.

    Uses file-based IPC instead of a multiprocessing.Queue to avoid the classic
    deadlock where queue.put() blocks because the pipe buffer is full and nobody
    is draining it (the parent is stuck in proc.join()).
    """
    try:
        result = process_pdf(pdf_path, max_pages)
        import tempfile, json as _json
        with open(result_file, "w") as f:
            _json.dump(result, f)
    except Exception as e:
        import json as _json
        with open(result_file, "w") as f:
            _json.dump({
                "file": str(pdf_path),
                "municipality": "",
                "tables": [],
                "audit": [],
                "error": f"Worker crash: {e}",
                "pages_scanned": 0,
            }, f)


def _run_with_timeout(pdf_path: Path, max_pages: int, muni: str) -> dict:
    """Run process_pdf in a subprocess with a hard kill timeout.

    Uses a temp file for IPC to avoid queue pipe-buffer deadlock on macOS
    (where multiprocessing uses 'spawn' and queue.put() can block indefinitely
    if the result is larger than the OS pipe buffer, ~64KB).
    """
    import tempfile
    # Create temp file for result transfer
    fd, result_file = tempfile.mkstemp(suffix=".json", prefix="budget_extract_")
    os.close(fd)

    proc = multiprocessing.Process(
        target=_worker_fn, args=(pdf_path, max_pages, result_file)
    )
    proc.start()
    proc.join(timeout=PDF_TIMEOUT_SECONDS)

    if proc.is_alive():
        proc.terminate()
        proc.join(timeout=5)
        if proc.is_alive():
            proc.kill()
            proc.join(timeout=5)
        try:
            os.unlink(result_file)
        except OSError:
            pass
        return {
            "file": str(pdf_path),
            "municipality": muni,
            "tables": [],
            "audit": [],
            "error": f"Killed after {PDF_TIMEOUT_SECONDS}s timeout",
            "pages_scanned": 0,
        }

    # Read result from temp file
    try:
        with open(result_file, "r") as f:
            result = json.load(f)
        if not result.get("municipality"):
            result["municipality"] = muni
        return result
    except (json.JSONDecodeError, FileNotFoundError, OSError) as e:
        return {
            "file": str(pdf_path),
            "municipality": muni,
            "tables": [],
            "audit": [],
            "error": f"Worker exited without valid results: {e}",
            "pages_scanned": 0,
        }
    finally:
        try:
            os.unlink(result_file)
        except OSError:
            pass


def main():
    parser = argparse.ArgumentParser(
        description="Extract budget tables from municipal financial PDFs"
    )
    parser.add_argument(
        "--output-dir", "-o",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory for markdown files",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=0,
        help="Max pages to scan per PDF (0 = all pages)",
    )
    parser.add_argument(
        "--municipality", "-m",
        type=str,
        default=None,
        help="Process only this municipality (subdirectory name)",
    )
    parser.add_argument(
        "--include-toplevel",
        action="store_true",
        help="Also process top-level PDFs in the WECANVOTE directory",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Limit total PDFs to process (0 = no limit, useful for testing)",
    )
    args = parser.parse_args()

    print(f"Collecting financial PDFs...")
    pdfs = collect_pdfs(
        BASE_DIR,
        municipality=args.municipality,
        include_toplevel=args.include_toplevel,
    )

    if args.limit > 0:
        pdfs = pdfs[: args.limit]

    print(f"Found {len(pdfs)} financial/budget PDFs to process")
    if not pdfs:
        print("No PDFs found. Check the directory structure.")
        sys.exit(0)

    # Group by municipality
    by_muni: dict[str, list[Path]] = {}
    for p in pdfs:
        try:
            rel = p.relative_to(MUNICIPALITY_CACHE)
            muni = rel.parts[0]
        except ValueError:
            muni = "top-level"
        by_muni.setdefault(muni, []).append(p)

    print(f"Municipalities: {', '.join(sorted(by_muni.keys()))}")
    print()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    # Write a summary index
    all_stats = {}

    for muni, muni_pdfs in sorted(by_muni.items()):
        print(f"{'='*60}")
        print(f"Processing: {muni} ({len(muni_pdfs)} PDFs)")
        print(f"{'='*60}")

        results = []
        start = time.time()

        # Process PDFs with hard per-PDF timeout via multiprocessing
        for i, pdf in enumerate(muni_pdfs, 1):
            result = _run_with_timeout(pdf, args.max_pages, muni)
            results.append(result)
            n_tables = len(result["tables"])
            status = f"{n_tables} tables" if n_tables else "no budget tables"
            if result["error"]:
                status += f" (ERROR: {result['error'][:80]})"
            print(f"  [{i}/{len(muni_pdfs)}] {pdf.name}: {status}", flush=True)

        elapsed = time.time() - start
        total_tables = sum(len(r["tables"]) for r in results)
        files_with_tables = sum(1 for r in results if r["tables"])

        print(f"\n  -> {total_tables} budget tables from {files_with_tables}/{len(muni_pdfs)} files ({elapsed:.1f}s)")

        if total_tables > 0 or any(r["error"] for r in results):
            out_path = write_municipality_html(muni, results, args.output_dir)
            print(f"  -> Written to: {out_path}")

            json_path = write_municipality_json(muni, results, args.output_dir)
            print(f"  -> JSON data: {json_path}")

        # Write audit report
        audit_path = write_audit_html(muni, results, args.output_dir)
        print(f"  -> Audit report: {audit_path}")

        all_stats[muni] = {
            "pdfs_scanned": len(muni_pdfs),
            "files_with_tables": files_with_tables,
            "total_tables": total_tables,
            "errors": sum(1 for r in results if r["error"]),
        }
        print()

    # Write summary index as HTML
    index_path = args.output_dir / "index.html"
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(HTML_HEAD.format(title="Budget Table Extraction Index"))
        f.write(f"<h1>Budget Table Extraction Index</h1>\n")
        f.write(f'<div class="stats">\n')
        f.write(f'  <div class="stat">Run date<br><b>{time.strftime("%Y-%m-%d %H:%M")}</b></div>\n')
        f.write("</div>\n")
        f.write('<div class="table-card">\n<table>\n')
        f.write("<thead><tr><th>Municipality</th><th>PDFs Scanned</th>"
                "<th>Files w/ Tables</th><th>Tables Extracted</th><th>Errors</th></tr></thead>\n")
        f.write("<tbody>\n")
        grand_pdfs = grand_files = grand_tables = grand_errors = 0
        for muni, stats in sorted(all_stats.items()):
            muni_title = html_mod.escape(muni.replace("-", " ").title())
            link = f"{muni}-budget-tables.html"
            f.write(
                f'<tr><td><a href="{link}">{muni_title}</a></td>'
                f'<td class="num">{stats["pdfs_scanned"]}</td>'
                f'<td class="num">{stats["files_with_tables"]}</td>'
                f'<td class="num">{stats["total_tables"]:,}</td>'
                f'<td class="num">{stats["errors"]}</td></tr>\n'
            )
            grand_pdfs += stats["pdfs_scanned"]
            grand_files += stats["files_with_tables"]
            grand_tables += stats["total_tables"]
            grand_errors += stats["errors"]
        f.write(
            f'<tr style="font-weight:700"><td>Total</td>'
            f'<td class="num">{grand_pdfs}</td>'
            f'<td class="num">{grand_files}</td>'
            f'<td class="num">{grand_tables:,}</td>'
            f'<td class="num">{grand_errors}</td></tr>\n'
        )
        f.write("</tbody></table>\n</div>\n")
        f.write(HTML_FOOT)

    print(f"{'='*60}")
    print(f"DONE. Index written to: {index_path}")
    print(f"Total: {grand_pdfs} PDFs scanned, {grand_tables} budget tables extracted")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
