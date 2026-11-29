"""Tests for the VocabularyStore."""
from __future__ import annotations

import json
import pytest
from pathlib import Path

from crawler.probe.vocabulary import VocabularyStore


@pytest.fixture
def tmp_state_dir(tmp_path):
    state_dir = tmp_path / "state"
    state_dir.mkdir()
    return state_dir


@pytest.fixture
def vocab(tmp_state_dir):
    return VocabularyStore(tmp_state_dir)


class TestVocabularyInit:
    def test_seed_on_first_load(self, vocab):
        """Vocabulary initialises with seed data when no file exists."""
        assert len(vocab.nav_link_patterns) > 40
        assert len(vocab.governing_body_names) > 25
        assert len(vocab.document_type_terms) > 30
        assert len(vocab.url_path_patterns) > 15

    def test_persistence_round_trip(self, tmp_state_dir):
        v1 = VocabularyStore(tmp_state_dir)
        v1.learn_nav_links(
            [{"text": "New Pattern XYZ", "subcategory": "meeting_legislative"}],
            "test-entity",
        )
        v1.save()

        v2 = VocabularyStore(tmp_state_dir)
        assert "new pattern xyz" in v2.nav_link_patterns

    def test_reset(self, vocab, tmp_state_dir):
        vocab.learn_nav_links(
            [{"text": "Custom Pattern", "subcategory": "budget_finance"}],
            "test",
        )
        vocab.save()
        vocab.reset()
        assert "custom pattern" not in vocab.nav_link_patterns
        # Should still have seeds
        assert "city council" in vocab.nav_link_patterns


class TestMatchMethods:
    def test_match_nav_link_exact(self, vocab):
        assert vocab.match_nav_link("City Council") == "meeting_legislative"

    def test_match_nav_link_partial(self, vocab):
        assert vocab.match_nav_link("City Council Meetings Archive") == "meeting_legislative"

    def test_match_nav_link_no_match(self, vocab):
        assert vocab.match_nav_link("Garbage Pickup Schedule") is None

    def test_match_body_name_exact(self, vocab):
        assert vocab.match_body_name("Planning Commission") == "planning"

    def test_match_body_name_partial(self, vocab):
        assert vocab.match_body_name("Joint Planning Commission Meeting") == "planning"

    def test_match_body_name_zoning(self, vocab):
        assert vocab.match_body_name("Board of Zoning Appeals") == "zoning"

    def test_match_document_term(self, vocab):
        assert vocab.match_document_term("Special Use Permit Application") == "zoning_permitting"

    def test_match_document_term_budget(self, vocab):
        assert vocab.match_document_term("FY2024 Adopted Budget") == "budget_pension"

    def test_match_document_term_no_match(self, vocab):
        assert vocab.match_document_term("Random Newsletter") is None


class TestURLPatternBoost:
    def test_known_pattern_gets_boost(self, vocab):
        # Seed patterns start with count=1, so no boost yet
        assert vocab.url_pattern_boost("https://city.gov/agendacenter") == 0

    def test_high_frequency_boost(self, tmp_state_dir):
        v = VocabularyStore(tmp_state_dir)
        # Manually bump count to 10
        v._data["url_path_patterns"]["/agendacenter"]["count"] = 10
        assert v.url_pattern_boost("https://city.gov/agendacenter") == 2

    def test_medium_frequency_boost(self, tmp_state_dir):
        v = VocabularyStore(tmp_state_dir)
        v._data["url_path_patterns"]["/agendacenter"]["count"] = 5
        assert v.url_pattern_boost("https://city.gov/agendacenter") == 1

    def test_no_match_no_boost(self, vocab):
        assert vocab.url_pattern_boost("https://city.gov/parks/trails") == 0


class TestLearning:
    def test_learn_nav_links(self, vocab):
        new = vocab.learn_nav_links(
            [
                {"text": "Board of Equalization", "subcategory": "budget_finance"},
                {"text": "Home", "subcategory": "meeting_legislative"},  # stop word
                {"text": "ab", "subcategory": "meeting_legislative"},  # too short
            ],
            "City of Test",
        )
        assert "board of equalization" in new
        assert len(new) == 1  # stop word + short filtered out

    def test_learn_increments_count(self, vocab):
        vocab.learn_nav_links(
            [{"text": "City Council", "subcategory": "meeting_legislative"}],
            "Entity A",
        )
        assert vocab.nav_link_patterns["city council"]["count"] == 2  # was 1 from seed

    def test_learn_governing_bodies(self, vocab):
        new = vocab.learn_governing_bodies(
            [
                {"name": "Environmental Advisory Board", "type": "other"},
                {"name": "City Council", "type": "council"},  # already seeded
            ],
            "City of Test",
        )
        assert "environmental advisory board" in new
        assert "city council" not in new

    def test_learn_document_terms(self, vocab):
        new = vocab.learn_document_terms(
            [{"term": "Design Review Overlay", "subcategory": "zoning_permitting"}],
            "City of Test",
        )
        assert "design review overlay" in new

    def test_learn_url_patterns(self, vocab):
        new = vocab.learn_url_patterns(
            ["https://city.gov/permits/applications/form1.pdf"],
            "City of Test",
        )
        assert "/permits/applications" in new

    def test_learn_platform_slug(self, vocab):
        vocab.learn_platform_slug("legistar", "richmond", "richmondva")
        assert vocab.get_platform_slug("legistar", "richmond") == "richmondva"

    def test_platform_slug_missing(self, vocab):
        assert vocab.get_platform_slug("legistar", "nonexistent") is None


class TestStatistics:
    def test_stats_has_expected_keys(self, vocab):
        s = vocab.stats()
        assert "nav_link_patterns" in s
        assert "governing_body_names" in s
        assert "document_type_terms" in s
        assert "url_path_patterns" in s
        assert "platform_slugs" in s
        assert "total_entries" in s
        assert s["total_entries"] > 100

    def test_top_patterns(self, vocab):
        # Bump one entry
        vocab._data["nav_link_patterns"]["city council"]["count"] = 50
        top = vocab.top_patterns("nav_link_patterns", n=3)
        assert top[0][0] == "city council"
        assert top[0][1] == 50
