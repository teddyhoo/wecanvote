#!/usr/bin/env python3
"""
GPT ACFR Revenue Extraction Experiment.

Hybrid pipeline: local marker-pdf extraction for table discovery and
pre-processing, then OpenAI GPT models for structured revenue extraction.

Compares prompt strategies across model tiers and generates an HTML report
showing: original PDF page, local marker results, GPT model results.

Usage:
    .venv-marker/bin/python scripts/budget/gpt-extraction-experiment.py

    # With explicit API key (or set OPENAI_API_KEY env var)
    OPENAI_API_KEY=sk-... .venv-marker/bin/python scripts/budget/gpt-extraction-experiment.py
"""

import argparse
import base64
import json
import os
import re
import sys
import time
import html as html_mod
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pypdfium2 as pdfium
from openai import OpenAI

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent.parent
MUNI_CACHE = ROOT / "municipality-cache"
MARKER_CACHE = ROOT / "data" / "acfr" / "marker_cache"
EXTRACTED_DIR = ROOT / "data" / "acfr" / "extracted_revenues_marker"
OUTPUT_DIR = ROOT / "data" / "acfr" / "gpt_experiment"
REPORT_PATH = ROOT / "gpt-extraction-experiment.html"
DPI = 150

# Target municipalities
TARGET_MUNIS = ["arlington", "fairfax-city", "henrico", "richmond"]

# ---------------------------------------------------------------------------
# GPT Models to test (cheapest first)
# ---------------------------------------------------------------------------

GPT_MODELS = [
    "gpt-4o-mini",
    "gpt-4o",
]

# ---------------------------------------------------------------------------
# Canonical revenue codes (from _marker_code_map.py)
# ---------------------------------------------------------------------------

VALID_CANONICAL_CODES = [
    "TAXES.PROPERTY.REAL_ESTATE",
    "TAXES.PROPERTY.PERSONAL_PROPERTY",
    "TAXES.PROPERTY.PUBLIC_SERVICE_CORP",
    "TAXES.PROPERTY.DELINQUENT_AND_PENALTIES",
    "TAXES.SALES.GENERAL_SALES",
    "TAXES.SALES.MEALS_AND_BEVERAGE",
    "TAXES.SALES.TRANSIENT_OCCUPANCY",
    "TAXES.SALES.SELECTIVE_EXCISE",
    "TAXES.UTILITY_AND_FRANCHISE",
    "TAXES.BUSINESS_OCCUPATIONAL",
    "TAXES.INCOME_AND_PAYROLL",
    "TAXES.RECORDATION_AND_TRANSFER",
    "TAXES.PILOT",
    "TAXES.OTHER",
    "NON_TAX.LICENSES_PERMITS",
    "NON_TAX.INTERGOVERNMENTAL",
    "NON_TAX.CHARGES_FOR_SERVICES",
    "NON_TAX.FINES_FORFEITURES",
    "NON_TAX.USE_OF_MONEY_PROPERTY",
    "NON_TAX.MISCELLANEOUS",
]

# ---------------------------------------------------------------------------
# ACFR Regex (reused)
# ---------------------------------------------------------------------------

ACFR_RE = re.compile(
    r'(acfr|cafr|annual.comprehensive|financial.report|comprehensive.annual)',
    re.IGNORECASE)


# =========================================================================
# Phase 1: Select best tables from existing marker extraction data
# =========================================================================

def load_marker_extractions(muni: str) -> list[dict]:
    """Load previously extracted marker tables for a municipality."""
    path = EXTRACTED_DIR / f"{muni}.json"
    if not path.exists():
        return []
    with open(path) as f:
        return json.load(f)


def score_table(table: dict) -> float:
    """Score a table for representativeness. Higher = better."""
    score = 0.0

    # Prefer most recent fiscal year
    try:
        fy = int(table.get("fiscal_year", "0"))
        score += (fy - 2000) * 10  # e.g., FY2025 = 250 pts
    except ValueError:
        pass

    # Prefer tables with more line items
    n_items = len(table.get("line_items", []))
    n_leaf = sum(1 for it in table.get("line_items", [])
                 if not it.get("is_subtotal_row"))
    score += n_leaf * 5

    # Prefer pattern-mapped items (higher quality local extraction)
    n_pattern = sum(1 for it in table.get("line_items", [])
                    if it.get("mapping_tier") == "pattern")
    score += n_pattern * 2

    # Prefer GOV_FUNDS_OPERATING or GENERAL_FUND_DETAILED
    st = table.get("statement_type", "")
    if st == "GOV_FUNDS_OPERATING":
        score += 50
    elif st == "GENERAL_FUND_DETAILED":
        score += 40

    # Prefer tables with reported totals
    if table.get("reported_total_revenues"):
        score += 30
    if table.get("reported_total_taxes"):
        score += 20

    # Penalize tables with many fallback mappings
    n_fallback = sum(1 for it in table.get("line_items", [])
                     if it.get("mapping_tier") == "fallback")
    score -= n_fallback * 3

    return score


def select_representative_tables(
    tables: list[dict], max_tables: int = 3
) -> list[dict]:
    """Select up to max_tables most representative revenue tables.

    Prioritizes: recent FY, more line items, pattern-mapped items,
    with reported totals. Deduplicates by page number to ensure
    variety across different pages/documents.
    """
    if not tables:
        return []

    # Score and sort
    scored = [(score_table(t), i, t) for i, t in enumerate(tables)]
    scored.sort(key=lambda x: -x[0])

    # Deduplicate by (pdf, page) - pick best from each unique page
    selected = []
    seen_pages = set()
    for _score, _idx, t in scored:
        pdf_name = os.path.basename(t.get("pdf_path", ""))
        pages = tuple(t.get("page_numbers", []))
        key = (pdf_name, pages)
        if key in seen_pages:
            continue
        seen_pages.add(key)
        selected.append(t)
        if len(selected) >= max_tables:
            break

    return selected


# =========================================================================
# Phase 2: Extract raw markdown for selected tables
# =========================================================================

def get_raw_markdown_for_table(muni: str, table: dict) -> str:
    """Get the raw markdown text around a table from the marker cache.

    Reads the cached markdown and extracts the section around the table's
    page number.
    """
    pdf_path = table.get("pdf_path", "")
    pdf_stem = Path(pdf_path).stem
    md_path = MARKER_CACHE / muni / f"{pdf_stem}.md"

    if not md_path.exists():
        return ""

    markdown = md_path.read_text()
    page_nums = table.get("page_numbers", [])
    if not page_nums:
        return ""

    target_page = page_nums[0]

    # Find the section of markdown for this page
    lines = markdown.split("\n")
    page_start = None
    page_end = None
    current_page = 0

    for i, line in enumerate(lines):
        m = re.match(r'\{(\d+)\}', line.strip())
        if m:
            p = int(m.group(1))
            if p == target_page and page_start is None:
                # Start a few lines before the page marker
                page_start = max(0, i - 2)
            elif p > target_page and page_start is not None:
                page_end = i
                break
            current_page = p

    if page_start is None:
        return ""
    if page_end is None:
        page_end = min(len(lines), page_start + 200)

    return "\n".join(lines[page_start:page_end])


def get_table_markdown_only(table: dict, muni: str) -> str:
    """Get just the markdown table lines from the raw page content."""
    raw = get_raw_markdown_for_table(muni, table)
    if not raw:
        return ""

    # Extract markdown table lines (lines containing |)
    table_lines = []
    in_table = False
    for line in raw.split("\n"):
        if "|" in line and not line.strip().startswith("!["):
            table_lines.append(line)
            in_table = True
        elif in_table and table_lines:
            # Allow one blank line within a table
            if line.strip() == "" and len(table_lines) > 2:
                break
            elif "|" not in line:
                break

    return "\n".join(table_lines)


# =========================================================================
# Phase 3: GPT Prompt Strategies
# =========================================================================

CODES_BLOCK = "\n".join(f"  - {c}" for c in VALID_CANONICAL_CODES)

STRATEGY_A_SYSTEM = """You are a municipal finance data extraction expert.
You extract structured revenue data from ACFR (Annual Comprehensive Financial Report) tables.
Your output must be valid JSON only - no explanation, no markdown fences."""

STRATEGY_A_USER = """Below is raw text from a municipal ACFR revenue table for {municipality}.

Identify ALL sources of tax revenue and other revenue in this table.
For each line item, extract:
- raw_label: the exact label from the table
- canonical_code: map to the closest code from this list:
{codes}
- amount: the dollar amount for the most recent/primary column
- is_total: true if this is a total/subtotal row

Return a JSON object with this structure:
{{
  "fiscal_year": "<detected FY>",
  "line_items": [
    {{"raw_label": "...", "canonical_code": "...", "amount": "...", "is_total": false}},
    ...
  ]
}}

RAW TABLE TEXT:
{table_text}"""

STRATEGY_B_SYSTEM = """You are a municipal finance data extraction expert.
You receive pre-processed table data and must map each row to canonical revenue codes.
Your output must be valid JSON only - no explanation, no markdown fences."""

STRATEGY_B_USER = """I have pre-processed a revenue table from the {municipality} ACFR.

The table has these column headers: {headers}

Here are the data rows (label | values):
{rows_text}

Map each row to one of these canonical revenue codes:
{codes}

Rules:
- "Real estate" -> TAXES.PROPERTY.REAL_ESTATE
- "Personal property" -> TAXES.PROPERTY.PERSONAL_PROPERTY
- "Sales tax" -> TAXES.SALES.GENERAL_SALES
- "Meals tax" -> TAXES.SALES.MEALS_AND_BEVERAGE
- Rows that say "Total" or "Subtotal" should have is_total=true
- If you can't determine the code, use the closest match

Return JSON:
{{
  "fiscal_year": "<detected FY>",
  "line_items": [
    {{"raw_label": "...", "canonical_code": "...", "amount": "...", "is_total": false}},
    ...
  ]
}}"""

STRATEGY_C_SYSTEM = """You are a structured data extraction system for municipal financial reports.
You MUST output valid JSON matching the exact schema provided. No other text."""

STRATEGY_C_USER = """Extract revenue data from this ACFR table for {municipality}.

SCHEMA (you must use exactly these field names):
{{
  "municipality": "{municipality}",
  "fiscal_year": "YYYY",
  "statement_type": "GOV_FUNDS_OPERATING | GENERAL_FUND_DETAILED",
  "line_items": [
    {{
      "raw_label": "<exact text from table>",
      "canonical_code": "<from allowed codes>",
      "columns": {{"<column_name>": "<dollar_amount>", ...}},
      "is_subtotal_row": true|false
    }}
  ],
  "total_taxes": "<total tax revenue if shown>",
  "total_revenues": "<total revenues if shown>"
}}

ALLOWED CANONICAL CODES:
{codes}

COLUMN HEADERS detected: {headers}

TABLE DATA:
{table_text}

Return ONLY the JSON object matching the schema above."""


def build_prompt_a(muni: str, table: dict, raw_md: str) -> list[dict]:
    """Strategy A: Raw text extraction."""
    return [
        {"role": "system", "content": STRATEGY_A_SYSTEM},
        {"role": "user", "content": STRATEGY_A_USER.format(
            municipality=muni.replace("-", " ").title(),
            codes=CODES_BLOCK,
            table_text=raw_md[:6000],
        )},
    ]


def build_prompt_b(muni: str, table: dict, raw_md: str) -> list[dict]:
    """Strategy B: Pre-processed data."""
    headers = table.get("column_headers", [])
    headers_str = " | ".join(headers[:5]) if headers else "unknown"

    # Build rows text from local extraction
    rows_lines = []
    for item in table.get("line_items", []):
        label = item.get("raw_label", "")
        cols = item.get("columns", {})
        vals = " | ".join(str(v) for v in list(cols.values())[:5])
        rows_lines.append(f"  {label} | {vals}")

    rows_text = "\n".join(rows_lines[:50])  # Limit rows

    return [
        {"role": "system", "content": STRATEGY_B_SYSTEM},
        {"role": "user", "content": STRATEGY_B_USER.format(
            municipality=muni.replace("-", " ").title(),
            headers=headers_str,
            rows_text=rows_text,
            codes=CODES_BLOCK,
        )},
    ]


def build_prompt_c(muni: str, table: dict, raw_md: str) -> list[dict]:
    """Strategy C: Schema-guided structured extraction."""
    headers = table.get("column_headers", [])
    headers_str = ", ".join(headers[:5]) if headers else "unknown"

    return [
        {"role": "system", "content": STRATEGY_C_SYSTEM},
        {"role": "user", "content": STRATEGY_C_USER.format(
            municipality=muni.replace("-", " ").title(),
            codes=CODES_BLOCK,
            headers=headers_str,
            table_text=raw_md[:6000],
        )},
    ]


STRATEGIES = {
    "A_raw_text": build_prompt_a,
    "B_preprocessed": build_prompt_b,
    "C_schema_guided": build_prompt_c,
}


# =========================================================================
# Phase 4: GPT API Calls
# =========================================================================

def call_gpt(
    client: OpenAI,
    model: str,
    messages: list[dict],
    temperature: float = 0.1,
    max_tokens: int = 4096,
) -> dict:
    """Call GPT API and return parsed result + metadata."""
    t0 = time.time()

    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        elapsed = time.time() - t0
        raw_text = response.choices[0].message.content or ""
        usage = response.usage

        # Parse JSON from response
        parsed = parse_gpt_json(raw_text)

        return {
            "success": True,
            "raw_response": raw_text,
            "parsed": parsed,
            "model": model,
            "elapsed_seconds": round(elapsed, 2),
            "prompt_tokens": usage.prompt_tokens if usage else 0,
            "completion_tokens": usage.completion_tokens if usage else 0,
            "total_tokens": (usage.prompt_tokens + usage.completion_tokens)
                            if usage else 0,
            "error": None,
        }

    except Exception as e:
        elapsed = time.time() - t0
        return {
            "success": False,
            "raw_response": "",
            "parsed": None,
            "model": model,
            "elapsed_seconds": round(elapsed, 2),
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "error": str(e),
        }


def parse_gpt_json(text: str) -> dict | None:
    """Parse JSON from GPT response, handling markdown fences."""
    text = text.strip()

    # Remove markdown code fences
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first line (```json or ```)
        lines = lines[1:]
        # Remove last line if it's ```)
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON object in text
        m = re.search(r'\{.*\}', text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    return None


# =========================================================================
# Phase 5: Scoring / Comparison
# =========================================================================

def score_gpt_result(gpt_result: dict, local_table: dict) -> dict:
    """Score a GPT result against the local marker extraction."""
    if not gpt_result.get("parsed"):
        return {"score": 0, "details": "No parsed result"}

    parsed = gpt_result["parsed"]
    gpt_items = parsed.get("line_items", [])
    local_items = local_table.get("line_items", [])

    # Count local leaf items (non-subtotal)
    local_leaf = [it for it in local_items if not it.get("is_subtotal_row")]
    local_codes = {it.get("canonical_code") for it in local_leaf}

    # Count GPT items
    gpt_codes = set()
    gpt_valid_codes = 0
    gpt_items_with_amounts = 0
    for it in gpt_items:
        code = it.get("canonical_code", "")
        if code in VALID_CANONICAL_CODES:
            gpt_valid_codes += 1
            gpt_codes.add(code)
        amt = it.get("amount", "") or ""
        if amt and amt not in ("", "-", "$-", "N/A"):
            gpt_items_with_amounts += 1

    # Overlap
    code_overlap = local_codes & gpt_codes
    code_only_gpt = gpt_codes - local_codes
    code_only_local = local_codes - gpt_codes

    # FY match
    local_fy = local_table.get("fiscal_year", "")
    gpt_fy = parsed.get("fiscal_year", "")
    fy_match = local_fy == gpt_fy if local_fy and gpt_fy else None

    # Compute composite score (0-100)
    score = 0
    if gpt_items:
        score += 20  # Got some results
    if gpt_valid_codes > 0:
        score += min(30, gpt_valid_codes * 3)  # Valid codes
    if code_overlap:
        score += min(30, len(code_overlap) * 5)  # Overlap with local
    if fy_match:
        score += 10
    if gpt_items_with_amounts > 0:
        score += min(10, gpt_items_with_amounts)

    return {
        "score": min(100, score),
        "gpt_items_count": len(gpt_items),
        "gpt_valid_codes": gpt_valid_codes,
        "gpt_items_with_amounts": gpt_items_with_amounts,
        "local_leaf_count": len(local_leaf),
        "local_codes_count": len(local_codes),
        "code_overlap": len(code_overlap),
        "code_only_gpt": len(code_only_gpt),
        "code_only_local": len(code_only_local),
        "fy_match": fy_match,
        "gpt_fy": gpt_fy,
        "local_fy": local_fy,
    }


# =========================================================================
# Phase 6: PDF Page Rendering
# =========================================================================

def render_page_to_base64(pdf_path: str, page_num: int) -> str:
    """Render a PDF page to base64 PNG.

    page_num comes from marker-pdf's {N} page markers which are 0-indexed.
    So page_num=62 means the 63rd page (index 62 in pypdfium2).
    Display label is page_num+1 (1-indexed for humans).
    """
    try:
        pdf_p = Path(pdf_path)
        muni = pdf_p.parent.parent.name  # municipality-cache/{muni}/pdfs/
        # Cache key uses 1-indexed display page to avoid confusion
        display_page = page_num + 1
        png_cache = (MARKER_CACHE / muni / "pages"
                     / f"{pdf_p.stem}_p{display_page}.png")

        if png_cache.exists():
            return base64.b64encode(png_cache.read_bytes()).decode()

        # Render from PDF — page_num is already the 0-indexed page
        doc = pdfium.PdfDocument(pdf_path)
        if page_num >= len(doc):
            doc.close()
            return ""
        page = doc[page_num]
        bitmap = page.render(scale=DPI / 72)
        img = bitmap.to_pil()
        doc.close()

        # Save to cache
        png_cache.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(png_cache), "PNG", optimize=True)

        return base64.b64encode(png_cache.read_bytes()).decode()

    except Exception as e:
        print(f"  WARNING: Could not render page {page_num}: {e}")
        return ""


# =========================================================================
# Phase 7: HTML Report Generation
# =========================================================================

def esc(s):
    return html_mod.escape(str(s))


def generate_html_report(experiment_results: list[dict]) -> str:
    """Generate a comprehensive HTML comparison report."""

    L = []
    L.append('<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">')
    L.append('<meta name="viewport" content="width=device-width,initial-scale=1.0">')
    L.append('<title>GPT ACFR Extraction Experiment</title>')
    L.append('<style>')
    L.append("""
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:system-ui,-apple-system,sans-serif;background:#0f172a;color:#e2e8f0;line-height:1.5}
.container{max-width:1800px;margin:0 auto;padding:20px}
h1{font-size:1.8rem;color:#f8fafc;margin-bottom:4px}
.subtitle{color:#94a3b8;margin-bottom:24px;font-size:.9rem}
.kpi-row{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px}
.kpi{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:16px 20px;min-width:150px;flex:1}
.kpi .label{font-size:.72rem;text-transform:uppercase;color:#94a3b8;letter-spacing:.5px}
.kpi .value{font-size:1.6rem;font-weight:700;color:#f8fafc}
.kpi .detail{font-size:.75rem;color:#64748b;margin-top:2px}
.muni-section{background:#1e293b;border:1px solid #334155;border-radius:10px;margin-bottom:16px;overflow:hidden}
.muni-header{padding:14px 20px;font-weight:700;font-size:1.1rem;color:#f8fafc;border-bottom:1px solid #334155;cursor:pointer;display:flex;align-items:center;gap:10px}
.muni-header:hover{background:#263548}
.muni-header .arrow{transition:transform .2s;font-size:.7rem;color:#64748b}
.muni-header.open .arrow{transform:rotate(90deg)}
.muni-body{display:none;padding:16px}
.muni-body.open{display:block}
.table-card{background:#0f172a;border:1px solid #334155;border-radius:8px;margin-bottom:20px;overflow:hidden}
.table-card-header{background:#1a2744;padding:10px 16px;font-weight:600;font-size:.9rem;color:#93c5fd;display:flex;flex-wrap:wrap;gap:8px;align-items:center;border-bottom:1px solid #334155}
.tag{font-weight:400;font-size:.72rem;color:#94a3b8;background:#1e293b;padding:2px 8px;border-radius:4px;border:1px solid #334155}
.three-panel{display:grid;grid-template-columns:1fr 1fr 1fr;gap:0;min-height:400px}
.panel{border-right:1px solid #334155;overflow:auto;max-height:600px}
.panel:last-child{border-right:none}
.panel-title{background:#1e293b;padding:8px 12px;font-weight:600;font-size:.78rem;text-transform:uppercase;color:#94a3b8;letter-spacing:.5px;position:sticky;top:0;z-index:1;border-bottom:1px solid #334155}
.panel img{max-width:100%;height:auto;display:block}
.panel .no-img{color:#475569;font-size:.85rem;padding:40px;text-align:center}
.data-table{border-collapse:collapse;width:100%;font-size:.75rem}
.data-table th,.data-table td{padding:4px 8px;border:1px solid #334155;text-align:left}
.data-table th{background:#1e293b;font-weight:600;font-size:.68rem;text-transform:uppercase;color:#94a3b8;position:sticky;top:28px;z-index:1}
.data-table tr:hover{background:#1e293b}
.data-table .num{text-align:right;font-variant-numeric:tabular-nums}
.badge{display:inline-block;padding:1px 6px;border-radius:9999px;font-size:.62rem;font-weight:600;text-transform:uppercase;letter-spacing:.3px}
.bp{background:#064e3b;color:#6ee7b7}
.bs{background:#1e3a5f;color:#93c5fd}
.bf{background:#451a03;color:#fbbf24}
.subtotal-row{background:#1a2744;font-weight:600;font-style:italic}
.strategy-results{padding:0 16px 16px}
.strategy-header{padding:12px 16px;font-weight:600;font-size:.85rem;color:#f8fafc;background:#1a2744;border-top:1px solid #334155;display:flex;align-items:center;gap:12px}
.strategy-models{display:grid;grid-template-columns:repeat(auto-fit,minmax(400px,1fr));gap:12px;padding:12px 16px}
.model-result{background:#0f172a;border:1px solid #334155;border-radius:6px;overflow:hidden}
.model-result-header{padding:8px 12px;background:#1e293b;font-weight:600;font-size:.8rem;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #334155}
.model-result-body{padding:8px 12px;font-size:.75rem;max-height:300px;overflow-y:auto}
.score-badge{display:inline-block;padding:2px 10px;border-radius:9999px;font-size:.72rem;font-weight:700}
.score-high{background:#064e3b;color:#6ee7b7}
.score-mid{background:#1e3a5f;color:#93c5fd}
.score-low{background:#451a03;color:#fbbf24}
.score-fail{background:#450a0a;color:#fca5a5}
.meta-row{display:flex;gap:12px;font-size:.7rem;color:#64748b;padding:4px 0;flex-wrap:wrap}
.meta-item{display:flex;gap:4px}
.error-msg{color:#f87171;font-size:.75rem;padding:8px;background:#1a0505;border-radius:4px}
.comparison-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;margin-top:8px}
.comp-cell{background:#1e293b;border:1px solid #334155;border-radius:4px;padding:6px 10px;font-size:.72rem}
.comp-cell .comp-label{color:#64748b;font-size:.65rem;text-transform:uppercase}
.comp-cell .comp-value{font-weight:600;color:#f8fafc;font-size:.85rem}
footer{margin-top:30px;padding:12px 0;border-top:1px solid #334155;font-size:.75rem;color:#475569;text-align:center}
.cost-summary{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:16px 20px;margin-bottom:24px}
.cost-summary h3{font-size:.9rem;color:#f8fafc;margin-bottom:8px}
.cost-table{border-collapse:collapse;width:100%;font-size:.78rem}
.cost-table th,.cost-table td{padding:6px 12px;border:1px solid #334155;text-align:left}
.cost-table th{background:#0f172a;color:#94a3b8;text-transform:uppercase;font-size:.7rem}
""")
    L.append('</style>')
    L.append("""<script>
function toggleMuni(id) {
  var body = document.getElementById(id);
  var header = body.previousElementSibling;
  body.classList.toggle('open');
  header.classList.toggle('open');
}
</script>""")
    L.append('</head><body><div class="container">')

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    total_tables = len(experiment_results)
    total_calls = sum(
        len(r.get("strategy_results", {}))
        for r in experiment_results
    )
    total_tokens = 0
    total_cost_approx = 0.0

    for r in experiment_results:
        for _sname, sresults in r.get("strategy_results", {}).items():
            for _model, mr in sresults.items():
                total_tokens += mr.get("total_tokens", 0)
                # Approximate cost
                pt = mr.get("prompt_tokens", 0)
                ct = mr.get("completion_tokens", 0)
                if "4o-mini" in mr.get("model", ""):
                    total_cost_approx += pt * 0.15 / 1e6 + ct * 0.6 / 1e6
                elif "4o" in mr.get("model", ""):
                    total_cost_approx += pt * 2.5 / 1e6 + ct * 10.0 / 1e6

    L.append(f'<h1>GPT ACFR Revenue Extraction Experiment</h1>')
    L.append(f'<div class="subtitle">{total_tables} tables x {len(STRATEGIES)} strategies x {len(GPT_MODELS)} models &mdash; Generated {now_str}</div>')

    # KPIs
    L.append('<div class="kpi-row">')
    L.append(f'<div class="kpi"><div class="label">Tables Selected</div><div class="value">{total_tables}</div><div class="detail">3 per municipality</div></div>')
    L.append(f'<div class="kpi"><div class="label">GPT Calls</div><div class="value">{total_calls}</div><div class="detail">{len(STRATEGIES)} strategies x {len(GPT_MODELS)} models</div></div>')
    L.append(f'<div class="kpi"><div class="label">Total Tokens</div><div class="value">{total_tokens:,}</div></div>')
    L.append(f'<div class="kpi"><div class="label">Approx Cost</div><div class="value">${total_cost_approx:.2f}</div></div>')

    # Compute avg scores per strategy+model
    scores_by_sm: dict[str, list[int]] = {}
    for r in experiment_results:
        for sname, sresults in r.get("strategy_results", {}).items():
            for model, mr in sresults.items():
                key = f"{sname} / {model}"
                sc = mr.get("comparison", {}).get("score", 0)
                scores_by_sm.setdefault(key, []).append(sc)

    if scores_by_sm:
        best_key = max(scores_by_sm, key=lambda k: sum(scores_by_sm[k])/len(scores_by_sm[k]))
        best_avg = sum(scores_by_sm[best_key]) / len(scores_by_sm[best_key])
        L.append(f'<div class="kpi"><div class="label">Best Strategy</div><div class="value">{int(best_avg)}</div><div class="detail">{esc(best_key)}</div></div>')
    L.append('</div>')

    # Cost breakdown
    L.append('<div class="cost-summary"><h3>Cost &amp; Performance by Model + Strategy</h3>')
    L.append('<table class="cost-table"><thead><tr><th>Strategy</th><th>Model</th><th>Avg Score</th><th>Avg Tokens</th><th>Avg Time</th><th>Calls</th></tr></thead><tbody>')
    for sname in STRATEGIES:
        for model in GPT_MODELS:
            key = f"{sname} / {model}"
            if key not in scores_by_sm:
                continue
            scores = scores_by_sm[key]
            avg_sc = sum(scores) / len(scores) if scores else 0

            # Gather token/time stats
            tokens_list = []
            times_list = []
            for r in experiment_results:
                sr = r.get("strategy_results", {}).get(sname, {}).get(model, {})
                if sr:
                    tokens_list.append(sr.get("total_tokens", 0))
                    times_list.append(sr.get("elapsed_seconds", 0))

            avg_tok = sum(tokens_list) / len(tokens_list) if tokens_list else 0
            avg_time = sum(times_list) / len(times_list) if times_list else 0

            sc_cls = "score-high" if avg_sc >= 70 else ("score-mid" if avg_sc >= 40 else "score-low")
            L.append(f'<tr><td>{esc(sname)}</td><td>{esc(model)}</td>'
                     f'<td><span class="{sc_cls}" style="padding:2px 8px;border-radius:4px">{avg_sc:.0f}</span></td>'
                     f'<td>{avg_tok:,.0f}</td><td>{avg_time:.1f}s</td><td>{len(scores)}</td></tr>')
    L.append('</tbody></table></div>')

    # Per-municipality sections
    munis_seen = {}
    for r in experiment_results:
        muni = r["municipality"]
        munis_seen.setdefault(muni, []).append(r)

    for muni in TARGET_MUNIS:
        tables = munis_seen.get(muni, [])
        if not tables:
            continue

        display_name = muni.replace("-", " ").title()
        muni_id = f"muni-{muni}"

        L.append(f'<div class="muni-section">')
        L.append(f'<div class="muni-header" onclick="toggleMuni(\'{muni_id}\')">'
                 f'<span class="arrow">&#9654;</span>{esc(display_name)} &mdash; {len(tables)} tables</div>')
        L.append(f'<div class="muni-body" id="{muni_id}">')

        for ti, r in enumerate(tables):
            table = r["local_table"]
            pdf_name = os.path.basename(table.get("pdf_path", ""))
            page_nums = table.get("page_numbers", [])
            fy = table.get("fiscal_year", "?")
            st = table.get("statement_type", "?")
            # page_nums are 0-indexed from marker-pdf; display as 1-indexed
            pages_str = ", ".join(str(p + 1) for p in page_nums)

            L.append('<div class="table-card">')
            L.append(f'<div class="table-card-header">Table {ti+1}'
                     f'<span class="tag">p.{esc(pages_str)}</span>'
                     f'<span class="tag">FY {esc(fy)}</span>'
                     f'<span class="tag">{esc(st)}</span>'
                     f'<span class="tag">{esc(pdf_name[:50])}</span></div>')

            # Three-panel: PDF | Local | Best GPT
            L.append('<div class="three-panel">')

            # Panel 1: PDF page
            L.append('<div class="panel">')
            L.append('<div class="panel-title">Original PDF Page</div>')
            page_b64 = r.get("page_image_b64", "")
            if page_b64:
                L.append(f'<img src="data:image/png;base64,{page_b64}" alt="PDF Page">')
            else:
                L.append('<div class="no-img">Page image not available</div>')
            L.append('</div>')

            # Panel 2: Local marker extraction
            L.append('<div class="panel">')
            L.append('<div class="panel-title">Local Marker Extraction</div>')
            L.append('<table class="data-table"><thead><tr>'
                     '<th>Label</th><th>Code</th><th>Tier</th><th class="num">Amount</th>'
                     '</tr></thead><tbody>')

            for item in table.get("line_items", [])[:30]:
                row_cls = ' class="subtotal-row"' if item.get("is_subtotal_row") else ""
                tier = item.get("mapping_tier", "?")
                tier_badge_cls = {"pattern": "bp", "section": "bs", "fallback": "bf"}.get(tier, "")
                badge = f'<span class="badge {tier_badge_cls}">{esc(tier)}</span>'
                cols = item.get("columns", {})
                # Get first column value
                first_val = next(iter(cols.values()), "") if cols else ""
                L.append(f'<tr{row_cls}>'
                         f'<td title="{esc(item.get("raw_label", ""))}">{esc(item.get("raw_label", "")[:40])}</td>'
                         f'<td><code style="font-size:.65rem">{esc(item.get("canonical_code", ""))}</code></td>'
                         f'<td>{badge}</td>'
                         f'<td class="num">{esc(str(first_val)[:20])}</td></tr>')

            L.append('</tbody></table></div>')

            # Panel 3: Best GPT result
            L.append('<div class="panel">')
            L.append('<div class="panel-title">Best GPT Result</div>')

            # Find best result across all strategies and models
            best_score = -1
            best_result = None
            best_label = ""
            for sname, sresults in r.get("strategy_results", {}).items():
                for model, mr in sresults.items():
                    sc = mr.get("comparison", {}).get("score", 0)
                    if sc > best_score:
                        best_score = sc
                        best_result = mr
                        best_label = f"{sname} / {model}"

            if best_result and best_result.get("parsed"):
                sc_cls = "score-high" if best_score >= 70 else ("score-mid" if best_score >= 40 else "score-low")
                L.append(f'<div style="padding:4px 8px;font-size:.72rem;color:#94a3b8">'
                         f'<span class="score-badge {sc_cls}">{best_score}</span> '
                         f'{esc(best_label)}</div>')

                L.append('<table class="data-table"><thead><tr>'
                         '<th>Label</th><th>Code</th><th class="num">Amount</th>'
                         '</tr></thead><tbody>')

                gpt_items = best_result["parsed"].get("line_items", [])
                for gi in gpt_items[:30]:
                    is_tot = gi.get("is_total") or gi.get("is_subtotal_row")
                    row_cls = ' class="subtotal-row"' if is_tot else ""
                    code = gi.get("canonical_code", "")
                    code_valid = code in VALID_CANONICAL_CODES
                    code_style = "" if code_valid else ' style="color:#f87171"'
                    amt = gi.get("amount", "")
                    if not amt:
                        # Try columns dict
                        cols = gi.get("columns", {})
                        amt = next(iter(cols.values()), "") if cols else ""
                    L.append(f'<tr{row_cls}>'
                             f'<td>{esc(str(gi.get("raw_label", ""))[:40])}</td>'
                             f'<td><code style="font-size:.65rem"{code_style}>{esc(code)}</code></td>'
                             f'<td class="num">{esc(str(amt)[:20])}</td></tr>')

                L.append('</tbody></table>')
            elif best_result and best_result.get("error"):
                L.append(f'<div class="error-msg">{esc(best_result["error"][:200])}</div>')
            else:
                L.append('<div class="no-img">No GPT results</div>')

            L.append('</div>')  # panel 3
            L.append('</div>')  # three-panel

            # Strategy comparison grid
            L.append('<div class="strategy-results">')
            for sname in STRATEGIES:
                sresults = r.get("strategy_results", {}).get(sname, {})
                if not sresults:
                    continue

                L.append(f'<div class="strategy-header">{esc(sname)}</div>')
                L.append('<div class="strategy-models">')

                for model in GPT_MODELS:
                    mr = sresults.get(model)
                    if not mr:
                        continue

                    comp = mr.get("comparison", {})
                    score = comp.get("score", 0)
                    sc_cls = ("score-high" if score >= 70
                              else "score-mid" if score >= 40
                              else "score-low" if score > 0
                              else "score-fail")

                    L.append('<div class="model-result">')
                    L.append(f'<div class="model-result-header">'
                             f'<span>{esc(model)}</span>'
                             f'<span class="score-badge {sc_cls}">{score}</span></div>')
                    L.append('<div class="model-result-body">')

                    if mr.get("error"):
                        L.append(f'<div class="error-msg">{esc(mr["error"][:200])}</div>')
                    else:
                        L.append('<div class="meta-row">')
                        L.append(f'<span class="meta-item">{mr.get("elapsed_seconds", 0):.1f}s</span>')
                        L.append(f'<span class="meta-item">{mr.get("total_tokens", 0):,} tok</span>')
                        L.append(f'<span class="meta-item">FY: {esc(str(comp.get("gpt_fy", "?")))}</span>')
                        L.append('</div>')

                        L.append('<div class="comparison-grid">')
                        L.append(f'<div class="comp-cell"><div class="comp-label">GPT Items</div><div class="comp-value">{comp.get("gpt_items_count", 0)}</div></div>')
                        L.append(f'<div class="comp-cell"><div class="comp-label">Valid Codes</div><div class="comp-value">{comp.get("gpt_valid_codes", 0)}</div></div>')
                        L.append(f'<div class="comp-cell"><div class="comp-label">Code Overlap</div><div class="comp-value">{comp.get("code_overlap", 0)}</div></div>')
                        L.append(f'<div class="comp-cell"><div class="comp-label">GPT Only</div><div class="comp-value">{comp.get("code_only_gpt", 0)}</div></div>')
                        L.append(f'<div class="comp-cell"><div class="comp-label">Local Only</div><div class="comp-value">{comp.get("code_only_local", 0)}</div></div>')
                        L.append(f'<div class="comp-cell"><div class="comp-label">With Amounts</div><div class="comp-value">{comp.get("gpt_items_with_amounts", 0)}</div></div>')
                        L.append('</div>')

                    L.append('</div></div>')  # model-result-body, model-result

                L.append('</div>')  # strategy-models

            L.append('</div>')  # strategy-results
            L.append('</div>')  # table-card

        L.append('</div></div>')  # muni-body, muni-section

    L.append(f'<footer>GPT ACFR Extraction Experiment &mdash; {datetime.now().strftime("%Y-%m-%d %H:%M:%S")} &mdash; {total_tables} tables, {total_calls} GPT calls, {total_tokens:,} tokens</footer>')
    L.append('</div></body></html>')

    return "\n".join(L)


# =========================================================================
# Main
# =========================================================================

def main():
    parser = argparse.ArgumentParser(
        description="GPT ACFR Revenue Extraction Experiment")
    parser.add_argument(
        "--municipality", default=None,
        help="Comma-separated municipality filter, or 'all' for every "
             "municipality with marker extraction data (default: TARGET_MUNIS)")
    parser.add_argument(
        "--api-key", default=None,
        help="OpenAI API key (or set OPENAI_API_KEY env)")
    parser.add_argument(
        "--models", default=",".join(GPT_MODELS),
        help=f"Comma-separated GPT models (default: {','.join(GPT_MODELS)})")
    parser.add_argument(
        "--strategies", default=",".join(STRATEGIES.keys()),
        help="Comma-separated strategies to test")
    parser.add_argument(
        "--max-tables", type=int, default=3,
        help="Max tables per municipality")
    parser.add_argument(
        "--skip-render", action="store_true",
        help="Skip PDF page rendering (faster for testing)")
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="Verbose output")
    args = parser.parse_args()

    api_key = args.api_key or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("ERROR: No OpenAI API key provided.")
        print("Set OPENAI_API_KEY env var or use --api-key")
        sys.exit(1)

    client = OpenAI(api_key=api_key)

    models = [m.strip() for m in args.models.split(",")]
    strategies_list = [s.strip() for s in args.strategies.split(",")]
    strategies_list = [s for s in strategies_list if s in STRATEGIES]

    # Determine municipality list
    if args.municipality and args.municipality.lower() == "all":
        # Scan extracted_revenues_marker for all available municipalities
        munis = sorted(
            p.stem for p in EXTRACTED_DIR.glob("*.json") if p.stat().st_size > 0
        )
    elif args.municipality:
        munis = [m.strip().lower() for m in args.municipality.split(",")]
    else:
        munis = list(TARGET_MUNIS)

    print(f"GPT ACFR Extraction Experiment")
    print(f"  Municipalities: {', '.join(munis)}")
    print(f"  Models: {', '.join(models)}")
    print(f"  Strategies: {', '.join(strategies_list)}")
    print(f"  Max tables per muni: {args.max_tables}")
    print()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    experiment_results = []

    for muni in munis:
        display = muni.replace("-", " ").title()
        print(f"\n{'='*60}")
        print(f"  {display}")
        print(f"{'='*60}")

        all_tables = load_marker_extractions(muni)
        if not all_tables:
            print(f"  No marker extraction data found for {muni}")
            continue

        print(f"  Loaded {len(all_tables)} marker-extracted tables")

        selected = select_representative_tables(all_tables, args.max_tables)
        print(f"  Selected {len(selected)} representative tables")

        for ti, table in enumerate(selected):
            pdf_path = table.get("pdf_path", "")
            page_nums = table.get("page_numbers", [])
            fy = table.get("fiscal_year", "?")
            n_items = len(table.get("line_items", []))

            print(f"\n  Table {ti+1}: FY{fy}, p.{page_nums}, "
                  f"{n_items} items, {os.path.basename(pdf_path)}")

            raw_md = get_raw_markdown_for_table(muni, table)
            table_md = get_table_markdown_only(table, muni)
            print(f"    Raw markdown: {len(raw_md)} chars, "
                  f"table markdown: {len(table_md)} chars")

            page_b64 = ""
            if not args.skip_render and page_nums and pdf_path:
                page_b64 = render_page_to_base64(pdf_path, page_nums[0])
                if page_b64:
                    print(f"    Page image rendered")

            strategy_results = {}

            for sname in strategies_list:
                builder = STRATEGIES[sname]
                strategy_results[sname] = {}

                for model in models:
                    print(f"    [{sname}][{model}] ...", end="", flush=True)

                    messages = builder(muni, table, raw_md or table_md)
                    result = call_gpt(client, model, messages)

                    comparison = score_gpt_result(result, table)
                    result["comparison"] = comparison

                    strategy_results[sname][model] = result

                    if result["success"]:
                        n_gpt = (len(result["parsed"].get("line_items", []))
                                 if result["parsed"] else 0)
                        print(f" score={comparison['score']}, "
                              f"items={n_gpt}, "
                              f"{result['elapsed_seconds']}s, "
                              f"{result['total_tokens']} tok")
                    else:
                        print(f" ERROR: {result['error'][:60]}")

                    time.sleep(0.5)

            experiment_results.append({
                "municipality": muni,
                "table_index": ti,
                "local_table": table,
                "raw_markdown": raw_md[:2000],
                "page_image_b64": page_b64,
                "strategy_results": strategy_results,
            })

    # Save raw results (without b64 images for size)
    results_path = OUTPUT_DIR / "experiment_results.json"
    results_for_save = []
    for r in experiment_results:
        r_copy = {k: v for k, v in r.items() if k != "page_image_b64"}
        results_for_save.append(r_copy)

    with open(results_path, "w") as f:
        json.dump(results_for_save, f, indent=2, default=str)
    print(f"\nResults saved to {results_path}")

    # Generate HTML report
    print("Generating HTML report...")
    html = generate_html_report(experiment_results)
    REPORT_PATH.write_text(html)
    sz = REPORT_PATH.stat().st_size
    print(f"Report written to {REPORT_PATH}")
    print(f"  Size: {sz / (1024*1024):.1f} MB")

    # Summary
    print(f"\n{'='*60}")
    print("EXPERIMENT SUMMARY")
    print(f"{'='*60}")
    print(f"Tables tested:    {len(experiment_results)}")
    print(f"Models tested:    {', '.join(models)}")
    print(f"Strategies:       {', '.join(strategies_list)}")

    total_tokens = 0
    for r in experiment_results:
        for sresults in r.get("strategy_results", {}).values():
            for mr in sresults.values():
                total_tokens += mr.get("total_tokens", 0)
    print(f"Total tokens:     {total_tokens:,}")

    # Best strategy/model combo
    scores_by_sm: dict[str, list[int]] = {}
    for r in experiment_results:
        for sname, sresults in r.get("strategy_results", {}).items():
            for model, mr in sresults.items():
                key = f"{sname} / {model}"
                sc = mr.get("comparison", {}).get("score", 0)
                scores_by_sm.setdefault(key, []).append(sc)

    if scores_by_sm:
        print(f"\nAverage scores by strategy + model:")
        for key, scores in sorted(scores_by_sm.items(),
                                   key=lambda x: -sum(x[1])/len(x[1])
                                   if x[1] else 0):
            avg = sum(scores) / len(scores) if scores else 0
            print(f"  {key:<40} avg={avg:.0f}  "
                  f"(range {min(scores)}-{max(scores)})")

    print(f"\nOpen report: file://{REPORT_PATH}")


if __name__ == "__main__":
    main()
