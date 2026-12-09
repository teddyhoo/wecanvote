#!/usr/bin/env python3
"""Post-process existing budget-table HTML files to add clickable links to source PDFs."""

import os
import re
import html
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = ROOT / "budget-table-extracts"

def process_html_file(html_path: Path):
    """Add PDF links to an existing budget-tables HTML file.

    Uses regex on whole-file text to handle the h2/file-meta ordering
    (the h2 comes before the file-meta div that contains the path).
    """
    text = html_path.read_text(encoding="utf-8")

    # Step 0: Strip any existing links from a previous run so this is idempotent.
    # Remove <a ...>...</a> wrappers from h3 page refs (keep inner text)
    text = re.sub(
        r'(<h3 id="table-\d+">)<a [^>]+>(Page\s+\d+/\d+)</a>',
        r'\1\2',
        text
    )
    # Remove <a ...>...</a> wrappers from h2 Source lines (keep inner text)
    text = re.sub(
        r'(<h2>Source:\s*)<a [^>]+>(.+?)</a>(</h2>)',
        r'\1\2\3',
        text
    )

    # Step 1: Find all file-header blocks and linkify the h2 Source lines.
    # Each block: <div class="file-header">\n  <h2>Source: NAME</h2>\n  <div class="file-meta">PATH &mdash; N pages scanned</div>\n</div>
    def linkify_header(m):
        h2_line = m.group(1)   # e.g. "  <h2>Source: FILENAME.pdf</h2>"
        meta_line = m.group(2) # e.g. '  <div class="file-meta">/full/path.pdf &mdash; 36 pages scanned</div>'

        # Extract full path from file-meta
        path_match = re.search(r'class="file-meta">(.+?)\s*&mdash;', meta_line)
        if not path_match:
            return m.group(0)  # no change
        full_path = path_match.group(1).strip()
        try:
            rel = os.path.relpath(full_path, str(html_path.parent))
        except ValueError:
            rel = full_path
        pdf_link = quote(rel, safe="/")

        # Extract filename from h2
        name_match = re.search(r'<h2>Source:\s*(.+?)</h2>', h2_line)
        if not name_match or "<a " in h2_line:
            return m.group(0)
        filename = name_match.group(1)
        new_h2 = f'  <h2>Source: <a href="{pdf_link}" target="_blank" style="color:#fff;text-decoration:underline">{filename}</a></h2>'
        return m.group(0).replace(h2_line, new_h2)

    text = re.sub(
        r'(<h2>Source:.+?</h2>)\n(\s*<div class="file-meta">.+?</div>)',
        linkify_header,
        text
    )

    # Step 2: Build a map of line positions → PDF relative paths.
    # We need to know which PDF each Page h3 belongs to.
    # Re-parse after step 1 modifications.
    current_pdf_rel = None
    lines = text.split("\n")
    new_lines = []

    for line in lines:
        # Update current PDF from file-meta lines
        meta_match = re.search(
            r'<div class="file-meta">(.+?)\s*&mdash;\s*\d+\s*pages?\s*scanned</div>',
            line
        )
        if meta_match:
            full_path = meta_match.group(1).strip()
            try:
                rel = os.path.relpath(full_path, str(html_path.parent))
            except ValueError:
                rel = full_path
            current_pdf_rel = quote(rel, safe="/")
            new_lines.append(line)
            continue

        # Linkify Page X/Y in h3 tags
        page_match = re.search(
            r'(<h3 id="table-\d+">)(Page\s+(\d+)/\d+)(\s*&mdash;.+</h3>)',
            line
        )
        if page_match and current_pdf_rel and "<a " not in line:
            prefix = page_match.group(1)
            page_text = page_match.group(2)
            page_num = page_match.group(3)
            suffix = page_match.group(4)
            linked = f'{prefix}<a href="{current_pdf_rel}#page={page_num}" target="_blank">{page_text}</a>{suffix}'
            new_lines.append(linked)
            continue

        new_lines.append(line)

    result = "\n".join(new_lines)
    html_path.write_text(result, encoding="utf-8")


def main():
    html_files = sorted(OUTPUT_DIR.glob("*-budget-tables.html"))
    print(f"Found {len(html_files)} HTML files to process")

    for hf in html_files:
        name = hf.name
        process_html_file(hf)
        print(f"  ✓ {name}")

    print(f"\nDone — {len(html_files)} files updated with PDF links.")


if __name__ == "__main__":
    main()
