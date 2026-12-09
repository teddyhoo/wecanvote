#!/usr/bin/env python3
"""
Diagnose pdfplumber table extraction on Richmond budget PDFs.

For a sample set of pages, this script:
1. Dumps all words with (x0, x1, top, bottom) coordinates
2. Dumps all line/rect/curve objects pdfplumber sees
3. Runs both strict and loose table_settings and compares results
4. Generates debug images with bounding boxes drawn
5. Reports specific failure causes
"""

import json
import os
import re
import sys
from pathlib import Path

import pdfplumber
from PIL import Image, ImageDraw, ImageFont

# --- Config ---
ROOT = Path(__file__).resolve().parent.parent.parent
RICHMOND_PDFS = ROOT / "municipality-cache/richmond/pdfs"
DIAG_DIR = ROOT / "budget-diag"
DIAG_DIR.mkdir(parents=True, exist_ok=True)

# The main budget book
PDF_PATH = RICHMOND_PDFS / "FY_2025_Adopted_Annual_Fiscal_Plan_-_Web_Version_V1_3.pdf"
# Also check a council presentation (different layout)
PDF_PATH_PRES = RICHMOND_PDFS / "FY_2025_Proposed_Operating_Budget_Council_Presentation_1.pdf"

TABLE_SETTINGS_STRICT = {
    "vertical_strategy": "lines_strict",
    "horizontal_strategy": "lines_strict",
    "snap_tolerance": 5,
    "join_tolerance": 5,
    "min_words_vertical": 2,
    "min_words_horizontal": 2,
}

TABLE_SETTINGS_LOOSE = {
    "vertical_strategy": "text",
    "horizontal_strategy": "text",
    "snap_tolerance": 5,
    "join_tolerance": 5,
    "min_words_vertical": 2,
    "min_words_horizontal": 2,
}

TABLE_SETTINGS_LINES_TEXT = {
    "vertical_strategy": "lines",
    "horizontal_strategy": "lines",
    "snap_tolerance": 5,
    "join_tolerance": 5,
    "min_words_vertical": 2,
    "min_words_horizontal": 2,
}


def analyze_page_objects(page, page_num):
    """Analyze what geometric objects pdfplumber sees on a page."""
    info = {
        "page": page_num,
        "width": float(page.width),
        "height": float(page.height),
        "lines": [],
        "rects": [],
        "curves": [],
        "words_sample": [],
        "char_count": 0,
    }

    # Lines
    for line in (page.lines or []):
        info["lines"].append({
            "x0": round(float(line["x0"]), 1),
            "y0": round(float(line["top"]), 1),
            "x1": round(float(line["x1"]), 1),
            "y1": round(float(line["bottom"]), 1),
            "orientation": "H" if abs(float(line["top"]) - float(line["bottom"])) < 2 else "V",
        })

    # Rects
    for rect in (page.rects or []):
        info["rects"].append({
            "x0": round(float(rect["x0"]), 1),
            "top": round(float(rect["top"]), 1),
            "x1": round(float(rect["x1"]), 1),
            "bottom": round(float(rect["bottom"]), 1),
        })

    # Curves
    info["curves"] = len(page.curves or [])

    # Words with positions
    words = page.extract_words(keep_blank_chars=True, x_tolerance=3, y_tolerance=3)
    info["char_count"] = len(page.chars or [])
    # Save all words (not just sample) for column analysis
    info["all_words"] = [{
        "text": w["text"],
        "x0": round(float(w["x0"]), 1),
        "x1": round(float(w["x1"]), 1),
        "top": round(float(w["top"]), 1),
        "bottom": round(float(w["bottom"]), 1),
    } for w in words]
    # Sample for JSON output
    info["words_sample"] = info["all_words"][:50]

    return info


def analyze_column_structure(words):
    """Analyze x-coordinate clusters to find column boundaries."""
    if not words:
        return []

    # Group word left-edges (x0) into clusters
    x0_values = sorted(set(round(w["x0"]) for w in words))

    # Find clusters by looking for gaps
    clusters = []
    current_cluster = [x0_values[0]]
    for i in range(1, len(x0_values)):
        if x0_values[i] - x0_values[i - 1] > 15:  # gap > 15 pts = new cluster
            clusters.append(current_cluster)
            current_cluster = [x0_values[i]]
        else:
            current_cluster.append(x0_values[i])
    clusters.append(current_cluster)

    return [{
        "x_range": (min(c), max(c)),
        "count": len(c),
        "center": round(sum(c) / len(c), 1),
    } for c in clusters]


def test_table_extraction(page, page_num, settings_name, settings):
    """Run table extraction with given settings and report results."""
    result = {
        "settings": settings_name,
        "tables_found": 0,
        "tables": [],
    }
    try:
        tables = page.extract_tables(settings)
        result["tables_found"] = len(tables)
        for t_idx, table in enumerate(tables):
            tbl_info = {
                "index": t_idx,
                "rows": len(table),
                "cols": max((len(r) for r in table), default=0),
                "col_counts": list(set(len(r) for r in table)),
                "sample_rows": [],
                "empty_cells": 0,
                "numeric_cells": 0,
                "total_cells": 0,
            }
            for row in table[:8]:  # First 8 rows as sample
                cleaned = [str(c).strip() if c else "" for c in row]
                tbl_info["sample_rows"].append(cleaned)
            for row in table:
                for cell in row:
                    tbl_info["total_cells"] += 1
                    if not cell or not str(cell).strip():
                        tbl_info["empty_cells"] += 1
                    elif re.search(r"[\d$,]+", str(cell)):
                        tbl_info["numeric_cells"] += 1
            result["tables"].append(tbl_info)
    except Exception as e:
        result["error"] = str(e)

    return result


def generate_debug_image(page, page_num, tables_strict, tables_loose, pdf_name):
    """Generate a debug image showing what pdfplumber found."""
    try:
        # Render page to image
        im = page.to_image(resolution=150)

        # Draw strict table bounding boxes in red
        if tables_strict:
            for tbl in page.find_tables(TABLE_SETTINGS_STRICT):
                bbox = tbl.bbox
                im.draw_rect(bbox, fill=None, stroke="red", stroke_width=2)

        # Draw loose table bounding boxes in blue
        if tables_loose:
            for tbl in page.find_tables(TABLE_SETTINGS_LOOSE):
                bbox = tbl.bbox
                im.draw_rect(bbox, fill=None, stroke="blue", stroke_width=1)

        # Draw lines in green
        for line in (page.lines or []):
            im.draw_line(
                (float(line["x0"]), float(line["top"]),
                 float(line["x1"]), float(line["bottom"])),
                stroke="green", stroke_width=1
            )

        # Save
        safe_name = pdf_name.replace(" ", "_").replace("/", "_")[:40]
        out_path = DIAG_DIR / f"debug_{safe_name}_p{page_num:03d}.png"
        im.save(str(out_path), format="PNG")
        return str(out_path)
    except Exception as e:
        return f"Error generating image: {e}"


def diagnose_pdf(pdf_path, page_range, label=""):
    """Run full diagnostics on a PDF for the given page range."""
    print(f"\n{'='*70}")
    print(f"DIAGNOSING: {pdf_path.name}")
    print(f"Pages: {page_range[0]}-{page_range[-1]}")
    print(f"{'='*70}\n")

    report = {
        "file": str(pdf_path),
        "label": label,
        "pages": [],
        "issues": [],
    }

    pdf = pdfplumber.open(str(pdf_path))
    total_pages = len(pdf.pages)
    print(f"Total pages: {total_pages}")

    for pg in page_range:
        if pg > total_pages:
            print(f"  Page {pg} > total {total_pages}, skipping")
            continue

        page = pdf.pages[pg - 1]  # 0-indexed
        print(f"\n--- Page {pg} ---")

        # 1. Analyze page objects
        obj_info = analyze_page_objects(page, pg)
        print(f"  Dimensions: {obj_info['width']} x {obj_info['height']}")
        print(f"  Lines: {len(obj_info['lines'])} (H: {sum(1 for l in obj_info['lines'] if l['orientation']=='H')}, V: {sum(1 for l in obj_info['lines'] if l['orientation']=='V')})")
        print(f"  Rects: {len(obj_info['rects'])}")
        print(f"  Words: {len(obj_info['all_words'])}, Chars: {obj_info['char_count']}")

        # 2. Column structure analysis
        columns = analyze_column_structure(obj_info["all_words"])
        print(f"  Column clusters (x0 positions): {len(columns)}")
        for col in columns[:10]:
            print(f"    x={col['x_range'][0]:.0f}-{col['x_range'][1]:.0f} ({col['count']} words, center={col['center']})")

        # 3. Extract text to see what's on the page
        text = page.extract_text() or ""
        text_lines = text.split("\n")
        print(f"  Text lines: {len(text_lines)}")
        for tl in text_lines[:5]:
            print(f"    | {tl[:100]}")
        if len(text_lines) > 5:
            print(f"    ... ({len(text_lines) - 5} more lines)")

        # 4. Test all three extraction strategies
        strict_res = test_table_extraction(page, pg, "strict", TABLE_SETTINGS_STRICT)
        loose_res = test_table_extraction(page, pg, "loose", TABLE_SETTINGS_LOOSE)
        lines_res = test_table_extraction(page, pg, "lines", TABLE_SETTINGS_LINES_TEXT)

        print(f"\n  Extraction results:")
        for res in [strict_res, loose_res, lines_res]:
            name = res["settings"]
            n = res["tables_found"]
            print(f"    {name:12s}: {n} tables")
            if "error" in res:
                print(f"      ERROR: {res['error']}")
            for tbl in res["tables"]:
                empty_pct = (tbl["empty_cells"] / tbl["total_cells"] * 100) if tbl["total_cells"] else 0
                print(f"      Table {tbl['index']}: {tbl['rows']}r x {tbl['cols']}c, "
                      f"col_counts={tbl['col_counts']}, "
                      f"numeric={tbl['numeric_cells']}/{tbl['total_cells']}, "
                      f"empty={empty_pct:.0f}%")
                for i, row in enumerate(tbl["sample_rows"][:4]):
                    display = [c[:25] for c in row]
                    print(f"        row{i}: {display}")

        # 5. Identify issues
        issues = []

        # No lines but has tabular data?
        h_lines = sum(1 for l in obj_info["lines"] if l["orientation"] == "H")
        v_lines = sum(1 for l in obj_info["lines"] if l["orientation"] == "V")
        has_numbers = any(re.search(r"\$[\d,]+", w["text"]) for w in obj_info["all_words"])

        if h_lines == 0 and v_lines == 0 and has_numbers:
            issues.append("NO_RULED_LINES: Page has dollar figures but no lines/rects — strict strategy will miss everything")

        if strict_res["tables_found"] == 0 and loose_res["tables_found"] > 0:
            issues.append("STRICT_MISS: Loose found tables but strict didn't — whitespace-aligned table")

        if strict_res["tables_found"] == 0 and loose_res["tables_found"] == 0 and has_numbers:
            issues.append("TOTAL_MISS: Both strategies found 0 tables despite dollar figures on page")

        for res in [strict_res, loose_res]:
            for tbl in res["tables"]:
                if len(tbl["col_counts"]) > 1:
                    issues.append(f"RAGGED_COLS ({res['settings']}): Table {tbl['index']} has inconsistent column counts {tbl['col_counts']}")
                if tbl["total_cells"] > 0 and tbl["empty_cells"] / tbl["total_cells"] > 0.4:
                    issues.append(f"HIGH_EMPTY ({res['settings']}): Table {tbl['index']} is {tbl['empty_cells']/tbl['total_cells']*100:.0f}% empty cells")
                # Check for multi-line cell content (newlines in cells)
                for row in tbl["sample_rows"]:
                    for cell in row:
                        if "\n" in cell:
                            issues.append(f"MULTILINE_CELL ({res['settings']}): Cell contains newlines")
                            break

        if issues:
            print(f"\n  ISSUES FOUND:")
            for iss in issues:
                print(f"    ⚠ {iss}")

        # 6. Generate debug image
        img_path = generate_debug_image(
            page, pg,
            strict_res["tables_found"] > 0,
            loose_res["tables_found"] > 0,
            pdf_path.stem
        )
        print(f"  Debug image: {img_path}")

        # Save page report
        page_report = {
            "page": pg,
            "objects": {
                "h_lines": h_lines,
                "v_lines": v_lines,
                "rects": len(obj_info["rects"]),
                "words": len(obj_info["all_words"]),
            },
            "columns": columns[:10],
            "strict": strict_res,
            "loose": loose_res,
            "lines": lines_res,
            "issues": issues,
            "text_preview": "\n".join(text_lines[:20]),
        }
        report["pages"].append(page_report)
        report["issues"].extend(issues)

    pdf.close()

    # Save full report as JSON
    safe_name = pdf_path.stem[:40].replace(" ", "_")
    report_path = DIAG_DIR / f"diag_{safe_name}.json"
    with open(report_path, "w") as f:
        # Remove all_words from JSON to keep it manageable
        json.dump(report, f, indent=2, default=str)
    print(f"\nFull report: {report_path}")

    return report


def main():
    # Diagnose pages 10-25 of the main budget book (should contain summary tables)
    r1 = diagnose_pdf(PDF_PATH, range(10, 26), "FY2025 Adopted Fiscal Plan")

    # Also check the presentation deck (likely slides with charts/tables)
    r2 = diagnose_pdf(PDF_PATH_PRES, range(1, 15), "FY2025 Proposed Operating Budget Presentation")

    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY OF ALL ISSUES")
    print("=" * 70)
    all_issues = r1["issues"] + r2["issues"]
    issue_types = {}
    for iss in all_issues:
        itype = iss.split(":")[0].strip()
        issue_types[itype] = issue_types.get(itype, 0) + 1
    for itype, count in sorted(issue_types.items(), key=lambda x: -x[1]):
        print(f"  {itype}: {count} occurrences")

    print(f"\nDebug images saved to: {DIAG_DIR}")
    print(f"Open in Finder: open {DIAG_DIR}")


if __name__ == "__main__":
    main()
