"""Integration tests for the deep crawl probe pipeline."""
from __future__ import annotations

import json
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch, PropertyMock

from crawler.config import CrawlConfig
from crawler.data.entity import EntityTarget
from crawler.probe import ProbePhase, PROBE_PHASES_REQUIRED
from crawler.probe.vocabulary import VocabularyStore
from crawler.probe.probe_state import ProbeStateManager
from crawler.probe.probe_report import ProbeReportWriter
from crawler.probe.probe_pipeline import DeepCrawlProbe, ProbeConfig


@pytest.fixture
def tmp_dirs(tmp_path):
    """Create temporary directories for a probe run."""
    state_dir = tmp_path / "state"
    state_dir.mkdir()
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    return {"state": state_dir, "output": output_dir, "cache": cache_dir, "root": tmp_path}


@pytest.fixture
def sample_entity():
    return EntityTarget(
        census_id="5100000",
        name="City of Richmond",
        entity_type="municipality",
        state_code="VA",
        state_name="Virginia",
        web_address="https://www.rva.gov",
        population=226610,
    )


@pytest.fixture
def sample_entity_b():
    return EntityTarget(
        census_id="5100001",
        name="City of Norfolk",
        entity_type="municipality",
        state_code="VA",
        state_name="Virginia",
        web_address="https://www.norfolk.gov",
        population=238000,
    )


# ── ProbePhase enum ─────────────────────────────────────────────────────────


class TestProbePhase:
    def test_phase_values(self):
        assert str(ProbePhase.HOMEPAGE) == "homepage"
        assert str(ProbePhase.BODIES) == "bodies"
        assert str(ProbePhase.MEETINGS) == "meetings"
        assert str(ProbePhase.INVENTORY) == "inventory"
        assert str(ProbePhase.CLASSIFY) == "classify"
        assert str(ProbePhase.DOWNLOAD) == "download"
        assert str(ProbePhase.REPORT) == "report"

    def test_required_phases_excludes_download(self):
        assert ProbePhase.DOWNLOAD not in PROBE_PHASES_REQUIRED
        assert len(PROBE_PHASES_REQUIRED) == 6


# ── ProbeStateManager ──────────────────────────────────────────────────────


class TestProbeStateManager:
    def test_entity_state_lifecycle(self, tmp_dirs):
        state = ProbeStateManager(tmp_dirs["state"], run_id="test")

        entity_state = state.get_entity_state("123")
        assert entity_state["phases_completed"] == []
        assert entity_state["bodies_discovered"] == []

        state.mark_phase_complete("123", ProbePhase.HOMEPAGE)
        assert state.is_phase_complete("123", ProbePhase.HOMEPAGE)
        assert not state.is_phase_complete("123", ProbePhase.BODIES)

    def test_entity_complete(self, tmp_dirs):
        state = ProbeStateManager(tmp_dirs["state"], run_id="test")

        for phase in PROBE_PHASES_REQUIRED:
            state.mark_phase_complete("123", phase)

        assert state.is_entity_complete("123")

    def test_persistence(self, tmp_dirs):
        s1 = ProbeStateManager(tmp_dirs["state"], run_id="test")
        s1.mark_phase_complete("123", ProbePhase.HOMEPAGE)
        s1.store_bodies("123", [{"name": "City Council"}])
        s1.save()

        s2 = ProbeStateManager(tmp_dirs["state"], run_id="test")
        assert s2.is_phase_complete("123", ProbePhase.HOMEPAGE)
        assert len(s2.get_bodies("123")) == 1

    def test_skip(self, tmp_dirs):
        state = ProbeStateManager(tmp_dirs["state"], run_id="test")
        state.set_skip("123", "no web address")
        assert state.should_skip("123")

    def test_completed_count(self, tmp_dirs):
        state = ProbeStateManager(tmp_dirs["state"], run_id="test")
        for phase in PROBE_PHASES_REQUIRED:
            state.mark_phase_complete("123", phase)
        assert state.completed_count == 1
        assert state.total_count == 1


# ── ProbeReportWriter ──────────────────────────────────────────────────────


class TestProbeReportWriter:
    def test_entity_report(self, tmp_dirs, sample_entity):
        writer = ProbeReportWriter(tmp_dirs["output"])
        path = writer.write_entity_report(
            sample_entity,
            platforms_detected=["Legistar"],
            bodies=[
                {"name": "City Council", "type": "council"},
                {"name": "Planning Commission", "type": "planning"},
            ],
            meetings={
                "City Council": [{"date": "2024-01-15"}] * 10,
                "Planning Commission": [{"date": "2024-02-01"}] * 5,
            },
            document_inventory=[
                {
                    "url": "https://example.com/budget.pdf",
                    "classifications": ["budget_finance"],
                    "priority": 10,
                    "source_body": "City Council",
                    "title": "FY2024 Budget",
                },
                {
                    "url": "https://example.com/zoning.pdf",
                    "classifications": ["zoning_permitting"],
                    "priority": 8,
                    "source_body": "Planning Commission",
                    "title": "Rezoning App",
                },
            ],
            vocabulary_contributions={
                "new_body_names": [],
                "new_document_terms": ["Design Review"],
            },
        )

        assert path.exists()
        data = json.loads(path.read_text())
        assert data["entity"]["name"] == "City of Richmond"
        assert data["entity"]["state"] == "VA"
        assert len(data["governing_bodies_found"]) == 2
        assert data["document_inventory"]["total_documents"] == 2
        assert data["document_inventory"]["by_category"]["budget_finance"] == 1
        assert data["download_queue"][0]["priority"] == 10

    def test_summary_report(self, tmp_dirs, sample_entity):
        writer = ProbeReportWriter(tmp_dirs["output"])
        # Write one entity report first
        writer.write_entity_report(
            sample_entity,
            platforms_detected=["Legistar"],
            bodies=[{"name": "City Council", "type": "council"}],
            meetings={"City Council": [{"date": "2024-01-15"}]},
            document_inventory=[
                {
                    "url": "https://example.com/doc.pdf",
                    "classifications": ["budget_finance"],
                    "priority": 10,
                    "source_body": "City Council",
                    "title": "Budget",
                },
            ],
            vocabulary_contributions={},
        )

        path = writer.write_summary_report(
            vocabulary_stats={"total_entries": 100},
        )

        assert path.exists()
        data = json.loads(path.read_text())
        assert data["entities_probed"] == 1
        assert data["total_documents_inventoried"] == 1


# ── ProbeConfig ────────────────────────────────────────────────────────────


class TestProbeConfig:
    def test_defaults(self, tmp_dirs):
        crawl_config = CrawlConfig(
            output_dir=tmp_dirs["output"],
            state_dir=tmp_dirs["state"],
            cache_dir=tmp_dirs["cache"],
        )
        probe_config = ProbeConfig(crawl_config=crawl_config)
        assert probe_config.max_meetings == 200
        assert probe_config.max_bodies == 50
        assert probe_config.download is False
        assert probe_config.output_dir == tmp_dirs["output"]


# ── DeepCrawlProbe integration ─────────────────────────────────────────────


class TestDeepCrawlProbe:
    @patch("crawler.probe.probe_pipeline.TieredHttpClient")
    @patch("crawler.probe.probe_pipeline.RequestLogger")
    def test_probe_one_entity(self, mock_logger_cls, mock_http_cls, tmp_dirs, sample_entity):
        """Test the full pipeline with mocked HTTP."""
        # Setup mock HTTP
        mock_http = MagicMock()
        mock_http_cls.return_value = mock_http

        homepage_html = """
        <html><body>
        <nav>
            <a href="/council">City Council</a>
            <a href="/planning">Planning Commission</a>
            <a href="/budget">Budget & Finance</a>
        </nav>
        <main>
            <a href="/docs/budget2024.pdf">FY2024 Budget</a>
        </main>
        </body></html>
        """

        meeting_html = """
        <html><body>
        <table>
        <tr>
            <td>January 15, 2024</td>
            <td><a href="/agenda-jan.pdf">Agenda</a></td>
        </tr>
        </table>
        </body></html>
        """

        def mock_get(url, **kwargs):
            resp = MagicMock()
            resp.status_code = 200
            if "rva.gov" in url and "/council" not in url and "/planning" not in url:
                resp.text = homepage_html
            else:
                resp.text = meeting_html
            resp.headers = {}
            resp.json = lambda: []
            return resp

        mock_http.get.side_effect = mock_get
        mock_http.set_phase = MagicMock()
        mock_http.set_entity = MagicMock()
        mock_http.close = MagicMock()

        mock_logger = MagicMock()
        mock_logger_cls.return_value = mock_logger

        crawl_config = CrawlConfig(
            output_dir=tmp_dirs["output"],
            state_dir=tmp_dirs["state"],
            cache_dir=tmp_dirs["cache"],
        )
        probe_config = ProbeConfig(crawl_config=crawl_config, run_id="test-run")

        probe = DeepCrawlProbe(probe_config)
        # Inject mocked HTTP
        probe._http_client = mock_http
        probe._request_logger = mock_logger

        try:
            results = probe.probe_entities([sample_entity])
        finally:
            probe._http_client = None
            probe._request_logger = None

        assert len(results) == 1
        assert results[0]["success"] is True
        assert results[0]["bodies_found"] >= 1

        # Check state was saved
        assert probe.state.is_entity_complete(sample_entity.census_id)

        # Check report was written
        report_dir = tmp_dirs["output"] / "probe-reports" / "va"
        assert report_dir.exists()

    def test_skip_no_web_entity(self, tmp_dirs):
        """Entities without web addresses are skipped."""
        entity = EntityTarget(
            census_id="9999",
            name="No Web Town",
            entity_type="municipality",
            state_code="VA",
            web_address="",
        )

        crawl_config = CrawlConfig(
            output_dir=tmp_dirs["output"],
            state_dir=tmp_dirs["state"],
            cache_dir=tmp_dirs["cache"],
        )
        probe_config = ProbeConfig(crawl_config=crawl_config)

        probe = DeepCrawlProbe(probe_config)
        # Won't need HTTP since entity has no web
        probe._http_client = MagicMock()
        probe._request_logger = MagicMock()

        try:
            results = probe.probe_entities([entity])
        finally:
            probe._http_client = None
            probe._request_logger = None

        # No results because entity was skipped
        assert len(results) == 0
        assert probe.state.should_skip("9999")


# ── Vocabulary growth across entities ──────────────────────────────────────


class TestVocabularyGrowth:
    def test_vocabulary_grows_across_entities(self, tmp_dirs):
        vocab = VocabularyStore(tmp_dirs["state"])
        initial_count = vocab.stats()["total_entries"]

        # Simulate entity 1 contributions
        vocab.learn_governing_bodies(
            [{"name": "Environmental Advisory Board", "type": "other"}],
            "City of Richmond",
        )
        vocab.learn_document_terms(
            [{"term": "Design Review Overlay", "subcategory": "zoning_permitting"}],
            "City of Richmond",
        )
        vocab.save()

        # Simulate entity 2 — reuses vocabulary
        assert vocab.match_body_name("Environmental Advisory Board") == "other"
        assert vocab.match_document_term("Design Review Overlay Application") == "zoning_permitting"

        # Entity 2 adds more
        vocab.learn_governing_bodies(
            [
                {"name": "Environmental Advisory Board", "type": "other"},
                {"name": "Stormwater Management Board", "type": "utility"},
            ],
            "City of Norfolk",
        )
        vocab.save()

        final_count = vocab.stats()["total_entries"]
        assert final_count > initial_count

        # Environmental board now has count=3 (seed count was not there, so 2 from learning)
        entry = vocab.governing_body_names.get("environmental advisory board")
        assert entry is not None
        assert entry["count"] == 2
