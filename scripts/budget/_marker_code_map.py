"""
Deterministic mapping from raw ACFR row labels to canonical revenue codes.

Used by extract-marker-tables.py to bridge marker-pdf's raw table output
to the production ExtractedRevenueTable schema (20 canonical codes).

Mapping tiers:
  - "pattern"  — matched by LABEL_PATTERNS regex (highest confidence)
  - "section"  — inferred from parent section header context
  - "fallback" — catch-all TAXES.OTHER or NON_TAX.MISCELLANEOUS
"""

import re

# ---------------------------------------------------------------------------
# Valid canonical codes (must match CanonicalRevenueCode enum)
# ---------------------------------------------------------------------------

VALID_CANONICAL_CODES = {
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
}

# ---------------------------------------------------------------------------
# Pattern table: ordered most-specific-first
# Each entry is (compiled_regex, canonical_code)
# ---------------------------------------------------------------------------

_RAW_PATTERNS: list[tuple[str, str]] = [
    # --- Property taxes ---
    (r'real\s+estate\s+tax', "TAXES.PROPERTY.REAL_ESTATE"),
    (r'real\s+estate', "TAXES.PROPERTY.REAL_ESTATE"),
    (r'real\s+property\s+tax', "TAXES.PROPERTY.REAL_ESTATE"),
    (r'current\s+real\s+estate', "TAXES.PROPERTY.REAL_ESTATE"),
    (r'personal\s+property\s+tax', "TAXES.PROPERTY.PERSONAL_PROPERTY"),
    (r'personal\s+property', "TAXES.PROPERTY.PERSONAL_PROPERTY"),
    (r'machinery\s+(?:and|&)\s+tools', "TAXES.PROPERTY.PERSONAL_PROPERTY"),
    (r'mobile\s+home\s+tax', "TAXES.PROPERTY.PERSONAL_PROPERTY"),
    (r'public\s+service\s+corp', "TAXES.PROPERTY.PUBLIC_SERVICE_CORP"),
    (r'delinquent\s+(?:real\s+estate|property|tax)', "TAXES.PROPERTY.DELINQUENT_AND_PENALTIES"),
    (r'(?:tax\s+)?penalties?\s+(?:and|&)\s+interest', "TAXES.PROPERTY.DELINQUENT_AND_PENALTIES"),

    # --- Sales taxes ---
    (r'sales\s+(?:and\s+use\s+)?tax', "TAXES.SALES.GENERAL_SALES"),
    (r'local\s+(?:option\s+)?sales\s+tax', "TAXES.SALES.GENERAL_SALES"),
    (r'general\s+sales', "TAXES.SALES.GENERAL_SALES"),
    (r'meals?\s+(?:and\s+beverage\s+)?tax', "TAXES.SALES.MEALS_AND_BEVERAGE"),
    (r'food\s+and\s+beverage\s+tax', "TAXES.SALES.MEALS_AND_BEVERAGE"),
    (r'prepared\s+food\s+tax', "TAXES.SALES.MEALS_AND_BEVERAGE"),
    (r'restaurant\s+tax', "TAXES.SALES.MEALS_AND_BEVERAGE"),
    (r'transient\s+(?:occupancy\s+)?tax', "TAXES.SALES.TRANSIENT_OCCUPANCY"),
    (r'transient\s+occupancy', "TAXES.SALES.TRANSIENT_OCCUPANCY"),
    (r'lodging\s+tax', "TAXES.SALES.TRANSIENT_OCCUPANCY"),
    (r'hotel(?:/motel)?\s+tax', "TAXES.SALES.TRANSIENT_OCCUPANCY"),
    (r'motel\s+tax', "TAXES.SALES.TRANSIENT_OCCUPANCY"),
    (r'room\s+tax', "TAXES.SALES.TRANSIENT_OCCUPANCY"),
    (r'cigarette\s+tax', "TAXES.SALES.SELECTIVE_EXCISE"),
    (r'tobacco\s+tax', "TAXES.SALES.SELECTIVE_EXCISE"),
    (r'admissions?\s+tax', "TAXES.SALES.SELECTIVE_EXCISE"),
    (r'amusement\s+tax', "TAXES.SALES.SELECTIVE_EXCISE"),
    (r'selective\s+excise', "TAXES.SALES.SELECTIVE_EXCISE"),

    # --- Utility and franchise ---
    (r'utility\s+(?:consumer\s+)?tax', "TAXES.UTILITY_AND_FRANCHISE"),
    (r'consumer\s+utility\s+tax', "TAXES.UTILITY_AND_FRANCHISE"),
    (r'franchise\s+(?:tax|fee)', "TAXES.UTILITY_AND_FRANCHISE"),
    (r'electric(?:ity)?\s+(?:utility\s+)?tax', "TAXES.UTILITY_AND_FRANCHISE"),
    (r'gas\s+utility\s+tax', "TAXES.UTILITY_AND_FRANCHISE"),
    (r'telecommunications?\s+tax', "TAXES.UTILITY_AND_FRANCHISE"),
    (r'e[\-\s]*911\s+tax', "TAXES.UTILITY_AND_FRANCHISE"),
    (r'communication\s+sales\s+tax', "TAXES.UTILITY_AND_FRANCHISE"),

    # --- Business/occupational ---
    (r'business.*license', "TAXES.BUSINESS_OCCUPATIONAL"),
    (r'bpol', "TAXES.BUSINESS_OCCUPATIONAL"),
    (r'business\s+professional', "TAXES.BUSINESS_OCCUPATIONAL"),
    (r'gross\s+receipts\s+tax', "TAXES.BUSINESS_OCCUPATIONAL"),
    (r'occupational\s+(?:license|tax)', "TAXES.BUSINESS_OCCUPATIONAL"),

    # --- Income / payroll ---
    (r'income\s+(?:and\s+payroll\s+)?tax', "TAXES.INCOME_AND_PAYROLL"),
    (r'payroll\s+tax', "TAXES.INCOME_AND_PAYROLL"),
    (r'local\s+income\s+tax', "TAXES.INCOME_AND_PAYROLL"),

    # --- Recordation / transfer ---
    (r'recordation\s+tax', "TAXES.RECORDATION_AND_TRANSFER"),
    (r'recording\s+tax', "TAXES.RECORDATION_AND_TRANSFER"),
    (r'(?:deed\s+)?transfer\s+tax', "TAXES.RECORDATION_AND_TRANSFER"),

    # --- PILOT ---
    (r'payment\s+in\s+lieu\s+of\s+tax', "TAXES.PILOT"),
    (r'\bpilot\b', "TAXES.PILOT"),

    # --- Motor vehicle (classified under TAXES.OTHER) ---
    (r'motor\s+vehicle\s+(?:license|tax|decal)', "TAXES.OTHER"),
    (r'vehicle\s+(?:license|registration)', "TAXES.OTHER"),
    (r'auto\s+decal', "TAXES.OTHER"),

    # --- Other taxes catch-all ---
    (r'other\s+(?:local\s+)?tax(?:es)?', "TAXES.OTHER"),
    (r'local\s+tax\s+revenue', "TAXES.OTHER"),

    # --- Non-tax: Licenses & Permits ---
    (r'permits?\s*,?\s*(?:privilege\s+)?fees?\s*(?:and|&)?\s*licenses?', "NON_TAX.LICENSES_PERMITS"),
    (r'licenses?\s+(?:and|&)\s+permits?', "NON_TAX.LICENSES_PERMITS"),
    (r'permits?\s+(?:and|&)\s+fees?', "NON_TAX.LICENSES_PERMITS"),
    (r'building\s+permits?', "NON_TAX.LICENSES_PERMITS"),
    (r'zoning\s+fees?', "NON_TAX.LICENSES_PERMITS"),
    (r'inspection\s+fees?', "NON_TAX.LICENSES_PERMITS"),
    (r'license\s+fees?', "NON_TAX.LICENSES_PERMITS"),

    # --- Non-tax: Intergovernmental ---
    (r'intergovernmental', "NON_TAX.INTERGOVERNMENTAL"),
    (r'from\s+(?:the\s+)?commonwealth', "NON_TAX.INTERGOVERNMENTAL"),
    (r'(?:from\s+)?(?:federal|state)\s+(?:government|grants?|aid|revenue)', "NON_TAX.INTERGOVERNMENTAL"),
    (r'revenue\s+from\s+(?:federal|state|commonwealth)', "NON_TAX.INTERGOVERNMENTAL"),
    (r'state\s+shared\s+revenue', "NON_TAX.INTERGOVERNMENTAL"),
    (r'(?:non[\-\s]?)?categorical\s+aid', "NON_TAX.INTERGOVERNMENTAL"),
    (r'hb\s+599', "NON_TAX.INTERGOVERNMENTAL"),
    (r'pptra', "NON_TAX.INTERGOVERNMENTAL"),
    (r'personal\s+property\s+tax\s+relief', "NON_TAX.INTERGOVERNMENTAL"),
    (r'abc\s+profits?', "NON_TAX.INTERGOVERNMENTAL"),
    (r'rolling\s+stock\s+tax', "NON_TAX.INTERGOVERNMENTAL"),
    (r'highway\s+maintenance\s+funds?', "NON_TAX.INTERGOVERNMENTAL"),

    # --- Non-tax: Charges for services ---
    (r'charges?\s+for\s+services?', "NON_TAX.CHARGES_FOR_SERVICES"),
    (r'service\s+charges?', "NON_TAX.CHARGES_FOR_SERVICES"),
    (r'user\s+fees?', "NON_TAX.CHARGES_FOR_SERVICES"),
    (r'recreation\s+fees?', "NON_TAX.CHARGES_FOR_SERVICES"),

    # --- Non-tax: Fines & Forfeitures ---
    (r'fines?\s+(?:and|&)\s+forfeit', "NON_TAX.FINES_FORFEITURES"),
    (r'court\s+fines?', "NON_TAX.FINES_FORFEITURES"),

    # --- Non-tax: Use of money & property ---
    (r'(?:use\s+of\s+money|interest\s+(?:income|earned|on\s+invest))', "NON_TAX.USE_OF_MONEY_PROPERTY"),
    (r'investment\s+(?:income|earnings?)', "NON_TAX.USE_OF_MONEY_PROPERTY"),
    (r'interest\s+earnings?', "NON_TAX.USE_OF_MONEY_PROPERTY"),
    (r'use\s+of\s+money\s+(?:and|&)\s+property', "NON_TAX.USE_OF_MONEY_PROPERTY"),
    (r'rental\s+income', "NON_TAX.USE_OF_MONEY_PROPERTY"),

    # --- Non-tax: Miscellaneous ---
    (r'miscellaneous\s+(?:revenue|income)?', "NON_TAX.MISCELLANEOUS"),
    (r'other\s+(?:local\s+)?revenue', "NON_TAX.MISCELLANEOUS"),
    (r'recovered\s+costs?', "NON_TAX.MISCELLANEOUS"),
    (r'donations?', "NON_TAX.MISCELLANEOUS"),
    (r'(?:sale|disposal)\s+of\s+(?:property|assets)', "NON_TAX.MISCELLANEOUS"),
    (r'insurance\s+recover', "NON_TAX.MISCELLANEOUS"),
]

LABEL_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(pat, re.IGNORECASE), code) for pat, code in _RAW_PATTERNS
]

# ---------------------------------------------------------------------------
# Subtotal / total detection
# ---------------------------------------------------------------------------

_SUBTOTAL_RE = re.compile(
    r'^\s*(?:total|subtotal|sub[\-\s]?total)\b',
    re.IGNORECASE,
)

_TOTAL_LINE_RE = re.compile(
    r'\btotal\s+(?:revenue|revenues|taxes|general\s+property|other\s+local|'
    r'intergovernmental|non[\-\s]?tax|charges|fines|miscellaneous)\b',
    re.IGNORECASE,
)


def detect_subtotal_row(raw_label: str) -> bool:
    """Return True if the label looks like a total/subtotal row."""
    label = raw_label.strip()
    if _SUBTOTAL_RE.search(label):
        return True
    if _TOTAL_LINE_RE.search(label):
        return True
    # All-caps "TOTAL" standalone
    if label.upper() == "TOTAL":
        return True
    return False


# ---------------------------------------------------------------------------
# Parent section detection (walk-backward heuristic)
# ---------------------------------------------------------------------------

def detect_parent_section(
    rows: list[list[str]], current_idx: int
) -> str | None:
    """Walk backward from current_idx to find a section header.

    A section header row is one where only the first cell has text and the
    remaining cells are empty or contain only whitespace/dashes.
    """
    for i in range(current_idx - 1, -1, -1):
        row = rows[i]
        if not row:
            continue
        first_cell = row[0].strip()
        if not first_cell:
            continue
        # Check if the other cells are all empty
        other_cells = [c.strip() for c in row[1:]]
        non_empty_others = [c for c in other_cells if c and c not in ('-', '\u2014', '\u2013')]
        if len(non_empty_others) == 0 and len(first_cell) > 2:
            return first_cell
        # If we hit a data row, stop looking
        if len(non_empty_others) >= 1:
            break
    return None


# ---------------------------------------------------------------------------
# Unit multiplier detection
# ---------------------------------------------------------------------------

_THOUSANDS_RE = re.compile(r'\(?\s*in\s+thousands\s*\)?', re.IGNORECASE)
_MILLIONS_RE = re.compile(r'\(?\s*in\s+millions\s*\)?', re.IGNORECASE)


def detect_unit_multiplier(text: str) -> int:
    """Detect (in thousands) or (in millions) from surrounding text."""
    if _MILLIONS_RE.search(text):
        return 1_000_000
    if _THOUSANDS_RE.search(text):
        return 1_000
    return 1


# ---------------------------------------------------------------------------
# Main mapping function
# ---------------------------------------------------------------------------

def map_to_canonical_code(
    raw_label: str,
    parent_section: str | None = None,
) -> tuple[str, str]:
    """Map a raw ACFR row label to a canonical revenue code.

    Returns (canonical_code, mapping_tier) where tier is one of:
      - "pattern"  — matched by regex
      - "section"  — inferred from parent section header
      - "fallback" — catch-all assignment

    If the label matches a subtotal pattern, the code is still assigned
    based on the best available match (caller should also call
    detect_subtotal_row to set is_subtotal_row).
    """
    label = raw_label.strip()
    label_lower = label.lower()

    # Tier 1: Direct pattern match
    for pattern, code in LABEL_PATTERNS:
        if pattern.search(label_lower):
            return code, "pattern"

    # Tier 2: Section context
    if parent_section:
        section_lower = parent_section.lower()

        # Try matching section header itself
        for pattern, code in LABEL_PATTERNS:
            if pattern.search(section_lower):
                return code, "section"

        # Broad section-based fallback
        if any(kw in section_lower for kw in ('tax', 'levy', 'property')):
            return "TAXES.OTHER", "section"
        if any(kw in section_lower for kw in (
            'intergovernmental', 'commonwealth', 'federal', 'state'
        )):
            return "NON_TAX.INTERGOVERNMENTAL", "section"
        if 'charges' in section_lower or 'service' in section_lower:
            return "NON_TAX.CHARGES_FOR_SERVICES", "section"
        if 'permit' in section_lower or 'license' in section_lower or 'fee' in section_lower:
            return "NON_TAX.LICENSES_PERMITS", "section"
        if 'fine' in section_lower or 'forfeit' in section_lower:
            return "NON_TAX.FINES_FORFEITURES", "section"
        if 'interest' in section_lower or 'money' in section_lower or 'investment' in section_lower:
            return "NON_TAX.USE_OF_MONEY_PROPERTY", "section"

    # Tier 3: Fallback — use label text to guess tax vs non-tax
    if any(kw in label_lower for kw in ('tax', 'levy', 'assessment')):
        return "TAXES.OTHER", "fallback"

    return "NON_TAX.MISCELLANEOUS", "fallback"
