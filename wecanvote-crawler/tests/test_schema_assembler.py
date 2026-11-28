"""Tests for the schema assembler and related utilities."""
import pytest

from crawler.pipeline.schema_assembler import deep_merge, SchemaAssembler
from crawler.data.entity import EntityTarget
from crawler.data.schema import build_empty_scaffold, _default_for_prop
from crawler.analysis.relevance import url_relevance_score, is_relevant_url
from crawler.analysis.social_media import extract_social_media
from crawler.analysis.html_extract import (
    extract_title, extract_headings, extract_visible_text,
    extract_links, extract_pdf_links, extract_urls_by_pattern,
)


# ---------------------------------------------------------------------------
# deep_merge
# ---------------------------------------------------------------------------

class TestDeepMerge:
    """Test recursive dict merging."""

    def test_simple_merge(self):
        base = {"a": 1, "b": 2}
        overlay = {"b": 3, "c": 4}
        result = deep_merge(base, overlay)
        assert result == {"a": 1, "b": 3, "c": 4}

    def test_nested_dict_merge(self):
        base = {"outer": {"a": 1, "b": 2}}
        overlay = {"outer": {"b": 3, "c": 4}}
        result = deep_merge(base, overlay)
        assert result == {"outer": {"a": 1, "b": 3, "c": 4}}

    def test_list_concatenation(self):
        base = {"items": ["a", "b"]}
        overlay = {"items": ["b", "c"]}
        result = deep_merge(base, overlay)
        assert result["items"] == ["a", "b", "c"]

    def test_list_deduplication(self):
        base = {"items": [{"id": 1}, {"id": 2}]}
        overlay = {"items": [{"id": 2}, {"id": 3}]}
        result = deep_merge(base, overlay)
        assert len(result["items"]) == 3

    def test_none_does_not_overwrite(self):
        base = {"a": "existing"}
        overlay = {"a": None}
        result = deep_merge(base, overlay)
        assert result["a"] == "existing"

    def test_scalar_overwrite(self):
        base = {"a": "old"}
        overlay = {"a": "new"}
        result = deep_merge(base, overlay)
        assert result["a"] == "new"

    def test_empty_base(self):
        result = deep_merge({}, {"a": 1})
        assert result == {"a": 1}

    def test_empty_overlay(self):
        result = deep_merge({"a": 1}, {})
        assert result == {"a": 1}

    def test_deep_nesting(self):
        base = {"l1": {"l2": {"l3": {"val": "base"}}}}
        overlay = {"l1": {"l2": {"l3": {"val": "overlay"}}}}
        result = deep_merge(base, overlay)
        assert result["l1"]["l2"]["l3"]["val"] == "overlay"

    def test_does_not_mutate_inputs(self):
        base = {"a": {"b": 1}}
        overlay = {"a": {"c": 2}}
        result = deep_merge(base, overlay)
        assert "c" not in base["a"]
        assert result["a"] == {"b": 1, "c": 2}


# ---------------------------------------------------------------------------
# SchemaAssembler
# ---------------------------------------------------------------------------

class TestSchemaAssembler:
    """Test the schema assembler."""

    @pytest.fixture
    def simple_schema(self):
        return {
            "type": "object",
            "properties": {
                "entity_identity": {
                    "type": "object",
                    "properties": {
                        "census_id": {"type": "string"},
                        "name": {"type": "string"},
                        "state": {"type": "string"},
                        "entity_type": {"type": "string"},
                        "population": {"type": ["integer", "null"]},
                        "web_address": {"type": ["string", "null"]},
                    },
                },
                "site_metadata": {
                    "type": "object",
                    "properties": {
                        "ssl_enabled": {"type": "boolean"},
                        "cms": {"type": ["string", "null"]},
                        "last_crawled": {"type": ["string", "null"]},
                    },
                },
                "legislative_documents": {
                    "type": "object",
                    "properties": {
                        "minutes": {"type": "object", "properties": {
                            "available": {"type": "boolean"},
                            "urls": {"type": "array"},
                        }},
                    },
                },
                "crawl_notes": {"type": ["string", "null"]},
            },
        }

    @pytest.fixture
    def sample_entity(self):
        return EntityTarget(
            census_id="5100000",
            name="City of Richmond",
            entity_type="municipality",
            state_code="VA",
            state_name="Virginia",
            web_address="https://www.rva.gov",
            population=226610,
            county_area="Richmond city",
            selection_role="state_capital",
        )

    def test_assemble_basic(self, simple_schema, sample_entity):
        assembler = SchemaAssembler(simple_schema)
        result = assembler.assemble(sample_entity, [])

        assert result["entity_identity"]["census_id"] == "5100000"
        assert result["entity_identity"]["name"] == "City of Richmond"
        assert result["entity_identity"]["state"] == "VA"
        assert result["entity_identity"]["entity_type"] == "municipality"
        assert result["entity_identity"]["population"] == 226610

    def test_assemble_with_adapter_results(self, simple_schema, sample_entity):
        assembler = SchemaAssembler(simple_schema)
        adapter_results = [
            {"site_metadata": {"cms": "WordPress"}},
            {"legislative_documents": {"minutes": {"available": True, "urls": ["/minutes"]}}},
        ]
        result = assembler.assemble(sample_entity, adapter_results)
        assert result["site_metadata"]["cms"] == "WordPress"
        assert result["legislative_documents"]["minutes"]["available"] is True

    def test_assemble_with_crawl_notes(self, simple_schema, sample_entity):
        assembler = SchemaAssembler(simple_schema)
        result = assembler.assemble(sample_entity, [], crawl_notes="Test crawl notes")
        assert result["crawl_notes"] == "Test crawl notes"

    def test_assemble_merges_multiple_adapters(self, simple_schema, sample_entity):
        assembler = SchemaAssembler(simple_schema)
        adapter_results = [
            {"legislative_documents": {"minutes": {"urls": ["/minutes1"]}}},
            {"legislative_documents": {"minutes": {"urls": ["/minutes2"]}}},
        ]
        result = assembler.assemble(sample_entity, adapter_results)
        urls = result["legislative_documents"]["minutes"]["urls"]
        assert "/minutes1" in urls
        assert "/minutes2" in urls

    def test_assemble_sets_ssl(self, simple_schema, sample_entity):
        assembler = SchemaAssembler(simple_schema)
        result = assembler.assemble(sample_entity, [])
        assert result["site_metadata"]["ssl_enabled"] is True

    def test_assemble_sets_last_crawled(self, simple_schema, sample_entity):
        assembler = SchemaAssembler(simple_schema)
        result = assembler.assemble(sample_entity, [])
        assert result["site_metadata"]["last_crawled"] is not None
        assert result["site_metadata"]["last_crawled"].endswith("Z")


# ---------------------------------------------------------------------------
# build_empty_scaffold
# ---------------------------------------------------------------------------

class TestBuildEmptyScaffold:
    """Test schema scaffold generation."""

    def test_string_defaults_to_none(self):
        assert _default_for_prop({"type": "string"}) is None

    def test_integer_defaults_to_none(self):
        assert _default_for_prop({"type": "integer"}) is None

    def test_boolean_defaults_to_false(self):
        assert _default_for_prop({"type": "boolean"}) is False

    def test_array_defaults_to_empty_list(self):
        assert _default_for_prop({"type": "array"}) == []

    def test_object_with_properties(self):
        prop = {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "active": {"type": "boolean"},
            },
        }
        result = _default_for_prop(prop)
        assert result == {"name": None, "active": False}

    def test_nullable_type(self):
        """Handle ["string", "null"] type arrays."""
        result = _default_for_prop({"type": ["string", "null"]})
        assert result is None

    def test_full_scaffold(self):
        schema = {
            "properties": {
                "section_a": {"type": "object", "properties": {"x": {"type": "string"}}},
                "section_b": {"type": "array"},
                "section_c": {"type": "boolean"},
            }
        }
        result = build_empty_scaffold(schema)
        assert result == {"section_a": {"x": None}, "section_b": [], "section_c": False}


# ---------------------------------------------------------------------------
# URL relevance scoring
# ---------------------------------------------------------------------------

class TestUrlRelevance:
    """Test URL relevance scoring."""

    def test_budget_url_high_priority(self):
        score, _ = url_relevance_score("https://city.gov/finance/budget")
        assert score == 3

    def test_minutes_url_high_priority(self):
        score, _ = url_relevance_score("https://city.gov/council/minutes")
        assert score == 3

    def test_department_url_medium_priority(self):
        score, _ = url_relevance_score("https://city.gov/department/pw")
        assert score == 2

    def test_parks_url_low_priority(self):
        score, _ = url_relevance_score("https://city.gov/parks/schedule")
        assert score == 1

    def test_irrelevant_url_zero(self):
        score, _ = url_relevance_score("https://city.gov/images/logo.png")
        assert score == 0

    def test_pdf_url_minimum_1(self):
        score, _ = url_relevance_score("https://city.gov/files/document.pdf")
        assert score >= 1

    def test_news_dated_penalty(self):
        _, bonus = url_relevance_score("https://city.gov/news/2024/story")
        assert bonus < 0

    def test_short_path_bonus(self):
        score, bonus = url_relevance_score("https://city.gov/budget")
        assert bonus > 0

    def test_deep_path_penalty(self):
        _, bonus = url_relevance_score("https://city.gov/a/b/c/d/e/page")
        assert bonus < 0

    def test_agendacenter_bonus(self):
        _, bonus = url_relevance_score("https://city.gov/agendacenter")
        assert bonus > 0

    def test_is_relevant_budget(self):
        assert is_relevant_url("https://city.gov/budget") is True

    def test_is_relevant_logo(self):
        assert is_relevant_url("https://city.gov/images/logo.png") is False


# ---------------------------------------------------------------------------
# Social media extraction
# ---------------------------------------------------------------------------

class TestExtractSocialMedia:
    """Test social media link extraction."""

    def test_youtube(self):
        html = '<a href="https://www.youtube.com/channel/UC123">YouTube</a>'
        result = extract_social_media(html)
        assert result["youtube"] is not None
        assert "youtube.com" in result["youtube"]

    def test_twitter_x(self):
        html = '<a href="https://x.com/cityname">Follow us</a>'
        result = extract_social_media(html)
        assert result["twitter_x"] is not None

    def test_facebook(self):
        html = '<a href="https://www.facebook.com/citypage">Facebook</a>'
        result = extract_social_media(html)
        assert result["facebook"] is not None

    def test_instagram(self):
        html = '<a href="https://www.instagram.com/cityname">Instagram</a>'
        result = extract_social_media(html)
        assert result["instagram"] is not None

    def test_bluesky(self):
        html = '<a href="https://bsky.app/profile/cityname">Bluesky</a>'
        result = extract_social_media(html)
        assert result["bluesky"] is not None

    def test_threads(self):
        html = '<a href="https://www.threads.net/@cityname">Threads</a>'
        result = extract_social_media(html)
        assert result["threads"] is not None

    def test_tiktok(self):
        html = '<a href="https://www.tiktok.com/@cityname">TikTok</a>'
        result = extract_social_media(html)
        assert result["tiktok"] is not None

    def test_linkedin_in_other(self):
        html = '<a href="https://www.linkedin.com/company/cityname">LinkedIn</a>'
        result = extract_social_media(html)
        assert len(result["other"]) >= 1
        assert result["other"][0]["platform"] == "LinkedIn"

    def test_nextdoor_in_other(self):
        html = '<a href="https://nextdoor.com/city/example">Nextdoor</a>'
        result = extract_social_media(html)
        assert any(o["platform"] == "Nextdoor" for o in result["other"])

    def test_no_social_links(self):
        html = "<html><body>No social links here</body></html>"
        result = extract_social_media(html)
        assert result["youtube"] is None
        assert result["twitter_x"] is None
        assert result["facebook"] is None
        assert result["instagram"] is None
        assert result["other"] == []

    def test_multiple_platforms(self):
        html = """
        <footer>
            <a href="https://www.youtube.com/channel/UC123">YouTube</a>
            <a href="https://www.facebook.com/citypage">Facebook</a>
            <a href="https://x.com/cityname">Twitter</a>
        </footer>
        """
        result = extract_social_media(html)
        assert result["youtube"] is not None
        assert result["facebook"] is not None
        assert result["twitter_x"] is not None


# ---------------------------------------------------------------------------
# HTML extraction
# ---------------------------------------------------------------------------

class TestHtmlExtract:
    """Test HTML extraction utilities."""

    SAMPLE_HTML = """
    <html>
    <head><title>City of Example - Official Website</title></head>
    <body>
        <script>var x = 1;</script>
        <style>.hidden { display: none; }</style>
        <h1>Welcome to the City of Example</h1>
        <h2>Departments</h2>
        <p>Visit our departments for more information.</p>
        <a href="/budget/fy2025.pdf">FY2025 Budget (PDF)</a>
        <a href="/minutes/2024-01.pdf">January Minutes</a>
        <a href="https://external.com/page">External Link</a>
        <a href="#top">Back to top</a>
        <a href="javascript:void(0)">Click</a>
        <a href="mailto:info@city.gov">Email</a>
    </body>
    </html>
    """

    def test_extract_title(self):
        title = extract_title(self.SAMPLE_HTML)
        assert title == "City of Example - Official Website"

    def test_extract_title_empty(self):
        assert extract_title("<html><body>No title</body></html>") == ""

    def test_extract_headings(self):
        headings = extract_headings(self.SAMPLE_HTML)
        assert len(headings) == 2
        assert headings[0] == {"level": 1, "text": "Welcome to the City of Example"}
        assert headings[1] == {"level": 2, "text": "Departments"}

    def test_extract_headings_max_count(self):
        html = "".join(f"<h1>Heading {i}</h1>" for i in range(100))
        headings = extract_headings(html, max_count=5)
        assert len(headings) == 5

    def test_extract_visible_text(self):
        text = extract_visible_text(self.SAMPLE_HTML)
        assert "Welcome to the City of Example" in text
        assert "Departments" in text
        assert "var x = 1" not in text  # script removed
        assert "display: none" not in text  # style removed

    def test_extract_visible_text_entities(self):
        html = "<p>Tom &amp; Jerry &lt;3&gt;</p>"
        text = extract_visible_text(html)
        assert "Tom & Jerry <3>" in text

    def test_extract_links(self):
        links = extract_links(self.SAMPLE_HTML, "https://city.gov")
        # Should include resolved links but not #, javascript:, mailto:
        assert "https://city.gov/budget/fy2025.pdf" in links
        assert "https://city.gov/minutes/2024-01.pdf" in links
        assert "https://external.com/page" in links
        # Excluded
        assert not any("javascript:" in l for l in links)
        assert not any("mailto:" in l for l in links)
        assert not any(l == "https://city.gov#top" for l in links if l.endswith("#top"))

    def test_extract_pdf_links(self):
        pdfs = extract_pdf_links(self.SAMPLE_HTML, "https://city.gov")
        assert len(pdfs) == 2
        urls = [p["url"] for p in pdfs]
        assert "https://city.gov/budget/fy2025.pdf" in urls
        assert "https://city.gov/minutes/2024-01.pdf" in urls
        # Check link text extraction
        budget_pdf = next(p for p in pdfs if "budget" in p["url"])
        assert "FY2025 Budget" in budget_pdf["link_text"]

    def test_extract_pdf_links_deduplication(self):
        html = """
        <a href="/doc.pdf">Doc</a>
        <a href="/doc.pdf">Same Doc</a>
        """
        pdfs = extract_pdf_links(html, "https://city.gov")
        assert len(pdfs) == 1

    def test_extract_urls_by_pattern(self):
        html = """
        <a href="/meetings/minutes/2024-01">January Minutes</a>
        <a href="/meetings/agenda/2024-01">January Agenda</a>
        <a href="/about">About</a>
        """
        results = extract_urls_by_pattern(html, [r"minut", r"agenda"])
        assert len(results) == 2


# ---------------------------------------------------------------------------
# EntityTarget
# ---------------------------------------------------------------------------

class TestEntityTarget:
    """Test EntityTarget dataclass."""

    def test_from_dict(self):
        d = {
            "census_id": "5100000",
            "name": "City of Richmond",
            "entity_type": "municipality",
            "state_code": "VA",
            "state_name": "Virginia",
            "web_address": "https://www.rva.gov",
            "population": 226610,
        }
        entity = EntityTarget.from_dict(d)
        assert entity.census_id == "5100000"
        assert entity.name == "City of Richmond"
        assert entity.state_code == "VA"
        assert entity.population == 226610

    def test_has_web_true(self):
        entity = EntityTarget("1", "Test", "municipality", "VA", web_address="https://test.gov")
        assert entity.has_web is True

    def test_has_web_false_none(self):
        entity = EntityTarget("1", "Test", "municipality", "VA", web_address=None)
        assert entity.has_web is False

    def test_has_web_false_empty(self):
        entity = EntityTarget("1", "Test", "municipality", "VA", web_address="")
        assert entity.has_web is False

    def test_has_web_false_null_string(self):
        entity = EntityTarget("1", "Test", "municipality", "VA", web_address="null")
        assert entity.has_web is False

    def test_slug(self):
        entity = EntityTarget("1", "City of Richmond", "municipality", "VA")
        assert entity.slug == "city-of-richmond"

    def test_slug_with_period(self):
        entity = EntityTarget("1", "St. Louis", "municipality", "MO")
        assert entity.slug == "st-louis"
