#!/usr/bin/env python3
"""
Budget Trend Analysis — Virginia Municipalities
Reads normalized table extracts, classifies tables, extracts 5 key financial
metrics across fiscal years, computes YoY trends, and outputs per-municipality
JSON + an HTML dashboard.

Usage:
    python analyze-budget-trends.py \
        --input-dir budget-table-extracts/ \
        --output-dir budget-table-extracts/budget-trend-analysis/ \
        --ontology budget-ontology.json \
        [--municipality NAME]
"""

# =============================================================================
# Section 1: Imports, constants, POPULATIONS dict
# =============================================================================
import argparse
import json
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent.parent

# 2020 US Census populations (from financial_comparison.py)
POPULATIONS = {
    "accomack": 33_413, "albemarle": 112_395, "alexandria": 159_467,
    "alleghany": 14_860, "amelia": 13_145, "amherst": 31_605,
    "appomattox": 16_067, "arlington": 238_643, "augusta": 76_363,
    "bath": 4_209, "bedford": 79_462, "bland": 6_064,
    "botetourt": 33_596, "bristol": 17_141, "brunswick": 15_849,
    "buchanan": 20_645, "buckingham": 16_824, "buena-vista": 6_478,
    "campbell": 55_514, "caroline": 30_725, "carroll": 28_756,
    "charlotte": 11_529, "charlottesville": 49_071, "chesterfield": 364_548,
    "clarke": 14_783, "covington": 5_538, "cumberland": 9_675,
    "danville": 40_044, "dinwiddie": 28_544, "fairfax": 1_150_309,
    "fairfax-city": 24_019, "falls-church": 14_658, "floyd": 15_749,
    "franklin-city": 8_180, "franklin-county": 56_042, "frederick": 91_419,
    "galax": 6_347, "giles": 16_720, "goochland": 24_727,
    "grayson": 15_333, "greene": 20_353, "greensville": 11_336,
    "hanover": 109_193, "henrico": 334_389, "henry": 50_557,
    "highland": 2_190, "hopewell": 22_529, "isle-of-wight": 38_606,
    "king-and-queen": 7_025, "king-george": 26_836, "king-william": 17_148,
    "lancaster": 10_603, "lee": 22_529, "loudoun": 420_959,
    "lynchburg": 82_168, "madison": 13_261, "manassas": 41_085,
    "manassas-park": 17_478, "martinsville": 12_554, "mathews": 8_533,
    "mecklenburg": 30_587, "middlesex": 10_582, "montgomery": 98_535,
    "nelson": 14_775, "newport-news": 186_247, "norfolk": 238_005,
    "northampton": 11_432, "nottoway": 15_232, "orange": 37_051,
    "page": 23_902, "petersburg": 33_458, "poquoson": 12_460,
    "powhatan": 30_333, "prince-edward": 22_802, "prince-george": 38_353,
    "prince-william": 482_204, "pulaski": 33_400, "radford": 18_249,
    "rappahannock": 7_370, "richmond": 226_610, "richmond-county": 8_923,
    "roanoke-county": 94_186, "rockbridge": 22_573, "rockingham": 83_757,
    "russell": 25_923, "salem": 25_301, "scott": 21_566,
    "shenandoah": 44_186, "southampton": 17_631, "spotsylvania": 140_382,
    "stafford": 156_927, "suffolk": 92_108, "surry": 6_422,
    "sussex": 10_804, "tazewell": 40_595, "warren": 40_727,
    "washington": 53_935, "westmoreland": 18_122, "williamsburg": 15_425,
    "winchester": 28_078, "wise": 36_529, "york": 71_049,
}

# Budget phase priority (higher = preferred)
PHASE_PRIORITY = {
    "Adopted": 5, "Amended": 4, "Proposed": 3, "Estimated": 2, "Actual": 1,
}

# Source file priority (higher = preferred)
def source_file_priority(fname):
    lower = fname.lower()
    if any(w in lower for w in ["adopted_budget", "adopted-budget", "budget_adopted",
                                 "adopted", "all-in-one", "all_in_one"]):
        return 4
    if any(w in lower for w in ["proposed", "budget", "appropriation"]):
        return 3
    if any(w in lower for w in ["acfr", "cafr", "financial_report",
                                 "annual_comprehensive"]):
        return 2
    return 1

# Departments we track
TRACKED_DEPARTMENTS = [
    "Police", "Fire & Rescue", "Public Works", "Parks & Recreation",
    "Public Schools", "Social Services", "Libraries",
]

# Revenue types we track
TRACKED_REVENUE_TYPES = [
    "Real Estate Tax", "Property Tax", "Sales Tax", "Meals Tax",
    "State/Commonwealth Revenue", "Federal Revenue", "Permits & Fees",
]

# Section/row patterns for identifying CAFR revenue summary tables (Pass 1)
REVENUE_SECTION_MARKERS = ["revenues", "revenue summary"]
TOTAL_REVENUE_PATTERNS = [
    "total revenue", "total revenues", "total receipts",
    "total resources", "total sources",
]
FUND_COLUMN_KEYWORDS = [
    "general", "special revenue", "capital project", "enterprise",
    "debt service", "total governmental", "total fund", "internal service",
]
ACTUAL_COLUMN_KEYWORDS = ["actual", "audited"]
TOTAL_COLUMN_KEYWORDS = ["total governmental", "total fund", "total"]


# =============================================================================
# Section 2: Dataclasses
# =============================================================================
@dataclass
class FiscalYearColumn:
    """A column in a table identified as a fiscal year."""
    col_index: int
    year: int              # e.g. 2025
    phase: str = ""        # Adopted, Proposed, Actual, etc.
    raw_header: str = ""


@dataclass
class BudgetMetric:
    """A single extracted budget metric for a fiscal year."""
    category: str          # e.g. "total_expenditures", "police_spending"
    subcategory: str = ""  # e.g. "General Fund", "Property Tax"
    fiscal_year: int = 0
    amount: float = 0.0
    phase: str = ""        # Adopted, Proposed, etc.
    confidence: int = 0
    source_file: str = ""
    source_page: int = 0
    label: str = ""        # Row label that matched


@dataclass
class YearTrend:
    """Trend data for a single fiscal year."""
    fiscal_year: int = 0
    amount: float = 0.0
    phase: str = ""
    yoy_dollar: Optional[float] = None
    yoy_pct: Optional[float] = None


@dataclass
class MetricTrend:
    """Multi-year trend for a metric category."""
    category: str = ""
    subcategory: str = ""
    years: list = field(default_factory=list)
    cagr: Optional[float] = None


@dataclass
class FiscalFact:
    """A contextual fiscal fact extracted from page text via NLP/regex."""
    fact_type: str        # "assessed_value", "tax_rate", "revenue_share", "budget_total"
    text: str             # The matched sentence
    value: float = 0.0    # Extracted numeric value
    unit: str = ""        # "dollars", "percent", "rate_per_100"
    year: int = 0         # Extracted year if present
    subject: str = ""     # e.g., "real property", "real estate tax"
    source_file: str = ""
    source_page: int = 0


@dataclass
class ReadingSummary:
    """Summary of all readings for a single metric, with consensus result."""
    readings: list = field(default_factory=list)  # [{amount, source_file, page, phase, confidence, label}]
    consensus_value: float = 0.0
    n_readings: int = 0
    n_agreeing: int = 0
    agreement_pct: float = 0.0
    outliers_removed: int = 0
    method: str = ""  # "median_cluster", "single_reading", "fallback"


@dataclass
class MunicipalityTrends:
    """All trend data for a municipality."""
    municipality: str = ""
    population: int = 0
    tables_analyzed: int = 0
    tables_used: int = 0
    fiscal_year_range: list = field(default_factory=list)
    total_expenditures: list = field(default_factory=list)
    department_spending: dict = field(default_factory=dict)
    revenue_trends: list = field(default_factory=list)
    revenue_by_type: dict = field(default_factory=dict)
    debt_service: list = field(default_factory=list)
    personnel_costs: list = field(default_factory=list)
    per_capita: dict = field(default_factory=dict)
    highlights: dict = field(default_factory=dict)
    fiscal_facts: list = field(default_factory=list)  # List of FiscalFact dicts
    metric_readings: dict = field(default_factory=dict)  # "cat|subcat|FY" -> ReadingSummary dict


# =============================================================================
# Section 3: Parsing (FY headers, dollar values, scale detection)
# =============================================================================

# Regex cascade for fiscal year parsing (most specific to least)
FY_LONG_RE = re.compile(
    r'FY\s*(\d{4})\s*(?:\n\s*)?'
    r'(Adopted|Proposed|Actual|Amended|Estimated|Recommended|Approved|'
    r'Revised|Audited|Budget|Projected|Forecast|Re-estimated)?',
    re.IGNORECASE
)
FY_SHORT_RE = re.compile(r'FY\s*(\d{2})\b', re.IGNORECASE)
RANGE_RE = re.compile(r'(\d{4})\s*[-–]\s*(\d{2})\b')
BARE_YEAR_RE = re.compile(r'\b(20[0-4]\d)\b')

# Phase patterns for column sub-headers
PHASE_RE = re.compile(
    r'(Adopted|Proposed|Actual|Amended|Estimated|Recommended|Approved|'
    r'Revised|Audited|Budget|Projected|Forecast|Re-estimated)',
    re.IGNORECASE
)

PHASE_NORMALIZE = {
    "adopted": "Adopted", "approved": "Adopted",
    "proposed": "Proposed", "recommended": "Proposed",
    "actual": "Actual", "audited": "Actual",
    "amended": "Amended", "revised": "Amended",
    "estimated": "Estimated", "projected": "Estimated",
    "forecast": "Estimated", "re-estimated": "Estimated",
    "budget": "",
}


def normalize_phase(raw):
    if not raw:
        return ""
    return PHASE_NORMALIZE.get(raw.lower().strip(), "")


def parse_fy_from_header(header_text):
    """Parse a fiscal year and optional phase from a header string.

    Returns (year: int, phase: str) or (None, None).
    """
    if not header_text:
        return None, None
    text = header_text.strip()

    # Skip variance/change/difference columns — they aren't budget amounts
    lower_text = text.lower()
    if any(kw in lower_text for kw in [
        "variance", "change", "difference", "increase", "decrease",
        "% change", "percent"
    ]):
        return None, None

    # Pattern 1: FY 2025 [Adopted]
    m = FY_LONG_RE.search(text)
    if m:
        year = int(m.group(1))
        phase = normalize_phase(m.group(2)) if m.group(2) else ""
        return year, phase

    # Pattern 2: FY23 (short form)
    m = FY_SHORT_RE.search(text)
    if m:
        short = int(m.group(1))
        year = 2000 + short if short < 50 else 1900 + short
        # Check for phase elsewhere in header
        pm = PHASE_RE.search(text)
        phase = normalize_phase(pm.group(1)) if pm else ""
        return year, phase

    # Pattern 3: 2024-25 (range, take end year)
    m = RANGE_RE.search(text)
    if m:
        end_short = int(m.group(2))
        year = 2000 + end_short if end_short < 50 else 1900 + end_short
        pm = PHASE_RE.search(text)
        phase = normalize_phase(pm.group(1)) if pm else ""
        return year, phase

    # Pattern 4: bare year 2025
    m = BARE_YEAR_RE.search(text)
    if m:
        year = int(m.group(1))
        pm = PHASE_RE.search(text)
        phase = normalize_phase(pm.group(1)) if pm else ""
        return year, phase

    return None, None


def parse_fy_columns(table):
    """Identify fiscal year columns from table headers, returning list of FiscalYearColumn.

    Also checks first data row as sub-header when main headers lack FY info.
    """
    headers = [str(h) if h else "" for h in table.get("raw_headers", [])]
    rows = table.get("raw_rows", [])
    columns = []

    # Try main headers first
    for i, hdr in enumerate(headers):
        year, phase = parse_fy_from_header(hdr)
        if year and 2015 <= year <= 2035:
            columns.append(FiscalYearColumn(
                col_index=i, year=year, phase=phase, raw_header=hdr
            ))

    # If no FY columns found in headers, check first few data rows as sub-headers
    if not columns and rows:
        for row_idx in range(min(5, len(rows))):
            check_row = [_safe_str(c) for c in rows[row_idx]]
            found_in_row = []
            for i, cell in enumerate(check_row):
                year, phase = parse_fy_from_header(cell)
                if year and 2015 <= year <= 2035:
                    found_in_row.append(FiscalYearColumn(
                        col_index=i, year=year, phase=phase, raw_header=cell
                    ))
            if found_in_row:
                columns = found_in_row
                break

    # Special case: if the only FY column is in column 0 (a label column),
    # map the first data column (column 1) to that FY instead
    if len(columns) == 1 and columns[0].col_index == 0:
        num_cols = len(headers)
        if num_cols > 1:
            columns[0] = FiscalYearColumn(
                col_index=1,
                year=columns[0].year,
                phase=columns[0].phase,
                raw_header=columns[0].raw_header,
            )

    # If phase is missing, try to infer from page_text or headers
    if columns and not any(c.phase for c in columns):
        page_text = _safe_str(table.get("page_text", ""))
        all_header_text = " ".join(headers)
        context = page_text[:500] + " " + all_header_text
        pm = PHASE_RE.search(context)
        if pm:
            phase = normalize_phase(pm.group(1))
            for c in columns:
                if not c.phase:
                    c.phase = phase

    return columns


# Dollar parsing
DOLLAR_RE = re.compile(r'^\s*\$?\s*([\d,]+(?:\.\d+)?)\s*$')
NEGATIVE_RE = re.compile(r'^\s*\(?\$?\s*([\d,]+(?:\.\d+)?)\s*\)?\s*$')
DOLLAR_M_RE = re.compile(r'^\s*\$?([\d.]+)\s*[Mm]\s*$')


def parse_dollar(cell_text):
    """Parse a dollar value from a table cell. Returns float or None.

    Handles: $1,234,567 | 1,234,567 | (1,234) [negative] | $1.5M
    """
    if not cell_text:
        return None
    text = cell_text.strip()
    if not text or text in ("-", "—", "–", "N/A", "n/a", ""):
        return None

    # Check for M/million shorthand: $76.5M
    m = DOLLAR_M_RE.match(text)
    if m:
        try:
            return float(m.group(1)) * 1_000_000
        except ValueError:
            pass

    # Negative: (1,234)
    is_negative = text.startswith("(") or text.startswith("-(") or text.startswith("-$")

    # Clean the text
    cleaned = text.replace("$", "").replace(",", "").replace(" ", "")
    cleaned = cleaned.strip("()")
    cleaned = cleaned.lstrip("-")

    # Must have at least one digit
    if not any(c.isdigit() for c in cleaned):
        return None

    try:
        val = float(cleaned)
    except ValueError:
        return None

    if is_negative:
        val = -val

    return val


def _safe_str(val):
    """Convert a value to str, handling None."""
    return str(val) if val is not None else ""


def _safe_join(items):
    """Join items as strings, handling None values."""
    return " ".join(_safe_str(x) for x in items)


def detect_scale(table):
    """Detect if table values are in thousands or millions from page_text.

    Returns multiplier: 1, 1000, or 1_000_000.
    """
    page_text = (_safe_str(table.get("page_text", "")) + " " +
                 _safe_join(table.get("raw_headers", [])))
    lower = page_text.lower()

    if any(p in lower for p in ["(in millions)", "in millions", "(millions)",
                                 "amounts in millions"]):
        return 1_000_000
    if any(p in lower for p in ["(in thousands)", "in thousands", "(thousands)",
                                 "(000s)", "(000's)", "amounts in thousands"]):
        return 1_000
    return 1


# =============================================================================
# Section 4: Table classification
# =============================================================================

def classify_table(table, ontology):
    """Classify a table's purpose(s) based on ontology_matches and text analysis.

    Returns set of purpose strings: 'expenditure_summary', 'revenue_summary',
    'department_detail', 'debt_schedule', 'personnel_detail', 'tax_rate_schedule'
    """
    purposes = set()
    om = table.get("ontology_matches", {})
    headers = [str(h) if h else "" for h in table.get("raw_headers", [])]
    rows = table.get("raw_rows", [])
    label = str(table.get("label", "") or "")
    page_text = str(table.get("page_text", "") or "")

    def safe_join(items):
        return " ".join(str(x) if x else "" for x in items)

    all_text = (label + " " + safe_join(headers) + " " +
                " ".join(safe_join(r) for r in rows[:15]))
    lower = all_text.lower()
    label_lower = label.lower()

    # Row-0 text for quick checks
    row0_text = _safe_join(rows[0]).lower() if rows else ""

    # --- Expenditure summary ---
    if om.get("fund_types") and any(
        kw in lower for kw in [
            "total expenditure", "total appropriation", "total budget",
            "expenditure summary", "all funds summary",
            "total expenses", "total disbursement",
            "total uses", "grand total"
        ]
    ):
        purposes.add("expenditure_summary")
    elif any(kw in label_lower for kw in [
        "budget summary", "expenditure summary", "all funds",
        "fund summary"
    ]):
        purposes.add("expenditure_summary")

    # --- Revenue summary ---
    if om.get("revenue_types") and any(
        kw in lower for kw in [
            "total revenue", "revenue summary", "total receipts",
            "total resources", "total sources",
            "revenue from local source", "general fund revenue"
        ]
    ):
        purposes.add("revenue_summary")
    elif any(kw in label_lower for kw in [
        "revenue summary", "revenue detail"
    ]):
        purposes.add("revenue_summary")

    # --- Department detail ---
    if len(om.get("departments", [])) >= 2:
        purposes.add("department_detail")
    elif om.get("departments") and any(
        kw in lower for kw in [
            "by department", "by division", "department summary",
            "departmental", "division description"
        ]
    ):
        purposes.add("department_detail")

    # --- Debt schedule ---
    if any(kw in lower for kw in [
        "debt service", "bond", "principal", "interest payment",
        "outstanding debt", "debt schedule", "bond referenda",
        "general obligation", "revenue bond"
    ]):
        purposes.add("debt_schedule")
    elif "Debt Service" in om.get("expenditure_categories", []):
        purposes.add("debt_schedule")

    # --- Personnel detail ---
    if any(kw in lower for kw in [
        "personal services", "salaries and wages", "salaries & wages",
        "personnel services", "fringe benefits", "employee benefits",
        "staffing summary", "personnel summary", "fte"
    ]):
        purposes.add("personnel_detail")
    elif ("Personal Services" in om.get("expenditure_categories", []) or
          "Fringe Benefits" in om.get("expenditure_categories", [])):
        # Only if the table seems focused on personnel
        personnel_rows = sum(1 for r in rows[:20]
                           if any(kw in _safe_join(r).lower()
                                  for kw in ["salari", "wage", "benefit",
                                             "personnel", "fringe", "fica",
                                             "retirement", "health insur"]))
        if personnel_rows >= 2:
            purposes.add("personnel_detail")

    # --- Tax rate schedule ---
    if any(kw in lower for kw in [
        "tax rate", "rate per $100", "levy rate", "tax levy"
    ]):
        # Verify small decimal values in data
        for r in rows[:10]:
            for cell in r:
                try:
                    v = float(_safe_str(cell).replace("$", "").replace(",", "").strip())
                    if 0.01 < v < 20.0:
                        purposes.add("tax_rate_schedule")
                        break
                except (ValueError, AttributeError):
                    pass

    return purposes


def score_revenue_summary_table(table, ontology):
    """Score a table 0–100 for being a comprehensive CAFR revenue summary.

    Fast/lightweight — only checks row labels and headers.
    Tables scoring >= 50 are candidates for ground-truth extraction.
    """
    rows = table.get("raw_rows", [])
    if not rows:
        return 0

    score = 0

    # Build set of all revenue type aliases and hierarchy parent names (lowercase)
    rev_aliases = set()
    for canonical, aliases in ontology.get("revenue_types", {}).items():
        rev_aliases.add(canonical.lower())
        for a in aliases:
            rev_aliases.add(a.lower())
    hierarchy = ontology.get("revenue_hierarchy", {})
    for parent_name in hierarchy:
        rev_aliases.add(parent_name.lower())

    # Count distinct revenue category rows
    matched_categories = set()
    has_total_revenues = False
    has_section_header = False

    for row in rows:
        if not row:
            continue
        row_str = [_safe_str(c) for c in row]
        label = row_str[0].strip() if row_str else ""
        lower = label.lower()

        # Check for "Total Revenues" row
        if any(pat in lower for pat in TOTAL_REVENUE_PATTERNS):
            has_total_revenues = True

        # Check for "REVENUES" section header
        if lower.strip() in REVENUE_SECTION_MARKERS:
            has_section_header = True

        # Check if row label matches a revenue category
        for alias in rev_aliases:
            if alias in lower and len(alias) >= 4:
                matched_categories.add(alias)
                break

    # +30: 4+ distinct revenue category rows
    if len(matched_categories) >= 4:
        score += 30

    # +20: Has "Total Revenues" row
    if has_total_revenues:
        score += 20

    # +15: Has "REVENUES" section header
    if has_section_header:
        score += 15

    # +15: Has fund-type or phase-type column headers in data rows 0-9
    has_fund_or_phase_cols = False
    for row_idx in range(min(10, len(rows))):
        row_str = [_safe_str(c).lower() for c in rows[row_idx]]
        fund_matches = sum(1 for cell in row_str
                          if any(kw in cell for kw in FUND_COLUMN_KEYWORDS))
        phase_matches = sum(1 for cell in row_str
                           if any(kw in cell for kw in ACTUAL_COLUMN_KEYWORDS))
        if fund_matches >= 2 or phase_matches >= 2:
            has_fund_or_phase_cols = True
            break
    if has_fund_or_phase_cols:
        score += 15

    # +10: Has "Total" or "Actual" column in header rows
    has_total_or_actual_col = False
    for row_idx in range(min(10, len(rows))):
        row_str = [_safe_str(c).lower() for c in rows[row_idx]]
        if any(any(kw in cell for kw in TOTAL_COLUMN_KEYWORDS) for cell in row_str):
            has_total_or_actual_col = True
            break
        if any(any(kw in cell for kw in ACTUAL_COLUMN_KEYWORDS) for cell in row_str):
            has_total_or_actual_col = True
            break
    if has_total_or_actual_col:
        score += 10

    # +10: Source file name contains CAFR/ACFR indicators
    source_file = _safe_str(table.get("source_file", "")).lower()
    if any(kw in source_file for kw in ["cafr", "acfr", "financial_report",
                                         "annual_comprehensive"]):
        score += 10

    # -20: If table has FY columns (already handled by existing pipeline)
    headers = [_safe_str(h) for h in table.get("raw_headers", [])]
    for hdr in headers:
        year, _ = parse_fy_from_header(hdr)
        if year and 2015 <= year <= 2035:
            score -= 20
            break

    return max(score, 0)


def detect_summary_columns(table, ontology):
    """Detect the value column, fiscal year, and data start row for a CAFR summary table.

    Scans data rows 0-9 to find actual column headers (since raw_headers often
    contain the city name, not column labels).

    Returns (value_col_index, fiscal_year, data_start_row) or None.
    """
    rows = table.get("raw_rows", [])
    if not rows:
        return None

    # Build fund-type alias lookup (lowercase -> canonical)
    fund_aliases = {}
    for canonical, aliases in ontology.get("fund_types", {}).items():
        fund_aliases[canonical.lower()] = canonical
        for a in aliases:
            fund_aliases[a.lower()] = canonical

    header_row_idx = None
    value_col = None
    is_fund_table = False
    is_phase_table = False

    # Scan rows 0-9 for column headers
    for row_idx in range(min(10, len(rows))):
        row_str = [_safe_str(c).lower().strip() for c in rows[row_idx]]

        # Check if 2+ cells match fund-type aliases
        fund_matches = []
        for ci, cell in enumerate(row_str):
            for alias in fund_aliases:
                if alias in cell and len(alias) >= 4:
                    fund_matches.append(ci)
                    break
        if len(fund_matches) >= 2:
            header_row_idx = row_idx
            is_fund_table = True
            # Build combined multi-row header per column (rows 0 through header_row)
            # to handle headers split across multiple rows like "Total" / "Governmental" / "Funds"
            num_cols = len(row_str)
            combined = [""] * num_cols
            for ri in range(row_idx + 1):
                prev_row = [_safe_str(c).lower().strip() for c in rows[ri]]
                for ci in range(min(len(prev_row), num_cols)):
                    if prev_row[ci]:
                        combined[ci] = (combined[ci] + " " + prev_row[ci]).strip()
            # Find the "Total" column — prefer rightmost "total" match using combined headers
            for ci in reversed(range(num_cols)):
                if any(kw in combined[ci] for kw in TOTAL_COLUMN_KEYWORDS):
                    value_col = ci
                    break
            # Also check the single header row as fallback
            if value_col is None:
                for ci in reversed(range(len(row_str))):
                    if any(kw in row_str[ci] for kw in TOTAL_COLUMN_KEYWORDS):
                        value_col = ci
                        break
            # Fallback: rightmost fund column
            if value_col is None and fund_matches:
                value_col = max(fund_matches)
            break

        # Check if 2+ cells match phase keywords (Original Budget, Actual, etc.)
        phase_keywords = ["actual", "audited", "original", "budget", "final",
                          "adopted", "amended", "variance"]
        phase_matches = []
        for ci, cell in enumerate(row_str):
            if any(kw in cell for kw in phase_keywords):
                phase_matches.append((ci, cell))
        if len(phase_matches) >= 2:
            header_row_idx = row_idx
            is_phase_table = True
            # Prefer "Actual" column
            for ci, cell in phase_matches:
                if any(kw in cell for kw in ACTUAL_COLUMN_KEYWORDS):
                    value_col = ci
                    break
            # Fallback: last column before variance
            if value_col is None:
                non_variance = [(ci, cell) for ci, cell in phase_matches
                               if "variance" not in cell and "change" not in cell]
                if non_variance:
                    value_col = non_variance[-1][0]
            break

    if value_col is None:
        return None

    # --- Determine fiscal year ---
    fiscal_year = None

    # Try page_text first: "Fiscal Year Ended June 30, YYYY"
    page_text = _safe_str(table.get("page_text", ""))
    fy_ended_re = re.compile(
        r'(?:fiscal\s+year\s+ended|year\s+ended|for\s+the\s+(?:fiscal\s+)?year\s+ended)'
        r'[^0-9]*(\d{4})', re.IGNORECASE)
    m = fy_ended_re.search(page_text)
    if m:
        fiscal_year = int(m.group(1))

    # Try table label
    if not fiscal_year:
        label_text = _safe_str(table.get("label", ""))
        m = fy_ended_re.search(label_text)
        if m:
            fiscal_year = int(m.group(1))

    # Try data rows 0-9 for FY text
    if not fiscal_year:
        for row_idx in range(min(10, len(rows))):
            row_text = " ".join(_safe_str(c) for c in rows[row_idx])
            m = fy_ended_re.search(row_text)
            if m:
                fiscal_year = int(m.group(1))
                break
            # Also try parse_fy_from_header on each cell
            for cell in rows[row_idx]:
                yr, _ = parse_fy_from_header(_safe_str(cell))
                if yr and 2015 <= yr <= 2035:
                    fiscal_year = yr
                    break
            if fiscal_year:
                break

    if not fiscal_year or not (2015 <= fiscal_year <= 2035):
        return None

    # --- Determine data start row ---
    # First row after header row AND after any section header ("REVENUES")
    data_start = (header_row_idx + 1) if header_row_idx is not None else 0
    for row_idx in range(data_start, min(data_start + 5, len(rows))):
        row_str = [_safe_str(c) for c in rows[row_idx]]
        label = row_str[0].strip().lower() if row_str else ""
        if label in REVENUE_SECTION_MARKERS:
            data_start = row_idx + 1
            break

    return (value_col, fiscal_year, data_start)


# =============================================================================
# Section 5: Extractors (one per category)
# =============================================================================

def _extract_row_values(row, fy_columns, scale):
    """Extract dollar values from a row for each FY column.

    Returns list of (year, phase, amount) tuples.
    """
    results = []
    for fyc in fy_columns:
        if fyc.col_index < len(row):
            val = parse_dollar(_safe_str(row[fyc.col_index]))
            if val is not None:
                val *= scale
                results.append((fyc.year, fyc.phase, val))
    return results


def _match_row_label(row, patterns, col0_only=True):
    """Check if a row's label matches any of the given patterns.

    Returns the matched pattern name or None.
    """
    text = row[0] if col0_only else " ".join(row)
    lower = text.lower().strip()
    for name, pats in patterns.items():
        for pat in pats:
            if pat.lower() in lower:
                return name
    return None


def extract_total_expenditures(table, fy_columns, ontology):
    """Extract total expenditure figures from a table.

    Looks for rows with 'Total Expenditures/Budget/Appropriations'
    and fund-level breakdowns.
    """
    metrics = []
    rows = table.get("raw_rows", [])
    scale = detect_scale(table)
    source = table.get("source_file", "")
    page = table.get("page", 0)
    conf = table.get("confidence", 0)

    total_patterns = {
        "Total Expenditures": [
            "total expenditures", "total expenditure",
            "total expenses", "total appropriation",
            "total budget", "total disbursement",
            "grand total", "total uses",
            "total charges to appropriation",
            "total city expenditure", "total county expenditure",
            "total town expenditure",
        ],
    }

    fund_patterns = {
        "General Fund": ["general fund"],
        "Enterprise Fund": ["enterprise fund", "enterprise"],
        "Capital Fund": ["capital fund", "capital improvement", "capital projects", "cip"],
        "Debt Service Fund": ["debt service fund"],
        "School Fund": ["school fund", "school operating", "education fund"],
        "Special Revenue Fund": ["special revenue"],
    }

    for i, row in enumerate(rows):
        if not row:
            continue
        row = [_safe_str(c) for c in row]
        if not row[0].strip():
            continue
        label = row[0].strip()
        lower = label.lower()

        # Total expenditures — must not be a department sub-total
        # Reject patterns like "TOTAL Police - Detail Expenditures"
        is_dept_subtotal = bool(re.search(
            r'total\s+\w[\w\s&\'-]*\s*[-–]\s*(detail|detailed)\s+expenditure',
            lower
        ))
        is_fund_subtotal = bool(re.search(
            r'total\s+\w[\w\s&\'-]*\s+fund[s]?\s+expenditure',
            lower
        ))

        if (not is_dept_subtotal and not is_fund_subtotal and
            any(pat in lower for pat in total_patterns["Total Expenditures"])):
            values = _extract_row_values(row, fy_columns, scale)
            for year, phase, amount in values:
                if amount > 0:
                    metrics.append(BudgetMetric(
                        category="total_expenditures",
                        subcategory="All Funds",
                        fiscal_year=year, amount=amount, phase=phase,
                        confidence=conf, source_file=source,
                        source_page=page, label=label,
                    ))

        # Fund-level breakdowns
        for fund_name, pats in fund_patterns.items():
            if any(pat in lower for pat in pats):
                values = _extract_row_values(row, fy_columns, scale)
                for year, phase, amount in values:
                    if amount > 0:
                        metrics.append(BudgetMetric(
                            category="total_expenditures",
                            subcategory=fund_name,
                            fiscal_year=year, amount=amount, phase=phase,
                            confidence=conf, source_file=source,
                            source_page=page, label=label,
                        ))

    return metrics


def extract_department_spending(table, fy_columns, ontology):
    """Extract per-department spending from a table."""
    metrics = []
    rows = table.get("raw_rows", [])
    scale = detect_scale(table)
    source = table.get("source_file", "")
    page = table.get("page", 0)
    conf = table.get("confidence", 0)

    # Build lookup from ontology
    dept_lookup = {}
    for canonical, aliases in ontology.get("departments", {}).items():
        if canonical in TRACKED_DEPARTMENTS:
            for alias in aliases:
                dept_lookup[alias.lower()] = canonical

    for row in rows:
        if not row:
            continue
        row = [_safe_str(c) for c in row]
        if not row[0].strip():
            continue
        label = row[0].strip()
        lower = label.lower()

        matched_dept = None
        for alias, canonical in dept_lookup.items():
            if alias in lower:
                matched_dept = canonical
                break

        if matched_dept:
            values = _extract_row_values(row, fy_columns, scale)
            for year, phase, amount in values:
                if amount > 0:
                    metrics.append(BudgetMetric(
                        category="department_spending",
                        subcategory=matched_dept,
                        fiscal_year=year, amount=amount, phase=phase,
                        confidence=conf, source_file=source,
                        source_page=page, label=label,
                    ))

    return metrics


def extract_revenue_trends(table, fy_columns, ontology):
    """Extract revenue totals and breakdowns by type.

    Two extraction modes:
    1. Row-label mode: revenue type keyword appears in row[0]
    2. Table-label mode: revenue type keyword appears in the table label,
       and rows contain FY data (e.g., "2019 (Actual)" in row[0] with
       dollar amounts in subsequent columns).
    """
    metrics = []
    rows = table.get("raw_rows", [])
    scale = detect_scale(table)
    source = table.get("source_file", "")
    page = table.get("page", 0)
    conf = table.get("confidence", 0)

    total_patterns = [
        "total revenue", "total revenues", "total receipts",
        "total resources", "total sources", "grand total revenue",
    ]

    # Build revenue type lookup (all aliases → canonical name)
    rev_lookup = {}
    for canonical, aliases in ontology.get("revenue_types", {}).items():
        if canonical in TRACKED_REVENUE_TYPES:
            for alias in aliases:
                rev_lookup[alias.lower()] = canonical

    # Build full lookup (including non-tracked) for table-label matching
    rev_lookup_all = {}
    for canonical, aliases in ontology.get("revenue_types", {}).items():
        for alias in aliases:
            rev_lookup_all[alias.lower()] = canonical

    # Check if table label matches a revenue type
    table_label = _safe_str(table.get("label", "")).strip()
    table_label_lower = table_label.lower()
    table_rev_type = None
    for alias, canonical in rev_lookup.items():
        if alias in table_label_lower:
            table_rev_type = canonical
            break
    # Also check non-tracked types so we can still extract if relevant
    if not table_rev_type:
        for alias, canonical in rev_lookup_all.items():
            if alias in table_label_lower:
                table_rev_type = canonical
                break

    # FY pattern for table-label mode — row[0] contains a fiscal year
    fy_in_row0_re = re.compile(
        r'(?:FY\s*)?(\d{4})\s*(?:\(?\s*(?:Actual|Adopted|Proposed|Estimated|Amended|Budget|Revised)\s*\)?)?',
        re.IGNORECASE
    )

    for row in rows:
        if not row:
            continue
        row = [_safe_str(c) for c in row]
        if not row[0].strip():
            continue
        label = row[0].strip()
        lower = label.lower()

        # Total revenue
        if any(pat in lower for pat in total_patterns):
            values = _extract_row_values(row, fy_columns, scale)
            for year, phase, amount in values:
                if amount > 0:
                    metrics.append(BudgetMetric(
                        category="total_revenue",
                        subcategory="All Sources",
                        fiscal_year=year, amount=amount, phase=phase,
                        confidence=conf, source_file=source,
                        source_page=page, label=label,
                    ))

        # Revenue by type — row-label mode
        matched_row = False
        for alias, canonical in rev_lookup.items():
            if alias in lower:
                values = _extract_row_values(row, fy_columns, scale)
                for year, phase, amount in values:
                    if amount > 0:
                        metrics.append(BudgetMetric(
                            category="revenue_by_type",
                            subcategory=canonical,
                            fiscal_year=year, amount=amount, phase=phase,
                            confidence=conf, source_file=source,
                            source_page=page, label=label,
                        ))
                matched_row = True
                break  # only match first revenue type per row

        # Revenue by type — table-label mode
        # If the table label matched a revenue type and this row has a FY in
        # column 0 with dollar amounts, extract using the table's type
        if not matched_row and table_rev_type and table_rev_type in TRACKED_REVENUE_TYPES:
            m = fy_in_row0_re.match(label)
            if m:
                year_str = m.group(1)
                year = int(year_str)
                if 2000 <= year <= 2050:
                    # Extract phase from row[0] if present
                    phase = ""
                    phase_m = re.search(
                        r'\(?\s*(Actual|Adopted|Proposed|Estimated|Amended|Budget|Revised)\s*\)?',
                        label, re.IGNORECASE)
                    if phase_m:
                        phase = phase_m.group(1).capitalize()
                    # Try each column for a dollar amount
                    # Skip tiny values (< $1000) which are likely rates or %
                    for ci in range(1, len(row)):
                        val = parse_dollar(row[ci])
                        if val is not None and val > 0:
                            val *= scale
                            if val >= 1000:
                                metrics.append(BudgetMetric(
                                    category="revenue_by_type",
                                    subcategory=table_rev_type,
                                    fiscal_year=year, amount=val, phase=phase,
                                    confidence=conf, source_file=source,
                                    source_page=page,
                                    label="%s: %s" % (table_label, label),
                                ))
                                break  # take first valid amount per row

    return metrics


def extract_ground_truth_revenue(table, ontology, value_col, fiscal_year, data_start):
    """Extract revenue values from a CAFR revenue summary table.

    Uses the value column identified by detect_summary_columns() and maps
    row labels to tracked revenue types using the ontology (including
    revenue_hierarchy parent names).

    All emitted metrics carry a '[GT]' label prefix to mark ground-truth origin.
    """
    rows = table.get("raw_rows", [])
    scale = detect_scale(table)
    source = table.get("source_file", "")
    page = table.get("page", 0)
    conf = table.get("confidence", 0)
    metrics = []

    # Build lookup: lowercase alias -> tracked revenue type name
    rev_lookup = {}
    for canonical, aliases in ontology.get("revenue_types", {}).items():
        if canonical in TRACKED_REVENUE_TYPES:
            rev_lookup[canonical.lower()] = canonical
            for a in aliases:
                rev_lookup[a.lower()] = canonical

    # Build parent_to_tracked map from revenue_hierarchy
    # e.g. "general property taxes" -> "Property Tax" (first tracked child)
    hierarchy = ontology.get("revenue_hierarchy", {})
    parent_to_tracked = {}
    for parent_name, parent_info in hierarchy.items():
        children = parent_info.get("children", {})
        for child_name, child_info in children.items():
            maps_to = child_info.get("maps_to", "")
            if maps_to in TRACKED_REVENUE_TYPES:
                parent_to_tracked[parent_name.lower()] = maps_to
                break  # first tracked child wins

    # Also add parent names to rev_lookup via parent_to_tracked
    for parent_lower, tracked_type in parent_to_tracked.items():
        if parent_lower not in rev_lookup:
            rev_lookup[parent_lower] = tracked_type

    found_total = False

    for row_idx in range(data_start, len(rows)):
        row = rows[row_idx]
        if not row:
            continue
        row_str = [_safe_str(c) for c in row]
        label = row_str[0].strip()
        lower = label.lower()

        if not lower:
            continue

        # Stop at "EXPENDITURES" section
        if lower.strip() in ("expenditures", "expenditure"):
            break

        # Check for "Total Revenues" row
        is_total = any(pat in lower for pat in TOTAL_REVENUE_PATTERNS)

        # Extract value from the designated column
        val = None
        if value_col < len(row_str):
            val = parse_dollar(row_str[value_col])
            if val is not None:
                val *= scale

        if val is None or val <= 0:
            # For total row, still record even if we can't parse a value
            if is_total:
                found_total = True
            continue

        if is_total:
            metrics.append(BudgetMetric(
                category="total_revenue",
                subcategory="All Sources",
                fiscal_year=fiscal_year,
                amount=val,
                phase="Actual",
                confidence=max(conf, 80),
                source_file=source,
                source_page=page,
                label="[GT] " + label,
            ))
            found_total = True
            break  # stop after total row

        # Try to match row label to a tracked revenue type
        matched_type = None
        for alias, canonical in rev_lookup.items():
            if alias in lower and len(alias) >= 4:
                matched_type = canonical
                break

        if matched_type:
            metrics.append(BudgetMetric(
                category="revenue_by_type",
                subcategory=matched_type,
                fiscal_year=fiscal_year,
                amount=val,
                phase="Actual",
                confidence=max(conf, 80),
                source_file=source,
                source_page=page,
                label="[GT] " + label,
            ))

    # If no "Total Revenues" row found, sum all extracted categories and emit synthetic total
    if not found_total and metrics:
        total_val = sum(m.amount for m in metrics)
        if total_val > 0:
            metrics.append(BudgetMetric(
                category="total_revenue",
                subcategory="All Sources",
                fiscal_year=fiscal_year,
                amount=total_val,
                phase="Actual",
                confidence=max(conf, 70),
                source_file=source,
                source_page=page,
                label="[GT] Sum of revenue categories",
            ))

    return metrics


def extract_debt_info(table, fy_columns, ontology):
    """Extract debt service payments and outstanding debt."""
    metrics = []
    rows = table.get("raw_rows", [])
    scale = detect_scale(table)
    source = table.get("source_file", "")
    page = table.get("page", 0)
    conf = table.get("confidence", 0)

    for row in rows:
        if not row:
            continue
        row = [_safe_str(c) for c in row]
        if not row[0].strip():
            continue
        label = row[0].strip()
        lower = label.lower()

        # Total debt service
        if any(kw in lower for kw in [
            "total debt service", "debt service total",
            "total principal and interest",
            "total debt payment",
        ]):
            values = _extract_row_values(row, fy_columns, scale)
            for year, phase, amount in values:
                if amount > 0:
                    metrics.append(BudgetMetric(
                        category="debt_service",
                        subcategory="Total",
                        fiscal_year=year, amount=amount, phase=phase,
                        confidence=conf, source_file=source,
                        source_page=page, label=label,
                    ))

        # Debt service line in expenditure table
        elif lower.strip() == "debt service" or lower.startswith("debt service "):
            values = _extract_row_values(row, fy_columns, scale)
            for year, phase, amount in values:
                if amount > 0:
                    metrics.append(BudgetMetric(
                        category="debt_service",
                        subcategory="Expenditure Line",
                        fiscal_year=year, amount=amount, phase=phase,
                        confidence=conf, source_file=source,
                        source_page=page, label=label,
                    ))

        # Outstanding debt
        elif any(kw in lower for kw in [
            "outstanding debt", "total outstanding",
            "total debt outstanding", "bonds outstanding",
            "general obligation bonds",
        ]):
            values = _extract_row_values(row, fy_columns, scale)
            for year, phase, amount in values:
                if amount > 0:
                    metrics.append(BudgetMetric(
                        category="outstanding_debt",
                        subcategory="Total",
                        fiscal_year=year, amount=amount, phase=phase,
                        confidence=conf, source_file=source,
                        source_page=page, label=label,
                    ))

    return metrics


def extract_personnel_costs(table, fy_columns, ontology):
    """Extract personnel (salaries + benefits) costs."""
    metrics = []
    rows = table.get("raw_rows", [])
    scale = detect_scale(table)
    source = table.get("source_file", "")
    page = table.get("page", 0)
    conf = table.get("confidence", 0)

    for row in rows:
        if not row:
            continue
        row = [_safe_str(c) for c in row]
        if not row[0].strip():
            continue
        label = row[0].strip()
        lower = label.lower()

        # Total personnel/personal services
        if any(kw in lower for kw in [
            "total personal services", "total personnel",
            "total salaries and wages", "total salaries & wages",
            "personal services", "personnel services",
        ]):
            # Avoid matching sub-items; prefer totals
            is_total = "total" in lower
            values = _extract_row_values(row, fy_columns, scale)
            for year, phase, amount in values:
                if amount > 0:
                    metrics.append(BudgetMetric(
                        category="personnel_costs",
                        subcategory="Salaries" if is_total else "Personal Services",
                        fiscal_year=year, amount=amount, phase=phase,
                        confidence=conf + (10 if is_total else 0),
                        source_file=source,
                        source_page=page, label=label,
                    ))

        # Fringe benefits
        elif any(kw in lower for kw in [
            "total fringe benefits", "total benefits",
            "total employee benefits", "fringe benefits",
            "employee benefits",
        ]):
            is_total = "total" in lower
            values = _extract_row_values(row, fy_columns, scale)
            for year, phase, amount in values:
                if amount > 0:
                    metrics.append(BudgetMetric(
                        category="personnel_costs",
                        subcategory="Benefits",
                        fiscal_year=year, amount=amount, phase=phase,
                        confidence=conf + (10 if is_total else 0),
                        source_file=source,
                        source_page=page, label=label,
                    ))

    return metrics


# =============================================================================
# Section 5b: Fiscal facts extraction (NLP/regex from page text)
# =============================================================================

# Regex patterns for fiscal fact extraction
_FISCAL_FACT_PATTERNS = {
    "assessed_value": re.compile(
        r'(?:assessed\s+value|taxable\s+(?:real\s+)?property\s+value|'
        r'total\s+assessed\s+(?:real\s+)?(?:property\s+)?value)'
        r'[^.]*?'
        r'\$([\d,.]+)\s*(billion|million|thousand|B|M|K)?',
        re.IGNORECASE,
    ),
    "tax_rate": re.compile(
        r'(?:tax\s+rate|levy\s+rate|real\s+estate\s+tax\s+rate)'
        r'[^.]*?'
        r'\$([\d.]+)\s*(?:per\s+\$100|per\s+hundred|\s*per\s+\$\s*100)',
        re.IGNORECASE,
    ),
    "revenue_share": re.compile(
        r'([\w\s]+(?:tax|revenue|taxes|revenues))'
        r'[^.]*?'
        r'(?:makes?\s+up|represents?|accounts?\s+for|comprises?|constitut\w+)'
        r'[^.]*?'
        r'(\d+(?:\.\d+)?)\s*(?:percent|%)',
        re.IGNORECASE,
    ),
    "budget_total": re.compile(
        r'(?:total\s+(?:general\s+fund\s+)?budget|operating\s+budget|'
        r'(?:general\s+fund\s+)?budget\s+(?:of|is|totals?|equals?))'
        r'[^.]*?'
        r'\$([\d,.]+)\s*(billion|million|thousand|B|M|K)?',
        re.IGNORECASE,
    ),
}

_SCALE_WORDS = {
    "billion": 1_000_000_000, "b": 1_000_000_000,
    "million": 1_000_000, "m": 1_000_000,
    "thousand": 1_000, "k": 1_000,
}

_FACT_YEAR_RE = re.compile(r'(?:CY|FY)\s*(\d{4})', re.IGNORECASE)

# Subject extraction helpers per fact type
_ASSESSED_SUBJECT_RE = re.compile(
    r'(?:assessed\s+value\s+of\s+)([\w\s]+?)(?:\s+(?:on|was|in|for|is)\b)',
    re.IGNORECASE,
)
_BUDGET_SUBJECT_RE = re.compile(
    r'((?:general\s+fund|operating|total|capital|all\s+funds?)\s+budget)',
    re.IGNORECASE,
)


def _parse_fact_dollar(raw_digits, scale_word):
    """Parse a dollar value from regex-captured groups with scale word."""
    cleaned = raw_digits.replace(",", "")
    try:
        val = float(cleaned)
    except ValueError:
        return 0.0
    if scale_word:
        multiplier = _SCALE_WORDS.get(scale_word.lower(), 1)
        val *= multiplier
    return val


def extract_fiscal_facts(tables):
    """Extract fiscal facts from page_text of all tables.

    Scans page_text, prev_page_text, and next_page_text from every table
    (not just classified ones — prose pages often contain these sentences).
    Returns a list of FiscalFact dicts (ready for JSON serialization).
    """
    facts = []
    seen = set()  # (fact_type, value, year) for dedup

    for table in tables:
        source_file = table.get("source_file", "")
        source_page = table.get("page", 0)

        # Collect page text from all three fields
        texts = []
        for field_name in ("page_text", "prev_page_text", "next_page_text"):
            txt = _safe_str(table.get(field_name, ""))
            if txt:
                texts.append(txt)

        full_text = " ".join(texts)
        if not full_text.strip():
            continue

        # Split into sentences
        sentences = re.split(r'(?<=[.!?])\s+', full_text)

        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) < 20:
                continue

            # Try each pattern
            for fact_type, pattern in _FISCAL_FACT_PATTERNS.items():
                m = pattern.search(sentence)
                if not m:
                    continue

                # Extract values based on fact type
                value = 0.0
                unit = ""
                subject = ""

                if fact_type == "assessed_value":
                    value = _parse_fact_dollar(m.group(1), m.group(2))
                    unit = "dollars"
                    sm = _ASSESSED_SUBJECT_RE.search(sentence)
                    subject = sm.group(1).strip() if sm else "real property"

                elif fact_type == "tax_rate":
                    try:
                        value = float(m.group(1))
                    except ValueError:
                        value = 0.0
                    unit = "rate_per_100"
                    subject = "real estate tax"

                elif fact_type == "revenue_share":
                    subject = m.group(1).strip()
                    try:
                        value = float(m.group(2))
                    except ValueError:
                        value = 0.0
                    unit = "percent"
                    # Clean up leading noise from subject
                    subject = re.sub(r'^(?:the|all|total|and|its?|our)\s+', '',
                                     subject, flags=re.IGNORECASE).strip()

                elif fact_type == "budget_total":
                    value = _parse_fact_dollar(m.group(1), m.group(2))
                    unit = "dollars"
                    sm = _BUDGET_SUBJECT_RE.search(sentence)
                    subject = sm.group(1).strip() if sm else "total budget"

                if value <= 0:
                    continue

                # Quality filters: reject implausible values and noisy sentences
                if fact_type == "assessed_value" and value < 1_000_000:
                    continue  # Assessed values should be at least $1M
                if fact_type == "budget_total" and value < 100_000:
                    continue  # Budget totals should be at least $100K
                # Reject sentences that look like tabular data (too many numbers)
                digit_groups = len(re.findall(r'\d{3,}', sentence))
                if digit_groups > 8:
                    continue  # Likely a row of tabular data, not prose

                # Extract year from sentence
                year = 0
                ym = _FACT_YEAR_RE.search(sentence)
                if ym:
                    year = int(ym.group(1))
                else:
                    ym = BARE_YEAR_RE.search(sentence)
                    if ym:
                        year = int(ym.group(1))

                # Deduplicate by (fact_type, value rounded, year)
                dedup_key = (fact_type, round(value, 2), year)
                if dedup_key in seen:
                    continue
                seen.add(dedup_key)

                # Truncate sentence for display (max 300 chars)
                display_text = sentence[:300].strip()
                if len(sentence) > 300:
                    display_text += "..."

                facts.append(asdict(FiscalFact(
                    fact_type=fact_type,
                    text=display_text,
                    value=value,
                    unit=unit,
                    year=year,
                    subject=subject,
                    source_file=source_file,
                    source_page=source_page,
                )))

    return facts


# =============================================================================
# Section 6: Deduplication
# =============================================================================

def _metric_to_reading(m):
    """Convert a BudgetMetric to a reading dict for ReadingSummary."""
    return {
        "amount": m.amount,
        "source_file": m.source_file,
        "page": m.source_page,
        "phase": m.phase,
        "confidence": m.confidence,
        "label": m.label,
        "ground_truth": "[GT]" in (m.label or ""),
    }


def compute_consensus(candidates, category, population):
    """Compute consensus value from multiple readings of the same metric.

    Uses population-based ceiling filters and median clustering to reject
    garbage values (concatenated cell text parsed as huge numbers) and
    scope-mismatched readings.

    Returns (consensus_value, ReadingSummary).
    """
    amounts = [m.amount for m in candidates if m.amount > 0]
    readings = [_metric_to_reading(m) for m in candidates]

    summary = ReadingSummary(readings=readings, n_readings=len(candidates))

    if not amounts:
        summary.method = "no_valid_readings"
        return 0.0, summary

    if len(amounts) == 1:
        summary.consensus_value = amounts[0]
        summary.n_agreeing = 1
        summary.agreement_pct = 100.0
        summary.method = "single_reading"
        return amounts[0], summary

    # --- Absolute floor filter (reuse existing thresholds) ---
    if category in ("total_expenditures", "total_revenue"):
        abs_floor = 1_000_000
    elif category in ("department_spending", "revenue_by_type"):
        abs_floor = 10_000
    elif category in ("debt_service", "outstanding_debt"):
        abs_floor = 50_000
    elif category == "personnel_costs":
        abs_floor = 10_000
    else:
        abs_floor = 1_000

    floor_filtered = [a for a in amounts if a >= abs_floor]
    if not floor_filtered:
        floor_filtered = amounts  # fallback: keep all if none pass

    # --- Population-based ceiling filter ---
    if population and population > 0:
        if category in ("total_expenditures", "total_revenue",
                        "debt_service", "outstanding_debt"):
            ceiling = population * 25_000
        else:
            ceiling = population * 10_000

        ceiling_filtered = [a for a in floor_filtered if a <= ceiling]
        outliers_removed = len(floor_filtered) - len(ceiling_filtered)
    else:
        ceiling_filtered = floor_filtered
        outliers_removed = 0

    if not ceiling_filtered:
        # All values exceeded ceiling — fall back to floor-filtered
        ceiling_filtered = floor_filtered
        outliers_removed = 0

    summary.outliers_removed = len(amounts) - len(ceiling_filtered)

    # --- Densest cluster detection ---
    # For each value, count how many readings are within ±50%.
    # Pick the value with the most "neighbors" — this finds the
    # dominant cluster regardless of where it sits in the distribution.
    # Ties broken by preferring the SMALLER seed — for detail categories
    # (dept/revenue), the smaller plausible value is typically the correct
    # scope (e.g., county school allocation vs combined schools budget).
    sorted_vals = sorted(ceiling_filtered)

    if not sorted_vals or sorted_vals[-1] <= 0:
        summary.consensus_value = max(ceiling_filtered) if ceiling_filtered else 0
        summary.n_agreeing = len(ceiling_filtered)
        summary.agreement_pct = 100.0
        summary.method = "fallback"
        return summary.consensus_value, summary

    best_seed = sorted_vals[-1]
    best_count = 0
    for seed in sorted_vals:
        if seed <= 0:
            continue
        lo = seed * 0.5
        hi = seed * 1.5
        count = sum(1 for a in ceiling_filtered if lo <= a <= hi)
        # Prefer denser cluster; break ties by smaller seed value
        if count > best_count or (count == best_count and seed < best_seed):
            best_count = count
            best_seed = seed

    if best_count >= 2 or (best_count / len(amounts)) >= 0.3:
        # Use median of the winning cluster
        lo = best_seed * 0.5
        hi = best_seed * 1.5
        cluster = sorted(a for a in ceiling_filtered if lo <= a <= hi)
        consensus = cluster[(len(cluster) - 1) // 2]
        summary.consensus_value = consensus
        summary.n_agreeing = best_count
        summary.agreement_pct = round(best_count / len(amounts) * 100, 1)
        summary.method = "densest_cluster"
        return consensus, summary

    # Fallback: plain median of ceiling-filtered values
    median_val = sorted_vals[(len(sorted_vals) - 1) // 2]
    summary.consensus_value = median_val
    summary.n_agreeing = 1
    summary.agreement_pct = round(1 / len(amounts) * 100, 1)
    summary.method = "fallback"
    return median_val, summary


def select_consensus_metrics(metrics, municipality=""):
    """Consensus-based deduplication for detail categories, with original
    "prefer largest plausible" logic preserved for aggregate categories.

    - revenue_by_type, department_spending: densest-cluster consensus
      (fixes garbage values like $11Q Permits & Fees, $2.2B Public Schools)
    - total_expenditures, total_revenue, debt_service: prefer largest
      plausible value (these have hundreds of line-item readings where
      the median is dragged too low)
    - everything else: standard priority scoring

    Returns (deduped_list, readings_map) where readings_map is
    "category|subcategory|fiscal_year" -> ReadingSummary dict.
    """
    population = POPULATIONS.get(municipality, 0)
    low_bound = population * 200 if population else 100_000
    # $10K/capita ceiling — very few US localities exceed this for
    # all-funds totals; catches concatenated/scope-mismatch garbage
    high_bound = population * 10_000 if population else 10_000_000_000
    # Per-capita midpoint for fallback when no reading is plausible
    mid_target = population * 5_000 if population else 1_000_000_000

    aggregate_categories = {"total_expenditures", "total_revenue", "debt_service",
                           "outstanding_debt"}
    consensus_categories = {"revenue_by_type", "department_spending"}

    grouped = defaultdict(list)
    for m in metrics:
        key = (m.category, m.subcategory, m.fiscal_year)
        grouped[key].append(m)

    deduped = []
    readings_map = {}

    for key, candidates in grouped.items():
        category, subcategory, fiscal_year = key

        # Always build a ReadingSummary for transparency
        all_readings = [_metric_to_reading(m) for m in candidates]

        # --- Ground truth priority: [GT]-labeled readings take precedence ---
        gt_candidates = [m for m in candidates if "[GT]" in (m.label or "")]
        if gt_candidates:
            best = max(gt_candidates, key=lambda m: (m.confidence, m.amount))
            deduped.append(best)

            # Calculate agreement_pct: fraction of ALL readings within ±10% of GT value
            if best.amount > 0:
                n_agree = sum(1 for m in candidates
                             if abs(m.amount - best.amount) / best.amount < 0.10)
            else:
                n_agree = len(gt_candidates)
            summary = ReadingSummary(
                readings=all_readings,
                consensus_value=best.amount,
                n_readings=len(candidates),
                n_agreeing=n_agree,
                agreement_pct=round(n_agree / max(len(candidates), 1) * 100, 1),
                method="ground_truth",
            )
            rkey = f"{category}|{subcategory}|{fiscal_year}"
            readings_map[rkey] = asdict(summary)
            continue  # skip existing consensus logic

        if category in consensus_categories:
            # --- Consensus-based selection for detail categories ---
            consensus_val, summary = compute_consensus(
                candidates, category, population)

            if consensus_val <= 0:
                continue

            # Pick the candidate closest to consensus value
            best = min(candidates, key=lambda m: abs(m.amount - consensus_val))
            best_copy = BudgetMetric(
                category=best.category,
                subcategory=best.subcategory,
                fiscal_year=best.fiscal_year,
                amount=consensus_val,
                phase=best.phase,
                confidence=best.confidence,
                source_file=best.source_file,
                source_page=best.source_page,
                label=best.label,
            )
            deduped.append(best_copy)

            rkey = f"{category}|{subcategory}|{fiscal_year}"
            readings_map[rkey] = asdict(summary)

        elif (category in aggregate_categories
              and subcategory in ("All Funds", "All Sources", "Total")):
            # --- Prefer largest plausible for aggregate totals ---
            plausible = [m for m in candidates
                        if low_bound <= m.amount <= high_bound]
            if plausible:
                best = max(plausible, key=lambda m: m.amount)
            else:
                # No reading in plausible range — pick the one closest
                # to a typical per-capita midpoint rather than the raw max
                # (which could be concatenated garbage)
                positive = [m for m in candidates if m.amount > 0]
                if positive:
                    best = min(positive,
                              key=lambda m: abs(m.amount - mid_target))
                else:
                    best = max(candidates, key=lambda m: m.amount)
            deduped.append(best)

            # Build a summary for transparency
            summary = ReadingSummary(
                readings=all_readings,
                consensus_value=best.amount,
                n_readings=len(candidates),
                n_agreeing=sum(1 for m in candidates
                              if abs(m.amount - best.amount) / max(best.amount, 1) < 0.01),
                agreement_pct=0.0,
                method="largest_plausible",
            )
            summary.agreement_pct = round(
                summary.n_agreeing / max(len(candidates), 1) * 100, 1)
            rkey = f"{category}|{subcategory}|{fiscal_year}"
            readings_map[rkey] = asdict(summary)

        else:
            # --- Standard priority scoring ---
            def score(m):
                phase_score = PHASE_PRIORITY.get(m.phase, 0)
                file_score = source_file_priority(
                    os.path.basename(m.source_file))
                return (m.confidence, phase_score, file_score)
            best = max(candidates, key=score)
            deduped.append(best)

            summary = ReadingSummary(
                readings=all_readings,
                consensus_value=best.amount,
                n_readings=len(candidates),
                n_agreeing=sum(1 for m in candidates
                              if abs(m.amount - best.amount) / max(best.amount, 1) < 0.01),
                agreement_pct=0.0,
                method="priority_scoring",
            )
            summary.agreement_pct = round(
                summary.n_agreeing / max(len(candidates), 1) * 100, 1)
            rkey = f"{category}|{subcategory}|{fiscal_year}"
            readings_map[rkey] = asdict(summary)

    return deduped, readings_map


def deduplicate_metrics(metrics, municipality=""):
    """Deduplicate metrics keeping highest priority source for each
    (category, subcategory, fiscal_year) combination.

    For aggregate categories (total_expenditures, total_revenue, debt_service),
    prefer the LARGEST plausible value (the city-wide total, not a department sub-total).
    For detail categories (department_spending, revenue_by_type, personnel_costs),
    use standard priority scoring.
    """
    # Plausibility bounds per-capita for total categories
    population = POPULATIONS.get(municipality, 0)
    low_bound = population * 200 if population else 100_000
    high_bound = population * 25_000 if population else 50_000_000_000

    aggregate_categories = {"total_expenditures", "total_revenue", "debt_service",
                           "outstanding_debt"}
    # Revenue sub-types and department spending benefit from "prefer largest"
    # to avoid tiny parsing artifacts and scope-mixed values (e.g., GF-only
    # transfer vs. total city allocation for schools)
    largest_categories = {"revenue_by_type", "department_spending"}

    grouped = defaultdict(list)
    for m in metrics:
        key = (m.category, m.subcategory, m.fiscal_year)
        grouped[key].append(m)

    deduped = []
    for key, candidates in grouped.items():
        category = key[0]

        if category in aggregate_categories and key[1] in ("All Funds", "All Sources", "Total"):
            # For aggregate totals, prefer largest plausible value
            plausible = [m for m in candidates if low_bound <= m.amount <= high_bound]
            if plausible:
                best = max(plausible, key=lambda m: m.amount)
            else:
                # Fall back to largest value if none in plausible range
                best = max(candidates, key=lambda m: m.amount)
        elif category in largest_categories:
            # For revenue sub-types, prefer largest value with priority as
            # tiebreaker — avoids tiny parsing artifacts winning
            def score_largest(m):
                phase_score = PHASE_PRIORITY.get(m.phase, 0)
                file_score = source_file_priority(os.path.basename(m.source_file))
                return (m.amount, m.confidence, phase_score, file_score)
            best = max(candidates, key=score_largest)
        else:
            # Standard priority scoring for detail categories
            def score(m):
                phase_score = PHASE_PRIORITY.get(m.phase, 0)
                file_score = source_file_priority(os.path.basename(m.source_file))
                return (m.confidence, phase_score, file_score)
            best = max(candidates, key=score)

        deduped.append(best)

    return deduped


# =============================================================================
# Section 7: Trend computation
# =============================================================================

def compute_yoy(year_data):
    """Compute year-over-year changes for a sorted list of (year, amount) pairs.

    Returns list of YearTrend objects.
    """
    if not year_data:
        return []

    # Sort by year
    sorted_data = sorted(year_data, key=lambda x: x[0])
    trends = []
    prev_amount = None
    for i, (year, amount, phase) in enumerate(sorted_data):
        yt = YearTrend(fiscal_year=year, amount=amount, phase=phase)
        if prev_amount and prev_amount > 0:
            yt.yoy_dollar = amount - prev_amount
            yt.yoy_pct = ((amount - prev_amount) / prev_amount) * 100
        trends.append(yt)
        prev_amount = amount
    return trends


def compute_cagr(first_amount, last_amount, num_years):
    """Compute compound annual growth rate."""
    if not first_amount or first_amount <= 0 or not last_amount or last_amount <= 0:
        return None
    if num_years <= 0:
        return None
    try:
        return ((last_amount / first_amount) ** (1.0 / num_years) - 1) * 100
    except (ZeroDivisionError, ValueError, OverflowError):
        return None


def clean_trend_outliers(year_data, category=""):
    """Remove statistical outliers from a trend series.

    Two-stage cleaning:
    Stage 1: Remove values below absolute minimums (parsing artifacts like
             tax rates, codes, or tiny amounts that aren't real budget figures)
    Stage 2: Compute median from surviving values, then remove values that
             are <25% or >400% of that median (scope mismatches)

    Returns cleaned list of (year, amount, phase) tuples.
    """
    if len(year_data) < 3:
        return year_data

    # Category-specific absolute floor
    if category in ("total_expenditures", "total_revenue"):
        abs_floor = 1_000_000  # $1M minimum for city-wide totals
    elif category in ("department_spending", "revenue_by_type"):
        abs_floor = 10_000  # $10K minimum for departments / tax categories
    elif category in ("debt_service", "outstanding_debt"):
        abs_floor = 50_000  # $50K minimum for debt entries
    elif category == "personnel_costs":
        abs_floor = 10_000
    else:
        abs_floor = 1_000

    # Stage 1: Remove values below absolute floor
    stage1 = [(yr, amt, phase) for yr, amt, phase in year_data
              if amt >= abs_floor]

    if len(stage1) < 2:
        return year_data

    # Stage 2: Compute median from floor-filtered data, apply pct bounds
    amounts = sorted(a for _, a, _ in stage1)
    median = amounts[len(amounts) // 2]

    if median <= 0:
        return stage1

    low_pct = 0.25  # 25% of median
    high_pct = 4.0   # 400% of median

    cleaned = []
    for yr, amt, phase in stage1:
        if amt < median * low_pct:
            continue
        if amt > median * high_pct:
            continue
        cleaned.append((yr, amt, phase))

    # If cleaning removed too much, return stage1
    if len(cleaned) < 2:
        return stage1

    return cleaned


def build_metric_trend(metrics, category, subcategory=""):
    """Build a MetricTrend from a list of BudgetMetrics.

    Filters to matching category/subcategory, removes outliers,
    computes YoY and CAGR.
    """
    filtered = [m for m in metrics
                if m.category == category and
                (not subcategory or m.subcategory == subcategory)]
    if not filtered:
        return None

    year_data = [(m.fiscal_year, m.amount, m.phase) for m in filtered]

    # Clean outliers before computing trends
    year_data = clean_trend_outliers(year_data, category)

    years = compute_yoy(year_data)
    if not years:
        return None

    cagr = None
    if len(years) >= 2:
        cagr = compute_cagr(years[0].amount, years[-1].amount,
                           years[-1].fiscal_year - years[0].fiscal_year)

    return MetricTrend(
        category=category,
        subcategory=subcategory,
        years=[asdict(y) for y in years],
        cagr=cagr,
    )


# =============================================================================
# Section 8: JSON output
# =============================================================================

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


def write_municipality_json(trends, output_dir):
    """Write per-municipality JSON trend file."""
    path = os.path.join(output_dir, f"{trends.municipality}-trends.json")
    data = asdict(trends)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    return path


def write_summary_json(all_trends, output_dir):
    """Write cross-municipality summary JSON."""
    path = os.path.join(output_dir, "budget-trends-summary.json")

    summary = {
        "generated": datetime.now().isoformat(),
        "municipalities": len(all_trends),
        "municipalities_with_data": sum(1 for t in all_trends
                                        if t.total_expenditures),
        "fiscal_year_range": [],
        "overview": [],
    }

    # Compute overall FY range
    all_years = set()
    for t in all_trends:
        for yt in t.total_expenditures:
            if isinstance(yt, dict):
                all_years.add(yt["fiscal_year"])
    if all_years:
        summary["fiscal_year_range"] = [min(all_years), max(all_years)]

    for t in all_trends:
        entry = {
            "municipality": t.municipality,
            "population": t.population,
            "tables_analyzed": t.tables_analyzed,
            "tables_used": t.tables_used,
        }

        # Latest expenditure
        if t.total_expenditures:
            latest = max(t.total_expenditures,
                        key=lambda x: x["fiscal_year"] if isinstance(x, dict)
                        else x.fiscal_year)
            if isinstance(latest, dict):
                entry["latest_expenditure"] = latest["amount"]
                entry["latest_expenditure_fy"] = latest["fiscal_year"]
                entry["expenditure_yoy_pct"] = latest.get("yoy_pct")
            if t.population:
                entry["expenditure_per_capita"] = round(
                    entry.get("latest_expenditure", 0) / t.population)

        # Latest revenue
        if t.revenue_trends:
            latest = max(t.revenue_trends,
                        key=lambda x: x["fiscal_year"] if isinstance(x, dict)
                        else x.fiscal_year)
            if isinstance(latest, dict):
                entry["latest_revenue"] = latest["amount"]
                entry["latest_revenue_fy"] = latest["fiscal_year"]

        # Debt service and personnel from highlights
        entry.update(t.highlights)
        summary["overview"].append(entry)

    # Sort by population desc
    summary["overview"].sort(key=lambda x: -x.get("population", 0))

    with open(path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)
    return path


# =============================================================================
# Section 9: HTML dashboard
# =============================================================================

def h(s):
    return escape(str(s)) if s else ""


def sparkline_svg(values, width=120, height=30, color="#3b82f6"):
    """Generate an inline SVG sparkline from a list of values."""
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
    # Area fill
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


def css_bar(value, max_val, color="#3b82f6"):
    """Return inline CSS for a horizontal bar in a table cell."""
    if not value or not max_val:
        return ""
    pct = min(abs(value) / max_val * 100, 100)
    return (f"background:linear-gradient(90deg, {color} {pct:.1f}%, "
            f"transparent {pct:.1f}%);")


def pct_badge(pct):
    """Format a percentage change as a colored badge."""
    if pct is None:
        return '<span class="na">—</span>'
    color = "var(--green)" if pct >= 0 else "var(--red)"
    arrow = "&#9650;" if pct > 0 else "&#9660;" if pct < 0 else "&#9644;"
    return (f'<span style="color:{color};font-weight:600;">'
            f'{arrow} {pct:+.1f}%</span>')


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


def generate_dashboard(all_trends, output_dir):
    """Generate a single-file HTML dashboard."""
    path = os.path.join(output_dir, "index.html")
    html = []
    w = html.append

    with_data = [t for t in all_trends if t.total_expenditures or t.revenue_trends]
    all_years = set()
    for t in all_trends:
        for yt in t.total_expenditures:
            if isinstance(yt, dict):
                all_years.add(yt["fiscal_year"])
        for yt in t.revenue_trends:
            if isinstance(yt, dict):
                all_years.add(yt["fiscal_year"])
    year_range = f"FY{min(all_years)}-FY{max(all_years)}" if all_years else "N/A"
    total_tables = sum(t.tables_analyzed for t in all_trends)
    tables_used = sum(t.tables_used for t in all_trends)

    w("<!DOCTYPE html>")
    w('<html lang="en">')
    w("<head>")
    w('<meta charset="UTF-8">')
    w('<meta name="viewport" content="width=device-width, initial-scale=1.0">')
    w("<title>Virginia Budget Trend Analysis</title>")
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
.bar-cell { position: relative; min-width: 140px; }
.bar-cell .bar {
    position: absolute; top: 2px; bottom: 2px; left: 0;
    border-radius: 3px; opacity: 0.15;
}
.bar-cell .val { position: relative; z-index: 1; }
.municipality-name { font-weight: 600; }
.section-note { color: var(--muted); font-size: 0.85rem; margin: 0.5rem 0 1rem; }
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
.highlight-box {
    background: #fffbeb; border: 1px solid #fbbf24; border-radius: 6px;
    padding: 1rem; margin: 1rem 0;
}
.highlight-box h3 { color: #92400e; font-size: 1rem; margin-bottom: 0.5rem; }
.highlight-item { margin: 0.25rem 0; font-size: 0.9rem; }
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
    w("<h1>Virginia Budget Trend Analysis</h1>")
    w(f'<div class="subtitle">'
      f'Generated {datetime.now().strftime("%B %d, %Y")} &middot; '
      f'Extracted from normalized budget table data &middot; '
      f'{year_range}'
      f'</div>')

    # Summary cards
    w('<div class="stats">')
    w(f'<div class="stat-card"><div class="number">{len(all_trends)}</div>'
      f'<div class="label">Municipalities</div></div>')
    w(f'<div class="stat-card"><div class="number">{len(with_data)}</div>'
      f'<div class="label">With Trend Data</div></div>')
    w(f'<div class="stat-card"><div class="number">{total_tables:,}</div>'
      f'<div class="label">Tables Analyzed</div></div>')
    w(f'<div class="stat-card"><div class="number">{tables_used:,}</div>'
      f'<div class="label">Tables Used</div></div>')
    w(f'<div class="stat-card"><div class="number">{year_range}</div>'
      f'<div class="label">Fiscal Year Range</div></div>')
    w("</div>")

    # Trend highlights
    fastest_growing = []
    highest_debt = []
    highest_personnel = []
    for t in with_data:
        hi = t.highlights
        if hi.get("expenditure_cagr") is not None:
            fastest_growing.append((t.municipality, hi["expenditure_cagr"]))
        if hi.get("debt_service_pct") is not None:
            highest_debt.append((t.municipality, hi["debt_service_pct"]))
        if hi.get("personnel_pct") is not None:
            highest_personnel.append((t.municipality, hi["personnel_pct"]))

    if fastest_growing or highest_debt or highest_personnel:
        w('<div class="highlight-box">')
        w("<h3>Trend Highlights</h3>")

        if fastest_growing:
            fastest_growing.sort(key=lambda x: -x[1])
            top = fastest_growing[:3]
            items = ", ".join(f"<strong>{h(m)}</strong> ({v:+.1f}%/yr)"
                            for m, v in top)
            w(f'<div class="highlight-item">Fastest expenditure growth (CAGR): {items}</div>')

            if len(fastest_growing) > 1:
                slowest = [x for x in fastest_growing if x[1] < 0]
                if slowest:
                    bot = sorted(slowest, key=lambda x: x[1])[:3]
                    items = ", ".join(f"<strong>{h(m)}</strong> ({v:+.1f}%/yr)"
                                    for m, v in bot)
                    w(f'<div class="highlight-item">Declining expenditures: {items}</div>')

        if highest_debt:
            highest_debt.sort(key=lambda x: -x[1])
            top = highest_debt[:3]
            items = ", ".join(f"<strong>{h(m)}</strong> ({v:.1f}%)"
                            for m, v in top)
            w(f'<div class="highlight-item">Highest debt service burden: {items}</div>')

        if highest_personnel:
            highest_personnel.sort(key=lambda x: -x[1])
            top = highest_personnel[:3]
            items = ", ".join(f"<strong>{h(m)}</strong> ({v:.1f}%)"
                            for m, v in top)
            w(f'<div class="highlight-item">Highest personnel ratio: {items}</div>')

        w("</div>")

    # Cross-municipality comparison table
    w("<h2>Cross-Municipality Comparison</h2>")
    w('<p class="section-note">Click any column header to sort. '
      'All amounts from most recent available fiscal year.</p>')
    w('<table id="mainTable"><thead><tr>')
    w('<th>Municipality</th>')
    w('<th class="num" data-type="num">Population</th>')
    w('<th class="num" data-type="num">Total Exp</th>')
    w('<th class="num" data-type="num">Exp/Capita</th>')
    w('<th class="num" data-type="num">YoY Growth</th>')
    w('<th class="num" data-type="num">Revenue</th>')
    w('<th class="num" data-type="num">Debt Svc %</th>')
    w('<th class="num" data-type="num">Personnel %</th>')
    w('<th>Trend</th>')
    w("</tr></thead><tbody>")

    max_exp_pc = 1
    for t in with_data:
        if t.per_capita.get("expenditure"):
            max_exp_pc = max(max_exp_pc, t.per_capita["expenditure"])

    for t in sorted(all_trends, key=lambda x: -x.population):
        hi = t.highlights
        exp = hi.get("latest_expenditure")
        exp_pc = t.per_capita.get("expenditure")
        yoy = hi.get("latest_yoy_pct")
        rev = hi.get("latest_revenue")
        debt_pct = hi.get("debt_service_pct")
        pers_pct = hi.get("personnel_pct")

        exp_s = fmt_dollar(exp) if exp else '<span class="na">—</span>'
        exp_pc_s = f"${exp_pc:,.0f}" if exp_pc else '<span class="na">—</span>'
        yoy_s = pct_badge(yoy) if yoy is not None else '<span class="na">—</span>'
        rev_s = fmt_dollar(rev) if rev else '<span class="na">—</span>'
        debt_s = f"{debt_pct:.1f}%" if debt_pct is not None else '<span class="na">—</span>'
        pers_s = f"{pers_pct:.1f}%" if pers_pct is not None else '<span class="na">—</span>'

        # Sparkline from expenditure history
        spark_vals = []
        for yt in sorted(t.total_expenditures,
                        key=lambda x: x["fiscal_year"] if isinstance(x, dict) else 0):
            if isinstance(yt, dict) and yt.get("amount"):
                spark_vals.append(yt["amount"])
        spark_html = sparkline_svg(spark_vals, color="var(--blue)")

        exp_pc_v = exp_pc or 0
        rev_v = rev or 0
        debt_v = debt_pct or -1
        pers_v = pers_pct or -1
        yoy_v = yoy if yoy is not None else -999

        w(f'<tr>'
          f'<td class="municipality-name">{h(t.municipality)}</td>'
          f'<td class="num" data-val="{t.population}">{t.population:,}</td>'
          f'<td class="num" data-val="{exp or 0}">{exp_s}</td>'
          f'<td class="num bar-cell" data-val="{exp_pc_v}">'
          f'<div class="bar" style="width:{exp_pc_v/max_exp_pc*100 if exp_pc_v else 0:.0f}%;'
          f'background:var(--blue);"></div>'
          f'<span class="val">{exp_pc_s}</span></td>'
          f'<td class="num" data-val="{yoy_v}">{yoy_s}</td>'
          f'<td class="num" data-val="{rev_v}">{rev_s}</td>'
          f'<td class="num" data-val="{debt_v}">{debt_s}</td>'
          f'<td class="num" data-val="{pers_v}">{pers_s}</td>'
          f'<td>{spark_html}</td>'
          f'</tr>')
    w("</tbody></table>")

    # Per-municipality detail sections
    w("<h2>Municipality Details</h2>")
    w('<p class="section-note">Click to expand detailed trend data for each municipality.</p>')

    for t in sorted(with_data, key=lambda x: -x.population):
        hi = t.highlights
        exp_s = fmt_dollar(hi.get("latest_expenditure"))
        rev_s = fmt_dollar(hi.get("latest_revenue"))

        w("<details>")
        w(f'<summary>{h(t.municipality).title()} &mdash; '
          f'pop. {t.population:,} &middot; '
          f'exp {exp_s} &middot; rev {rev_s} &middot; '
          f'{t.tables_used} tables used</summary>')
        w('<div class="detail-body">')

        w('<div class="trend-grid">')

        # Expenditure trend card
        if t.total_expenditures:
            w('<div class="trend-card">')
            w("<h4>Total Expenditures</h4>")
            sorted_exp = sorted(t.total_expenditures,
                              key=lambda x: x["fiscal_year"] if isinstance(x, dict) else 0)
            max_amt = max((yt["amount"] for yt in sorted_exp
                          if isinstance(yt, dict)), default=1)
            exp_readings = t.metric_readings if hasattr(t, 'metric_readings') else {}
            w('<div class="bar-chart">')
            for yt in sorted_exp:
                if not isinstance(yt, dict):
                    continue
                yr = yt["fiscal_year"]
                amt = yt["amount"]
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
            cagr = hi.get("expenditure_cagr")
            if cagr is not None:
                w(f'<div style="font-size:0.8rem;color:var(--muted);margin-top:0.5rem;">'
                  f'CAGR: {cagr:+.1f}%</div>')
            w("</div>")

        # Revenue trend card
        if t.revenue_trends:
            w('<div class="trend-card">')
            w("<h4>Total Revenue</h4>")
            sorted_rev = sorted(t.revenue_trends,
                              key=lambda x: x["fiscal_year"] if isinstance(x, dict) else 0)
            max_amt = max((yt["amount"] for yt in sorted_rev
                          if isinstance(yt, dict)), default=1)
            rev_readings = t.metric_readings if hasattr(t, 'metric_readings') else {}
            w('<div class="bar-chart">')
            for yt in sorted_rev:
                if not isinstance(yt, dict):
                    continue
                yr = yt["fiscal_year"]
                amt = yt["amount"]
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

        # Department breakdown card
        if t.department_spending:
            w('<div class="trend-card">')
            w("<h4>Department Spending (Latest Year)</h4>")
            # Get latest year per department
            dept_latest = {}
            dept_latest_fy = {}
            for dept, years_list in t.department_spending.items():
                if years_list:
                    latest = max(years_list,
                               key=lambda x: x["fiscal_year"] if isinstance(x, dict) else 0)
                    if isinstance(latest, dict):
                        dept_latest[dept] = latest["amount"]
                        dept_latest_fy[dept] = latest["fiscal_year"]
            if dept_latest:
                max_dept = max(dept_latest.values())
                readings_map = t.metric_readings if hasattr(t, 'metric_readings') else {}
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

        # Revenue sources card
        if t.revenue_by_type:
            w('<div class="trend-card">')
            w("<h4>Revenue Sources (Latest Year)</h4>")
            rev_latest = {}
            rev_latest_fy = {}
            for rtype, years_list in t.revenue_by_type.items():
                if years_list:
                    latest = max(years_list,
                               key=lambda x: x["fiscal_year"] if isinstance(x, dict) else 0)
                    if isinstance(latest, dict):
                        rev_latest[rtype] = latest["amount"]
                        rev_latest_fy[rtype] = latest["fiscal_year"]
            if rev_latest:
                max_rev = max(rev_latest.values())
                readings_map = t.metric_readings if hasattr(t, 'metric_readings') else {}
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
                      f'background:var(--amber);">{fmt_dollar(amt)}</div>'
                      f'{badge}'
                      f'</div>')
                    if src_link:
                        w(f'<div style="margin-left:148px;margin-bottom:2px;">{src_link}</div>')
            w("</div>")

        # Debt service card
        if t.debt_service:
            w('<div class="trend-card">')
            w("<h4>Debt Service</h4>")
            sorted_debt = sorted(t.debt_service,
                               key=lambda x: x["fiscal_year"] if isinstance(x, dict) else 0)
            max_amt = max((yt["amount"] for yt in sorted_debt
                          if isinstance(yt, dict)), default=1)
            w('<div class="bar-chart">')
            for yt in sorted_debt:
                if not isinstance(yt, dict):
                    continue
                yr = yt["fiscal_year"]
                amt = yt["amount"]
                pct = (amt / max_amt * 100) if max_amt else 0
                w(f'<div class="bar-row">'
                  f'<span class="bar-label">FY{yr}</span>'
                  f'<div class="bar-fill" style="width:{pct:.0f}%;'
                  f'background:var(--red);">{fmt_dollar(amt)}</div>'
                  f'</div>')
            w("</div>")
            w("</div>")

        # Personnel costs card
        if t.personnel_costs:
            w('<div class="trend-card">')
            w("<h4>Personnel Costs (Salaries + Benefits)</h4>")
            sorted_pers = sorted(t.personnel_costs,
                               key=lambda x: x["fiscal_year"] if isinstance(x, dict) else 0)
            max_amt = max((yt["amount"] for yt in sorted_pers
                          if isinstance(yt, dict)), default=1)
            w('<div class="bar-chart">')
            for yt in sorted_pers:
                if not isinstance(yt, dict):
                    continue
                yr = yt["fiscal_year"]
                amt = yt["amount"]
                pct = (amt / max_amt * 100) if max_amt else 0
                w(f'<div class="bar-row">'
                  f'<span class="bar-label">FY{yr}</span>'
                  f'<div class="bar-fill" style="width:{pct:.0f}%;'
                  f'background:#8b5cf6;">{fmt_dollar(amt)}</div>'
                  f'</div>')
            w("</div>")
            if hi.get("personnel_pct") is not None:
                w(f'<div style="font-size:0.8rem;color:var(--muted);margin-top:0.5rem;">'
                  f'{hi["personnel_pct"]:.1f}% of total expenditures</div>')
            w("</div>")

        w("</div>")  # trend-grid

        # Fiscal Context card — extracted sentences from budget docs
        if t.fiscal_facts:
            w('<div style="margin-top:1rem;">')
            w('<div class="trend-card" style="border-left:3px solid var(--amber);">')
            w('<h4 style="color:var(--amber);">Fiscal Context (Extracted from Budget Documents)</h4>')

            # Group facts by type
            fact_groups = {}
            for ff in t.fiscal_facts:
                ft = ff["fact_type"] if isinstance(ff, dict) else ff.fact_type
                fact_groups.setdefault(ft, []).append(ff)

            type_labels = {
                "assessed_value": "Assessed Values",
                "tax_rate": "Tax Rates",
                "revenue_share": "Revenue Composition",
                "budget_total": "Budget Totals",
            }
            type_icons = {
                "assessed_value": "&#x1F3E0;",
                "tax_rate": "&#x1F4B2;",
                "revenue_share": "&#x1F4CA;",
                "budget_total": "&#x1F4B0;",
            }

            for ft in ("assessed_value", "tax_rate", "revenue_share", "budget_total"):
                group = fact_groups.get(ft, [])
                if not group:
                    continue
                label = type_labels.get(ft, ft)
                icon = type_icons.get(ft, "")
                w(f'<div style="margin:0.75rem 0;">')
                w(f'<div style="font-weight:600;font-size:0.85rem;color:var(--text);'
                  f'margin-bottom:0.25rem;">{icon} {label}</div>')
                for ff in group:
                    text = ff["text"] if isinstance(ff, dict) else ff.text
                    val = ff["value"] if isinstance(ff, dict) else ff.value
                    unit = ff["unit"] if isinstance(ff, dict) else ff.unit
                    year = ff["year"] if isinstance(ff, dict) else ff.year
                    src_file = ff["source_file"] if isinstance(ff, dict) else ff.source_file
                    src_page = ff["source_page"] if isinstance(ff, dict) else ff.source_page

                    # Format value badge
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

                    w(f'<div style="font-size:0.82rem;margin:0.3rem 0;padding:0.4rem 0.6rem;'
                      f'background:var(--bg);border-radius:4px;">')
                    w(f'<span style="font-weight:600;color:var(--accent);">{val_s}{yr_s}</span> ')
                    w(f'<span style="color:var(--text);">— {h(text)}</span>')
                    if src_link:
                        w(f'<div style="font-size:0.75rem;color:var(--muted);margin-top:0.15rem;">'
                          f'Source: {src_link}</div>')
                    w("</div>")
                w("</div>")
            w("</div></div>")

        w("</div></details>")

    # Footer
    w("<footer>")
    w(f"<p>Generated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} from "
      f"{total_tables:,} extracted tables across {len(all_trends)} municipalities. "
      f"{tables_used:,} tables contributed to trend data.</p>")
    w("<p>Population: 2020 US Census. Per-capita figures are approximate. "
      "Data extracted from publicly reported budget documents; "
      "verify critical figures against source PDFs.</p>")
    w("</footer>")

    # Sort JS
    w("""
<script>
document.querySelectorAll('#mainTable th').forEach((th, colIdx) => {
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

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(html))
    return path


# =============================================================================
# Section 10: Main orchestrator
# =============================================================================

def process_municipality(municipality, tables, ontology):
    """Process all tables for a municipality: classify, extract, deduplicate, trend."""
    population = POPULATIONS.get(municipality, 0)
    trends = MunicipalityTrends(
        municipality=municipality,
        population=population,
    )

    all_metrics = []
    tables_used = 0

    # Filter to HIGH/MEDIUM confidence only
    good_tables = [t for t in tables
                   if t.get("confidence", 0) >= 50]
    trends.tables_analyzed = len(good_tables)

    # === PASS 1: Ground truth extraction from CAFR revenue summaries ===
    scored_tables = []
    for table in good_tables:
        gt_score = score_revenue_summary_table(table, ontology)
        if gt_score >= 50:
            scored_tables.append((gt_score, table))

    scored_tables.sort(key=lambda x: -x[0])
    gt_pages_seen = set()  # Avoid duplicate extraction from same page

    for gt_score, table in scored_tables[:10]:  # Cap at 10 candidates
        page_key = (table.get("source_file", ""), table.get("page", 0))
        if page_key in gt_pages_seen:
            continue

        result = detect_summary_columns(table, ontology)
        if result is None:
            continue
        value_col, fiscal_year, data_start = result

        gt_metrics = extract_ground_truth_revenue(
            table, ontology, value_col, fiscal_year, data_start)
        if gt_metrics:
            all_metrics.extend(gt_metrics)
            gt_pages_seen.add(page_key)
            tables_used += 1

    # === PASS 2: Existing extraction pipeline (unchanged) ===
    for table in good_tables:
        # Parse FY columns
        fy_columns = parse_fy_columns(table)
        if not fy_columns:
            continue

        # Classify table
        purposes = classify_table(table, ontology)
        if not purposes:
            continue

        tables_used += 1
        metrics = []

        # Always run total extractors — any classified table may contain
        # "Total Expenditures" or "Total Revenue" rows
        metrics.extend(extract_total_expenditures(table, fy_columns, ontology))
        metrics.extend(extract_revenue_trends(table, fy_columns, ontology))

        # Run specialized extractors based on classification
        if "department_detail" in purposes:
            metrics.extend(extract_department_spending(table, fy_columns, ontology))
        if "debt_schedule" in purposes or "expenditure_summary" in purposes:
            metrics.extend(extract_debt_info(table, fy_columns, ontology))
        if "personnel_detail" in purposes or "expenditure_summary" in purposes:
            metrics.extend(extract_personnel_costs(table, fy_columns, ontology))

        all_metrics.extend(metrics)

    trends.tables_used = tables_used

    # Extract fiscal facts from page text (scans ALL tables, not just classified)
    fiscal_facts = extract_fiscal_facts(good_tables)
    trends.fiscal_facts = fiscal_facts

    # Deduplicate using consensus-based selection
    deduped, readings_map = select_consensus_metrics(all_metrics, municipality)
    trends.metric_readings = readings_map

    # Build trends for each category
    # Total expenditures (All Funds)
    exp_trend = build_metric_trend(deduped, "total_expenditures", "All Funds")
    if exp_trend:
        trends.total_expenditures = exp_trend.years
        trends.highlights["expenditure_cagr"] = exp_trend.cagr

    # Department spending
    for dept in TRACKED_DEPARTMENTS:
        dept_trend = build_metric_trend(deduped, "department_spending", dept)
        if dept_trend:
            trends.department_spending[dept] = dept_trend.years

    # Revenue trends (All Sources)
    rev_trend = build_metric_trend(deduped, "total_revenue", "All Sources")
    if rev_trend:
        trends.revenue_trends = rev_trend.years

    # Revenue by type
    for rtype in TRACKED_REVENUE_TYPES:
        rt_trend = build_metric_trend(deduped, "revenue_by_type", rtype)
        if rt_trend:
            trends.revenue_by_type[rtype] = rt_trend.years

    # Debt service
    debt_trend = build_metric_trend(deduped, "debt_service", "Total")
    if not debt_trend:
        debt_trend = build_metric_trend(deduped, "debt_service", "Expenditure Line")
    if debt_trend:
        trends.debt_service = debt_trend.years

    # Personnel costs — combine salaries + benefits per FY
    salary_metrics = [m for m in deduped if m.category == "personnel_costs"
                      and m.subcategory in ("Salaries", "Personal Services")]
    benefit_metrics = [m for m in deduped if m.category == "personnel_costs"
                       and m.subcategory == "Benefits"]

    # Group by year and sum
    personnel_by_year = defaultdict(lambda: {"salary": 0, "benefits": 0, "phase": ""})
    for m in salary_metrics:
        personnel_by_year[m.fiscal_year]["salary"] = m.amount
        personnel_by_year[m.fiscal_year]["phase"] = m.phase
    for m in benefit_metrics:
        personnel_by_year[m.fiscal_year]["benefits"] = m.amount
        if not personnel_by_year[m.fiscal_year]["phase"]:
            personnel_by_year[m.fiscal_year]["phase"] = m.phase

    if personnel_by_year:
        year_data = []
        for yr, data in sorted(personnel_by_year.items()):
            total = data["salary"] + data["benefits"]
            if total > 0:
                year_data.append((yr, total, data["phase"]))
        if year_data:
            year_data = clean_trend_outliers(year_data, "personnel_costs")
            pers_years = compute_yoy(year_data)
            trends.personnel_costs = [asdict(y) for y in pers_years]

    # --- Cross-validate totals against component sums ---
    # When no real "Total Revenue" or "Total Expenditure" row was extracted,
    # the total can be absurdly low (e.g. $67M revenue for a county with
    # $1.69B in property tax).  If the sum of typed components for the
    # latest year exceeds the reported total by >2×, replace the total
    # with the component sum — it's a better estimate.
    def _latest_amount(year_list):
        """Return (fiscal_year, amount) for the most recent entry."""
        if not year_list:
            return 0, 0
        latest = max(year_list,
                     key=lambda x: x["fiscal_year"] if isinstance(x, dict) else 0)
        if isinstance(latest, dict):
            return latest["fiscal_year"], latest["amount"]
        return 0, 0

    def _component_sum_for_fy(by_type_dict, target_fy):
        """Sum all typed components that have data for target_fy (±1 year)."""
        total = 0.0
        for _type_name, years_list in by_type_dict.items():
            for yt in years_list:
                if isinstance(yt, dict) and abs(yt["fiscal_year"] - target_fy) <= 1:
                    total += yt["amount"]
                    break
        return total

    # Cross-validate revenue
    rev_fy, rev_total = _latest_amount(trends.revenue_trends)
    if trends.revenue_by_type:
        rev_component_sum = _component_sum_for_fy(trends.revenue_by_type,
                                                   rev_fy if rev_fy else 2025)
        if rev_component_sum > 0 and (rev_total <= 0
                                       or rev_component_sum > rev_total * 2):
            # Component sum is a better estimate — synthesize a trend entry
            best_fy = rev_fy if rev_fy else 2025
            synth = asdict(YearTrend(fiscal_year=best_fy,
                                     amount=rev_component_sum,
                                     phase="Synthesized"))
            if trends.revenue_trends:
                # Replace the latest entry
                trends.revenue_trends = [
                    yt for yt in trends.revenue_trends
                    if yt["fiscal_year"] != best_fy
                ]
            trends.revenue_trends.append(synth)

    # Cross-validate expenditures
    exp_fy, exp_total = _latest_amount(trends.total_expenditures)
    if trends.department_spending:
        dept_component_sum = _component_sum_for_fy(trends.department_spending,
                                                    exp_fy if exp_fy else 2025)
        if dept_component_sum > 0 and (exp_total <= 0
                                        or dept_component_sum > exp_total * 2):
            best_fy = exp_fy if exp_fy else 2025
            synth = asdict(YearTrend(fiscal_year=best_fy,
                                     amount=dept_component_sum,
                                     phase="Synthesized"))
            if trends.total_expenditures:
                trends.total_expenditures = [
                    yt for yt in trends.total_expenditures
                    if yt["fiscal_year"] != best_fy
                ]
            trends.total_expenditures.append(synth)

    # Compute highlights
    # Latest expenditure/revenue
    if trends.total_expenditures:
        latest_exp = max(trends.total_expenditures,
                        key=lambda x: x["fiscal_year"])
        trends.highlights["latest_expenditure"] = latest_exp["amount"]
        trends.highlights["latest_expenditure_fy"] = latest_exp["fiscal_year"]
        trends.highlights["latest_yoy_pct"] = latest_exp.get("yoy_pct")

    if trends.revenue_trends:
        latest_rev = max(trends.revenue_trends,
                        key=lambda x: x["fiscal_year"])
        trends.highlights["latest_revenue"] = latest_rev["amount"]
        trends.highlights["latest_revenue_fy"] = latest_rev["fiscal_year"]

    # Per-capita
    if population and trends.highlights.get("latest_expenditure"):
        trends.per_capita["expenditure"] = round(
            trends.highlights["latest_expenditure"] / population)
    if population and trends.highlights.get("latest_revenue"):
        trends.per_capita["revenue"] = round(
            trends.highlights["latest_revenue"] / population)

    # Debt service as % of expenditure
    if trends.debt_service and trends.total_expenditures:
        latest_debt = max(trends.debt_service,
                         key=lambda x: x["fiscal_year"])
        latest_exp_all = max(trends.total_expenditures,
                            key=lambda x: x["fiscal_year"])
        if latest_exp_all["amount"] > 0:
            trends.highlights["debt_service_pct"] = round(
                latest_debt["amount"] / latest_exp_all["amount"] * 100, 1)

    # Personnel as % of expenditure
    if trends.personnel_costs and trends.total_expenditures:
        latest_pers = max(trends.personnel_costs,
                         key=lambda x: x["fiscal_year"])
        latest_exp_all = max(trends.total_expenditures,
                            key=lambda x: x["fiscal_year"])
        if latest_exp_all["amount"] > 0:
            trends.highlights["personnel_pct"] = round(
                latest_pers["amount"] / latest_exp_all["amount"] * 100, 1)

    # FY range
    all_years = set()
    for yt in trends.total_expenditures:
        if isinstance(yt, dict):
            all_years.add(yt["fiscal_year"])
    for yt in trends.revenue_trends:
        if isinstance(yt, dict):
            all_years.add(yt["fiscal_year"])
    if all_years:
        trends.fiscal_year_range = [min(all_years), max(all_years)]

    return trends


def main():
    parser = argparse.ArgumentParser(
        description="Analyze budget trends across Virginia municipalities")
    parser.add_argument("--input-dir", default=str(ROOT / "budget-table-extracts"),
                       help="Directory containing *-tables-normalized.json files")
    parser.add_argument("--output-dir",
                       default=str(ROOT / "budget-table-extracts" / "budget-trend-analysis"),
                       help="Output directory for JSON and HTML")
    parser.add_argument("--ontology", default=str(ROOT / "budget-ontology.json"),
                       help="Path to budget-ontology.json")
    parser.add_argument("--municipality", default=None,
                       help="Process only this municipality (comma-separated for multiple)")
    args = parser.parse_args()

    input_dir = args.input_dir
    output_dir = args.output_dir
    ontology_path = args.ontology

    # Load ontology
    if not os.path.exists(ontology_path):
        print(f"Error: ontology file not found: {ontology_path}")
        sys.exit(1)
    with open(ontology_path, "r", encoding="utf-8") as f:
        ontology = json.load(f)
    print(f"Loaded ontology: {sum(len(v) for v in ontology.get('departments', {}).values())} "
          f"department aliases, "
          f"{sum(len(v) for v in ontology.get('revenue_types', {}).values())} revenue aliases")

    # Find input files
    if not os.path.isdir(input_dir):
        print(f"Error: input directory not found: {input_dir}")
        sys.exit(1)

    # Discover municipality files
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
            # Fallback to non-normalized
            muni = fname.replace("-tables.json", "")
            if target_munis and muni not in target_munis:
                continue
            input_files.append((muni, os.path.join(input_dir, fname)))

    if not input_files:
        print("No input files found.")
        sys.exit(1)

    print(f"\nProcessing {len(input_files)} municipalities from {input_dir}\n")

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    # Process each municipality
    all_trends = []
    for idx, (muni, filepath) in enumerate(input_files, 1):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            print(f"  [{idx:3d}] {muni:30s}  ERROR: {e}")
            continue

        tables = data.get("tables", [])
        trends = process_municipality(muni, tables, ontology)

        # Write per-municipality JSON
        write_municipality_json(trends, output_dir)

        # Status line
        exp_s = fmt_dollar(trends.highlights.get("latest_expenditure"))
        rev_s = fmt_dollar(trends.highlights.get("latest_revenue"))
        fy_s = (f"FY{trends.fiscal_year_range[0]}-FY{trends.fiscal_year_range[1]}"
                if trends.fiscal_year_range else "no FY data")
        facts_s = f"{len(trends.fiscal_facts)} facts" if trends.fiscal_facts else ""
        print(f"  [{idx:3d}] {muni:30s}  "
              f"{len(tables):5d} tables, {trends.tables_used:4d} used  "
              f"exp={exp_s:>10s}  rev={rev_s:>10s}  {fy_s}"
              f"  {facts_s}")

        all_trends.append(trends)

    # Write summary JSON
    summary_path = write_summary_json(all_trends, output_dir)

    # Generate HTML dashboard
    dashboard_path = generate_dashboard(all_trends, output_dir)

    # Final summary
    with_data = sum(1 for t in all_trends if t.total_expenditures or t.revenue_trends)
    total_tables = sum(t.tables_analyzed for t in all_trends)
    tables_used = sum(t.tables_used for t in all_trends)

    print(f"\n{'='*70}")
    print(f"Budget Trend Analysis Complete")
    print(f"{'='*70}")
    print(f"Municipalities processed: {len(all_trends)}")
    print(f"Municipalities with data: {with_data}")
    print(f"Tables analyzed: {total_tables:,}")
    print(f"Tables used: {tables_used:,}")
    print(f"\nOutput:")
    print(f"  Per-municipality JSON: {output_dir}/<municipality>-trends.json".replace("//", "/"))
    print(f"  Summary JSON:          {summary_path}")
    print(f"  HTML Dashboard:        {dashboard_path}")
    print(f"  Dashboard size:        {os.path.getsize(dashboard_path) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
