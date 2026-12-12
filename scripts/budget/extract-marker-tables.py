#!/usr/bin/env python3
"""
ACFR Revenue Extraction — marker-pdf pipeline.

Converts ACFR PDFs to markdown via marker-pdf, parses markdown tables,
classifies them as revenue tables, maps row labels to canonical codes
using deterministic regex matching, and outputs ExtractedRevenueTable
JSON compatible with the LLM-based extraction pipeline.

Usage:
    .venv-marker/bin/python scripts/budget/extract-marker-tables.py \\
        --municipality arlington -v

    .venv-marker/bin/python scripts/budget/extract-marker-tables.py \\
        --triage-only --municipality arlington -v

    .venv-marker/bin/python scripts/budget/extract-marker-tables.py \\
        --convert-only --municipality arlington -v
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field

# Resolve project root (scripts/budget/extract-marker-tables.py -> ROOT)
ROOT = Path(__file__).resolve().parent.parent.parent

# Import the deterministic code mapper (sibling module)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _marker_code_map import (
    VALID_CANONICAL_CODES,
    LABEL_PATTERNS,
    map_to_canonical_code,
    detect_subtotal_row,
    detect_parent_section,
    detect_unit_multiplier,
)


# =========================================================================
# Section 1: Pydantic Schemas
# =========================================================================

class CanonicalRevenueCode(StrEnum):
    TAXES_PROPERTY_REAL_ESTATE = "TAXES.PROPERTY.REAL_ESTATE"
    TAXES_PROPERTY_PERSONAL_PROPERTY = "TAXES.PROPERTY.PERSONAL_PROPERTY"
    TAXES_PROPERTY_PUBLIC_SERVICE_CORP = "TAXES.PROPERTY.PUBLIC_SERVICE_CORP"
    TAXES_PROPERTY_DELINQUENT_AND_PENALTIES = "TAXES.PROPERTY.DELINQUENT_AND_PENALTIES"
    TAXES_SALES_GENERAL_SALES = "TAXES.SALES.GENERAL_SALES"
    TAXES_SALES_MEALS_AND_BEVERAGE = "TAXES.SALES.MEALS_AND_BEVERAGE"
    TAXES_SALES_TRANSIENT_OCCUPANCY = "TAXES.SALES.TRANSIENT_OCCUPANCY"
    TAXES_SALES_SELECTIVE_EXCISE = "TAXES.SALES.SELECTIVE_EXCISE"
    TAXES_UTILITY_AND_FRANCHISE = "TAXES.UTILITY_AND_FRANCHISE"
    TAXES_BUSINESS_OCCUPATIONAL = "TAXES.BUSINESS_OCCUPATIONAL"
    TAXES_INCOME_AND_PAYROLL = "TAXES.INCOME_AND_PAYROLL"
    TAXES_RECORDATION_AND_TRANSFER = "TAXES.RECORDATION_AND_TRANSFER"
    TAXES_PILOT = "TAXES.PILOT"
    TAXES_OTHER = "TAXES.OTHER"
    NON_TAX_LICENSES_PERMITS = "NON_TAX.LICENSES_PERMITS"
    NON_TAX_INTERGOVERNMENTAL = "NON_TAX.INTERGOVERNMENTAL"
    NON_TAX_CHARGES_FOR_SERVICES = "NON_TAX.CHARGES_FOR_SERVICES"
    NON_TAX_FINES_FORFEITURES = "NON_TAX.FINES_FORFEITURES"
    NON_TAX_USE_OF_MONEY_PROPERTY = "NON_TAX.USE_OF_MONEY_PROPERTY"
    NON_TAX_MISCELLANEOUS = "NON_TAX.MISCELLANEOUS"


class StatementType(StrEnum):
    GOV_FUNDS_OPERATING = "GOV_FUNDS_OPERATING"
    GENERAL_FUND_DETAILED = "GENERAL_FUND_DETAILED"
    STATISTICAL_10YR_TAX = "STATISTICAL_10YR_TAX"


class RevenueLineItem(BaseModel):
    raw_label: str
    canonical_code: CanonicalRevenueCode
    columns: dict[str, str]
    is_subtotal_row: bool
    mapping_tier: str = "pattern"


class ExtractedRevenueTable(BaseModel):
    municipality: str
    pdf_path: str
    page_numbers: list[int]
    statement_type: StatementType
    unit_multiplier: int = 1
    fiscal_year: str
    column_headers: list[str]
    line_items: list[RevenueLineItem]
    extraction_model: str = "marker-pdf"
    extraction_timestamp: str = ""
    prompt_version: str = ""
    raw_text_preview: str = ""
    confidence_notes: list[str] = []
    reported_total_taxes: dict[str, str] = Field(default_factory=dict)
    reported_total_revenues: dict[str, str] = Field(default_factory=dict)


# =========================================================================
# Section 2: Regexes (reused from production scripts)
# =========================================================================

ACFR_RE = re.compile(
    r'(acfr|cafr|annual.comprehensive|financial.report|comprehensive.annual)',
    re.IGNORECASE)

FY_RE = re.compile(
    r'(?:for\s+the\s+)?(?:fiscal\s+)?year\s+ended\s+\w+\s+\d+,?\s+(\d{4})|'
    r'fiscal\s+year\s+(\d{4})\s*[-\u2013]\s*(\d{4})|'
    r'FY\s*[-/]?\s*(\d{4})',
    re.IGNORECASE)

MULTI_FY_RE = re.compile(r'\b(19|20)\d{2}\b')

TARGET_PATTERNS = {
    "GOV_FUNDS_OPERATING": [
        r"statement of revenues,\s*expenditures,?\s*and changes in fund balances",
        r"governmental funds",
    ],
    "GENERAL_FUND_DETAILED": [
        r"general fund",
        r"(schedule of revenues|budget and actual|budgetary comparison)",
        r"(real property|personal property|sales tax|taxes)",
    ],
    "STATISTICAL_10YR_TAX": [
        r"tax revenues by source",
        r"last ten fiscal years",
    ],
}

SCHEDULE_TITLE_RE = re.compile(
    r'(?:combining\s+)?(?:schedule|statement)\s+of\s+revenues',
    re.IGNORECASE)

BUDGET_ACTUAL_RE = re.compile(
    r'original\s+budget|final\s+budget|budgeted\s+amounts|budget\s+and\s+actual|'
    r'budgetary\s+comparison|variance.*(?:over|under|favorable)',
    re.IGNORECASE)

GOV_FUND_RE = re.compile(
    r'general\s+fund|capital\s+projects?|nonmajor|total\s+governmental\s+funds?|'
    r'special\s+revenue|debt\s+service\s+fund',
    re.IGNORECASE)

BALANCE_SHEET_RE = re.compile(
    r'statement\s+of\s+net\s+(?:position|assets)|'
    r'balance\s+sheet|'
    r'statement\s+of\s+(?:financial\s+)?(?:condition|position)',
    re.IGNORECASE)

SCHOOL_RE = re.compile(
    r'school\s+(?:fund|board|district|operating)|public\s+school',
    re.IGNORECASE)

# Table classification keywords (from experiment)
INCLUDE_KEYWORDS = [
    "revenue", "tax", "levy", "receipts",
    "property tax", "real estate tax", "local tax",
    "permits", "fees", "licenses", "fines", "charges for services",
    "intergovernmental", "from the commonwealth", "from federal",
    "total revenue", "fiscal year",
    "general fund", "budget summary",
    "adopted", "actual", "estimated", "budgeted",
]

EXCLUDE_KEYWORDS = [
    "pension", "fiduciary", "trust fund", "opeb", "retiree",
    "bond", "debt service schedule", "note payable", "long-term debt",
    "balance sheet", "net position", "net assets", "statement of net",
    "cash flow", "cash and cash equivalents",
    "component unit", "discretely presented",
    "schedule of changes in net pension",
    "schedule of employer contributions",
    "notes to financial statements",
]

# Tighter revenue-specific include patterns
REVENUE_INCLUDE_RE = re.compile(
    r'(?:statement\s+of\s+revenues|schedule\s+of\s+revenues|'
    r'revenue\s+(?:summary|by\s+source|from\s+local)|'
    r'tax\s+revenues?\s+by\s+source|'
    r'budgetary\s+comparison|budget\s+(?:and|vs)\s+actual|'
    r'real\s+estate\s+tax|personal\s+property\s+tax|'
    r'general\s+property\s+tax|other\s+local\s+tax)',
    re.IGNORECASE)


# =========================================================================
# Section 3: PDF Discovery
# =========================================================================

def discover_acfr_pdfs(
    input_dir: Path, muni_filter: set[str] | None = None
) -> dict[str, list[Path]]:
    """Scan municipality-cache/{muni}/pdfs/ for ACFR PDFs."""
    result: dict[str, list[Path]] = {}
    if not input_dir.is_dir():
        print(f"Input directory not found: {input_dir}")
        return result
    for muni_dir in sorted(input_dir.iterdir()):
        if not muni_dir.is_dir():
            continue
        name = muni_dir.name
        if name.startswith('.') or name.startswith('_'):
            continue
        if muni_filter and name not in muni_filter:
            continue
        pdf_dir = muni_dir / 'pdfs'
        if not pdf_dir.is_dir():
            continue
        acfr_pdfs = sorted(
            p for p in pdf_dir.glob('*.pdf') if ACFR_RE.search(p.name))
        if acfr_pdfs:
            result[name] = acfr_pdfs
    return result


# =========================================================================
# Section 4: Marker Conversion with Caching
# =========================================================================

_marker_models = None


def _patch_marker_null_children():
    """Monkey-patch marker-pdf to handle pages with children=None.

    Some PDFs produce pages where the layout builder finds no blocks,
    leaving page.children as None.  Multiple processors and renderers
    iterate page.children without guarding against None, causing
    TypeError: 'NoneType' object is not iterable.

    Fix: patch PdfConverter.build_document to initialise children=[]
    on every page before any processor runs.
    """
    from marker.converters.pdf import PdfConverter

    _original_build_document = PdfConverter.build_document

    def _safe_build_document(self, filepath):
        # --- call original builder (creates Document, runs StructureBuilder) ---
        # We need to replicate the original but inject our fix between
        # document creation and processor execution.
        from marker.providers.registry import provider_from_filepath
        from marker.builders.document import DocumentBuilder
        from marker.builders.line import LineBuilder
        from marker.builders.ocr import OcrBuilder
        from marker.builders.structure import StructureBuilder

        provider_cls = provider_from_filepath(filepath)
        layout_builder = self.resolve_dependencies(self.layout_builder_class)
        line_builder = self.resolve_dependencies(LineBuilder)
        ocr_builder = self.resolve_dependencies(OcrBuilder)
        with provider_cls(filepath, self.config) as provider:
            document = DocumentBuilder(self.config)(
                provider, layout_builder, line_builder, ocr_builder
            )
        structure_builder_cls = self.resolve_dependencies(StructureBuilder)
        structure_builder_cls(document)

        # --- FIX: ensure every page has a children list ---
        for page in document.pages:
            if page.children is None:
                page.children = []

        for processor in self.processor_list:
            processor(document)

        return document

    PdfConverter.build_document = _safe_build_document


def load_marker_models() -> tuple[dict, dict]:
    """Load marker-pdf models once. Returns (config_dict, artifact_dict)."""
    global _marker_models
    if _marker_models is not None:
        return _marker_models

    # Set env vars before import
    os.environ.setdefault("SURYA_MAX_TOKENS_FULL_PAGE", "16384")
    os.environ.setdefault("SURYA_MAX_TOKENS_BLOCK_CEILING", "12288")

    from marker.converters.pdf import PdfConverter
    from marker.config.parser import ConfigParser
    from marker.models import create_model_dict

    # Apply the null-children fix before anything runs
    _patch_marker_null_children()

    print("[marker] Loading models...")
    config_parser = ConfigParser({
        "output_format": "markdown",
        "paginate_output": True,
    })
    config_dict = config_parser.generate_config_dict()
    artifact_dict = create_model_dict()
    print("[marker] Models loaded.")

    _marker_models = (config_dict, artifact_dict)
    return _marker_models


def convert_pdf_to_markdown(
    pdf_path: Path,
    config_dict: dict,
    artifact_dict: dict,
    cache_dir: Path,
    municipality: str,
    no_cache: bool = False,
    verbose: bool = False,
) -> str:
    """Convert a PDF to markdown via marker-pdf with file-based caching.

    Cache layout:
      {cache_dir}/{municipality}/{pdf_stem}.md
      {cache_dir}/{municipality}/{pdf_stem}.meta.json
    """
    from marker.converters.pdf import PdfConverter

    pdf_stem = pdf_path.stem
    muni_cache = cache_dir / municipality
    md_path = muni_cache / f"{pdf_stem}.md"
    meta_path = muni_cache / f"{pdf_stem}.meta.json"

    pdf_mtime = pdf_path.stat().st_mtime

    # Check cache
    if not no_cache and md_path.exists() and meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text())
            if meta.get("pdf_mtime") == pdf_mtime:
                if verbose:
                    print(f"  [cache hit] {pdf_path.name}")
                return md_path.read_text()
        except (json.JSONDecodeError, KeyError):
            pass  # Cache corrupt, re-convert

    # Convert
    if verbose:
        print(f"  [marker] Converting {pdf_path.name} ...")

    t0 = time.time()
    converter = PdfConverter(artifact_dict=artifact_dict, config=config_dict)
    rendered = converter(str(pdf_path))
    markdown_text = rendered.markdown
    elapsed = time.time() - t0

    # Count pages (approximate from page markers)
    page_markers = re.findall(r'\{(\d+)\}', markdown_text)
    page_count = max((int(p) for p in page_markers), default=0) if page_markers else 0

    # Save cache
    muni_cache.mkdir(parents=True, exist_ok=True)
    md_path.write_text(markdown_text)
    meta = {
        "pdf_mtime": pdf_mtime,
        "marker_version": "marker-pdf",
        "conversion_time": round(elapsed, 2),
        "page_count": page_count,
        "char_count": len(markdown_text),
        "converted_at": datetime.now(timezone.utc).isoformat(),
    }
    meta_path.write_text(json.dumps(meta, indent=2))

    if verbose:
        print(f"  [marker] Converted {pdf_path.name}: "
              f"{len(markdown_text):,} chars, ~{page_count} pages, "
              f"{elapsed:.1f}s")

    return markdown_text


# =========================================================================
# Section 5: Markdown Table Parsing
# =========================================================================

def parse_markdown_tables(markdown_text: str) -> list[dict]:
    """Extract tables from marker-pdf markdown output.

    Tracks {N} page markers for page number tracking.
    Returns list of dicts with keys:
      page, context_before, context_after, raw_lines, line_start
    """
    tables = []
    lines = markdown_text.split("\n")
    current_page = 0
    i = 0

    while i < len(lines):
        # Track page markers
        page_match = re.match(r'\{(\d+)\}', lines[i].strip())
        if page_match:
            current_page = int(page_match.group(1))
            i += 1
            continue

        # Detect markdown table (line with |, not an image)
        if "|" in lines[i] and not lines[i].strip().startswith("!["):
            table_start = i
            context_start = max(0, i - 5)
            context_before = "\n".join(lines[context_start:i])

            table_lines = []
            while i < len(lines) and "|" in lines[i]:
                table_lines.append(lines[i])
                i += 1

            context_end = min(len(lines), i + 3)
            context_after = "\n".join(lines[i:context_end])

            if len(table_lines) >= 2:
                tables.append({
                    "line_start": table_start,
                    "page": current_page,
                    "context_before": context_before,
                    "context_after": context_after,
                    "raw_lines": table_lines,
                })
        else:
            i += 1

    return tables


def markdown_table_to_rows(
    table_lines: list[str],
) -> tuple[list[str], list[list[str]]]:
    """Parse markdown table lines into (headers, data_rows).

    Strips pipes, skips separator rows (---|---),
    and strips marker's \\$ escaping.
    """
    parsed_rows: list[list[str]] = []

    for line in table_lines:
        stripped = line.strip().strip("|")
        # Skip separator rows
        if re.match(r'^[\s\-:|\+]+$', stripped):
            continue
        cells = [c.strip().replace("\\$", "$") for c in stripped.split("|")]
        parsed_rows.append(cells)

    if not parsed_rows:
        return [], []

    headers = parsed_rows[0]
    data_rows = parsed_rows[1:] if len(parsed_rows) > 1 else []

    return headers, data_rows


# =========================================================================
# Section 6: Table Classification
# =========================================================================

def extract_fiscal_year(text: str) -> str:
    """Extract a fiscal year string from text."""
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


def classify_statement_type(text: str) -> StatementType:
    """Classify statement type from surrounding text."""
    text_sample = text[:3000]

    # Statistical 10-year table
    fy_matches = MULTI_FY_RE.findall(text_sample)
    if len(set(fy_matches)) >= 4:
        return StatementType.STATISTICAL_10YR_TAX

    # Budget vs actual
    if BUDGET_ACTUAL_RE.search(text_sample):
        return StatementType.GENERAL_FUND_DETAILED

    # Governmental funds
    if GOV_FUND_RE.search(text_sample):
        return StatementType.GOV_FUNDS_OPERATING

    return StatementType.GOV_FUNDS_OPERATING


def classify_revenue_table(
    table_info: dict,
) -> tuple[bool, str, StatementType | None]:
    """Classify whether a markdown table is a revenue table.

    Returns (is_revenue, reason, statement_type_or_none).
    """
    full_context = (
        table_info["context_before"] + "\n" +
        "\n".join(table_info["raw_lines"]) + "\n" +
        table_info["context_after"]
    )
    context_lower = full_context.lower()

    # Check excludes first
    for kw in EXCLUDE_KEYWORDS:
        if kw in context_lower:
            return False, f"excluded: '{kw}'", None

    # Check balance sheet
    if BALANCE_SHEET_RE.search(full_context):
        return False, "excluded: balance sheet", None

    # Check school fund
    if SCHOOL_RE.search(full_context):
        return False, "excluded: school fund", None

    # Check revenue-specific patterns (high confidence)
    if REVENUE_INCLUDE_RE.search(full_context):
        stmt_type = classify_statement_type(full_context)
        return True, "revenue pattern match", stmt_type

    # Check general include keywords (need 2+ matches for inclusion)
    include_hits = []
    for kw in INCLUDE_KEYWORDS:
        if kw in context_lower:
            include_hits.append(kw)

    if len(include_hits) >= 2:
        # Additional filter: must have at least one tax-specific keyword
        tax_keywords = {'tax', 'revenue', 'levy', 'property tax',
                        'real estate tax', 'local tax', 'total revenue'}
        if any(kw in tax_keywords for kw in include_hits):
            stmt_type = classify_statement_type(full_context)
            return True, f"keywords: {', '.join(include_hits[:3])}", stmt_type

    return False, "no matching revenue patterns", None


# =========================================================================
# Section 7: Schema Assembly
# =========================================================================

def _parse_number(raw: str) -> Decimal | None:
    """Parse a verbatim number string from ACFR tables."""
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if s in ('-', '\u2014', '\u2013', '', 'N/A', 'n/a'):
        return None
    negative = s.startswith('(') and s.endswith(')')
    if negative:
        s = s[1:-1]
    s = s.replace('$', '').replace(',', '').replace(' ', '').strip()
    try:
        val = Decimal(s)
        return -val if negative else val
    except InvalidOperation:
        return None


def build_extracted_table(
    municipality: str,
    pdf_path: Path,
    table_info: dict,
    headers: list[str],
    rows: list[list[str]],
    statement_type: StatementType,
    fiscal_year: str,
    alias_index: int,
) -> ExtractedRevenueTable | None:
    """Build an ExtractedRevenueTable from parsed markdown table rows.

    Returns None if no mappable rows found.
    """
    if not headers or not rows:
        return None

    # Determine value column headers (all columns after the first label column)
    label_col_idx = 0
    value_headers = headers[label_col_idx + 1:]

    if not value_headers:
        return None

    # Detect unit multiplier from context
    full_text = (
        table_info["context_before"] + "\n" +
        "\n".join(table_info["raw_lines"]) + "\n" +
        table_info["context_after"]
    )
    unit_mult = detect_unit_multiplier(full_text)

    line_items: list[RevenueLineItem] = []
    reported_total_taxes: dict[str, str] = {}
    reported_total_revenues: dict[str, str] = {}
    confidence_notes: list[str] = []

    for row_idx, row in enumerate(rows):
        if not row:
            continue

        raw_label = row[label_col_idx].strip() if len(row) > label_col_idx else ""
        if not raw_label:
            continue

        # Build column values
        col_values: dict[str, str] = {}
        for ci, col_name in enumerate(value_headers):
            cell_idx = label_col_idx + 1 + ci
            if cell_idx < len(row):
                val = row[cell_idx].strip()
                if val:
                    col_values[col_name] = val

        # Skip rows with no numeric data at all
        has_numeric = any(_parse_number(v) is not None for v in col_values.values())
        if not has_numeric and col_values:
            continue

        # Detect subtotal
        is_subtotal = detect_subtotal_row(raw_label)

        # Capture reported totals
        label_lower = raw_label.lower()
        if 'total revenue' in label_lower or 'total revenues' in label_lower:
            reported_total_revenues = col_values.copy()
        elif re.search(r'total\s+(?:general\s+property\s+)?tax', label_lower):
            reported_total_taxes = col_values.copy()

        # Map to canonical code
        parent_section = detect_parent_section(rows, row_idx)
        code, tier = map_to_canonical_code(raw_label, parent_section)

        # Validate code
        if code not in VALID_CANONICAL_CODES:
            confidence_notes.append(f"Unmapped label: {raw_label}")
            continue

        line_items.append(RevenueLineItem(
            raw_label=raw_label,
            canonical_code=CanonicalRevenueCode(code),
            columns=col_values,
            is_subtotal_row=is_subtotal,
            mapping_tier=tier,
        ))

    if not line_items:
        return None

    # Detect fiscal year from context if not already set
    if not fiscal_year:
        fiscal_year = extract_fiscal_year(full_text)

    return ExtractedRevenueTable(
        municipality=municipality,
        pdf_path=str(pdf_path),
        page_numbers=[table_info["page"]] if table_info["page"] else [],
        statement_type=statement_type,
        unit_multiplier=unit_mult,
        fiscal_year=fiscal_year,
        column_headers=value_headers,
        line_items=line_items,
        extraction_model="marker-pdf",
        extraction_timestamp=datetime.now(timezone.utc).isoformat(),
        raw_text_preview=table_info["context_before"][:200],
        confidence_notes=confidence_notes,
        reported_total_taxes=reported_total_taxes,
        reported_total_revenues=reported_total_revenues,
    )


# =========================================================================
# Section 8: Validation
# =========================================================================

def validate_extracted_table(
    table: ExtractedRevenueTable, tolerance: int = 2,
) -> tuple[bool, list[str]]:
    """Validate an extracted table. Returns (is_valid, errors)."""
    errors: list[str] = []
    is_valid = True

    if not table.municipality.strip():
        errors.append("REQUIRED: municipality is empty")
        is_valid = False

    if not table.fiscal_year.strip():
        errors.append("REQUIRED: fiscal_year is empty")
        is_valid = False
    else:
        try:
            fy_int = int(table.fiscal_year)
            if fy_int < 1990 or fy_int > 2030:
                errors.append(
                    f"REQUIRED: fiscal_year {fy_int} not in range 1990-2030")
                is_valid = False
        except ValueError:
            errors.append(
                f"REQUIRED: fiscal_year '{table.fiscal_year}' is not an integer")
            is_valid = False

    if len(table.line_items) == 0:
        errors.append("REQUIRED: no line_items extracted")
        is_valid = False

    # Check duplicate canonical_codes among leaf rows
    leaf_codes: list[str] = []
    for item in table.line_items:
        if not item.is_subtotal_row:
            leaf_codes.append(item.canonical_code.value)
    seen: set[str] = set()
    for code in leaf_codes:
        if code in seen:
            errors.append(
                f"WARNING: duplicate canonical_code '{code}' among leaf rows")
            break
        seen.add(code)

    if table.unit_multiplier not in (1, 1000, 1_000_000):
        errors.append(
            f"WARNING: unit_multiplier {table.unit_multiplier} "
            f"not in {{1, 1000, 1000000}}")

    # Subtotal consistency check
    _check_subtotal_consistency(table, errors, "TAXES.")

    # Total revenue consistency
    _check_total_revenue_consistency(table, errors)

    return is_valid, errors


def _check_subtotal_consistency(
    table: ExtractedRevenueTable, errors: list[str], prefix: str,
) -> None:
    """Check leaf rows under prefix sum ≈ subtotal."""
    if not table.column_headers:
        return
    col = table.column_headers[0]

    leaf_sum = Decimal("0")
    leaf_count = 0
    subtotal_val = None

    for item in table.line_items:
        val = _parse_number(item.columns.get(col, ''))
        if val is None:
            continue
        if item.canonical_code.value.startswith(prefix):
            if item.is_subtotal_row:
                subtotal_val = val
            else:
                leaf_sum += val
                leaf_count += 1

    if subtotal_val is not None and leaf_count > 0 and subtotal_val != 0:
        ratio = abs(leaf_sum - subtotal_val) / abs(subtotal_val)
        if ratio > Decimal("0.01"):
            errors.append(
                f"WARNING: {prefix}* leaf sum ({leaf_sum}) differs from "
                f"subtotal ({subtotal_val}) by {ratio:.1%}")


def _check_total_revenue_consistency(
    table: ExtractedRevenueTable, errors: list[str],
) -> None:
    """Check all subtotals sum ≈ total revenue row."""
    if not table.column_headers:
        return
    col = table.column_headers[0]

    subtotal_sum = Decimal("0")
    total_rev_val = None

    for item in table.line_items:
        val = _parse_number(item.columns.get(col, ''))
        if val is None:
            continue
        label_lower = item.raw_label.lower()
        if 'total revenue' in label_lower or 'total revenues' in label_lower:
            total_rev_val = val
        elif item.is_subtotal_row:
            subtotal_sum += val

    if (total_rev_val is not None and subtotal_sum != 0
            and total_rev_val != 0):
        ratio = abs(subtotal_sum - total_rev_val) / abs(total_rev_val)
        if ratio > Decimal("0.01"):
            errors.append(
                f"WARNING: category subtotals sum ({subtotal_sum}) differs "
                f"from total revenue ({total_rev_val}) by {ratio:.1%}")


# =========================================================================
# Section 9: Optional LLM Mapping (Tier 3)
# =========================================================================

def refine_fallback_labels_with_llm(
    table: ExtractedRevenueTable,
    ollama_url: str,
    ollama_model: str,
    verbose: bool = False,
) -> ExtractedRevenueTable:
    """Send rows with mapping_tier='fallback' to Ollama for refined mapping.

    Lightweight text-only batch call per table.
    """
    fallback_items = [
        (i, item) for i, item in enumerate(table.line_items)
        if item.mapping_tier == "fallback" and not item.is_subtotal_row
    ]

    if not fallback_items:
        return table

    valid_codes_str = "\n".join(sorted(VALID_CANONICAL_CODES))
    labels = "\n".join(
        f"  {i}: \"{item.raw_label}\""
        for i, item in fallback_items
    )

    prompt = (
        f"Map these ACFR revenue row labels to canonical codes.\n\n"
        f"Valid codes:\n{valid_codes_str}\n\n"
        f"Labels:\n{labels}\n\n"
        f"Return JSON object mapping index to code, e.g.: "
        f'{{\"0\": \"TAXES.OTHER\", \"3\": \"NON_TAX.MISCELLANEOUS\"}}\n'
        f"Return ONLY the JSON."
    )

    try:
        payload = {
            "model": ollama_model,
            "stream": False,
            "messages": [
                {"role": "user", "content": prompt},
            ],
            "options": {"num_predict": 2048, "temperature": 0.1},
        }
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            f"{ollama_url}/api/chat",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        resp = urllib.request.urlopen(req, timeout=120)
        body = json.loads(resp.read().decode('utf-8'))
        raw_text = body.get("message", {}).get("content", "")

        # Parse JSON from response
        text = raw_text.strip()
        if text.startswith("```"):
            lines = text.split('\n')
            lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            text = '\n'.join(lines)

        mapping = json.loads(text)

        # Apply refined mappings
        for idx_str, code in mapping.items():
            idx = int(idx_str)
            if code in VALID_CANONICAL_CODES:
                # Find the corresponding item
                for orig_idx, item in fallback_items:
                    if orig_idx == idx:
                        item.canonical_code = CanonicalRevenueCode(code)
                        item.mapping_tier = "llm"
                        break

        if verbose:
            print(f"    [llm] Refined {len(mapping)} fallback labels")

    except Exception as e:
        if verbose:
            print(f"    [llm] Refinement failed: {e}")
        table.confidence_notes.append(f"LLM refinement failed: {e}")

    return table


# =========================================================================
# Section 10: CLI
# =========================================================================

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description='ACFR Revenue Extraction — marker-pdf pipeline. '
                    'Converts ACFR PDFs to markdown, parses tables, '
                    'maps to canonical revenue codes.')
    p.add_argument(
        '--municipality', default=None,
        help='Comma-separated municipality filter (default: all)')
    p.add_argument(
        '--input-dir', default=str(ROOT / 'municipality-cache'),
        help='municipality-cache directory')
    p.add_argument(
        '--output-dir', default=str(ROOT / 'data' / 'acfr'),
        help='Output base directory')
    p.add_argument(
        '--cache-dir', default=str(ROOT / 'data' / 'acfr' / 'marker_cache'),
        help='Markdown cache directory')
    p.add_argument(
        '--triage-only', action='store_true',
        help='Discover + convert + classify tables, no extraction')
    p.add_argument(
        '--convert-only', action='store_true',
        help='Only run marker conversion, populate cache')
    p.add_argument(
        '--no-cache', action='store_true',
        help='Force re-conversion (ignore cache)')
    p.add_argument(
        '--llm-mapping', action='store_true',
        help='Use Ollama to refine ambiguous (fallback) label mappings')
    p.add_argument(
        '--ollama-url', default='http://localhost:11434',
        help='Ollama API URL for --llm-mapping')
    p.add_argument(
        '--ollama-model', default='qwen2.5:32b',
        help='Ollama model for --llm-mapping')
    p.add_argument(
        '--max-pdfs', type=int, default=0,
        help='Limit PDFs processed (0=all)')
    p.add_argument(
        '--verbose', '-v', action='store_true',
        help='Detailed progress output')
    return p.parse_args()


# =========================================================================
# Section 11: Main
# =========================================================================

def main():
    args = parse_args()
    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)
    cache_dir = Path(args.cache_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    muni_filter: set[str] | None = None
    if args.municipality:
        muni_filter = set(
            m.strip().lower() for m in args.municipality.split(','))

    # Phase 1: Discover PDFs
    print(f"Discovering ACFR PDFs from {input_dir} ...")
    muni_pdfs = discover_acfr_pdfs(input_dir, muni_filter)
    total_pdfs = sum(len(v) for v in muni_pdfs.values())
    print(f"Found {total_pdfs} ACFR PDFs across {len(muni_pdfs)} municipalities")

    if not muni_pdfs:
        print("No ACFR PDFs found.")
        sys.exit(0)

    # Apply max-pdfs limit
    if args.max_pdfs > 0:
        limited: dict[str, list[Path]] = {}
        count = 0
        for muni in sorted(muni_pdfs):
            for pdf in muni_pdfs[muni]:
                if count >= args.max_pdfs:
                    break
                limited.setdefault(muni, []).append(pdf)
                count += 1
            if count >= args.max_pdfs:
                break
        muni_pdfs = limited
        total_pdfs = count
        print(f"Limited to {total_pdfs} PDFs")

    # Phase 2: Load marker models
    config_dict, artifact_dict = load_marker_models()

    # Phase 3: Process each municipality
    total_tables_found = 0
    total_tables_classified = 0
    total_tables_extracted = 0
    total_tables_validated = 0
    total_fallback_labels = 0

    all_results: dict[str, list[ExtractedRevenueTable]] = {}

    for muni in sorted(muni_pdfs):
        pdfs = muni_pdfs[muni]
        display = muni.replace('-', ' ').title()
        print(f"\n{'='*60}")
        print(f"{display}: {len(pdfs)} ACFR PDFs")
        print(f"{'='*60}")

        muni_tables: list[ExtractedRevenueTable] = []

        for pdf_path in pdfs:
            print(f"\n  {pdf_path.name}")

            # Convert PDF to markdown
            try:
                markdown_text = convert_pdf_to_markdown(
                    pdf_path, config_dict, artifact_dict,
                    cache_dir, muni,
                    no_cache=args.no_cache, verbose=args.verbose,
                )
            except Exception as e:
                print(f"    ERROR converting: {e}")
                continue

            if args.convert_only:
                continue

            # Parse markdown tables
            raw_tables = parse_markdown_tables(markdown_text)
            total_tables_found += len(raw_tables)

            if args.verbose:
                print(f"    Found {len(raw_tables)} markdown tables")

            # Detect fiscal year from full document
            doc_fiscal_year = extract_fiscal_year(markdown_text[:5000])

            # Classify and extract each table
            for t_idx, table_info in enumerate(raw_tables):
                is_revenue, reason, stmt_type = classify_revenue_table(
                    table_info)

                if not is_revenue:
                    continue

                total_tables_classified += 1

                if args.triage_only:
                    if args.verbose:
                        print(f"    Table #{t_idx} p.{table_info['page']}: "
                              f"{reason} [{stmt_type}]")
                    continue

                # Parse table rows
                headers, rows = markdown_table_to_rows(
                    table_info["raw_lines"])

                if not headers or not rows:
                    continue

                # Build extracted table
                table = build_extracted_table(
                    municipality=muni,
                    pdf_path=pdf_path,
                    table_info=table_info,
                    headers=headers,
                    rows=rows,
                    statement_type=stmt_type or StatementType.GOV_FUNDS_OPERATING,
                    fiscal_year=doc_fiscal_year,
                    alias_index=t_idx,
                )

                if table is None:
                    continue

                total_tables_extracted += 1

                # Optional LLM refinement
                if args.llm_mapping:
                    table = refine_fallback_labels_with_llm(
                        table, args.ollama_url, args.ollama_model,
                        verbose=args.verbose,
                    )

                # Count fallback labels
                for item in table.line_items:
                    if item.mapping_tier == "fallback":
                        total_fallback_labels += 1

                # Validate
                is_valid, val_errors = validate_extracted_table(table)

                if is_valid:
                    total_tables_validated += 1
                    warnings = [e for e in val_errors if e.startswith("WARNING:")]
                    table.confidence_notes.extend(warnings)
                    muni_tables.append(table)

                    if args.verbose:
                        n_leaf = sum(
                            1 for i in table.line_items
                            if not i.is_subtotal_row)
                        tiers = {}
                        for i in table.line_items:
                            tiers[i.mapping_tier] = \
                                tiers.get(i.mapping_tier, 0) + 1
                        tier_str = ", ".join(
                            f"{k}={v}" for k, v in sorted(tiers.items()))
                        print(
                            f"    Table #{t_idx} p.{table_info['page']}: "
                            f"PASS {len(table.line_items)} items "
                            f"({n_leaf} leaf) "
                            f"FY{table.fiscal_year} [{tier_str}]")
                        for w in warnings:
                            print(f"      {w}")
                else:
                    if args.verbose:
                        required_errs = [
                            e for e in val_errors
                            if e.startswith("REQUIRED:")]
                        print(
                            f"    Table #{t_idx} p.{table_info['page']}: "
                            f"FAIL — {', '.join(required_errs)}")

        if muni_tables:
            all_results[muni] = muni_tables

    # Phase 4: Save results
    if args.convert_only:
        print(f"\n[convert-only] Conversion complete for {total_pdfs} PDFs.")
        sys.exit(0)

    if args.triage_only:
        print(f"\n[triage-only] {total_tables_found} tables found, "
              f"{total_tables_classified} classified as revenue.")
        sys.exit(0)

    for muni, tables in sorted(all_results.items()):
        out_path = (output_dir / 'extracted_revenues_marker'
                    / f'{muni}.json')
        out_path.parent.mkdir(parents=True, exist_ok=True)
        data = [t.model_dump(mode='json') for t in tables]
        with open(out_path, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"\nSaved {len(tables)} tables: {out_path}")

    # Phase 5: Summary
    print(f"\n{'='*60}")
    print("EXTRACTION SUMMARY")
    print(f"{'='*60}")
    print(f"PDFs processed:         {total_pdfs}")
    print(f"Tables found (raw):     {total_tables_found}")
    print(f"Tables classified:      {total_tables_classified}")
    print(f"Tables extracted:       {total_tables_extracted}")
    print(f"Tables validated:       {total_tables_validated}")
    if total_tables_extracted > 0:
        pct = total_tables_validated / total_tables_extracted * 100
        print(f"Validation pass rate:   {pct:.0f}%")
    print(f"Fallback-tier labels:   {total_fallback_labels}")

    # Mapping tier breakdown
    if all_results:
        tier_totals: dict[str, int] = {}
        code_totals: dict[str, int] = {}
        for tables in all_results.values():
            for table in tables:
                for item in table.line_items:
                    tier_totals[item.mapping_tier] = \
                        tier_totals.get(item.mapping_tier, 0) + 1
                    if not item.is_subtotal_row:
                        code_totals[item.canonical_code.value] = \
                            code_totals.get(item.canonical_code.value, 0) + 1

        print(f"\nMapping tier distribution:")
        for tier, count in sorted(tier_totals.items(), key=lambda x: -x[1]):
            print(f"  {tier:<12} {count:>5}")

        print(f"\nTop canonical codes (leaf rows):")
        for code, count in sorted(
                code_totals.items(), key=lambda x: -x[1])[:15]:
            print(f"  {count:>4}x  {code}")

    print("\nDone.")


if __name__ == '__main__':
    main()
