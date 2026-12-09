#!/usr/bin/env python3.14
"""
Diagnostic: Extract & Classify Table Titles from Municipal PDFs

Scans every page of every PDF in municipality-cache, extracts the table/statement
title, classifies it into one of ~21 table types, and produces an HTML report
grouped by type. For pages classified as revenue_summary or expenditure_summary,
extracts actual dollar values using ontology-based alias matching and produces
pivot tables with consensus validation.

Usage:
    python3.14 diagnose-table-titles.py
    python3.14 diagnose-table-titles.py --municipality amelia -v
    python3.14 diagnose-table-titles.py --municipality loudoun
"""

import argparse
import json
import math
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parent.parent.parent

import pymupdf

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class PageInfo:
    municipality: str
    pdf_path: str
    pdf_name: str
    page_num: int          # 0-indexed
    title: str
    table_type: str        # e.g. "cash_flows", "unclassified"
    exhibit_number: str    # e.g. "Exhibit 5", "Schedule A-1"
    fiscal_year: str
    continuation: str      # e.g. "(Continued)", "Page 2 of 4", ""
    fund_type: str         # e.g. "General Fund", ""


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
# Classification taxonomy
# ---------------------------------------------------------------------------

MAJOR_CATEGORIES = {
    'financial_statements': {
        'label': 'Financial Statements (GAAP)',
        'color': '#0d47a1',
        'bg': '#e3f2fd',
    },
    'budgetary': {
        'label': 'Budgetary & Supplementary',
        'color': '#1b5e20',
        'bg': '#e8f5e9',
    },
    'statistical': {
        'label': 'Statistical Section',
        'color': '#e65100',
        'bg': '#fff3e0',
    },
    'other': {
        'label': 'Other',
        'color': '#4a148c',
        'bg': '#f3e5f5',
    },
}

# (type_id, label, major_category, [regex_patterns])
# Order matters: most specific first. First match wins.
TABLE_TYPE_PATTERNS = [
    # --- Financial Statements (GAAP) ---
    ('cash_flows', 'Statement of Cash Flows', 'financial_statements', [
        r'statement\s+of\s+cash\s+flows',
        r'cash\s+flows\s+from\s+operating',
    ]),
    ('fiduciary_net_position', 'Fiduciary Net Position', 'financial_statements', [
        r'fiduciary\s+net\s+position',
        r'changes\s+in\s+fiduciary',
        r'statement\s+of\s+fiduciary',
    ]),
    ('proprietary_income', 'Revenues, Expenses & Changes (Proprietary)', 'financial_statements', [
        r'statement\s+of\s+revenues?,?\s+expenses?',
        r'revenues?,?\s+expenses?,?\s+and\s+changes\s+in\s+(?:fund\s+)?net\s+(?:position|assets)',
        r'statement\s+of\s+revenue,?\s+expenses?\s+and\s+change',
    ]),
    ('governmental_rev_exp', 'Revenues, Expenditures & Changes (Governmental)', 'financial_statements', [
        r'statement\s+of\s+revenues?,?\s+expenditures',
        r'revenues?,?\s+expenditures?,?\s+and\s+changes\s+in\s+fund\s+balance',
    ]),
    ('statement_of_activities', 'Statement of Activities', 'financial_statements', [
        r'statement\s+of\s+activities',
    ]),
    ('net_position', 'Net Position / Balance Sheet', 'financial_statements', [
        r'statement\s+of\s+net\s+(?:position|assets)',
        r'balance\s+sheet',
        r'statement\s+of\s+(?:financial\s+)?(?:condition|position)',
    ]),
    ('pension_opeb', 'Pension & OPEB Schedules', 'financial_statements', [
        r'schedule\s+of.*net\s+pension',
        r'opeb\s+contributions',
        r'schedule\s+of.*pension\s+contributions',
        r'schedule\s+of\s+changes.*net\s+pension',
        r'schedule\s+of.*opeb',
        r'schedule\s+of\s+the.*proportionate\s+share',
        r'pension\s+(?:and|&)\s+opeb\s+plans?',
        r'pension\s+trust\s+fund',
        r'required\s+supplementary\s+information.*pension',
        r'required\s+supplementary\s+information.*opeb',
    ]),
    ('mda', "Management's Discussion & Analysis", 'financial_statements', [
        r'management.s\s+discussion\s+(?:and|&)\s+analysis',
        r'\bmd\s*&\s*a\b',
    ]),
    ('rsi', 'Required Supplementary Information', 'financial_statements', [
        r'required\s+supplementary\s+information',
    ]),
    ('combining_statements', 'Combining Financial Statements', 'financial_statements', [
        r'combining\s+(?:statement|schedule)\s+of\s+(?:net\s+position|activities|fiduciary)',
        r'combining\s+balance\s+sheet',
        r'nonmajor\s+(?:governmental|enterprise|special)',
    ]),
    ('reconciliation', 'Reconciliation Schedules', 'financial_statements', [
        r'reconciliation\s+of\s+(?:the\s+)?(?:statement|balance|governmental)',
        r'reconciliation\s+of.*fund.*to.*government',
        r'amounts\s+reported\s+for\s+governmental\s+activities',
    ]),

    # --- Budgetary & Supplementary ---
    ('budgetary_comparison', 'Budgetary Comparison', 'budgetary', [
        r'budgetary\s+comparison',
        r'budget\s+and\s+actual',
        r'budget\s+vs\.?\s+actual',
        r'budget\s+to\s+actual',
    ]),
    ('schedule_rev_exp', 'Schedule of Revenues & Expenditures', 'budgetary', [
        r'schedule\s+of\s+revenues',
        r'combining\s+(?:schedule|statement)\s+of\s+revenues',
    ]),
    ('revenue_summary', 'Revenue Summary', 'budgetary', [
        r'revenue\s+summary',
        r'revenue\s+by\s+source',
        r'revenue\s+detail',
        r'sources\s+of\s+revenue',
        r'multi.year\s+financial\s+forecast',
        r'financial\s+forecast',
    ]),
    ('expenditure_summary', 'Expenditure Summary', 'budgetary', [
        r'expenditure\s+summary',
        r'expenditures\s+by\s+department',
        r'expenditure\s+detail',
    ]),
    # department_detail handled separately after regex cascade

    # --- Statistical Section ---
    ('tax_revenue_by_source', 'Tax Revenue by Source', 'statistical', [
        r'tax\s+revenues?\s+by\s+source',
        r'principal\s+revenue\s+sources',
    ]),
    ('assessed_value_tax_rate', 'Assessed Value / Tax Rate', 'statistical', [
        r'assessed\s+value',
        r'tax\s+rate',
        r'rate\s+per\s+\$\s*100',
        r'tax\s+levy',
        r'property\s+tax\s+levies?\s+and\s+collections',
    ]),
    ('debt_tables', 'Debt Tables', 'statistical', [
        r'outstanding\s+debt',
        r'legal\s+debt\s+margin',
        r'principal\s+and\s+interest\s+schedule',
        r'ratios?\s+of\s+(?:outstanding|net)\s+(?:general\s+)?(?:bonded\s+)?debt',
        r'computation\s+of\s+legal\s+debt',
        r'direct\s+and\s+overlapping',
    ]),
    ('demographic_economic', 'Demographic / Economic', 'statistical', [
        r'principal\s+taxpayers',
        r'principal\s+employers',
        r'demographic\s+(?:and\s+economic\s+)?statistics',
        r'demographic\s+data',
        r'population\s+statistics',
        r'(?:full.time|full\s+time)\s+(?:equivalent\s+)?(?:county|city|town|government)\s+employees',
        r'employees\s+by\s+function',
        r'miscellaneous\s+statistics',
        r'operating\s+indicators',
        r'capital\s+asset\s+statistics',
    ]),

    # --- Other ---
    ('notes', 'Notes to Financial Statements', 'other', [
        r'notes?\s+to\s+(?:the\s+)?(?:basic\s+)?financial\s+statements',
        r'note\s+\d+',
        r'notes?\s+to\s+financial\s+statements',
    ]),
    ('audit_compliance', 'Audit / Compliance', 'other', [
        r'schedule\s+of\s+findings',
        r'independent\s+auditor',
        r'single\s+audit',
        r'schedule\s+of\s+expenditures\s+of\s+federal\s+awards',
        r'corrective\s+action\s+plan',
        r'auditor.?s?\s+report',
        r'report\s+on\s+(?:the\s+)?audit',
        r'report\s+on\s+internal\s+control',
        r'report\s+on\s+compliance',
    ]),
    ('capital_improvement', 'Capital Improvement', 'other', [
        r'capital\s+improvement\s+program',
        r'capital\s+improvement\s+plan',
        r'capital\s+project\s+detail',
        r'capital\s+projects?\s+fund\s+summary',
    ]),
    ('meeting_minutes', 'Meeting Minutes', 'other', [
        r'(?:draft\s+)?minutes?\s+(?:of\s+(?:the\s+)?)?(?:regular|special|work|board|council|joint)',
        r'(?:regular|special|work\s+session|board|council|joint)\s+meeting\s+minutes',
        r'\bminutes?\s*[-—]\s*draft\b',
        r'\bdraft\s+minutes\b',
        r'(?:signed|approved)\s+minutes',
        r'meeting\s+minutes',
    ]),
    ('agenda', 'Meeting Agenda', 'other', [
        r'\b(?:meeting|session|board|council)\s+agenda\b',
        r'\bagenda\s+[-—]\s+(?:regular|special|work)',
        r'\bagenda\b.*\b(?:regular|special|work)\s+(?:meeting|session)',
    ]),
    ('ordinance', 'Ordinances & Resolutions', 'other', [
        r'\bordinance\s+(?:no\.?|number|#)\s*\d',
        r'\bresolution\s+(?:no\.?|number|#)\s*\d',
        r'\bpublic\s+hearing\b',
        r'\bproclamation\b',
    ]),
    ('public_notice', 'Public Notice', 'other', [
        r'\bpublic\s+notice\b',
        r'\bhearing\s+notice\b',
        r'\bnotice\s+of\s+(?:public\s+)?hearing',
        r'\bnotice\s+is\s+hereby\s+given',
    ]),
    ('legislative_policy', 'Legislative / Policy', 'other', [
        r'\blegislative\s+(?:agenda|program|priorities|update)',
        r'\blegislation\b.*\bcongress\b',
        r'\bcongress\b.*\blegislation\b',
        r'\bgeneral\s+assembly\b.*\blegislat',
        r'\blegislat.*\bgeneral\s+assembly\b',
        r'strategies\s+and\s+principles\s+for\s+the\s+\d+',
        r'\bsupported\s+legislation\b',
    ]),
    ('plan_report', 'Plans & Reports', 'other', [
        r'\bcomprehensive\s+plan\b',
        r'\bstrategic\s+plan\b',
        r'\bmaster\s+plan\b',
        r'\brisk\s+assessment\b',
        r'\bstandards\s+of\s+cover\b',
        r'\bimpact\s+report\b',
        r'\bneeds\s+assessment\b',
        r'\bphysical\s+assessment\b',
        r'\bfeasibility\s+study\b',
    ]),
    ('cover_toc_transmittal', 'Cover / TOC / Transmittal', 'other', [
        r'table\s+of\s+contents',
        r'letter\s+of\s+transmittal',
        r'comprehensive.*financial\s+report',
        r'annual\s+(?:comprehensive\s+)?financial\s+report',
        r'organizational\s+chart',
        r'directory\s+of\s+(?:principal\s+)?officials',
        r'certificate\s+of\s+achievement',
        r'government\s+finance\s+officers\s+association',
    ]),
    ('section_divider', 'Section Divider', 'other', [
        r'^introductory\s+section$',
        r'^financial\s+section$',
        r'^statistical\s+section',
        r'^basic\s+financial\s+statements?$',
        r'^basic\s*$',
        r'^supplementary\s+information',
        r'page\s+(?:left\s+)?(?:intentionally\s+)?blank',
        r'this\s+page\s+(?:is\s+)?intentionally',
        r'this\s+page\s+left\s+blank',
    ]),
]

# Build the type → category mapping and type → label mapping
TYPE_TO_CATEGORY = {}
TYPE_TO_LABEL = {}
for type_id, label, category, _ in TABLE_TYPE_PATTERNS:
    TYPE_TO_CATEGORY[type_id] = category
    TYPE_TO_LABEL[type_id] = label
TYPE_TO_CATEGORY['department_detail'] = 'budgetary'
TYPE_TO_LABEL['department_detail'] = 'Department Budget Detail'
TYPE_TO_CATEGORY['blank_page'] = 'other'
TYPE_TO_LABEL['blank_page'] = 'Blank / Placeholder'
TYPE_TO_CATEGORY['unclassified'] = 'other'
TYPE_TO_LABEL['unclassified'] = 'Unclassified'

# Compile patterns once
COMPILED_PATTERNS = []
for type_id, label, category, patterns in TABLE_TYPE_PATTERNS:
    compiled = [re.compile(p, re.IGNORECASE) for p in patterns]
    COMPILED_PATTERNS.append((type_id, compiled))


# ---------------------------------------------------------------------------
# Regexes
# ---------------------------------------------------------------------------

FY_RE = re.compile(
    r'(?:for\s+the\s+)?(?:fiscal\s+)?year\s+ended\s+\w+\s+\d+,?\s+(\d{4})|'
    r'fiscal\s+year\s+(\d{4})\s*[-\u2013]\s*(\d{4})|'
    r'FY\s*[-/]?\s*(\d{4})',
    re.IGNORECASE)

FINANCIAL_RE = re.compile(r'\$\s*[\d,]+|\d{1,3}(?:,\d{3}){2,}')

EXHIBIT_RE = re.compile(
    r'(?:exhibit|schedule|table)\s+([A-Za-z][\-\d]*|\d+[\-A-Za-z]*)',
    re.IGNORECASE)

CONTINUATION_RE = re.compile(
    r'\(continued\)|page\s+\d+\s+of\s+\d+',
    re.IGNORECASE)

PAGE_NUMBER_RE = re.compile(r'^\s*\d+\s*$|^\s*-\s*\d+\s*-\s*$')

BARE_YEAR_RE = re.compile(r'^\d{4}$')

NUMBER_RE = re.compile(r'\d{1,3}(?:,\d{3})+')

PAREN_NUMBER_RE = re.compile(r'\([\d,.\s$]+\)')

SCALE_THOUSANDS_RE = re.compile(r'\(in\s+thousands\)', re.IGNORECASE)
SCALE_MILLIONS_RE = re.compile(r'\(in\s+millions\)', re.IGNORECASE)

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

TAX_KEYWORDS = [
    r'real\s+estate', r'personal\s+property', r'sales\s+(?:and\s+use\s+)?tax',
    r'business.*license', r'meals?\s+tax', r'transient.*tax',
    r'motor\s+vehicle', r'permits?\s*,?\s*fees?', r'fines?\s+and\s+forfeit',
    r'intergovernmental', r'charges?\s+for\s+services?',
]

# ---------------------------------------------------------------------------
# Extraction display order & categories
# ---------------------------------------------------------------------------

EXTRACT_TABLE_TYPES = {'revenue_summary', 'expenditure_summary'}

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


def build_department_aliases(ontology):
    """Build set of lowercased department aliases for department_detail matching."""
    aliases = set()
    for canonical, alias_list in ontology.get("departments", {}).items():
        aliases.add(canonical.strip().lower())
        for alias in alias_list:
            a = alias.strip().lower()
            if len(a) >= 4:
                aliases.add(a)
    return aliases


def build_fund_type_aliases(ontology):
    """Build list of (lowercase_alias, canonical_name) sorted longest-first."""
    pairs = []
    for canonical, alias_list in ontology.get("fund_types", {}).items():
        pairs.append((canonical.strip().lower(), canonical))
        for alias in alias_list:
            a = alias.strip().lower()
            if len(a) >= 4:
                pairs.append((a, canonical))
    # Sort longest-first for greedy matching
    pairs.sort(key=lambda x: -len(x[0]))
    return pairs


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
# PDF discovery (adapted from extract-revenue-tables.py)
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
# Title extraction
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


def extract_page_title(text, municipality_name=''):
    """Extract a descriptive title from the first 1500 chars of a page.

    1. Split into lines, strip whitespace
    2. Skip empty lines, bare page numbers, municipality name lines
    3. Stop at data rows (lines with 2+ comma-formatted numbers or dollar amounts)
    4. Collect up to 5 non-data lines → join as title
    5. Also extract exhibit/schedule number, fiscal year, continuation status
    """
    top_text = text[:1500]
    lines = top_text.split('\n')

    muni_words = set()
    if municipality_name:
        # Build set of words from municipality name variants
        display = municipality_name.replace('-', ' ').title()
        for variant in [municipality_name, display, display.upper(),
                        municipality_name.upper(), municipality_name.lower()]:
            for w in variant.split():
                if len(w) >= 3:
                    muni_words.add(w.lower())
        # Also add "virginia" and common prefixes to skip municipality header lines
        muni_words.add('virginia')
        muni_words.add('county')
        muni_words.add('city')
        muni_words.add('town')

    title_parts = []
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        # Skip bare page numbers
        if PAGE_NUMBER_RE.match(ln):
            continue
        # Skip bare years
        if BARE_YEAR_RE.match(ln):
            continue
        # Skip municipality name lines (strip punctuation for word matching)
        if muni_words:
            # Clean punctuation from words for matching
            ln_clean = re.sub(r'[,.\-;:\'"]', ' ', ln)
            ln_words = set(w.lower() for w in ln_clean.split() if len(w) >= 3)
            if ln_words and ln_words.issubset(muni_words):
                continue
        # Stop at data rows (2+ financial numbers)
        if len(FINANCIAL_RE.findall(ln)) >= 2:
            break
        if ln.startswith('$'):
            break
        title_parts.append(ln)
        if len(title_parts) >= 5:
            break

    title = ' — '.join(title_parts) if title_parts else '(empty page)'
    if len(title) > 200:
        title = title[:197] + '...'

    # Extract exhibit/schedule number
    exhibit = ''
    em = EXHIBIT_RE.search(top_text)
    if em:
        exhibit = em.group(0).strip()

    # Extract fiscal year
    fy = extract_fiscal_year(top_text)

    # Extract continuation status
    continuation = ''
    cm = CONTINUATION_RE.search(top_text[:600])
    if cm:
        continuation = cm.group(0).strip()

    return title, exhibit, fy, continuation


# ---------------------------------------------------------------------------
# Fund type extraction
# ---------------------------------------------------------------------------

def extract_fund_type(text, fund_aliases):
    """Match against ontology fund_types aliases in the first 1500 chars."""
    top_lower = text[:1500].lower()
    for alias, canonical in fund_aliases:
        if alias in top_lower:
            return canonical
    return ''


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

def classify_page(title, raw_text, department_aliases):
    """Classify a page into a table type using title + raw text fallback.

    Cascade:
      1. Blank page detection (very short text)
      2. Regex patterns against extracted title (most precise)
      3. Department alias check against title
      4. Regex patterns against raw page text first 1500 chars (broader)
      5. Department alias check against raw text
      6. Unclassified
    """
    # Phase 0: Blank page detection
    stripped = raw_text.strip()
    if len(stripped) < 50:
        return 'blank_page'
    if title == '(empty page)':
        return 'blank_page'

    title_lower = title.lower()

    # Phase 1: Regex patterns against title
    for type_id, compiled_list in COMPILED_PATTERNS:
        for regex in compiled_list:
            if regex.search(title_lower):
                return type_id

    # Phase 2: Department alias check on title
    for alias in department_aliases:
        if alias in title_lower:
            return 'department_detail'

    # Phase 3: Regex patterns against raw text (first 1500 chars)
    raw_lower = raw_text[:1500].lower()
    for type_id, compiled_list in COMPILED_PATTERNS:
        for regex in compiled_list:
            if regex.search(raw_lower):
                return type_id

    # Phase 4: Department alias check on raw text
    for alias in department_aliases:
        if alias in raw_lower:
            return 'department_detail'

    return 'unclassified'


# ---------------------------------------------------------------------------
# Value extraction (ported from extract-revenue-tables.py)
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


def detect_scale_factor(text):
    """Detect scale factor from page text: (in thousands) or (in millions)."""
    if SCALE_MILLIONS_RE.search(text):
        return 1_000_000
    if SCALE_THOUSANDS_RE.search(text):
        return 1_000
    return 1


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
        # Allow values in peak bucket and one above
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


# ---------------------------------------------------------------------------
# Main scanning
# ---------------------------------------------------------------------------

def scan_all_pages(muni_pdfs, department_aliases, fund_aliases,
                   alias_keys=None, alias_map=None, verbose=False):
    """Scan every page of every PDF. Returns (list of PageInfo, list of Reading)."""
    all_pages = []
    all_readings = []
    total_pdfs = 0
    total_pages = 0
    do_extract = alias_keys is not None and alias_map is not None

    for muni in sorted(muni_pdfs):
        pdfs = muni_pdfs[muni]
        display_name = muni.replace('-', ' ').title()
        muni_type_counts = defaultdict(int)

        for pdf_path in pdfs:
            total_pdfs += 1
            basename = os.path.basename(pdf_path)

            try:
                doc = pymupdf.Document(pdf_path)
            except Exception as e:
                print(f"  WARNING: cannot open {basename}: {e}")
                continue

            n_pages = len(doc)
            pdf_type_counts = defaultdict(int)

            # Phase 1: classify every page, buffer texts for Phase 2
            page_texts = []        # text per page index
            page_infos = []        # PageInfo per page index
            extracted_pages = set()  # pages already extracted in Phase 1

            for i in range(n_pages):
                total_pages += 1
                try:
                    text = doc[i].get_text()
                except Exception:
                    text = ''

                page_texts.append(text)

                title, exhibit, fy, continuation = extract_page_title(text, muni)
                fund_type = extract_fund_type(text, fund_aliases)
                table_type = classify_page(title, text, department_aliases)

                page_info = PageInfo(
                    municipality=muni,
                    pdf_path=pdf_path,
                    pdf_name=basename,
                    page_num=i,
                    title=title,
                    table_type=table_type,
                    exhibit_number=exhibit,
                    fiscal_year=fy,
                    continuation=continuation,
                    fund_type=fund_type,
                )
                all_pages.append(page_info)
                page_infos.append(page_info)
                pdf_type_counts[table_type] += 1
                muni_type_counts[table_type] += 1

                # Extract values from revenue_summary / expenditure_summary pages
                if do_extract and table_type in EXTRACT_TABLE_TYPES and fy:
                    page_readings = extract_readings_from_page(
                        text, muni, os.path.abspath(pdf_path),
                        i, fy, title, alias_keys, alias_map)
                    all_readings.extend(page_readings)
                    extracted_pages.add(i)

            # Phase 2: content-based fallback extraction
            if do_extract:
                content_match_count = 0
                for i in range(n_pages):
                    if i in extracted_pages:
                        continue

                    text = page_texts[i]
                    top800 = text[:800]

                    # Exclusions
                    if BALANCE_SHEET_RE.search(top800):
                        continue
                    if SCHOOL_RE.search(top800):
                        continue

                    # Content gates
                    if not has_real_estate_tax(text):
                        continue
                    if not has_financial_data(text):
                        continue

                    # Revenue context: regex match OR 3+ distinct tax keywords
                    has_context = bool(REVENUE_CONTEXT_RE.search(text))
                    if not has_context:
                        text_lower = text.lower()
                        tax_count = sum(1 for pat in TAX_KEYWORDS
                                        if re.search(pat, text_lower))
                        has_context = tax_count >= 3

                    if not has_context:
                        continue

                    # Content match — extract from this page
                    pi = page_infos[i]
                    fy = pi.fiscal_year
                    if not fy:
                        continue

                    content_match_count += 1
                    if verbose:
                        print(f"    MATCH(content) p.{i + 1}: "
                              f"{pi.title[:80]}")

                    page_readings = extract_readings_from_page(
                        text, muni, os.path.abspath(pdf_path),
                        i, fy, pi.title, alias_keys, alias_map)
                    all_readings.extend(page_readings)
                    extracted_pages.add(i)

                    # Extend forward through continuation pages
                    for p in range(i + 1, min(n_pages, i + 15)):
                        if p in extracted_pages:
                            break
                        pt = page_texts[p]
                        if BALANCE_SHEET_RE.search(pt[:800]):
                            break
                        if has_financial_data(pt) or CONTINUATION_RE.search(pt[:500]):
                            pp = page_infos[p]
                            p_fy = pp.fiscal_year or fy
                            if verbose:
                                print(f"    MATCH(content+cont) p.{p + 1}: "
                                      f"{pp.title[:80]}")
                            cont_readings = extract_readings_from_page(
                                pt, muni, os.path.abspath(pdf_path),
                                p, p_fy, pp.title, alias_keys, alias_map)
                            all_readings.extend(cont_readings)
                            extracted_pages.add(p)
                        else:
                            break

                if verbose and content_match_count > 0:
                    print(f"    Content fallback: {content_match_count} anchor "
                          f"pages, {len(extracted_pages)} total extracted")

            doc.close()

            if verbose:
                top3 = sorted(pdf_type_counts.items(), key=lambda x: -x[1])[:3]
                top_str = ', '.join(f"{t}:{c}" for t, c in top3)
                print(f"  {basename}: {n_pages} pp → {top_str}")

        if verbose:
            classified = sum(c for t, c in muni_type_counts.items() if t != 'unclassified')
            unclass = muni_type_counts.get('unclassified', 0)
            total = classified + unclass
            print(f"  {display_name}: {total} pages, {classified} classified, "
                  f"{unclass} unclassified")

    print(f"\nScanned {total_pdfs} PDFs, {total_pages} total pages")
    return all_pages, all_readings


# ---------------------------------------------------------------------------
# HTML generation
# ---------------------------------------------------------------------------

def html_escape(s):
    """Minimal HTML escaping."""
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def _build_section_table(sorted_keys, pivot, columns, section_type):
    """Build one HTML table section (revenue or expenditure)."""
    html = '<div class="table-wrap">\n<table>\n<thead>\n<tr>\n'
    html += '  <th class="col-muni">Municipality</th>\n'
    html += '  <th class="col-fy">FY</th>\n'
    for col in columns:
        short = col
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


def generate_html_report(all_pages, output_path, muni_pdfs, all_readings=None):
    """Generate diagnostic HTML report with optional revenue/expenditure tables."""
    if all_readings is None:
        all_readings = []

    # Aggregate by type
    by_type = defaultdict(list)
    for p in all_pages:
        by_type[p.table_type].append(p)

    # Collect unique municipalities & PDFs
    all_munis = sorted(set(p.municipality for p in all_pages))
    all_pdf_count = sum(len(v) for v in muni_pdfs.values())
    total_pages = len(all_pages)

    # Type counts sorted by count desc
    type_counts = sorted(by_type.items(), key=lambda x: -len(x[1]))
    max_count = max(len(v) for v in by_type.values()) if by_type else 1

    # Category aggregates
    cat_counts = defaultdict(int)
    for type_id, pages in by_type.items():
        cat = TYPE_TO_CATEGORY.get(type_id, 'other')
        cat_counts[cat] += len(pages)

    # Ordered list of all type_ids that appear
    all_type_ids = []
    seen_types = set()
    # Group by major category, within each category order by count desc
    for cat_key in ['financial_statements', 'budgetary', 'statistical', 'other']:
        cat_types = [(tid, pages) for tid, pages in type_counts
                     if TYPE_TO_CATEGORY.get(tid, 'other') == cat_key]
        for tid, pages in cat_types:
            if tid not in seen_types:
                all_type_ids.append(tid)
                seen_types.add(tid)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Table Title Diagnostic — Virginia Municipal PDFs</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
         margin: 1.5rem; color: #1a1a2e; background: #fafbfc; font-size: 14px; }}
  h1 {{ color: #16213e; margin-bottom: 0.3rem; font-size: 1.4rem; }}
  h2 {{ color: #16213e; margin-top: 2rem; margin-bottom: 0.5rem; font-size: 1.1rem;
       border-bottom: 2px solid #16213e; padding-bottom: 0.3rem; }}
  h3 {{ margin-top: 1.2rem; margin-bottom: 0.4rem; font-size: 1rem; }}
  .subtitle {{ color: #666; margin-bottom: 1rem; font-size: 0.85rem; }}
  .summary {{ background: #f8f9fa; padding: 0.8rem 1.2rem; border-radius: 6px;
              margin-bottom: 1rem; font-size: 0.85rem; color: #444; line-height: 1.6; }}
  .bar-chart {{ margin: 1rem 0 1.5rem 0; }}
  .bar-row {{ display: flex; align-items: center; margin-bottom: 4px; font-size: 0.82rem; }}
  .bar-label {{ width: 260px; text-align: right; padding-right: 10px; white-space: nowrap;
                overflow: hidden; text-overflow: ellipsis; flex-shrink: 0; }}
  .bar-track {{ flex: 1; height: 20px; background: #eee; border-radius: 3px;
                overflow: hidden; position: relative; }}
  .bar-fill {{ height: 100%; border-radius: 3px; min-width: 2px; }}
  .bar-count {{ min-width: 60px; padding-left: 8px; font-variant-numeric: tabular-nums;
                font-size: 0.78rem; color: #666; }}
  .cat-section {{ margin-bottom: 2rem; padding: 1rem; border-radius: 8px; }}
  .cat-header {{ font-size: 1rem; font-weight: 700; margin-bottom: 0.8rem; }}
  .type-block {{ margin-bottom: 1.2rem; padding: 0.8rem; background: #fff;
                 border-radius: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
  .type-title {{ font-weight: 700; font-size: 0.95rem; margin-bottom: 0.3rem; }}
  .type-meta {{ font-size: 0.8rem; color: #666; margin-bottom: 0.5rem; }}
  .sample-title {{ font-size: 0.82rem; color: #333; padding: 2px 0; border-bottom: 1px solid #f0f0f0; }}
  details {{ margin-top: 0.5rem; }}
  summary {{ cursor: pointer; font-size: 0.82rem; color: #555; font-weight: 600; }}
  summary:hover {{ color: #16213e; }}
  .detail-table {{ width: 100%; border-collapse: collapse; font-size: 0.78rem; margin-top: 0.4rem; }}
  .detail-table th {{ background: #f5f5f5; text-align: left; padding: 4px 8px;
                      font-weight: 600; border-bottom: 1px solid #ddd; font-size: 0.72rem;
                      text-transform: uppercase; letter-spacing: 0.03em; }}
  .detail-table td {{ padding: 3px 8px; border-bottom: 1px solid #eee; vertical-align: top; }}
  .detail-table tr:hover td {{ background: #f9f9f9; }}
  .unclassified-highlight {{ background: #fff8e1; border: 2px solid #ffca28; }}
  .cat-pct {{ display: inline-block; padding: 2px 8px; border-radius: 10px;
              font-size: 0.78rem; font-weight: 600; margin-right: 6px; }}
  .footer {{ font-size: 0.75rem; color: #999; margin-top: 1.5rem; line-height: 1.6; }}
  .tag {{ display: inline-block; padding: 1px 6px; border-radius: 3px;
          font-size: 0.72rem; margin-right: 4px; }}
  .table-wrap {{ overflow-x: auto; margin-bottom: 1.5rem; }}
  .table-wrap table {{ border-collapse: collapse; white-space: nowrap; background: #fff;
           box-shadow: 0 1px 3px rgba(0,0,0,0.1); font-size: 0.82rem; }}
  .table-wrap th {{ background: #16213e; color: #fff; padding: 7px 10px; text-align: right;
       font-weight: 600; font-size: 0.72rem; text-transform: uppercase;
       letter-spacing: 0.03em; position: sticky; top: 0; z-index: 2;
       border-right: 1px solid #2a3a5e; }}
  .table-wrap th.col-muni, .table-wrap th.col-fy {{ text-align: left; }}
  .table-wrap th.col-total {{ background: #0d2137; border-left: 2px solid #4a6fa5; }}
  .table-wrap td {{ padding: 5px 10px; border-bottom: 1px solid #eaeaea; text-align: right;
       font-variant-numeric: tabular-nums; vertical-align: middle; }}
  .table-wrap td.col-muni {{ text-align: left; font-weight: 600; position: sticky; left: 0;
                 background: inherit; z-index: 1; min-width: 130px; }}
  .table-wrap td.col-fy {{ text-align: left; white-space: nowrap; }}
  .table-wrap td.col-total {{ font-weight: 700; border-left: 2px solid #ccc; }}
  .table-wrap tr:nth-child(even) {{ background: #fcfcfc; }}
  .table-wrap tr:hover td {{ background: #f0f4ff !important; }}
  .table-wrap tr.muni-first td {{ border-top: 2px solid #bbb; }}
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
</style>
</head>
<body>
<h1>Table Title Diagnostic — Virginia Municipal PDFs</h1>
<p class="subtitle">Page-level classification of every PDF page &middot;
Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>

<div class="summary">
  <strong>{len(all_munis)}</strong> municipalities &middot;
  <strong>{all_pdf_count}</strong> PDFs &middot;
  <strong>{total_pages:,}</strong> pages scanned &middot;
  <strong>{len(by_type)}</strong> table types detected
</div>
"""

    # --- Summary bar chart ---
    html += '<h2>Distribution by Table Type</h2>\n'
    html += '<div class="bar-chart">\n'
    for type_id, pages in type_counts:
        count = len(pages)
        pct = count / total_pages * 100 if total_pages else 0
        width_pct = count / max_count * 100
        cat = TYPE_TO_CATEGORY.get(type_id, 'other')
        color = MAJOR_CATEGORIES[cat]['color']
        label = TYPE_TO_LABEL.get(type_id, type_id)
        html += f'<div class="bar-row">\n'
        html += f'  <div class="bar-label">{html_escape(label)}</div>\n'
        html += f'  <div class="bar-track"><div class="bar-fill" style="width:{width_pct:.1f}%;background:{color};"></div></div>\n'
        html += f'  <div class="bar-count">{count:,} ({pct:.1f}%)</div>\n'
        html += f'</div>\n'
    html += '</div>\n'

    # --- Category breakdown ---
    html += '<h2>Category Breakdown</h2>\n'
    html += '<div class="summary">\n'
    for cat_key in ['financial_statements', 'budgetary', 'statistical', 'other']:
        cat_info = MAJOR_CATEGORIES[cat_key]
        count = cat_counts.get(cat_key, 0)
        pct = count / total_pages * 100 if total_pages else 0
        html += (f'<span class="cat-pct" style="background:{cat_info["bg"]};'
                 f'color:{cat_info["color"]};">{cat_info["label"]}: '
                 f'{count:,} ({pct:.1f}%)</span>\n')
    html += '</div>\n'

    # --- Detailed sections by category ---
    for cat_key in ['financial_statements', 'budgetary', 'statistical', 'other']:
        cat_info = MAJOR_CATEGORIES[cat_key]
        cat_type_ids = [tid for tid in all_type_ids
                        if TYPE_TO_CATEGORY.get(tid, 'other') == cat_key]
        if not cat_type_ids:
            continue

        html += f'<h2 style="color:{cat_info["color"]};">{html_escape(cat_info["label"])}</h2>\n'

        for type_id in cat_type_ids:
            pages = by_type.get(type_id, [])
            if not pages:
                continue

            count = len(pages)
            pct = count / total_pages * 100 if total_pages else 0
            label = TYPE_TO_LABEL.get(type_id, type_id)

            extra_class = ' unclassified-highlight' if type_id == 'unclassified' else ''
            html += f'<div class="type-block{extra_class}">\n'
            html += f'  <div class="type-title" style="color:{cat_info["color"]};">'
            html += f'{html_escape(label)}</div>\n'
            html += f'  <div class="type-meta">{count:,} pages ({pct:.1f}%)'

            # Count unique municipalities
            type_munis = set(p.municipality for p in pages)
            html += f' &middot; {len(type_munis)} municipalities'

            # Fund type distribution
            fund_counts = defaultdict(int)
            for p in pages:
                if p.fund_type:
                    fund_counts[p.fund_type] += 1
            if fund_counts:
                top_funds = sorted(fund_counts.items(), key=lambda x: -x[1])[:3]
                fund_str = ', '.join(f'{f} ({c})' for f, c in top_funds)
                html += f' &middot; Funds: {html_escape(fund_str)}'
            html += '</div>\n'

            # Sample unique titles (first 5)
            unique_titles = []
            seen_titles = set()
            for p in pages:
                t = p.title.strip()
                t_key = t.lower()[:80]
                if t_key not in seen_titles:
                    seen_titles.add(t_key)
                    unique_titles.append(t)
                if len(unique_titles) >= 5:
                    break

            if unique_titles:
                html += '  <div style="margin-top:0.4rem;">\n'
                for t in unique_titles:
                    html += f'    <div class="sample-title">{html_escape(t)}</div>\n'
                html += '  </div>\n'

            # Collapsible detail: per-municipality/PDF/page listings
            html += '  <details>\n'
            html += f'    <summary>Show all {count:,} pages</summary>\n'
            html += '    <table class="detail-table">\n'
            html += '    <thead><tr><th>Municipality</th><th>PDF</th><th>Page</th>'
            html += '<th>FY</th><th>Fund</th><th>Title</th></tr></thead>\n'
            html += '    <tbody>\n'

            # Sort by municipality, pdf, page
            sorted_pages = sorted(pages, key=lambda p: (p.municipality, p.pdf_name, p.page_num))
            for p in sorted_pages:
                display_muni = p.municipality.replace('-', ' ').title()
                html += '    <tr>\n'
                html += f'      <td>{html_escape(display_muni)}</td>\n'
                html += f'      <td>{html_escape(p.pdf_name)}</td>\n'
                html += f'      <td>{p.page_num + 1}</td>\n'
                html += f'      <td>{html_escape(p.fiscal_year)}</td>\n'
                html += f'      <td>{html_escape(p.fund_type)}</td>\n'
                title_display = p.title
                if p.continuation:
                    title_display += f' [{p.continuation}]'
                if p.exhibit_number:
                    title_display += f' [{p.exhibit_number}]'
                html += f'      <td>{html_escape(title_display)}</td>\n'
                html += '    </tr>\n'

            html += '    </tbody></table>\n'
            html += '  </details>\n'
            html += '</div>\n'

    # --- Revenue & Expenditure Extraction Tables ---
    if all_readings:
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
        extract_munis = sorted(set(k[0] for k in list(rev_pivot.keys()) + list(exp_pivot.keys())))
        extract_fys = sorted(set(k[1] for k in list(rev_pivot.keys()) + list(exp_pivot.keys()) if k[1]))

        html += '<h2 style="color:#0d47a1; border-bottom:3px solid #0d47a1;">Extracted Values</h2>\n'
        html += '<div class="summary">\n'
        html += (f'  <strong>{len(all_readings):,}</strong> readings extracted from '
                 f'<strong>{len(extract_munis)}</strong> municipalities, '
                 f'<strong>{len(extract_fys)}</strong> fiscal years. '
                 f'Each cell shows the <strong>largest</strong> reading value. '
                 f'<span class="icon-ok">&#10003;</span> = 80%+ readings agree &nbsp; '
                 f'<span class="icon-warn">&#9888;</span> = &lt;50% agree on largest. '
                 f'Hover for details.\n')
        html += '</div>\n'

        if rev_keys:
            html += '<h3>Revenue</h3>\n'
            html += _build_section_table(rev_keys, rev_pivot, rev_cols, "revenue")

        if exp_keys:
            html += '<h3>Expenditures</h3>\n'
            html += _build_section_table(exp_keys, exp_pivot, exp_cols, "expenditure")

    # --- Footer ---
    html += f"""
<div class="footer">
<p><strong>Methodology:</strong> Every page of every PDF in the municipality-cache was scanned.
The first 1500 characters of each page were used to extract a table/statement title.
Titles were classified against {len(TABLE_TYPE_PATTERNS)} pattern groups plus department alias
matching from the budget ontology. Pages that matched no pattern are classified as
"Unclassified" and highlighted in amber."""
    if all_readings:
        html += """ For pages classified as <em>revenue_summary</em> or
<em>expenditure_summary</em>, dollar values were extracted using ontology-based alias
matching. The largest reading value per category is displayed, with consensus icons
indicating agreement level."""
    html += f"""</p>
<p>Generated by <code>diagnose-table-titles.py</code> on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
</div>
</body>
</html>
"""

    with open(output_path, 'w') as f:
        f.write(html)

    print(f"HTML: {output_path}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args():
    p = argparse.ArgumentParser(
        description='Diagnostic: Extract & classify table titles from every page of '
                    'municipal PDFs. Produces an HTML report grouped by table type.')
    p.add_argument('--municipality', default=None,
                   help='Comma-separated list of municipalities to include (default: all)')
    p.add_argument('--input-dir', default=str(ROOT / 'municipality-cache'),
                   help='Base directory with municipality subdirectories (default: municipality-cache/)')
    p.add_argument('--output-html', default=str(ROOT / 'table-title-diagnostic.html'),
                   help='Output HTML path (default: table-title-diagnostic.html)')
    p.add_argument('--ontology', default=str(ROOT / 'budget-ontology.json'),
                   help='Path to budget-ontology.json (default: budget-ontology.json)')
    p.add_argument('--verbose', '-v', action='store_true',
                   help='Show per-PDF classification counts')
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
    department_aliases = build_department_aliases(ontology)
    fund_aliases = build_fund_type_aliases(ontology)
    alias_map = build_alias_map(ontology)
    alias_keys = sorted_aliases(alias_map)
    print(f"  {len(department_aliases)} department aliases, "
          f"{len(fund_aliases)} fund type aliases, "
          f"{len(alias_map)} extraction aliases")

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

    # Scan all pages
    print(f"\nScanning all pages ...")
    all_pages, all_readings = scan_all_pages(
        muni_pdfs, department_aliases, fund_aliases,
        alias_keys=alias_keys, alias_map=alias_map,
        verbose=args.verbose)

    if not all_pages:
        print("No pages found. Nothing to report.")
        sys.exit(0)

    # Summary stats
    by_type = defaultdict(int)
    for p in all_pages:
        by_type[p.table_type] += 1

    classified = sum(c for t, c in by_type.items() if t != 'unclassified')
    unclass = by_type.get('unclassified', 0)
    print(f"\nClassified: {classified:,} pages")
    print(f"Unclassified: {unclass:,} pages")
    print(f"Top types:")
    for type_id, count in sorted(by_type.items(), key=lambda x: -x[1])[:10]:
        pct = count / len(all_pages) * 100
        label = TYPE_TO_LABEL.get(type_id, type_id)
        print(f"  {label}: {count:,} ({pct:.1f}%)")

    # Extraction summary
    if all_readings:
        rev_count = sum(1 for r in all_readings if r.category_type == "revenue")
        exp_count = sum(1 for r in all_readings if r.category_type == "expenditure")
        print(f"\nExtracted {len(all_readings):,} readings "
              f"(revenue: {rev_count:,}, expenditure: {exp_count:,})")

    # Generate HTML report
    generate_html_report(all_pages, args.output_html, muni_pdfs,
                         all_readings=all_readings)

    print("\nDone.")


if __name__ == '__main__':
    main()
