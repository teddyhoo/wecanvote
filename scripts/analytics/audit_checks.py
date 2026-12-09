from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path
from typing import Iterable

try:
    import pdfplumber  # type: ignore
except ImportError:
    pdfplumber = None


FIELDNAMES = [
    "doc_name",
    "page",
    "fund",
    "department",
    "account_code",
    "line_item",
    "row_type",
    "group_key",
    "prior_amt",
    "current_amt",
    "proposed_amt",
    "transfer_direction",
    "counterparty_fund",
]

# Matches numbers like $1,234,567.89, (45,000), -12,300, or 0.00
NUM_TOKEN_RE = re.compile(r"^\(?\$?-?\d[\d,]*(?:\.\d+)?\)?$")
FUND_RE = re.compile(r"^(?:Fund\s+\d+|General Fund|Enterprise Fund|Capital Projects Fund|Special Revenue Fund)\b.*$", re.I)
DEPT_RE = re.compile(r"^(?:Department|Dept\.?|Division)\s*[:\-–]\s*(.+)$", re.I)
ACCT_PREFIX_RE = re.compile(r"^(\d{3,8}(?:-\d{1,4})?)\s+(.+)$")
SUBTOTAL_RE = re.compile(r"\b(?:subtotal|sub-total|net\s+(?:revenues|expenditures|operating))\b", re.I)
TOTAL_RE = re.compile(r"\b(?:total\s+(?:fund|department|dept|division|expenditures|revenues|appropriations|budget)|grand\s+total)\b", re.I)
XFER_IN_RE = re.compile(r"\b(?:transfer(?:s)?\s+in|operating\s+transfer\s+from|interfund\s+inflow)\b", re.I)
XFER_OUT_RE = re.compile(r"\b(?:transfer(?:s)?\s+out|operating\s+transfer\s+to|interfund\s+outflow)\b", re.I)
COUNTERPARTY_RE = re.compile(r"\b(?:from|to)\s+((?:the\s+)?[A-Z][A-Za-z0-9 &/-]{2,40}?)(?:\s+Fund|\s*$)")


def normalize_num_str(tok: str) -> str:
    t = tok.strip()
    if t in {"", "-", "—", "N/A", "n/a"}:
        return "0"
    neg = t.startswith("(") and t.endswith(")")
    cleaned = t.strip("()$").replace(",", "")
    if neg and not cleaned.startswith("-"):
        cleaned = "-" + cleaned
    return cleaned


def classify_row_type(label: str) -> str:
    if TOTAL_RE.search(label):
        return "total"
    if SUBTOTAL_RE.search(label):
        return "subtotal"
    return "item"


def detect_transfer(label: str) -> tuple[str, str]:
    xfer_dir = ""
    if XFER_OUT_RE.search(label):
        xfer_dir = "out"
    elif XFER_IN_RE.search(label):
        xfer_dir = "in"

    counterparty = ""
    if xfer_dir:
        m = COUNTERPARTY_RE.search(label)
        if m:
            counterparty = m.group(1).strip()
    return xfer_dir, counterparty


def extract_account_and_label(raw_label: str) -> tuple[str, str]:
    s = " ".join(raw_label.split()).strip(" .:-–")
    m = ACCT_PREFIX_RE.match(s)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return "", s


def extract_amounts_from_right(tokens: list[str], num_cols: int = 3) -> tuple[str, list[str]]:
    """
    Given whitespace-separated tokens on a line, peel numeric tokens from the right
    (up to `num_cols`) and return (left_label_text, [prior, current, proposed]).
    """
    nums_rev: list[str] = []
    idx = len(tokens) - 1
    while idx >= 0 and len(nums_rev) < num_cols:
        tok = tokens[idx]
        if NUM_TOKEN_RE.match(tok):
            nums_rev.append(normalize_num_str(tok))
            idx -= 1
        elif tok in {"-", "—"} and len(tokens[: idx + 1]) > 1:
            nums_rev.append("0")
            idx -= 1
        else:
            break

    label = " ".join(tokens[: idx + 1]).strip()
    nums = list(reversed(nums_rev))
    # Pad on the left with empty/zero if fewer than num_cols numbers appeared
    while len(nums) < num_cols:
        nums.insert(0, "")
    return label, nums


def parse_lines_to_rows(
    lines: Iterable[tuple[str, str]],  # (page_label, line_text)
    doc_name: str,
    num_cols: int = 3,
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    current_fund = ""
    current_dept = ""
    group_counter = 0
    current_group = ""

    for page, raw_line in lines:
        line = " ".join(raw_line.split()).strip()
        if not line:
            continue

        # Update context headers if encountered
        if FUND_RE.match(line) and len(line.split()) <= 10 and not re.search(r"\d[\d,]{2,}$", line):
            current_fund = line
            group_counter += 1
            current_group = f"{current_fund or 'GENERAL'}::{current_dept or 'ALL'}::{group_counter}"
            continue

        dept_match = DEPT_RE.match(line)
        if dept_match:
            current_dept = dept_match.group(1).strip()
            group_counter += 1
            current_group = f"{current_fund or 'GENERAL'}::{current_dept}::{group_counter}"
            continue

        tokens = line.split()
        label_part, amounts = extract_amounts_from_right(tokens, num_cols=num_cols)

        # Require at least 2 numeric columns on a line to treat it as a budget table row
        non_empty_amts = [a for a in amounts if a != ""]
        if len(non_empty_amts) < 2 or not label_part:
            continue

        if not current_group:
            group_counter += 1
            current_group = f"{current_fund or 'GENERAL'}::{current_dept or 'ALL'}::{group_counter}"

        acct, clean_label = extract_account_and_label(label_part)
        row_type = classify_row_type(clean_label)
        xfer_dir, counterparty = detect_transfer(clean_label)

        prior_amt, current_amt, proposed_amt = (
            amounts[0] if len(amounts) > 0 else "",
            amounts[1] if len(amounts) > 1 else "",
            amounts[2] if len(amounts) > 2 else "",
        )

        rows.append(
            {
                "doc_name": doc_name,
                "page": page,
                "fund": current_fund,
                "department": current_dept,
                "account_code": acct,
                "line_item": clean_label,
                "row_type": row_type,
                "group_key": current_group,
                "prior_amt": prior_amt,
                "current_amt": current_amt,
                "proposed_amt": proposed_amt,
                "transfer_direction": xfer_dir,
                "counterparty_fund": counterparty,
            }
        )

        if row_type == "total":
            group_counter += 1
            current_group = f"{current_fund or 'GENERAL'}::{current_dept or 'ALL'}::{group_counter}"

    return rows


def iter_txt_lines(txt_path: Path) -> Iterable[tuple[str, str]]:
    page = "1"
    with txt_path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            # Support optional form-feed or page markers like "--- PAGE 12 ---"
            if "\f" in line:
                for part in line.split("\f"):
                    yield page, part
                    page = str(int(page) + 1) if page.isdigit() else page
                continue
            pm = re.match(r"^\s*-{2,}\s*PAGE\s+(\d+)\s*-{2,}\s*$", line, re.I)
            if pm:
                page = pm.group(1)
                continue
            yield page, line


def iter_pdf_lines(pdf_path: Path) -> Iterable[tuple[str, str]]:
    if pdfplumber is None:
        raise RuntimeError("pdfplumber is not installed. Run `pip install pdfplumber` or parse .txt files.")
    with pdfplumber.open(pdf_path) as pdf:
        for idx, p in enumerate(pdf.pages, start=1):
            # Try structured tables first; fall back to layout-preserving text extraction
            tables = p.extract_tables() or []
            emitted_table_row = False
            for tbl in tables:
                for r in tbl:
                    cells = [c.strip() if c else "" for c in r]
                    joined = "  ".join(c for c in cells if c)
                    if joined:
                        emitted_table_row = True
                        yield str(idx), joined
            if not emitted_table_row:
                txt = p.extract_text(layout=True) or ""
                for line in txt.splitlines():
                    yield str(idx), line


def collect_rows(input_dir: Path, num_cols: int = 3) -> list[dict[str, str]]:
    all_rows: list[dict[str, str]] = []
    files = sorted(
        [p for p in input_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".txt", ".pdf"}],
        key=lambda p: str(p).lower(),
    )
    for path in files:
        if path.suffix.lower() == ".txt":
            lines = iter_txt_lines(path)
        else:
            lines = iter_pdf_lines(path)
        all_rows.extend(parse_lines_to_rows(lines, doc_name=path.name, num_cols=num_cols))
    return all_rows


def write_csv(rows: list[dict[str, str]], out_csv: Path) -> None:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract municipal budget tables into normalized CSV.")
    parser.add_argument("input_dir", type=Path, help="Directory containing .txt or .pdf budget files")
    parser.add_argument("output_csv", type=Path, help="Path for normalized output CSV")
    parser.add_argument(
        "--num-cols",
        type=int,
        default=3,
        help="Number of trailing numeric amount columns per line (default: 3 -> prior, current, proposed)",
    )
    args = parser.parse_args()

    rows = collect_rows(args.input_dir, num_cols=args.num_cols)
    write_csv(rows, args.output_csv)
    print(f"Wrote {len(rows)} normalized rows to {args.output_csv}")


if __name__ == "__main__":
    main()