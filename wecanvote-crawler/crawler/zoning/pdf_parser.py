"""Parse zoning PDFs using pdfplumber for text and table extraction.

Detects common sections in staff reports, meeting minutes, and
zoning documents via regex header patterns.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from crawler.zoning.schemas import ParsedDocument

log = logging.getLogger(__name__)

# Section header patterns (case-insensitive)
_SECTION_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("staff_report", re.compile(
        r"(?:^|\n)\s*(STAFF\s+REPORT|STAFF\s+ANALYSIS|STAFF\s+SUMMARY)\s*\n",
        re.IGNORECASE,
    )),
    ("recommendation", re.compile(
        r"(?:^|\n)\s*(RECOMMENDATION|STAFF\s+RECOMMENDATION|MOTION)\s*[:.]?\s*\n",
        re.IGNORECASE,
    )),
    ("conditions", re.compile(
        r"(?:^|\n)\s*(CONDITIONS?\s+(?:OF\s+)?APPROVAL|STIPULATIONS?|PROFFERS?)\s*[:.]?\s*\n",
        re.IGNORECASE,
    )),
    ("applicant", re.compile(
        r"(?:^|\n)\s*(APPLICANT\s+INFORMATION|APPLICANT|PETITIONER|OWNER)\s*[:.]?\s*\n",
        re.IGNORECASE,
    )),
    ("property", re.compile(
        r"(?:^|\n)\s*(PROPERTY\s+INFORMATION|PROPERTY\s+DESCRIPTION|"
        r"SITE\s+(?:INFORMATION|DESCRIPTION|LOCATION)|LOCATION)\s*[:.]?\s*\n",
        re.IGNORECASE,
    )),
    ("findings", re.compile(
        r"(?:^|\n)\s*(FINDINGS?\s+(?:OF\s+FACT)?|ANALYSIS|DISCUSSION)\s*[:.]?\s*\n",
        re.IGNORECASE,
    )),
    ("background", re.compile(
        r"(?:^|\n)\s*(BACKGROUND|HISTORY|OVERVIEW|INTRODUCTION|SUMMARY)\s*[:.]?\s*\n",
        re.IGNORECASE,
    )),
    ("public_comment", re.compile(
        r"(?:^|\n)\s*(PUBLIC\s+(?:COMMENT|HEARING|INPUT)|"
        r"CITIZEN\s+(?:COMMENT|INPUT))\s*[:.]?\s*\n",
        re.IGNORECASE,
    )),
    ("zoning_information", re.compile(
        r"(?:^|\n)\s*(ZONING\s+(?:INFORMATION|CLASSIFICATION|ANALYSIS)|"
        r"CURRENT\s+ZONING|PROPOSED\s+ZONING)\s*[:.]?\s*\n",
        re.IGNORECASE,
    )),
]


def parse_pdf(
    local_path: str | Path,
    source_url: str = "",
) -> ParsedDocument:
    """Parse a PDF file and extract text, tables, and sections.

    Args:
        local_path: Path to the PDF file on disk.
        source_url: Original URL the PDF was downloaded from.

    Returns:
        ParsedDocument with extracted content.
    """
    local_path = Path(local_path)

    if not local_path.exists():
        return ParsedDocument(
            source_url=source_url,
            local_path=str(local_path),
            full_text="",
            parse_error=f"File not found: {local_path}",
        )

    try:
        import pdfplumber
    except ImportError:
        return ParsedDocument(
            source_url=source_url,
            local_path=str(local_path),
            full_text="",
            parse_error="pdfplumber not installed",
        )

    try:
        with pdfplumber.open(str(local_path)) as pdf:
            # Check for encryption (attribute name varies by pdfplumber version)
            is_locked = getattr(pdf, "is_locked", False)
            if not is_locked and hasattr(pdf, "doc"):
                is_locked = getattr(pdf.doc, "is_extractable", True) is False
            if is_locked:
                return ParsedDocument(
                    source_url=source_url,
                    local_path=str(local_path),
                    full_text="",
                    is_encrypted=True,
                    parse_error="PDF is encrypted/locked",
                )

            page_texts: list[str] = []
            all_tables: list[list[list[str]]] = []
            metadata: dict[str, Any] = {}

            if pdf.metadata:
                metadata = {
                    k: str(v)[:200]
                    for k, v in pdf.metadata.items()
                    if v is not None
                }

            for page in pdf.pages:
                text = page.extract_text() or ""
                page_texts.append(text)

                tables = page.extract_tables() or []
                for table in tables:
                    cleaned = [
                        [str(cell).strip() if cell else "" for cell in row]
                        for row in table
                        if row
                    ]
                    if cleaned:
                        all_tables.append(cleaned)

            full_text = "\n\n".join(page_texts)

            # Check for image-only PDF (empty text extraction)
            is_image_only = len(full_text.strip()) < 50 and len(pdf.pages) > 0

            # Detect sections
            sections = _detect_sections(full_text)

            return ParsedDocument(
                source_url=source_url,
                local_path=str(local_path),
                full_text=full_text,
                sections=sections,
                tables=all_tables,
                page_count=len(pdf.pages),
                metadata=metadata,
                is_image_only=is_image_only,
            )

    except Exception as exc:
        log.warning("Failed to parse PDF %s: %s", local_path, exc)
        return ParsedDocument(
            source_url=source_url,
            local_path=str(local_path),
            full_text="",
            parse_error=str(exc),
        )


def _detect_sections(text: str) -> dict[str, str]:
    """Detect and extract named sections from document text.

    Finds section headers and extracts text between consecutive headers.
    """
    if not text:
        return {}

    # Find all section header positions
    found: list[tuple[str, int, int]] = []  # (name, header_start, content_start)

    for name, pattern in _SECTION_PATTERNS:
        for m in pattern.finditer(text):
            found.append((name, m.start(), m.end()))

    if not found:
        return {}

    # Sort by position in text
    found.sort(key=lambda x: x[1])

    # Extract text between consecutive headers
    sections: dict[str, str] = {}
    for i, (name, _header_start, content_start) in enumerate(found):
        if i + 1 < len(found):
            end = found[i + 1][1]
        else:
            # Last section extends to end of text (capped at 5000 chars)
            end = min(content_start + 5000, len(text))

        section_text = text[content_start:end].strip()
        # Keep the first occurrence of each section name
        if name not in sections and section_text:
            sections[name] = section_text

    return sections
