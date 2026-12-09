#!/usr/bin/env python3
"""Quick scan to find which pages in the Richmond budget PDF actually have tabular content."""

import re
from pathlib import Path
import pdfplumber

ROOT = Path(__file__).resolve().parent.parent.parent
PDF_PATH = ROOT / "municipality-cache/richmond/pdfs/FY_2025_Adopted_Annual_Fiscal_Plan_-_Web_Version_V1_3.pdf"

pdf = pdfplumber.open(str(PDF_PATH))
total = len(pdf.pages)
print(f"Total pages: {total}\n")

# Scan every page quickly for lines/rects and dollar figures
table_pages = []
for i in range(total):
    page = pdf.pages[i]
    pnum = i + 1

    h_lines = sum(1 for l in (page.lines or []) if abs(float(l["top"]) - float(l["bottom"])) < 2)
    v_lines = sum(1 for l in (page.lines or []) if abs(float(l["top"]) - float(l["bottom"])) >= 2)
    rects = len(page.rects or [])

    # Quick text check
    text = ""
    try:
        text = page.extract_text() or ""
    except:
        pass

    has_dollar = bool(re.search(r'\$[\d,]+', text))
    has_numbers = len(re.findall(r'\d{1,3}(?:,\d{3})+', text))

    # Count lines that look like they're tabular data
    lines = text.split('\n')
    lines_with_multiple_numbers = sum(1 for l in lines if len(re.findall(r'\d{1,3}(?:,\d{3})+', l)) >= 2)

    if h_lines > 3 or (lines_with_multiple_numbers >= 3):
        marker = "***" if h_lines > 3 else "   "
        table_pages.append(pnum)
        if len(table_pages) <= 60:  # Print first 60
            print(f"{marker} p.{pnum:3d}: H_lines={h_lines}, V_lines={v_lines}, rects={rects}, "
                  f"$={has_dollar}, numbers={has_numbers}, tabular_lines={lines_with_multiple_numbers}")
            # Show first tabular-looking line
            for l in lines:
                if len(re.findall(r'\d{1,3}(?:,\d{3})+', l)) >= 2:
                    print(f"          | {l[:120]}")
                    break

print(f"\n\nTotal pages with potential tables: {len(table_pages)}")
print(f"Page numbers: {table_pages[:80]}")
pdf.close()
