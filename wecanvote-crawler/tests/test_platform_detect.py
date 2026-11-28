"""Tests for third-party platform detection."""
import pytest
from crawler.analysis.platform_detect import detect_third_party, PLATFORM_SIGNATURES


class TestDetectThirdParty:
    """Test detect_third_party() function."""

    def test_empty_html(self):
        assert detect_third_party("") == []

    def test_single_platform_legistar(self):
        html = '<a href="https://cityname.legistar.com/Calendar.aspx">View Meetings</a>'
        result = detect_third_party(html)
        assert "Legistar" in result

    def test_single_platform_granicus(self):
        html = '<iframe src="https://granicus.com/player/embed/123"></iframe>'
        result = detect_third_party(html)
        assert "Granicus" in result

    def test_single_platform_boarddocs(self):
        html = '<a href="https://go.boarddocs.com/vsba/district/Board.nsf">BoardDocs</a>'
        result = detect_third_party(html)
        assert "BoardDocs" in result

    def test_single_platform_municode(self):
        html = '<a href="https://library.municode.com/va/richmond">Municipal Code</a>'
        result = detect_third_party(html)
        assert "Municode" in result

    def test_single_platform_socrata(self):
        html = '<a href="https://data.socrata.com/dataset">Open Data</a>'
        result = detect_third_party(html)
        assert "Socrata" in result

    def test_single_platform_opengov(self):
        html = '<a href="https://cityname.opengov.com/transparency">Budget</a>'
        result = detect_third_party(html)
        assert "OpenGov" in result

    def test_single_platform_govqa(self):
        html = '<a href="https://cityname.govqa.us/WEBAPP/Home">FOIA Requests</a>'
        result = detect_third_party(html)
        assert "GovQA" in result

    def test_single_platform_civicclerk(self):
        html = '<a href="https://cityname.civicclerk.com">Meeting Portal</a>'
        result = detect_third_party(html)
        assert "CivicClerk" in result

    def test_single_platform_primegov(self):
        html = '<a href="https://cityname.primegov.com/portal">PrimeGov Portal</a>'
        result = detect_third_party(html)
        assert "PrimeGov" in result

    def test_single_platform_novus_agenda(self):
        html = '<iframe src="https://cityname.novusagenda.com/agendapublic">Agenda</iframe>'
        result = detect_third_party(html)
        assert "Novus Agenda" in result

    def test_single_platform_accela(self):
        html = '<a href="https://aca.accela.com/CITYNAME">Permits</a>'
        result = detect_third_party(html)
        assert "Accela" in result

    def test_single_platform_laserfiche(self):
        html = '<a href="https://cityname.laserfiche.com/documents">Records</a>'
        result = detect_third_party(html)
        assert "Laserfiche" in result

    def test_multiple_platforms(self):
        html = """
        <div>
            <a href="https://city.legistar.com">Meetings</a>
            <a href="https://library.municode.com/va/city">Code</a>
            <a href="https://city.opengov.com">Budget</a>
            <a href="https://city.govqa.us">FOIA</a>
        </div>
        """
        result = detect_third_party(html)
        assert "Legistar" in result
        assert "Municode" in result
        assert "OpenGov" in result
        assert "GovQA" in result
        assert len(result) >= 4

    def test_no_duplicates(self):
        html = """
        <a href="https://city.legistar.com/Calendar">Calendar</a>
        <a href="https://city.legistar.com/Legislation">Legislation</a>
        """
        result = detect_third_party(html)
        assert result.count("Legistar") == 1

    def test_case_insensitive(self):
        html = '<a href="https://CITY.LEGISTAR.COM">Meetings</a>'
        result = detect_third_party(html)
        assert "Legistar" in result

    def test_platforms_added_from_agent_crawls(self):
        """Test platforms added from agent crawl discoveries."""
        html_snippets = {
            "Apptegy": "Powered by apptegy",
            "Bonfire": "Submit bids via gobonfire.com",
            "JustFOIA": "Submit requests at justfoia.com",
            "NextRequest": "Records at nextrequest.com",
            "eCode360": "Municipal code on ecode360.com",
            "ClearGov": "Budget transparency on cleargov.com",
        }
        for platform, html in html_snippets.items():
            result = detect_third_party(html)
            assert platform in result, f"{platform} not detected in '{html}'"

    def test_no_false_positive_on_plain_html(self):
        html = """
        <html><head><title>City of Example</title></head>
        <body><h1>Welcome</h1><p>Government services</p></body></html>
        """
        assert detect_third_party(html) == []


class TestPlatformSignatures:
    """Test that every platform in the registry has valid keywords."""

    def test_all_signatures_have_keywords(self):
        for platform, keywords in PLATFORM_SIGNATURES.items():
            assert len(keywords) > 0, f"Platform '{platform}' has no keywords"
            for kw in keywords:
                assert isinstance(kw, str), f"Keyword for '{platform}' is not a string"
                assert kw == kw.lower() or "." in kw, \
                    f"Keyword '{kw}' for '{platform}' should be lowercase"

    def test_signature_count(self):
        """We should have at least 30 platforms registered."""
        assert len(PLATFORM_SIGNATURES) >= 30
