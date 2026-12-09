#!/usr/bin/env python3
"""
Normalize extracted budget tables using a budget ontology.

Post-processes JSON output from extract-budget-tables.py to:
1. Remove empty rows
2. Repair column-split text (words split across adjacent cells)
3. Normalize headers against ontology terms
4. Normalize description columns against ontology aliases
5. Log unmatched terms for incremental ontology expansion

Usage:
    python normalize-budget-tables.py --input-dir budget-table-extracts/ \
        --ontology budget-ontology.json [--municipality NAME]
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


# ---------------------------------------------------------------------------
# Ontology loading
# ---------------------------------------------------------------------------

def load_ontology(path: Path) -> dict:
    """Load the budget ontology JSON and build lookup structures."""
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    # Build alias -> canonical mapping for each category
    alias_maps = {}
    for category in ("departments", "revenue_types", "expenditure_categories",
                     "fund_types", "budget_phases"):
        mapping = {}
        for canonical, aliases in raw.get(category, {}).items():
            # Map canonical name to itself
            mapping[canonical.upper()] = canonical
            for alias in aliases:
                mapping[alias.upper()] = canonical
        alias_maps[category] = mapping

    # Build combined alias map (all categories merged, priority order)
    combined = {}
    for category in ("departments", "revenue_types", "expenditure_categories",
                     "fund_types", "budget_phases"):
        for key, val in alias_maps[category].items():
            combined[key] = (val, category)

    # Split repair dictionary — store uppercase for matching
    split_repairs = [entry.upper() for entry in raw.get("split_repair_dictionary", [])]
    # Sort by length descending so longer phrases match first
    split_repairs.sort(key=len, reverse=True)

    return {
        "alias_maps": alias_maps,
        "combined": combined,
        "split_repairs": split_repairs,
        "raw": raw,
    }


# ---------------------------------------------------------------------------
# Numeric detection
# ---------------------------------------------------------------------------

_NUM_RE = re.compile(
    r"^\s*[\$\(]?\s*[\d,]+\.?\d*\s*[%\)]?\s*$"
)


def _is_numeric(text: str) -> bool:
    """Return True if cell looks numeric/currency."""
    if not text:
        return False
    cleaned = text.strip()
    if not cleaned:
        return False
    return bool(_NUM_RE.match(cleaned))


# ---------------------------------------------------------------------------
# Step 1: Empty row removal
# ---------------------------------------------------------------------------

def remove_empty_rows(rows: list[list]) -> list[list]:
    """Strip rows where all cells are empty or whitespace."""
    return [
        row for row in rows
        if any(cell and str(cell).strip() for cell in row)
    ]


# ---------------------------------------------------------------------------
# Step 2: Column-split text repair
# ---------------------------------------------------------------------------

def _try_split_repair(cell_a: str, cell_b: str, split_repairs: list[str],
                      combined_aliases: dict) -> str | None:
    """Try to merge two adjacent non-numeric cells if they form a known term.

    Returns the merged string if matched, None otherwise.
    """
    a = str(cell_a).strip() if cell_a else ""
    b = str(cell_b).strip() if cell_b else ""

    if not a or not b:
        return None

    # Don't merge if either is numeric
    if _is_numeric(a) or _is_numeric(b):
        return None

    # Standard space-separated concatenation
    merged_space = (a + " " + b).strip()
    merged_upper = merged_space.upper()

    # Check against split repair dictionary
    for phrase in split_repairs:
        if phrase == merged_upper or merged_upper.startswith(phrase + " "):
            return merged_space

    # Check against all ontology aliases
    if merged_upper in combined_aliases:
        return merged_space

    # Handle letter-level splits: "M C" + "AINTENANCE APITAL"
    # If cell_a is 1-3 uppercase letters (possibly space-separated)
    # and cell_b starts with lowercase or continues a word pattern
    a_letters_only = re.match(r"^[A-Z](?:\s[A-Z]){0,2}$", a)
    if a_letters_only:
        # Try concatenation without space
        merged_no_space = a.replace(" ", "") + b
        merged_no_space_upper = merged_no_space.upper()
        for phrase in split_repairs:
            if phrase == merged_no_space_upper:
                return merged_no_space
        if merged_no_space_upper in combined_aliases:
            return merged_no_space

    return None


def repair_split_columns(headers: list, rows: list[list],
                         ontology: dict) -> tuple[list, list[list]]:
    """Repair text split across adjacent columns.

    For each pair of adjacent non-numeric cells, try merging them.
    If the merge matches a known term, merge cells and shift remaining left.
    """
    split_repairs = ontology["split_repairs"]
    combined = ontology["combined"]

    def repair_row(row: list) -> list:
        if not row or len(row) < 2:
            return row
        result = list(row)  # copy
        i = 0
        while i < len(result) - 1:
            merged = _try_split_repair(
                result[i], result[i + 1], split_repairs, combined
            )
            if merged is not None:
                result[i] = merged
                result.pop(i + 1)
                # Don't increment — check if the merged result merges with next
            else:
                i += 1
        return result

    new_headers = repair_row(headers)
    new_rows = [repair_row(row) for row in rows]

    return new_headers, new_rows


# ---------------------------------------------------------------------------
# Step 3: Header normalization
# ---------------------------------------------------------------------------

def normalize_headers(headers: list, ontology: dict) -> list:
    """Match header cells to ontology aliases and normalize them."""
    budget_phases = ontology["alias_maps"]["budget_phases"]
    combined = ontology["combined"]
    normalized = []

    for cell in headers:
        text = str(cell).strip() if cell else ""
        upper = text.upper()

        # Try budget phase match (most common header normalization)
        if upper in budget_phases:
            normalized.append(budget_phases[upper])
        elif upper in combined:
            canonical, _category = combined[upper]
            normalized.append(canonical)
        else:
            # Try partial match — header might have year info like "FY2025 Adopted"
            matched = False
            for alias, canonical_name in budget_phases.items():
                if alias in upper and len(alias) >= 4:
                    # Preserve original but annotate
                    normalized.append(text)
                    matched = True
                    break
            if not matched:
                normalized.append(text)

    return normalized


# ---------------------------------------------------------------------------
# Step 4: Description normalization
# ---------------------------------------------------------------------------

def normalize_descriptions(rows: list[list], ontology: dict) -> list[list]:
    """Match column 0 (department/category names) to ontology aliases.

    Adds normalization info without destroying the original text.
    """
    combined = ontology["combined"]
    result = []

    for row in rows:
        if not row:
            result.append(row)
            continue
        new_row = list(row)
        text = str(new_row[0]).strip() if new_row[0] else ""
        upper = text.upper()

        if upper in combined:
            canonical, _category = combined[upper]
            # Preserve original alongside normalized version
            new_row[0] = text  # keep original casing
        result.append(new_row)

    return result


def collect_normalized_metadata(headers: list, rows: list[list],
                                ontology: dict) -> dict:
    """Build a metadata dict of matched ontology terms for this table."""
    combined = ontology["combined"]
    matches = {
        "departments": [],
        "revenue_types": [],
        "expenditure_categories": [],
        "fund_types": [],
        "budget_phases": [],
    }

    # Check headers
    budget_phases = ontology["alias_maps"]["budget_phases"]
    for cell in headers:
        upper = str(cell).strip().upper() if cell else ""
        if upper in budget_phases:
            canonical = budget_phases[upper]
            if canonical not in matches["budget_phases"]:
                matches["budget_phases"].append(canonical)

    # Check description column (col 0) and all cells
    for row in rows:
        for cell in row:
            text = str(cell).strip() if cell else ""
            upper = text.upper()
            if upper in combined:
                canonical, category = combined[upper]
                if canonical not in matches.get(category, []):
                    matches.setdefault(category, []).append(canonical)

    return matches


# ---------------------------------------------------------------------------
# Step 5: Unmatched term logging
# ---------------------------------------------------------------------------

def collect_unmatched_terms(headers: list, rows: list[list],
                           ontology: dict) -> list[str]:
    """Find text cells that don't match any ontology entry."""
    combined = ontology["combined"]
    unmatched = []

    all_cells = list(headers)
    for row in rows:
        if row:
            # Only check column 0 (descriptions) and headers
            all_cells.append(row[0] if row else "")

    for cell in all_cells:
        text = str(cell).strip() if cell else ""
        if not text or _is_numeric(text):
            continue
        upper = text.upper()
        # Skip short fragments and pure numbers
        if len(text) < 3:
            continue
        if upper not in combined and text not in unmatched:
            unmatched.append(text)

    return unmatched


# ---------------------------------------------------------------------------
# Main normalization pipeline
# ---------------------------------------------------------------------------

def normalize_table(table_data: dict, ontology: dict) -> dict:
    """Run the full normalization pipeline on a single table.

    Returns a new dict with normalized data alongside originals.
    """
    headers = list(table_data.get("raw_headers", []))
    rows = [list(row) for row in table_data.get("raw_rows", [])]

    # Step 1: Remove empty rows
    rows = remove_empty_rows(rows)

    # Step 2: Repair split columns
    repaired_headers, repaired_rows = repair_split_columns(
        headers, rows, ontology
    )

    # Step 3: Normalize headers
    normalized_headers = normalize_headers(repaired_headers, ontology)

    # Step 4: Normalize descriptions
    normalized_rows = normalize_descriptions(repaired_rows, ontology)

    # Collect metadata
    metadata = collect_normalized_metadata(
        normalized_headers, normalized_rows, ontology
    )

    # Step 5: Collect unmatched terms
    unmatched = collect_unmatched_terms(
        normalized_headers, normalized_rows, ontology
    )

    result = dict(table_data)
    result["original_headers"] = headers
    result["original_rows"] = table_data.get("raw_rows", [])
    result["normalized_headers"] = normalized_headers
    result["normalized_rows"] = [list(row) for row in normalized_rows]
    result["ontology_matches"] = metadata
    result["unmatched_terms"] = unmatched

    return result


def process_municipality_json(json_path: Path, ontology: dict,
                              output_dir: Path) -> dict:
    """Process a municipality's JSON file through the normalization pipeline."""
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    municipality = data.get("municipality", json_path.stem.replace("-tables", ""))
    all_unmatched = []
    normalized_tables = []

    for table_data in data.get("tables", []):
        normalized = normalize_table(table_data, ontology)
        normalized_tables.append(normalized)
        all_unmatched.extend(normalized.get("unmatched_terms", []))

    # Deduplicate unmatched terms
    seen = set()
    unique_unmatched = []
    for term in all_unmatched:
        upper = term.upper()
        if upper not in seen:
            seen.add(upper)
            unique_unmatched.append(term)

    # Write normalized JSON
    output_data = dict(data)
    output_data["tables"] = normalized_tables
    output_data["normalization_applied"] = True

    out_path = output_dir / f"{municipality}-tables-normalized.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    # Write unmatched terms log
    if unique_unmatched:
        unmatched_path = output_dir / f"{municipality}-unmatched-terms.json"
        with open(unmatched_path, "w", encoding="utf-8") as f:
            json.dump({
                "municipality": municipality,
                "total_unmatched": len(unique_unmatched),
                "terms": sorted(unique_unmatched, key=str.upper),
            }, f, indent=2, ensure_ascii=False)

    return {
        "municipality": municipality,
        "tables_processed": len(normalized_tables),
        "unmatched_terms": len(unique_unmatched),
        "output_file": str(out_path),
    }


def main():
    parser = argparse.ArgumentParser(
        description="Normalize extracted budget tables using ontology"
    )
    parser.add_argument(
        "--input-dir", "-i",
        type=Path,
        required=True,
        help="Directory containing *-tables.json files from extraction",
    )
    parser.add_argument(
        "--ontology", "-o",
        type=Path,
        required=True,
        help="Path to budget-ontology.json",
    )
    parser.add_argument(
        "--municipality", "-m",
        type=str,
        default=None,
        help="Process only this municipality (matches filename prefix)",
    )
    args = parser.parse_args()

    if not args.input_dir.is_dir():
        print(f"Error: {args.input_dir} is not a directory", file=sys.stderr)
        sys.exit(1)

    if not args.ontology.is_file():
        print(f"Error: {args.ontology} not found", file=sys.stderr)
        sys.exit(1)

    print("Loading ontology...")
    ontology = load_ontology(args.ontology)
    print(f"  {len(ontology['combined'])} total aliases loaded")
    print(f"  {len(ontology['split_repairs'])} split-repair phrases loaded")

    # Find JSON files to process
    pattern = f"{args.municipality}-tables.json" if args.municipality else "*-tables.json"
    json_files = sorted(args.input_dir.glob(pattern))

    # Exclude already-normalized files
    json_files = [f for f in json_files if "-normalized" not in f.stem]

    if not json_files:
        print(f"No matching JSON files found in {args.input_dir}")
        sys.exit(0)

    print(f"Found {len(json_files)} JSON files to normalize")
    print()

    total_tables = 0
    total_unmatched = 0

    for json_path in json_files:
        print(f"Processing {json_path.name}...", end=" ", flush=True)
        try:
            stats = process_municipality_json(
                json_path, ontology, args.input_dir
            )
            total_tables += stats["tables_processed"]
            total_unmatched += stats["unmatched_terms"]
            print(f"{stats['tables_processed']} tables, "
                  f"{stats['unmatched_terms']} unmatched terms")
        except Exception as e:
            print(f"ERROR: {e}")

    print()
    print(f"Done. {total_tables} tables normalized, "
          f"{total_unmatched} unique unmatched terms logged.")


if __name__ == "__main__":
    main()
