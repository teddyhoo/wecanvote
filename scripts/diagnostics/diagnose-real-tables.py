#!/usr/bin/env python3
"""Deep diagnosis of REAL budget table pages in the Richmond FY2025 PDF."""

import json
import os
import re
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent.parent
DIAG_DIR = ROOT / "budget-diag"
DIAG_DIR.mkdir(parents=True, exist_ok=True)
PDF_PATH = ROOT / "municipality-cache/richmond/pdfs/FY_2025_Adopted_Annual_Fiscal_Plan_-_Web_Version_V1_3.pdf"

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

# Real budget table pages identified from the scan
SAMPLE_PAGES = [55, 56, 59, 60, 61, 62, 63, 66, 90, 91, 107, 110, 113]


def dump_page_deep(pdf, pg_num):
    """Deep analysis of a single page."""
    page = pdf.pages[pg_num - 1]
    print(f"\n{'='*70}")
    print(f"PAGE {pg_num}")
    print(f"{'='*70}")

    # Full text
    text = page.extract_text() or ""
    lines = text.split("\n")
    print(f"\nFULL TEXT ({len(lines)} lines):")
    for i, l in enumerate(lines):
        print(f"  {i+1:3d}| {l}")

    # Lines/rects
    h_lines = [l for l in (page.lines or []) if abs(float(l["top"]) - float(l["bottom"])) < 2]
    v_lines = [l for l in (page.lines or []) if abs(float(l["top"]) - float(l["bottom"])) >= 2]
    print(f"\nGEOMETRY: {len(h_lines)} H-lines, {len(v_lines)} V-lines, {len(page.rects or [])} rects")

    # Show horizontal line positions (top values = y-positions of row dividers)
    if h_lines:
        h_tops = sorted(set(round(float(l["top"])) for l in h_lines))
        print(f"  H-line Y positions: {h_tops[:30]}")
    if v_lines:
        v_x0s = sorted(set(round(float(l["x0"])) for l in v_lines))
        print(f"  V-line X positions: {v_x0s[:30]}")

    # Word positions - group by y-coordinate to show row structure
    words = page.extract_words(keep_blank_chars=True, x_tolerance=3, y_tolerance=3)
    print(f"\nWORD POSITIONS ({len(words)} words):")

    # Group words by approximate Y position (row)
    y_groups = {}
    for w in words:
        y_key = round(float(w["top"]) / 5) * 5  # Round to nearest 5
        if y_key not in y_groups:
            y_groups[y_key] = []
        y_groups[y_key].append(w)

    for y_key in sorted(y_groups.keys())[:40]:
        row_words = sorted(y_groups[y_key], key=lambda w: float(w["x0"]))
        display = "  ".join(f"[{w['text'][:30]} @x={float(w['x0']):.0f}-{float(w['x1']):.0f}]" for w in row_words[:8])
        print(f"  y≈{y_key:3d}: {display}")

    # Test extraction strategies
    print(f"\nEXTRACTION TESTS:")
    for name, settings in [("strict", TABLE_SETTINGS_STRICT), ("loose", TABLE_SETTINGS_LOOSE)]:
        try:
            tables = page.extract_tables(settings)
            print(f"\n  {name}: {len(tables)} tables")
            for t_idx, table in enumerate(tables):
                print(f"    Table {t_idx}: {len(table)} rows x {max((len(r) for r in table), default=0)} cols")
                for i, row in enumerate(table[:6]):
                    cleaned = [str(c).strip()[:35] if c else "∅" for c in row]
                    print(f"      row {i:2d}: {cleaned}")
                if len(table) > 6:
                    print(f"      ... ({len(table) - 6} more rows)")
                    # Show last 2 rows
                    for i in range(max(6, len(table)-2), len(table)):
                        cleaned = [str(c).strip()[:35] if c else "∅" for c in table[i]]
                        print(f"      row {i:2d}: {cleaned}")
        except Exception as e:
            print(f"  {name}: ERROR - {e}")

    # Find tables and get bounding boxes
    print(f"\n  TABLE BOUNDING BOXES:")
    for name, settings in [("strict", TABLE_SETTINGS_STRICT)]:
        try:
            found = page.find_tables(settings)
            for t_idx, tbl in enumerate(found):
                bbox = tbl.bbox
                print(f"    {name} table {t_idx}: bbox=({bbox[0]:.1f}, {bbox[1]:.1f}, {bbox[2]:.1f}, {bbox[3]:.1f})")
        except Exception as e:
            print(f"    {name}: error - {e}")

    # Generate debug image
    try:
        im = page.to_image(resolution=150)
        # Draw strict table boxes in red
        try:
            for tbl in page.find_tables(TABLE_SETTINGS_STRICT):
                im.draw_rect(tbl.bbox, fill=None, stroke="red", stroke_width=3)
        except:
            pass
        # Draw lines
        for line in (page.lines or []):
            im.draw_line(
                (float(line["x0"]), float(line["top"]),
                 float(line["x1"]), float(line["bottom"])),
                stroke="green", stroke_width=1
            )
        out = DIAG_DIR / f"real_p{pg_num:03d}.png"
        im.save(str(out), format="PNG")
        print(f"\n  Debug image: {out}")
    except Exception as e:
        print(f"\n  Debug image error: {e}")


def main():
    pdf = pdfplumber.open(str(PDF_PATH))
    print(f"PDF: {PDF_PATH.name}, {len(pdf.pages)} pages")

    for pg in SAMPLE_PAGES:
        dump_page_deep(pdf, pg)

    pdf.close()
    print(f"\nDone. Images in: {DIAG_DIR}")


if __name__ == "__main__":
    main()
