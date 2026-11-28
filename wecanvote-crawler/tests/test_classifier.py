"""Tests for page and PDF classification."""
import pytest
from crawler.analysis.classifier import (
    classify_page, classify_pdf,
    PAGE_CLASSIFICATIONS, PDF_CLASSIFICATIONS,
)


class TestClassifyPage:
    """Test page classification based on URL, title, and text."""

    def test_budget_page_by_title(self):
        result = classify_page(
            "https://city.gov/finance",
            "FY2025 Adopted Budget",
            "The city's adopted budget for fiscal year 2025.",
        )
        assert "budget" in result

    def test_meeting_minutes_by_url(self):
        result = classify_page(
            "https://city.gov/meetings/minutes",
            "City Council",
            "Regular council meeting records.",
        )
        assert "meeting_minutes" in result

    def test_agenda_by_title(self):
        result = classify_page(
            "https://city.gov/council",
            "City Council Meeting Agenda",
            "Agenda items for the regular meeting.",
        )
        assert "agenda" in result

    def test_ordinance_by_url(self):
        result = classify_page(
            "https://city.gov/ordinances/2024-01",
            "Zoning Ordinance Amendment",
            "An ordinance amending the zoning code.",
        )
        assert "ordinance" in result

    def test_annual_report_by_title(self):
        result = classify_page(
            "https://city.gov/finance/cafr",
            "Comprehensive Annual Financial Report",
            "The city's annual financial report.",
        )
        assert "annual_report" in result

    def test_audit_by_text(self):
        result = classify_page(
            "https://city.gov/documents/audit2024",
            "Financial Documents",
            "Report of the independent auditor for the fiscal year.",
        )
        assert "audit" in result

    def test_press_release_by_title(self):
        result = classify_page(
            "https://city.gov/news/release-123",
            "Press Release: New Park Opening",
            "The city announces the opening of a new park.",
        )
        assert "press_release" in result

    def test_department_by_text(self):
        result = classify_page(
            "https://city.gov/departments/pw",
            "Public Works",
            "The Department of Public Works provides services.",
        )
        assert "department" in result

    def test_org_chart(self):
        result = classify_page(
            "https://city.gov/hr/org-chart",
            "Organizational Chart",
            "City organizational structure and staff directory.",
        )
        assert "org_chart" in result

    def test_plan_by_title(self):
        result = classify_page(
            "https://city.gov/planning",
            "Comprehensive Plan 2040",
            "The city's comprehensive plan for growth.",
        )
        assert "plan" in result

    def test_multiple_classifications(self):
        result = classify_page(
            "https://city.gov/finance/budget-audit",
            "FY2025 Budget and Audit Report",
            "Combined budget and independent auditor report.",
        )
        assert "budget" in result
        assert "audit" in result

    def test_general_fallback(self):
        result = classify_page(
            "https://city.gov/",
            "Welcome to City",
            "This is the homepage.",
        )
        assert result == ["general"]

    def test_empty_inputs(self):
        result = classify_page("", "", "")
        assert result == ["general"]

    def test_text_truncated_to_2000(self):
        """Classification uses first 2000 chars of text."""
        long_text = "a" * 3000 + " budget"
        result = classify_page("https://city.gov", "Title", long_text)
        # "budget" is after 2000 chars in text, but url+title are prepended
        # so it should still be in combined string's first part
        assert "general" in result or "budget" not in result[:2000]


class TestClassifyPdf:
    """Test PDF classification based on URL and link text."""

    def test_budget_pdf(self):
        result = classify_pdf(
            "https://city.gov/documents/FY2025-adopted-budget.pdf",
            "FY2025 Adopted Budget",
        )
        assert "budget" in result

    def test_meeting_minutes_pdf(self):
        result = classify_pdf(
            "https://city.gov/minutes/2024-01-15-minutes.pdf",
            "January Meeting Minutes",
        )
        assert "meeting_minutes" in result

    def test_agenda_pdf(self):
        result = classify_pdf(
            "https://city.gov/agendas/council-agenda-2024-02.pdf",
            "Council Agenda",
        )
        assert "agenda" in result

    def test_annual_report_cafr(self):
        result = classify_pdf(
            "https://city.gov/finance/cafr-2024.pdf",
            "CAFR 2024",
        )
        assert "annual_report" in result

    def test_audit_pdf(self):
        result = classify_pdf(
            "https://city.gov/finance/audit-report-2024.pdf",
            "Audit Report",
        )
        assert "audit" in result

    def test_ordinance_pdf(self):
        result = classify_pdf(
            "https://city.gov/code/zoning-ordinance.pdf",
            "Zoning Ordinance",
        )
        assert "ordinance" in result

    def test_addendum_pdf(self):
        result = classify_pdf(
            "https://city.gov/procurement/bid-addendum-3.pdf",
            "Addendum #3",
        )
        assert "addendum" in result

    def test_unknown_fallback(self):
        result = classify_pdf(
            "https://city.gov/documents/misc-document.pdf",
            "Some Document",
        )
        assert result == ["unknown"]

    def test_empty_inputs(self):
        result = classify_pdf("", "")
        assert result == ["unknown"]


class TestClassificationPatterns:
    """Test that classification pattern dicts are well-formed."""

    def test_page_classifications_all_compiled(self):
        for name, pattern in PAGE_CLASSIFICATIONS.items():
            assert hasattr(pattern, "search"), f"{name} is not a compiled regex"

    def test_pdf_classifications_all_compiled(self):
        for name, pattern in PDF_CLASSIFICATIONS.items():
            assert hasattr(pattern, "search"), f"{name} is not a compiled regex"

    def test_page_classifications_minimum_count(self):
        assert len(PAGE_CLASSIFICATIONS) >= 8

    def test_pdf_classifications_minimum_count(self):
        assert len(PDF_CLASSIFICATIONS) >= 6
