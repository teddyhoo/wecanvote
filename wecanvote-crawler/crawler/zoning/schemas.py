"""Data models for zoning document analysis."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class DocumentRef:
    """Reference to a source document."""

    url: str
    title: str = ""
    doc_type: str = ""  # staff_report, minutes, agenda, ordinance, resolution


@dataclass
class ZoningEvent:
    """A single action on a zoning matter at a specific meeting."""

    date: str  # ISO 8601 YYYY-MM-DD
    body: str  # e.g. "Planning Commission"
    action_type: str  # public_hearing, work_session, vote, deferral, withdrawal
    description: str = ""
    outcome: str = ""  # approved, denied, deferred, withdrawn, continued, tabled
    vote: Optional[dict[str, int]] = None  # {"ayes": 5, "nays": 2, "abstentions": 0}
    conditions: list[str] = field(default_factory=list)
    compliance_notes: str = ""
    documents: list[DocumentRef] = field(default_factory=list)
    source_meeting_url: str = ""
    source_pdf_url: str = ""

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "date": self.date,
            "body": self.body,
            "action_type": self.action_type,
            "description": self.description,
            "outcome": self.outcome,
        }
        if self.vote:
            d["vote"] = self.vote
        if self.conditions:
            d["conditions"] = self.conditions
        if self.compliance_notes:
            d["compliance_notes"] = self.compliance_notes
        if self.documents:
            d["documents"] = [
                {"url": r.url, "title": r.title, "doc_type": r.doc_type}
                for r in self.documents
            ]
        if self.source_meeting_url:
            d["source_meeting_url"] = self.source_meeting_url
        if self.source_pdf_url:
            d["source_pdf_url"] = self.source_pdf_url
        return d


@dataclass
class Applicant:
    """Applicant information for a zoning matter."""

    name: str = ""
    address: str = ""
    representative: str = ""
    representative_firm: str = ""

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {}
        if self.name:
            d["name"] = self.name
        if self.address:
            d["address"] = self.address
        if self.representative:
            d["representative"] = self.representative
        if self.representative_firm:
            d["representative_firm"] = self.representative_firm
        return d


@dataclass
class Property:
    """Property information for a zoning matter."""

    address: str = ""
    parcel_id: str = ""
    current_zoning: str = ""
    proposed_zoning: str = ""
    acreage: Optional[float] = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {}
        if self.address:
            d["address"] = self.address
        if self.parcel_id:
            d["parcel_id"] = self.parcel_id
        if self.current_zoning:
            d["current_zoning"] = self.current_zoning
        if self.proposed_zoning:
            d["proposed_zoning"] = self.proposed_zoning
        if self.acreage is not None:
            d["acreage"] = self.acreage
        return d


@dataclass
class ZoningMatter:
    """A complete zoning matter with its full event timeline."""

    matter_id: str
    alternate_ids: list[str] = field(default_factory=list)
    entity: dict[str, str] = field(default_factory=dict)  # name, state, census_id
    request_type: str = "other"  # rezoning, variance, special_use_permit, etc.
    applicant: Applicant = field(default_factory=Applicant)
    property: Property = field(default_factory=Property)
    description: str = ""
    events: list[ZoningEvent] = field(default_factory=list)
    current_status: str = "pending"  # pending, approved, denied, withdrawn, deferred
    first_seen_date: str = ""
    last_action_date: str = ""
    extraction_confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "matter_id": self.matter_id,
            "alternate_ids": self.alternate_ids,
            "entity": self.entity,
            "request_type": self.request_type,
            "applicant": self.applicant.to_dict(),
            "property": self.property.to_dict(),
            "description": self.description,
            "events": [e.to_dict() for e in self.events],
            "current_status": self.current_status,
            "first_seen_date": self.first_seen_date,
            "last_action_date": self.last_action_date,
            "extraction_confidence": round(self.extraction_confidence, 2),
        }


@dataclass
class ParsedDocument:
    """Result of parsing a single PDF."""

    source_url: str
    local_path: str
    full_text: str
    sections: dict[str, str] = field(default_factory=dict)
    tables: list[list[list[str]]] = field(default_factory=list)
    page_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)
    is_image_only: bool = False
    is_encrypted: bool = False
    parse_error: str = ""


# ── Request type constants ───────────────────────────────────────────────────

REQUEST_TYPES = [
    "rezoning",
    "variance",
    "special_use_permit",
    "conditional_use_permit",
    "site_plan",
    "subdivision",
    "text_amendment",
    "annexation",
    "planned_unit_development",
    "overlay_district",
    "proffer_amendment",
    "other",
]

# ── Action type constants ────────────────────────────────────────────────────

ACTION_TYPES = [
    "public_hearing",
    "work_session",
    "vote",
    "first_reading",
    "second_reading",
    "deferral",
    "withdrawal",
    "recommendation",
    "other",
]

# ── Outcome constants ────────────────────────────────────────────────────────

OUTCOMES = [
    "approved",
    "denied",
    "deferred",
    "withdrawn",
    "continued",
    "tabled",
    "recommended_approval",
    "recommended_denial",
    "other",
]
