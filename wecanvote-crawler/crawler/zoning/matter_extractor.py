"""Extract structured zoning fields from parsed PDF text using regex patterns.

Confidence scoring: each extracted field contributes to a 0–1 confidence
score reflecting how much structured data we could recover.
"""
from __future__ import annotations

import re
import logging
from typing import Any, Optional

from crawler.zoning.schemas import (
    Applicant,
    DocumentRef,
    Property,
    ZoningEvent,
    ZoningMatter,
    ParsedDocument,
    REQUEST_TYPES,
)

log = logging.getLogger(__name__)

# ── Regex patterns ───────────────────────────────────────────────────────────

_RE_MATTER_ID = re.compile(
    r"(?:case|application|matter|docket|file|petition|item)\s*"
    r"(?:no|number|num|#|id)\s*[:.]?\s*([\w\-\/\.]+)",
    re.IGNORECASE,
)

_RE_APPLICANT = re.compile(
    r"(?:applicant|petitioner|owner|developer)\s*[:.]?\s*(.+?)(?:\n|$)",
    re.IGNORECASE,
)

_RE_REPRESENTATIVE = re.compile(
    r"(?:representative|agent|attorney|contact)\s*[:.]?\s*(.+?)(?:\n|$)",
    re.IGNORECASE,
)

_RE_PROPERTY_ADDRESS = re.compile(
    r"(?:property\s*address|site\s*(?:address|location)|"
    r"locat(?:ed|ion)\s*(?:at|:)|street\s*address)\s*[:.]?\s*(.+?)(?:\n|$)",
    re.IGNORECASE,
)

_RE_PARCEL_ID = re.compile(
    r"(?:parcel\s*(?:id|number|#|no)|tax\s*(?:map|id|parcel)|"
    r"gpin|pin)\s*[:.]?\s*([\w\-\.]+)",
    re.IGNORECASE,
)

_RE_CURRENT_ZONING = re.compile(
    r"(?:current|existing|present)\s*zon(?:ing|e)\s*[:.]?\s*(\S+)",
    re.IGNORECASE,
)

_RE_PROPOSED_ZONING = re.compile(
    r"(?:proposed|requested|new)\s*zon(?:ing|e)\s*[:.]?\s*(\S+)",
    re.IGNORECASE,
)

_RE_ACREAGE = re.compile(
    r"(?:acreage|area|size|acres)\s*[:.]?\s*([\d,.]+)\s*(?:acres?|ac\.?)?",
    re.IGNORECASE,
)

_RE_VOTE_PATTERN = re.compile(
    r"(?:passed|approved|denied|rejected|vote|voted|motion)\s+.*?(\d{1,2})\s*[-–—]\s*(\d{1,2})(?:\s*[-–—]\s*(\d{1,2}))?",
    re.IGNORECASE,
)

_RE_UNANIMOUS = re.compile(
    r"(?:approved|passed|adopted)\s+unanimously",
    re.IGNORECASE,
)

_RE_DATE = re.compile(
    r"(?:January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\s+\d{1,2},?\s+\d{4}|"
    r"\d{1,2}/\d{1,2}/\d{4}|"
    r"\d{4}-\d{2}-\d{2}",
    re.IGNORECASE,
)

# Request type detection: priority-ordered
_REQUEST_TYPE_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("rezoning", re.compile(r"\brezon(?:ing|e)\b", re.I)),
    ("special_use_permit", re.compile(r"\bspecial\s+(?:use|exception)\s*(?:permit)?\b", re.I)),
    ("conditional_use_permit", re.compile(r"\bconditional\s+use\s*(?:permit)?\b", re.I)),
    ("variance", re.compile(r"\bvariance\b", re.I)),
    ("site_plan", re.compile(r"\bsite\s+plan\b", re.I)),
    ("subdivision", re.compile(r"\bsubdivision\b", re.I)),
    ("text_amendment", re.compile(r"\btext\s+amendment\b", re.I)),
    ("annexation", re.compile(r"\bannexation\b", re.I)),
    ("planned_unit_development", re.compile(r"\b(?:pud|planned\s+unit)\b", re.I)),
    ("proffer_amendment", re.compile(r"\bproffer\b", re.I)),
]

# Conditions extraction: numbered/bulleted lists after conditions header
_RE_CONDITION_ITEM = re.compile(
    r"(?:^|\n)\s*(?:\d+[.)]\s*|[•\-\*]\s*|[a-z][.)]\s*)(.+?)(?=\n\s*(?:\d+[.)]\s|[•\-\*]\s|[a-z][.)]\s|$))",
    re.DOTALL,
)


# ── Confidence weights ───────────────────────────────────────────────────────

_CONFIDENCE_WEIGHTS = {
    "matter_id": 0.30,
    "request_type": 0.20,
    "applicant": 0.15,
    "address": 0.15,
    "vote": 0.10,
    "conditions": 0.10,
}


# ── Main extraction ─────────────────────────────────────────────────────────

def extract_matter(
    parsed: ParsedDocument,
    *,
    entity_name: str = "",
    entity_state: str = "",
    entity_census_id: str = "",
    source_meeting_date: str = "",
    source_body: str = "",
    source_meeting_url: str = "",
) -> Optional[ZoningMatter]:
    """Extract a ZoningMatter from a parsed document.

    Returns None if no meaningful zoning data could be extracted.
    """
    text = parsed.full_text
    if not text or len(text.strip()) < 100:
        return None

    confidence = 0.0
    fields_found: dict[str, bool] = {}

    # ── Matter ID ────────────────────────────────────────────────────
    matter_id = ""
    m = _RE_MATTER_ID.search(text)
    if m:
        matter_id = m.group(1).strip()
        confidence += _CONFIDENCE_WEIGHTS["matter_id"]
        fields_found["matter_id"] = True

    # ── Request type ─────────────────────────────────────────────────
    request_type = "other"
    for rtype, pattern in _REQUEST_TYPE_PATTERNS:
        if pattern.search(text):
            request_type = rtype
            confidence += _CONFIDENCE_WEIGHTS["request_type"]
            fields_found["request_type"] = True
            break

    # ── Applicant ────────────────────────────────────────────────────
    applicant = Applicant()
    applicant_section = parsed.sections.get("applicant", "")
    search_text = applicant_section or text[:3000]

    m = _RE_APPLICANT.search(search_text)
    if m:
        applicant.name = _clean_field(m.group(1))
        confidence += _CONFIDENCE_WEIGHTS["applicant"]
        fields_found["applicant"] = True

    m = _RE_REPRESENTATIVE.search(search_text)
    if m:
        applicant.representative = _clean_field(m.group(1))

    # ── Property ─────────────────────────────────────────────────────
    prop = Property()
    property_section = parsed.sections.get("property", "")
    search_text = property_section or text[:3000]

    m = _RE_PROPERTY_ADDRESS.search(search_text)
    if m:
        prop.address = _clean_field(m.group(1))
        confidence += _CONFIDENCE_WEIGHTS["address"]
        fields_found["address"] = True

    m = _RE_PARCEL_ID.search(search_text)
    if m:
        prop.parcel_id = m.group(1).strip()

    zoning_section = parsed.sections.get("zoning_information", "")
    zoning_text = zoning_section or text

    m = _RE_CURRENT_ZONING.search(zoning_text)
    if m:
        prop.current_zoning = m.group(1).strip()

    m = _RE_PROPOSED_ZONING.search(zoning_text)
    if m:
        prop.proposed_zoning = m.group(1).strip()

    m = _RE_ACREAGE.search(search_text)
    if m:
        try:
            prop.acreage = float(m.group(1).replace(",", ""))
        except ValueError:
            pass

    # ── Vote ─────────────────────────────────────────────────────────
    vote: Optional[dict[str, int]] = None
    if _RE_UNANIMOUS.search(text):
        vote = {"ayes": 0, "nays": 0, "abstentions": 0}  # ayes unknown
        confidence += _CONFIDENCE_WEIGHTS["vote"]
        fields_found["vote"] = True
    else:
        m = _RE_VOTE_PATTERN.search(text)
        if m:
            ayes = int(m.group(1))
            nays = int(m.group(2))
            abstentions = int(m.group(3)) if m.group(3) else 0
            vote = {"ayes": ayes, "nays": nays, "abstentions": abstentions}
            confidence += _CONFIDENCE_WEIGHTS["vote"]
            fields_found["vote"] = True

    # ── Conditions ───────────────────────────────────────────────────
    conditions: list[str] = []
    conditions_section = parsed.sections.get("conditions", "")
    if conditions_section:
        for cm in _RE_CONDITION_ITEM.finditer(conditions_section):
            cond = _clean_field(cm.group(1))
            if len(cond) > 10:  # Skip very short fragments
                conditions.append(cond)
        if conditions:
            confidence += _CONFIDENCE_WEIGHTS["conditions"]
            fields_found["conditions"] = True

    # ── Description ──────────────────────────────────────────────────
    description = _extract_description(parsed, request_type)

    # ── Outcome ──────────────────────────────────────────────────────
    outcome = _infer_outcome(text)

    # ── Action type ──────────────────────────────────────────────────
    action_type = _infer_action_type(text)

    # ── Skip if nothing meaningful found ─────────────────────────────
    if confidence < 0.15 and not matter_id and request_type == "other":
        return None

    # ── Assemble ─────────────────────────────────────────────────────
    if not matter_id:
        # Generate a synthetic ID from available info
        import hashlib
        hash_input = f"{entity_name}:{prop.address}:{request_type}:{source_meeting_date}"
        matter_id = f"SYNTH-{hashlib.md5(hash_input.encode()).hexdigest()[:8].upper()}"

    event = ZoningEvent(
        date=source_meeting_date,
        body=source_body,
        action_type=action_type,
        description=description[:500] if description else "",
        outcome=outcome,
        vote=vote,
        conditions=conditions,
        documents=[DocumentRef(
            url=parsed.source_url,
            title=parsed.metadata.get("Title", ""),
            doc_type="staff_report" if "staff_report" in parsed.sections else "unknown",
        )],
        source_meeting_url=source_meeting_url,
        source_pdf_url=parsed.source_url,
    )

    matter = ZoningMatter(
        matter_id=matter_id,
        entity={"name": entity_name, "state": entity_state, "census_id": entity_census_id},
        request_type=request_type,
        applicant=applicant,
        property=prop,
        description=description,
        events=[event],
        first_seen_date=source_meeting_date,
        last_action_date=source_meeting_date,
        extraction_confidence=min(confidence, 1.0),
    )

    log.debug(
        "Extracted matter %s (type=%s, confidence=%.2f, fields=%s)",
        matter_id, request_type, confidence, list(fields_found.keys()),
    )
    return matter


# ── Helpers ──────────────────────────────────────────────────────────────────

def _clean_field(text: str) -> str:
    """Clean extracted field text: strip whitespace, collapse spaces."""
    text = re.sub(r"\s+", " ", text).strip()
    # Remove trailing punctuation artifacts
    text = text.rstrip(":;,.")
    return text[:200]


def _extract_description(parsed: ParsedDocument, request_type: str) -> str:
    """Build a description from available sections."""
    # Prefer background section, then findings, then first 500 chars
    for section_name in ("background", "findings", "staff_report"):
        section = parsed.sections.get(section_name, "")
        if section and len(section) > 50:
            return _clean_field(section[:500])

    # Fallback: first substantial paragraph
    text = parsed.full_text
    paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 50]
    if paragraphs:
        return _clean_field(paragraphs[0][:500])

    return ""


def _infer_outcome(text: str) -> str:
    """Infer the action outcome from document text."""
    lower = text.lower()

    outcome_patterns = [
        ("approved", r"\b(?:approved|granted|adopted)\b"),
        ("denied", r"\b(?:denied|rejected|disapproved)\b"),
        ("deferred", r"\b(?:deferred|continued|postponed|tabled)\b"),
        ("withdrawn", r"\b(?:withdrawn|withdrew)\b"),
        ("recommended_approval", r"\brecommend(?:s|ed)?\s+(?:for\s+)?approval\b"),
        ("recommended_denial", r"\brecommend(?:s|ed)?\s+(?:for\s+)?denial\b"),
    ]

    # Check recommendation section first
    rec_section = ""
    rec_match = re.search(
        r"(?:recommendation|motion|action)\s*[:.]?\s*(.{10,300})",
        lower,
    )
    if rec_match:
        rec_section = rec_match.group(1)

    search_text = rec_section if rec_section else lower[-2000:]

    for outcome, pattern in outcome_patterns:
        if re.search(pattern, search_text, re.I):
            return outcome

    return ""


def _infer_action_type(text: str) -> str:
    """Infer the type of action from document text."""
    lower = text.lower()

    if re.search(r"\bpublic\s+hearing\b", lower):
        return "public_hearing"
    if re.search(r"\bwork\s+session\b", lower):
        return "work_session"
    if re.search(r"\bfirst\s+reading\b", lower):
        return "first_reading"
    if re.search(r"\bsecond\s+reading\b", lower):
        return "second_reading"
    if re.search(r"\brecommendation\b", lower):
        return "recommendation"

    return "other"
