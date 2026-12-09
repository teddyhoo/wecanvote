#!/usr/bin/env python3
"""
Organize extracted budget tables into a browsable HTML directory structure.

Replaces monolithic HTML files with per-table pages organized by municipality,
date, and document type.

Usage:
    python organize-budget-html.py --input-dir budget-table-extracts/ \
        --output-dir budget-table-extracts/
"""

import argparse
import html as html_mod
import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


# ---------------------------------------------------------------------------
# Shared CSS (extracted from extract-budget-tables.py HTML_HEAD)
# ---------------------------------------------------------------------------

SHARED_CSS = """\
:root {
  --bg: #f8f9fa; --fg: #1a1a2e; --accent: #2563eb; --border: #d1d5db;
  --tbl-head: #1e3a5f; --tbl-head-fg: #fff; --tbl-stripe: #eef2f7;
  --tbl-hover: #dbeafe; --card-bg: #fff; --code-bg: #f1f3f5;
}
*, *::before, *::after { box-sizing: border-box; }
body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  background: var(--bg); color: var(--fg); margin: 0; padding: 0;
  line-height: 1.5;
}
.wrap { max-width: 1400px; margin: 0 auto; padding: 1rem 1.5rem; }
h1 { color: var(--tbl-head); border-bottom: 3px solid var(--accent); padding-bottom: .4rem; }
h2 { color: var(--tbl-head); margin-top: 2.5rem; border-bottom: 2px solid var(--border); padding-bottom: .3rem; }
h3 { margin-top: 2rem; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.stats { display: flex; gap: 1.5rem; flex-wrap: wrap; margin: 1rem 0; }
.stat { background: var(--card-bg); border: 1px solid var(--border); border-radius: 8px;
        padding: .6rem 1.2rem; font-size: .95rem; }
.stat b { color: var(--accent); font-size: 1.3rem; }
.breadcrumb { font-size: .85rem; color: #6b7280; margin-bottom: 1rem; }
.breadcrumb a { color: var(--accent); }

/* Tables */
.table-card {
  background: var(--card-bg); border: 1px solid var(--border); border-radius: 8px;
  padding: 1rem 1.25rem; margin: 1.25rem 0; overflow-x: auto;
}
table { border-collapse: collapse; width: 100%; font-size: .85rem; }
th, td { padding: 6px 10px; border: 1px solid var(--border); text-align: left;
         white-space: nowrap; }
th { background: var(--tbl-head); color: var(--tbl-head-fg); font-weight: 600;
     position: sticky; top: 0; }
tr:nth-child(even) { background: var(--tbl-stripe); }
tr:hover { background: var(--tbl-hover); }
td:last-child, th:last-child { border-right: none; }
td:first-child, th:first-child { border-left: none; }
td.num { text-align: right; font-variant-numeric: tabular-nums; }

/* Context blocks */
details { margin: .5rem 0; }
summary { cursor: pointer; color: var(--accent); font-weight: 500; font-size: .9rem; }
details pre {
  background: var(--code-bg); padding: .75rem 1rem; border-radius: 6px;
  font-size: .8rem; overflow-x: auto; white-space: pre-wrap;
  word-wrap: break-word; max-height: 400px; overflow-y: auto;
}
.label { font-weight: 600; color: var(--tbl-head); margin-bottom: .3rem; }
.page-ref { color: #6b7280; font-size: .8rem; }

/* Badges */
.badge {
  display: inline-block; padding: 2px 8px; border-radius: 4px;
  font-size: .75rem; font-weight: 600; margin-left: .5rem; vertical-align: middle;
}
.badge-high { background: #dcfce7; color: #166534; }
.badge-medium { background: #fef9c3; color: #854d0e; }
.badge-low { background: #fee2e2; color: #991b1b; }
.strategy-label {
  display: inline-block; padding: 2px 8px; border-radius: 4px;
  font-size: .72rem; background: #e0e7ff; color: #3730a3;
  margin-left: .4rem; vertical-align: middle;
}

/* Navigation */
.nav-bar {
  display: flex; gap: 1rem; align-items: center;
  padding: .5rem 0; margin: .5rem 0; font-size: .85rem;
}
.nav-bar a { padding: 4px 12px; border: 1px solid var(--border);
             border-radius: 4px; background: var(--card-bg); }
.nav-bar a:hover { background: var(--tbl-hover); }

/* Doc list */
.doc-list { list-style: none; padding: 0; }
.doc-list li { padding: .4rem 0; border-bottom: 1px solid var(--border); }
.doc-list .count { color: #6b7280; font-size: .85rem; margin-left: .5rem; }

/* Year group */
.year-group { margin: 1.5rem 0; }
.year-group h3 { margin-top: .5rem; }

hr { border: none; border-top: 1px solid var(--border); margin: 2rem 0; }
"""


_NUM_CELL_RE = re.compile(r"^[\s$()]*[\d,]+\.?\d*%?\s*[)]?$")


def _is_numeric_cell(text: str) -> bool:
    """Return True if cell looks numeric/currency."""
    return bool(_NUM_CELL_RE.match(text.replace(",", "").replace(" ", "")))


def render_table_html(raw_headers: list, raw_rows: list[list]) -> str:
    """Render an HTML <table> from raw headers and rows."""
    if not raw_headers and not raw_rows:
        return ""

    esc = html_mod.escape

    # Determine max column count
    all_rows = [raw_headers] + raw_rows if raw_headers else raw_rows
    max_cols = max((len(row) for row in all_rows), default=0)
    if max_cols == 0:
        return ""

    lines = ["<table>"]

    # Header
    if raw_headers:
        lines.append("<thead><tr>")
        for cell in raw_headers:
            text = re.sub(r"\s+", " ", str(cell or "")).strip()
            lines.append(f"<th>{esc(text)}</th>")
        # Pad if needed
        for _ in range(max_cols - len(raw_headers)):
            lines.append("<th></th>")
        lines.append("</tr></thead>")

    # Body
    lines.append("<tbody>")
    for row in raw_rows:
        lines.append("<tr>")
        for cell in row:
            text = re.sub(r"\s+", " ", str(cell or "")).strip()
            cls = ' class="num"' if _is_numeric_cell(text) else ""
            lines.append(f"<td{cls}>{esc(text)}</td>")
        # Pad if needed
        for _ in range(max_cols - len(row)):
            lines.append("<td></td>")
        lines.append("</tr>")
    lines.append("</tbody></table>")

    return "\n".join(lines)


def html_page(title: str, body: str, css_path: str = "../../style.css") -> str:
    """Wrap body HTML in a full page with linked CSS."""
    return f"""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html_mod.escape(title)}</title>
<link rel="stylesheet" href="{css_path}">
</head>
<body>
<div class="wrap">
{body}
</div>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Filename classification
# ---------------------------------------------------------------------------

def decode_filename(name: str) -> str:
    """Decode URL-encoded filenames."""
    # Handle _20 as space (common in some scrapers)
    decoded = name.replace("_20", " ")
    # Handle standard URL encoding
    decoded = urllib.parse.unquote(decoded)
    return decoded


# Year extraction patterns (applied in order)
_YEAR_PATTERNS = [
    (re.compile(r"FY[-_]?(\d{4})", re.IGNORECASE), lambda m: int(m.group(1))),
    (re.compile(r"FY[-_]?(\d{2})\b", re.IGNORECASE), lambda m: 2000 + int(m.group(1)) if int(m.group(1)) < 50 else 1900 + int(m.group(1))),
    (re.compile(r"(\d{4})[-\u2013](\d{4})"), lambda m: int(m.group(2))),  # biennial: use end year
    (re.compile(r"(20\d{2})"), lambda m: int(m.group(1))),
]


def extract_year(filename: str) -> int | None:
    """Extract fiscal year from a filename."""
    decoded = decode_filename(filename)
    for pattern, extractor in _YEAR_PATTERNS:
        m = pattern.search(decoded)
        if m:
            year = extractor(m)
            if 1990 <= year <= 2035:
                return year
    return None


# Document type classification (first match wins)
_DOC_TYPE_PATTERNS = [
    (re.compile(r"adopted.*budget|adopted.*fiscal|adopted.*plan", re.IGNORECASE), "Adopted Budget"),
    (re.compile(r"proposed.*budget|proposed.*fiscal|proposed.*plan", re.IGNORECASE), "Proposed Budget"),
    (re.compile(r"cafr|acfr|comprehensive.*annual.*financial", re.IGNORECASE), "CAFR / ACFR"),
    (re.compile(r"capital.*improvement|cip[-_ ]", re.IGNORECASE), "Capital Improvement Plan"),
    (re.compile(r"audit(?!orium)", re.IGNORECASE), "Audit Reports"),
    (re.compile(r"bond|debt.*service", re.IGNORECASE), "Bond Documents"),
    (re.compile(r"budget", re.IGNORECASE), "Budget (General)"),
]


def classify_document(filename: str) -> str:
    """Classify a document by type from its filename."""
    decoded = decode_filename(filename)
    for pattern, doc_type in _DOC_TYPE_PATTERNS:
        if pattern.search(decoded):
            return doc_type
    return "Other Financial Document"


def slugify(text: str) -> str:
    """Convert text to URL-safe directory name."""
    slug = text.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug or "other"


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_municipality_data(json_path: Path) -> dict | None:
    """Load a municipality's JSON table data."""
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        print(f"  Warning: could not load {json_path.name}: {e}")
        return None


# ---------------------------------------------------------------------------
# Page generation
# ---------------------------------------------------------------------------

def write_table_page(table: dict, table_idx: int, total_tables: int,
                     doc_tables: list, doc_title: str,
                     output_dir: Path, css_path: str,
                     back_link: str, pdf_rel_path: str) -> Path:
    """Write a single-table HTML page."""
    output_dir.mkdir(parents=True, exist_ok=True)
    page_path = output_dir / f"table-{table_idx}.html"

    esc = html_mod.escape
    page_num = table.get("page", 0)
    total_pages = table.get("total_pages", 0)
    label = esc(table.get("label", "") or f"Table {table.get('table_index', table_idx)}")
    conf_lbl = table.get("confidence_label", "")
    conf_score = table.get("confidence", 0)
    strategy = table.get("strategy", "")
    badge_cls = {"HIGH": "badge-high", "MEDIUM": "badge-medium", "LOW": "badge-low"}.get(conf_lbl, "badge-low")

    # Navigation
    prev_link = f"table-{table_idx - 1}.html" if table_idx > 1 else ""
    next_link = f"table-{table_idx + 1}.html" if table_idx < total_tables else ""

    nav_html = '<div class="nav-bar">'
    if prev_link:
        nav_html += f'<a href="{prev_link}">&larr; Previous</a>'
    nav_html += f'<a href="{back_link}">Back to Document</a>'
    if next_link:
        nav_html += f'<a href="{next_link}">Next &rarr;</a>'
    nav_html += f'<span class="page-ref">Table {table_idx} of {total_tables}</span>'
    nav_html += '</div>'

    # Build body
    body_parts = []
    body_parts.append(f'<div class="breadcrumb">'
                      f'<a href="{back_link}">{esc(doc_title)}</a> &rsaquo; Table {table_idx}'
                      f'</div>')
    body_parts.append(nav_html)

    # PDF link
    pdf_page_link = f"{pdf_rel_path}#page={page_num}" if pdf_rel_path else ""
    if pdf_page_link:
        body_parts.append(f'<h2><a href="{pdf_page_link}">Page {page_num}/{total_pages}</a> &mdash; {label}</h2>')
    else:
        body_parts.append(f'<h2>Page {page_num}/{total_pages} &mdash; {label}</h2>')

    # Previous page context
    prev_text = table.get("prev_page_text", "")
    if prev_text:
        body_parts.append(f'<details><summary>Context: Previous page (p.{page_num - 1})</summary>')
        body_parts.append(f'<pre>{esc(prev_text)}</pre></details>')

    # Table itself
    badge_html = f'<span class="badge {badge_cls}">{conf_lbl} ({conf_score})</span>' if conf_lbl else ""
    strat_html = f'<span class="strategy-label">{esc(strategy)}</span>' if strategy else ""

    body_parts.append(f'<div class="table-card">')
    body_parts.append(f'<div class="label">Page {page_num} table {badge_html} {strat_html}</div>')
    # Render table HTML from raw data if pre-rendered HTML isn't available
    table_html = table.get("table_html", "")
    if not table_html:
        table_html = render_table_html(
            table.get("raw_headers", []),
            table.get("raw_rows", []),
        )
    body_parts.append(table_html)
    body_parts.append('</div>')

    # Next page context
    next_text = table.get("next_page_text", "")
    if next_text:
        body_parts.append(f'<details><summary>Context: Next page (p.{page_num + 1})</summary>')
        body_parts.append(f'<pre>{esc(next_text)}</pre></details>')

    body_parts.append(nav_html)

    page_html = html_page(
        f"{doc_title} - Table {table_idx}",
        "\n".join(body_parts),
        css_path=css_path,
    )

    with open(page_path, "w", encoding="utf-8") as f:
        f.write(page_html)

    return page_path


def write_document_index(doc_title: str, tables: list, doc_dir: Path,
                         css_path: str, back_link: str,
                         year: int | None, doc_type: str,
                         pdf_link: str = "", source_filename: str = "") -> Path:
    """Write index page for a single document (listing all its tables)."""
    doc_dir.mkdir(parents=True, exist_ok=True)
    index_path = doc_dir / "index.html"
    esc = html_mod.escape

    body_parts = []
    body_parts.append(f'<div class="breadcrumb"><a href="{back_link}">Back</a></div>')
    body_parts.append(f'<h1>{esc(doc_title)}</h1>')

    # Source PDF link
    if pdf_link:
        display_name = esc(source_filename or doc_title)
        body_parts.append(f'<p><strong>Source PDF:</strong> <a href="{pdf_link}">{display_name}</a></p>')

    body_parts.append('<div class="stats">')
    body_parts.append(f'<div class="stat">Tables<br><b>{len(tables)}</b></div>')
    if year:
        body_parts.append(f'<div class="stat">Year<br><b>{year}</b></div>')
    body_parts.append(f'<div class="stat">Type<br><b>{esc(doc_type)}</b></div>')
    body_parts.append('</div>')

    body_parts.append('<ul class="doc-list">')
    for i, tbl in enumerate(tables, 1):
        label = esc(tbl.get("label", "") or f"Table {tbl.get('table_index', i)}")
        page_num = tbl.get("page", 0)
        conf = tbl.get("confidence_label", "")
        body_parts.append(
            f'<li><a href="table-{i}.html">Table {i}</a> &mdash; '
            f'p.{page_num} &mdash; {label} '
            f'<span class="count">[{conf}]</span></li>'
        )
    body_parts.append('</ul>')

    page_html = html_page(doc_title, "\n".join(body_parts), css_path=css_path)
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(page_html)

    return index_path


# ---------------------------------------------------------------------------
# Main organization logic
# ---------------------------------------------------------------------------

def organize_municipality(data: dict, muni_slug: str,
                          output_base: Path, input_dir: Path) -> dict:
    """Organize a single municipality's tables into directory structure."""
    municipality = data.get("municipality", muni_slug)
    muni_dir = output_base / muni_slug
    muni_dir.mkdir(parents=True, exist_ok=True)

    # Group tables by source file
    by_file: dict[str, list[dict]] = {}
    for tbl in data.get("tables", []):
        source = tbl.get("source_file", "unknown")
        by_file.setdefault(source, []).append(tbl)

    # Classify each document
    doc_infos = []
    for source_file, tables in by_file.items():
        filename = Path(source_file).name
        year = extract_year(filename)
        doc_type = classify_document(filename)
        doc_infos.append({
            "source_file": source_file,
            "filename": filename,
            "year": year,
            "doc_type": doc_type,
            "tables": tables,
            "table_count": len(tables),
        })

    # --- By-date view ---
    by_date_dir = muni_dir / "by-date"
    by_date_dir.mkdir(parents=True, exist_ok=True)

    # Group by year
    by_year: dict[int | None, list[dict]] = {}
    for info in doc_infos:
        by_year.setdefault(info["year"], []).append(info)

    # Write per-document pages under by-date
    for info in doc_infos:
        year_str = str(info["year"]) if info["year"] else "unknown"
        doc_slug = slugify(Path(info["filename"]).stem)
        doc_dir = by_date_dir / year_str / doc_slug

        # Compute CSS path relative to doc_dir
        depth = len(doc_dir.relative_to(output_base).parts)
        css_rel = "../" * depth + "style.css"
        back_rel = "../" * (depth - len(muni_dir.relative_to(output_base).parts)) + "index.html"

        # Compute PDF relative path from doc_dir to original file
        pdf_rel_str = ""
        try:
            source_path = Path(info["source_file"]).resolve()
            doc_dir_resolved = doc_dir.resolve()
            pdf_rel_str = str(os.path.relpath(source_path, doc_dir_resolved))
            pdf_rel_str = urllib.parse.quote(pdf_rel_str, safe="/.&=-_~")
        except (ValueError, TypeError):
            pdf_rel_str = ""

        doc_title = decode_filename(Path(info["filename"]).stem)

        # Write table pages
        for t_idx, tbl in enumerate(info["tables"], 1):
            write_table_page(
                tbl, t_idx, len(info["tables"]),
                info["tables"], doc_title,
                doc_dir, css_rel, "index.html", pdf_rel_str,
            )

        # Write document index
        write_document_index(
            doc_title, info["tables"], doc_dir, css_rel,
            "../index.html", info["year"], info["doc_type"],
            pdf_link=pdf_rel_str, source_filename=info["filename"],
        )

    # Write by-date index
    by_date_body = []
    by_date_body.append(f'<div class="breadcrumb"><a href="../index.html">{html_mod.escape(municipality)}</a> &rsaquo; By Date</div>')
    by_date_body.append('<h1>Documents by Date</h1>')

    for year in sorted((y for y in by_year if y is not None), reverse=True):
        docs = by_year[year]
        by_date_body.append(f'<div class="year-group"><h3>{year}</h3>')
        by_date_body.append('<ul class="doc-list">')
        for info in sorted(docs, key=lambda d: d["filename"]):
            doc_slug = slugify(Path(info["filename"]).stem)
            decoded = html_mod.escape(decode_filename(Path(info["filename"]).stem))
            by_date_body.append(
                f'<li><a href="{year}/{doc_slug}/index.html">{decoded}</a>'
                f' <span class="count">{info["table_count"]} tables &mdash; {html_mod.escape(info["doc_type"])}</span></li>'
            )
        by_date_body.append('</ul></div>')

    if None in by_year:
        docs = by_year[None]
        by_date_body.append('<div class="year-group"><h3>Unknown Year</h3>')
        by_date_body.append('<ul class="doc-list">')
        for info in sorted(docs, key=lambda d: d["filename"]):
            doc_slug = slugify(Path(info["filename"]).stem)
            decoded = html_mod.escape(decode_filename(Path(info["filename"]).stem))
            by_date_body.append(
                f'<li><a href="unknown/{doc_slug}/index.html">{decoded}</a>'
                f' <span class="count">{info["table_count"]} tables</span></li>'
            )
        by_date_body.append('</ul></div>')

    depth = len(by_date_dir.relative_to(output_base).parts)
    css_rel = "../" * depth + "style.css"
    with open(by_date_dir / "index.html", "w", encoding="utf-8") as f:
        f.write(html_page(
            f"{municipality} - By Date",
            "\n".join(by_date_body),
            css_path=css_rel,
        ))

    # --- By-type view ---
    by_type_dir = muni_dir / "by-type"
    by_type_dir.mkdir(parents=True, exist_ok=True)

    by_doc_type: dict[str, list[dict]] = {}
    for info in doc_infos:
        by_doc_type.setdefault(info["doc_type"], []).append(info)

    for doc_type, docs in sorted(by_doc_type.items()):
        type_slug = slugify(doc_type)
        type_dir = by_type_dir / type_slug
        type_dir.mkdir(parents=True, exist_ok=True)

        type_body = []
        depth = len(type_dir.relative_to(output_base).parts)
        css_rel = "../" * depth + "style.css"

        type_body.append(f'<div class="breadcrumb">'
                         f'<a href="../../index.html">{html_mod.escape(municipality)}</a> &rsaquo; '
                         f'<a href="../index.html">By Type</a> &rsaquo; {html_mod.escape(doc_type)}</div>')
        type_body.append(f'<h1>{html_mod.escape(doc_type)}</h1>')
        total_tables_in_type = sum(d["table_count"] for d in docs)
        type_body.append(f'<div class="stats">'
                         f'<div class="stat">Documents<br><b>{len(docs)}</b></div>'
                         f'<div class="stat">Tables<br><b>{total_tables_in_type}</b></div>'
                         f'</div>')

        type_body.append('<ul class="doc-list">')
        for info in sorted(docs, key=lambda d: (d["year"] or 0, d["filename"]), reverse=True):
            year_str = str(info["year"]) if info["year"] else "unknown"
            doc_slug = slugify(Path(info["filename"]).stem)
            decoded = html_mod.escape(decode_filename(Path(info["filename"]).stem))
            # Link to the by-date document page
            link = f"../../by-date/{year_str}/{doc_slug}/index.html"
            year_label = f" ({info['year']})" if info["year"] else ""
            type_body.append(
                f'<li><a href="{link}">{decoded}</a>{year_label}'
                f' <span class="count">{info["table_count"]} tables</span></li>'
            )
        type_body.append('</ul>')

        with open(type_dir / "index.html", "w", encoding="utf-8") as f:
            f.write(html_page(
                f"{municipality} - {doc_type}",
                "\n".join(type_body),
                css_path=css_rel,
            ))

    # Write by-type index
    by_type_body = []
    by_type_body.append(f'<div class="breadcrumb"><a href="../index.html">{html_mod.escape(municipality)}</a> &rsaquo; By Type</div>')
    by_type_body.append('<h1>Documents by Type</h1>')
    by_type_body.append('<ul class="doc-list">')
    for doc_type in sorted(by_doc_type.keys()):
        docs = by_doc_type[doc_type]
        type_slug = slugify(doc_type)
        total_t = sum(d["table_count"] for d in docs)
        by_type_body.append(
            f'<li><a href="{type_slug}/index.html">{html_mod.escape(doc_type)}</a>'
            f' <span class="count">{len(docs)} documents, {total_t} tables</span></li>'
        )
    by_type_body.append('</ul>')

    depth = len(by_type_dir.relative_to(output_base).parts)
    css_rel = "../" * depth + "style.css"
    with open(by_type_dir / "index.html", "w", encoding="utf-8") as f:
        f.write(html_page(
            f"{municipality} - By Type",
            "\n".join(by_type_body),
            css_path=css_rel,
        ))

    # --- Municipality index page ---
    muni_body = []
    total_tables = sum(len(info["tables"]) for info in doc_infos)
    muni_title = municipality.replace("-", " ").title()

    muni_body.append(f'<div class="breadcrumb"><a href="../index.html">All Municipalities</a> &rsaquo; {html_mod.escape(muni_title)}</div>')
    muni_body.append(f'<h1>{html_mod.escape(muni_title)}</h1>')
    muni_body.append('<div class="stats">')
    muni_body.append(f'<div class="stat">Documents<br><b>{len(doc_infos)}</b></div>')
    muni_body.append(f'<div class="stat">Tables<br><b>{total_tables:,}</b></div>')

    years = [i["year"] for i in doc_infos if i["year"]]
    if years:
        muni_body.append(f'<div class="stat">Year Range<br><b>{min(years)}&ndash;{max(years)}</b></div>')
    muni_body.append('</div>')

    muni_body.append('<h2>Browse</h2>')
    muni_body.append('<ul class="doc-list">')
    muni_body.append(f'<li><a href="by-date/index.html">By Date</a> <span class="count">{len(set(y for y in by_year if y))} years</span></li>')
    muni_body.append(f'<li><a href="by-type/index.html">By Type</a> <span class="count">{len(by_doc_type)} categories</span></li>')
    muni_body.append('</ul>')

    depth = len(muni_dir.relative_to(output_base).parts)
    css_rel = "../" * depth + "style.css"
    with open(muni_dir / "index.html", "w", encoding="utf-8") as f:
        f.write(html_page(muni_title, "\n".join(muni_body), css_path=css_rel))

    return {
        "municipality": municipality,
        "slug": muni_slug,
        "documents": len(doc_infos),
        "tables": total_tables,
        "years": sorted(set(y for y in by_year if y is not None)),
        "doc_types": sorted(by_doc_type.keys()),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Organize budget table extracts into browsable HTML"
    )
    parser.add_argument(
        "--input-dir", "-i",
        type=Path,
        required=True,
        help="Directory containing *-tables.json files",
    )
    parser.add_argument(
        "--output-dir", "-o",
        type=Path,
        required=True,
        help="Output directory for organized HTML structure",
    )
    parser.add_argument(
        "--municipality", "-m",
        type=str,
        default=None,
        help="Process only this municipality",
    )
    args = parser.parse_args()

    if not args.input_dir.is_dir():
        print(f"Error: {args.input_dir} is not a directory", file=sys.stderr)
        sys.exit(1)

    args.output_dir.mkdir(parents=True, exist_ok=True)

    # Write shared CSS
    css_path = args.output_dir / "style.css"
    with open(css_path, "w", encoding="utf-8") as f:
        f.write(SHARED_CSS)
    print(f"Wrote {css_path}")

    # Find JSON files
    pattern = f"{args.municipality}-tables.json" if args.municipality else "*-tables.json"
    json_files = sorted(args.input_dir.glob(pattern))
    # Exclude normalized files
    json_files = [f for f in json_files if "-normalized" not in f.stem]

    if not json_files:
        print(f"No matching JSON files in {args.input_dir}")
        sys.exit(0)

    print(f"Found {len(json_files)} municipality JSON files")
    print()

    all_munis = []

    for json_path in json_files:
        muni_slug = json_path.stem.replace("-tables", "")
        print(f"Organizing {muni_slug}...", end=" ", flush=True)

        data = load_municipality_data(json_path)
        if not data:
            continue

        table_count = len(data.get("tables", []))
        if table_count == 0:
            print("no tables, skipping")
            continue

        stats = organize_municipality(
            data, muni_slug, args.output_dir, args.input_dir
        )
        all_munis.append(stats)
        print(f"{stats['documents']} docs, {stats['tables']} tables")

    # Write master index
    index_path = args.output_dir / "index.html"
    esc = html_mod.escape
    body = []
    body.append('<h1>Budget Table Extraction Index</h1>')
    body.append('<div class="stats">')
    body.append(f'<div class="stat">Generated<br><b>{time.strftime("%Y-%m-%d %H:%M")}</b></div>')
    body.append(f'<div class="stat">Municipalities<br><b>{len(all_munis)}</b></div>')
    grand_tables = sum(m["tables"] for m in all_munis)
    grand_docs = sum(m["documents"] for m in all_munis)
    body.append(f'<div class="stat">Documents<br><b>{grand_docs:,}</b></div>')
    body.append(f'<div class="stat">Tables<br><b>{grand_tables:,}</b></div>')
    body.append('</div>')

    body.append('<div class="table-card"><table>')
    body.append('<thead><tr><th>Municipality</th><th>Documents</th><th>Tables</th>'
                '<th>Year Range</th><th>Document Types</th></tr></thead>')
    body.append('<tbody>')
    for m in sorted(all_munis, key=lambda x: x["municipality"]):
        title = esc(m["municipality"].replace("-", " ").title())
        years = m.get("years", [])
        year_range = f"{min(years)}&ndash;{max(years)}" if years else "&mdash;"
        types = ", ".join(esc(t) for t in m.get("doc_types", []))
        body.append(
            f'<tr><td><a href="{m["slug"]}/index.html">{title}</a></td>'
            f'<td class="num">{m["documents"]}</td>'
            f'<td class="num">{m["tables"]:,}</td>'
            f'<td>{year_range}</td>'
            f'<td>{types}</td></tr>'
        )
    body.append('</tbody></table></div>')

    with open(index_path, "w", encoding="utf-8") as f:
        f.write(html_page(
            "Budget Table Extraction Index",
            "\n".join(body),
            css_path="style.css",
        ))

    print()
    print(f"Master index: {index_path}")
    print(f"Total: {len(all_munis)} municipalities, "
          f"{grand_docs} documents, {grand_tables:,} tables")


if __name__ == "__main__":
    main()
