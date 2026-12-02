"""Tests for body enumeration and meeting navigation."""
from __future__ import annotations

import json
import pytest
from unittest.mock import MagicMock, patch

from crawler.probe.vocabulary import VocabularyStore
from crawler.probe.body_enumerator import (
    GoverningBodyEnumerator,
    BODY_TYPE_KEYWORDS,
    _classify_body_type,
)
from crawler.probe.navigator import MeetingNavigator, probe_url_relevance_score
from crawler.probe.link_text_extractor import (
    extract_nav_links,
    filter_meeting_links,
    filter_budget_links,
)


@pytest.fixture
def tmp_state_dir(tmp_path):
    d = tmp_path / "state"
    d.mkdir()
    return d


@pytest.fixture
def vocab(tmp_state_dir):
    return VocabularyStore(tmp_state_dir)


@pytest.fixture
def mock_http():
    """A mock TieredHttpClient."""
    client = MagicMock()
    client.get.return_value = MagicMock(status_code=404, text="", json=lambda: [])
    return client


# ── Body type classification ────────────────────────────────────────────────


class TestBodyTypeClassification:
    def test_council_keywords(self, vocab):
        assert _classify_body_type("City Council", vocab) == "council"
        assert _classify_body_type("Board of Aldermen", vocab) == "council"

    def test_planning_keywords(self, vocab):
        assert _classify_body_type("Planning Commission", vocab) == "planning"
        assert _classify_body_type("Plan Commission", vocab) == "planning"

    def test_zoning_keywords(self, vocab):
        assert _classify_body_type("Board of Zoning Appeals", vocab) == "zoning"

    def test_budget_keywords(self, vocab):
        assert _classify_body_type("Finance Committee", vocab) == "budget"
        assert _classify_body_type("Audit Committee", vocab) == "budget"

    def test_historic_keywords(self, vocab):
        assert _classify_body_type("Historic Preservation Commission", vocab) == "historic"

    def test_unknown_body(self, vocab):
        assert _classify_body_type("Parks and Recreation Board", vocab) == "other"


# ── Legistar enumeration ───────────────────────────────────────────────────


class TestLegistarEnumeration:
    def test_legistar_bodies(self, mock_http, vocab):
        legistar_response = [
            {"BodyId": 1, "BodyName": "City Council"},
            {"BodyId": 2, "BodyName": "Planning Commission"},
            {"BodyId": 3, "BodyName": "Board of Zoning Appeals"},
        ]
        mock_http.get.return_value = MagicMock(
            status_code=200,
            json=lambda: legistar_response,
        )

        enumerator = GoverningBodyEnumerator(mock_http, vocab)
        bodies = enumerator.enumerate(
            platforms=["Legistar"],
            legistar_client="richmondva",
        )

        assert len(bodies) == 3
        assert bodies[0]["name"] == "City Council"
        assert bodies[0]["type"] == "council"
        assert bodies[0]["is_primary"] is True
        assert bodies[1]["type"] == "planning"
        assert bodies[2]["type"] == "zoning"

    def test_legistar_api_failure(self, mock_http, vocab):
        mock_http.get.return_value = MagicMock(status_code=500)

        enumerator = GoverningBodyEnumerator(mock_http, vocab)
        bodies = enumerator.enumerate(
            platforms=["Legistar"],
            legistar_client="bad",
        )
        # Falls through to generic which returns default
        assert len(bodies) >= 1


# ── Generic enumeration ────────────────────────────────────────────────────


class TestGenericEnumeration:
    def test_extract_from_html(self, mock_http, vocab):
        html = """
        <html><body>
        <nav>
            <a href="/council">City Council</a>
            <a href="/planning">Planning Commission</a>
            <a href="/parks">Parks Department</a>
        </nav>
        </body></html>
        """
        mock_http.get.return_value = MagicMock(
            status_code=200, text=html,
        )

        enumerator = GoverningBodyEnumerator(mock_http, vocab)
        bodies = enumerator.enumerate(
            platforms=[],
            meeting_section_urls=["https://city.gov/meetings"],
            homepage_html=html,
            homepage_url="https://city.gov",
        )

        body_names = [b["name"] for b in bodies]
        assert "City Council" in body_names
        assert "Planning Commission" in body_names

    def test_default_body_when_none_found(self, mock_http, vocab):
        html = "<html><body><p>No meetings here</p></body></html>"
        mock_http.get.return_value = MagicMock(status_code=200, text=html)

        enumerator = GoverningBodyEnumerator(mock_http, vocab)
        bodies = enumerator.enumerate(
            platforms=[],
            meeting_section_urls=["https://city.gov/meetings"],
            homepage_html=html,
            homepage_url="https://city.gov",
        )

        assert len(bodies) >= 1
        assert bodies[0]["type"] == "council"


# ── Link text extraction ───────────────────────────────────────────────────


class TestLinkTextExtractor:
    def test_extract_nav_links(self):
        html = """
        <html><body>
        <nav>
            <a href="/meetings">Council Meetings</a>
            <a href="/budget">Budget</a>
            <a href="https://external.com/page">External</a>
        </nav>
        <main>
            <a href="/docs">Documents</a>
        </main>
        </body></html>
        """
        links = extract_nav_links(html, "https://city.gov", same_domain_only=True)
        hrefs = [l["href"] for l in links]
        assert "https://city.gov/meetings" in hrefs
        assert "https://city.gov/budget" in hrefs
        assert "https://external.com/page" not in hrefs

    def test_region_classification(self):
        html = """
        <html><body>
        <nav><a href="/a">Nav Link</a></nav>
        <header><a href="/b">Header Link</a></header>
        <main><a href="/c">Main Link</a></main>
        <footer><a href="/d">Footer Link</a></footer>
        </body></html>
        """
        links = extract_nav_links(html, "https://city.gov")
        regions = {l["text"]: l["region"] for l in links}
        assert regions["Nav Link"] == "nav"
        assert regions["Header Link"] == "header"
        assert regions["Main Link"] == "main"
        assert regions["Footer Link"] == "footer"

    def test_filter_meeting_links(self, vocab):
        links = [
            {"text": "City Council Meetings", "href": "https://city.gov/council", "region": "nav"},
            {"text": "Parks Department", "href": "https://city.gov/parks", "region": "nav"},
            {"text": "Board of Supervisors", "href": "https://city.gov/board", "region": "nav"},
        ]
        filtered = filter_meeting_links(links, vocabulary=vocab)
        texts = [l["text"] for l in filtered]
        assert "City Council Meetings" in texts
        assert "Board of Supervisors" in texts
        assert "Parks Department" not in texts

    def test_filter_budget_links(self, vocab):
        links = [
            {"text": "Annual Budget", "href": "https://city.gov/budget", "region": "nav"},
            {"text": "City Council", "href": "https://city.gov/council", "region": "nav"},
            {"text": "Financial Reports", "href": "https://city.gov/finance", "region": "nav"},
        ]
        filtered = filter_budget_links(links, vocabulary=vocab)
        texts = [l["text"] for l in filtered]
        assert "Annual Budget" in texts
        assert "Financial Reports" in texts
        assert "City Council" not in texts


# ── URL relevance scoring ──────────────────────────────────────────────────


class TestProbeUrlRelevance:
    def test_basic_score_passthrough(self):
        score, bonus = probe_url_relevance_score("https://city.gov/budget")
        assert score >= 2  # "budget" is a high-priority keyword

    def test_vocab_boost(self, tmp_state_dir):
        v = VocabularyStore(tmp_state_dir)
        v._data["url_path_patterns"]["/budget"]["count"] = 10
        score, bonus = probe_url_relevance_score("https://city.gov/budget", v)
        assert bonus >= 2  # vocabulary boost for 10+ count

    def test_no_boost_without_vocab(self):
        score, bonus = probe_url_relevance_score("https://city.gov/budget")
        # Still gets structural bonus but no vocab boost
        assert score > 0


# ── Meeting navigation ─────────────────────────────────────────────────────


class TestMeetingNavigator:
    def test_legistar_navigation(self, mock_http, vocab):
        events = [
            {
                "EventId": 100,
                "EventDate": "2024-06-15T00:00:00",
                "EventBodyName": "City Council",
                "EventAgendaFile": "https://legistar.com/agenda.pdf",
                "EventMinutesFile": "",
            },
        ]
        items = [
            {
                "EventItemTitle": "Rezoning Application",
                "EventItemMatterId": 500,
                "EventItemMatterType": "Ordinance",
                "EventItemActionText": "Approved",
            },
        ]
        attachments = [
            {"MatterAttachmentHyperlink": "https://legistar.com/doc.pdf"},
        ]

        def mock_get(url, **kwargs):
            resp = MagicMock()
            if "/Events" in url and "EventItems" not in url:
                resp.status_code = 200
                resp.json = lambda: events
            elif "EventItems" in url:
                resp.status_code = 200
                resp.json = lambda: items
            elif "Attachments" in url:
                resp.status_code = 200
                resp.json = lambda: attachments
            else:
                resp.status_code = 404
                resp.json = lambda: []
            return resp

        mock_http.get.side_effect = mock_get

        nav = MeetingNavigator(mock_http, vocab)
        bodies = [
            {
                "name": "City Council",
                "type": "council",
                "platform_id": "1",
                "meeting_page_url": "https://richmondva.legistar.com/Calendar.aspx",
            },
        ]
        result = nav.navigate(bodies, platforms=["Legistar"], legistar_client="richmondva")

        assert "City Council" in result
        meetings = result["City Council"]
        assert len(meetings) == 1
        assert meetings[0]["date"] == "2024-06-15"
        assert meetings[0]["has_agenda"] is True
        assert meetings[0]["attachments_discovered"] >= 1

    def test_generic_navigation(self, mock_http, vocab):
        html = """
        <html><body>
        <table>
        <tr>
            <td>January 15, 2024</td>
            <td><a href="/agenda-jan.pdf">Agenda</a></td>
            <td><a href="/minutes-jan.pdf">Minutes</a></td>
        </tr>
        <tr>
            <td>February 12, 2024</td>
            <td><a href="/agenda-feb.pdf">Agenda</a></td>
        </tr>
        </table>
        </body></html>
        """
        mock_resp = MagicMock(status_code=200, text=html)
        mock_resp.headers = {"content-type": "text/html; charset=utf-8"}
        mock_http.get.return_value = mock_resp

        nav = MeetingNavigator(mock_http, vocab, max_pages_per_body=1)
        bodies = [
            {
                "name": "City Council",
                "type": "council",
                "platform_id": "",
                "meeting_page_url": "https://city.gov/meetings",
            },
        ]
        result = nav.navigate(bodies, platforms=[])

        assert "City Council" in result
        meetings = result["City Council"]
        assert len(meetings) >= 1
