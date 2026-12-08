"""Tests for the ontology loader and ontology-driven classification."""
from __future__ import annotations

import pytest

from crawler.zoning_crawl.ontology import (
    classify_by_ontology,
    get_body_canonical,
    get_document_type_patterns,
    get_request_type,
)


class TestGetDocumentTypePatterns:
    """Tests for get_document_type_patterns()."""

    def test_returns_non_empty_list(self):
        patterns = get_document_type_patterns()
        assert len(patterns) > 0

    def test_sorted_by_priority_descending(self):
        patterns = get_document_type_patterns()
        priorities = [p[2] for p in patterns]
        assert priorities == sorted(priorities, reverse=True)

    def test_each_entry_is_tuple_of_three(self):
        patterns = get_document_type_patterns()
        for entry in patterns:
            assert len(entry) == 3
            type_key, pattern, priority = entry
            assert isinstance(type_key, str)
            assert hasattr(pattern, "search")  # compiled regex
            assert isinstance(priority, int)

    def test_contains_key_document_types(self):
        patterns = get_document_type_patterns()
        type_keys = {p[0] for p in patterns}
        expected = {
            "ordinance", "comprehensive_plan", "zoning_map", "staff_report",
            "building_permit", "checklist", "public_notice", "presentation",
            "plat_survey", "study_report", "meeting_packet", "decision_letter",
            "specific_plan", "form_template", "conditional_use",
            "community_engagement", "meeting_agenda", "meeting_minutes",
        }
        assert expected.issubset(type_keys)


class TestClassifyByOntology:
    """Tests for classify_by_ontology()."""

    # ── Regulatory code ────────────────────────────────────────────────

    def test_ordinance_from_link_text(self):
        assert classify_by_ontology("", "Zoning Code Chapter 3") == "ordinance"

    def test_ordinance_from_url(self):
        assert classify_by_ontology("https://city.gov/zoning-code/article-5.pdf", "") == "ordinance"

    def test_code_amendment(self):
        assert classify_by_ontology("", "Zoning Text Amendment ZTA-24-01") == "code_amendment"

    # ── Land use policy ────────────────────────────────────────────────

    def test_comprehensive_plan(self):
        assert classify_by_ontology("", "2024 Comprehensive Plan Update") == "comprehensive_plan"

    def test_specific_plan(self):
        assert classify_by_ontology("", "Downtown Corridor Plan") == "specific_plan"

    def test_design_guidelines(self):
        assert classify_by_ontology("", "Architectural Design Guidelines") == "design_guidelines"

    # ── Applications / permits ─────────────────────────────────────────

    def test_building_permit_from_text(self):
        assert classify_by_ontology("", "Building Permit Application") == "building_permit"

    def test_building_permit_from_url(self):
        assert classify_by_ontology("https://city.gov/permits/residential.pdf", "") == "building_permit"

    def test_conditional_use(self):
        assert classify_by_ontology("", "Conditional Use Permit Application") == "conditional_use"

    def test_variance_application(self):
        assert classify_by_ontology("", "Variance Application Form") == "variance_application"

    def test_sign_permit(self):
        # "Sign Permit Application" contains "permit" which matches building_permit
        # at the same priority; use a more specific text
        assert classify_by_ontology("", "Sign Permit Regulations") == "sign_permit"

    # ── Decisions / actions ────────────────────────────────────────────

    def test_staff_report(self):
        assert classify_by_ontology("", "Staff Report - Case ZC-2024-001") == "staff_report"

    def test_decision_letter(self):
        assert classify_by_ontology("", "Approval Letter with Conditions") == "decision_letter"

    def test_public_notice(self):
        assert classify_by_ontology("", "Public Hearing Notice") == "public_notice"

    def test_resolution(self):
        assert classify_by_ontology("", "Resolution No. 2024-15 Adopting...") == "resolution"

    # ── Maps / spatial ─────────────────────────────────────────────────

    def test_zoning_map(self):
        assert classify_by_ontology("", "Official Zoning Map") == "zoning_map"

    def test_plat_survey(self):
        # "Final Subdivision Plat" matches subdivision at higher priority;
        # use text that only matches plat_survey
        assert classify_by_ontology("", "Final Plat of Survey") == "plat_survey"

    def test_plat_from_url(self):
        assert classify_by_ontology("https://city.gov/plats/lot-42.pdf", "") == "plat_survey"

    # ── Meeting materials ──────────────────────────────────────────────

    def test_meeting_agenda(self):
        assert classify_by_ontology("", "Planning Commission Agenda") == "meeting_agenda"

    def test_meeting_minutes(self):
        assert classify_by_ontology("", "BZA Meeting Minutes December 2024") == "meeting_minutes"

    def test_meeting_packet(self):
        assert classify_by_ontology("", "Board Packet for January Meeting") == "meeting_packet"

    def test_presentation(self):
        assert classify_by_ontology("", "Staff Presentation to Commission") == "presentation"

    # ── Reference / administrative ─────────────────────────────────────

    def test_checklist(self):
        assert classify_by_ontology("", "Submittal Checklist for Variance") == "checklist"

    def test_form_template(self):
        assert classify_by_ontology("", "Fillable Application Form") == "form_template"

    def test_form_from_url(self):
        # URL with /forms/ and "variance" in path matches variance_application
        # at higher priority; use a URL that only matches form_template
        assert classify_by_ontology("https://city.gov/forms/general-app.pdf", "") == "form_template"

    def test_study_report(self):
        assert classify_by_ontology("", "Traffic Impact Study") == "study_report"

    def test_fee_schedule(self):
        assert classify_by_ontology("", "Development Fee Schedule 2024") == "fee_schedule"

    def test_community_engagement(self):
        assert classify_by_ontology("", "Community Engagement Summary") == "community_engagement"

    # ── No match ───────────────────────────────────────────────────────

    def test_no_match_returns_none(self):
        assert classify_by_ontology("https://city.gov/page.html", "random content") is None

    def test_empty_inputs_returns_none(self):
        assert classify_by_ontology("", "") is None


class TestGetRequestType:
    """Tests for get_request_type()."""

    def test_canonical_term(self):
        assert get_request_type("variance") == "variance"

    def test_synonym_match(self):
        assert get_request_type("zoning variance") == "variance"

    def test_abbreviation_match(self):
        assert get_request_type("CUP") == "use_permit"

    def test_case_insensitive(self):
        assert get_request_type("VARIANCE") == "variance"

    def test_state_term_map_va(self):
        assert get_request_type("special exception", "VA") == "conditional_use"

    def test_state_term_map_tx(self):
        assert get_request_type("specific use permit", "TX") == "conditional_use"

    def test_state_term_map_il(self):
        assert get_request_type("variation", "IL") == "variance"

    def test_unknown_term_returned_lowered(self):
        assert get_request_type("some random thing") == "some random thing"

    def test_new_type_annexation(self):
        assert get_request_type("annexation") == "annexation"

    def test_new_type_development_agreement(self):
        assert get_request_type("development agreement") == "development_agreement"


class TestGetBodyCanonical:
    """Tests for get_body_canonical()."""

    def test_exact_match(self):
        assert get_body_canonical("Board of Zoning Appeals") == "Board of Zoning Appeals"

    def test_abbreviation(self):
        assert get_body_canonical("BZA") == "Board of Zoning Appeals"

    def test_synonym(self):
        assert get_body_canonical("Plan Commission") == "Planning Commission"

    def test_new_body_hearing_examiner(self):
        assert get_body_canonical("Hearing Examiner") == "Hearing Examiner"

    def test_new_body_historic(self):
        assert get_body_canonical("HPC") == "Historic Preservation Commission"

    def test_village_board(self):
        assert get_body_canonical("Village Board") == "City Council"

    def test_board_of_adjustment(self):
        assert get_body_canonical("Board of Adjustment") == "Board of Zoning Appeals"

    def test_unrecognized_returns_stripped(self):
        assert get_body_canonical("  Some Unknown Board  ") == "Some Unknown Board"


class TestClassifyZoningDocument:
    """Integration tests for the full classification cascade in document_harvester."""

    def test_import_works(self):
        from crawler.zoning_crawl.document_harvester import classify_zoning_document
        assert callable(classify_zoning_document)

    def test_ontology_hit(self):
        from crawler.zoning_crawl.document_harvester import classify_zoning_document
        result = classify_zoning_document(
            "https://city.gov/doc.pdf",
            "Traffic Impact Study for Rezoning",
        )
        assert result == "study_report"

    def test_url_path_heuristic(self):
        from crawler.zoning_crawl.document_harvester import classify_zoning_document
        # URL with /permits/ path but no link text match
        result = classify_zoning_document(
            "https://city.gov/permits/abc123.pdf",
            "",
        )
        assert result == "building_permit"

    def test_fallback_to_other_zoning(self):
        from crawler.zoning_crawl.document_harvester import classify_zoning_document
        # "zoning" in text matches the base classifier's ordinance pattern
        # and also the ontology patterns; use text that is zoning-adjacent
        # but won't match any specific pattern
        result = classify_zoning_document(
            "https://city.gov/misc.pdf",
            "land use related item",
        )
        assert result == "other_zoning"
