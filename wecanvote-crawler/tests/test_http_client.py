"""Tests for the HTTP client, challenge detector, and rate limiter."""
import pytest
import time
from unittest.mock import MagicMock, patch

from crawler.fetching.challenge import ChallengeDetector
from crawler.fetching.rate_limiter import PerDomainRateLimiter
from crawler.fetching.http_client import TieredHttpClient, _PlaywrightResponse


# ---------------------------------------------------------------------------
# ChallengeDetector
# ---------------------------------------------------------------------------

class TestChallengeDetector:
    """Test challenge detection for Cloudflare/Akamai."""

    def test_none_response(self):
        assert ChallengeDetector.is_challenge(None) is False

    def test_normal_200_response(self):
        resp = MagicMock()
        resp.status_code = 200
        resp.headers = {}
        resp.cookies = {}
        resp.text = "<html><body>Normal page</body></html>"
        assert ChallengeDetector.is_challenge(resp) is False

    def test_cloudflare_header_cf_mitigated(self):
        resp = MagicMock()
        resp.status_code = 403
        resp.headers = {"cf-mitigated": "challenge"}
        resp.cookies = {}
        assert ChallengeDetector.is_challenge(resp) is True

    def test_cloudflare_header_cf_chl_bypass(self):
        resp = MagicMock()
        resp.status_code = 200
        resp.headers = {"cf-chl-bypass": "1"}
        resp.cookies = {}
        assert ChallengeDetector.is_challenge(resp) is True

    def test_cloudflare_cookie_on_403(self):
        cookie = MagicMock()
        cookie.name = "__cf_bm"
        resp = MagicMock()
        resp.status_code = 403
        resp.headers = {}
        resp.cookies = [cookie]
        resp.text = "<html>Blocked</html>"
        assert ChallengeDetector.is_challenge(resp) is True

    def test_cloudflare_cookie_on_200_not_challenge(self):
        """CF cookies on a 200 should NOT be detected as challenge."""
        cookie = MagicMock()
        cookie.name = "__cf_bm"
        resp = MagicMock()
        resp.status_code = 200
        resp.headers = {}
        resp.cookies = [cookie]
        resp.text = "<html>Normal</html>"
        assert ChallengeDetector.is_challenge(resp) is False

    def test_akamai_cookie_on_503(self):
        cookie = MagicMock()
        cookie.name = "_abck"
        resp = MagicMock()
        resp.status_code = 503
        resp.headers = {}
        resp.cookies = [cookie]
        resp.text = "<html>Challenge</html>"
        assert ChallengeDetector.is_challenge(resp) is True

    def test_challenge_title_just_a_moment(self):
        resp = MagicMock()
        resp.status_code = 503
        resp.headers = {}
        resp.cookies = {}
        resp.text = "<html><title>Just a moment...</title></html>"
        assert ChallengeDetector.is_challenge(resp) is True

    def test_challenge_title_access_denied(self):
        resp = MagicMock()
        resp.status_code = 403
        resp.headers = {}
        resp.cookies = {}
        resp.text = "<html><title>Access Denied</title></html>"
        assert ChallengeDetector.is_challenge(resp) is True

    def test_challenge_title_attention_required(self):
        resp = MagicMock()
        resp.status_code = 403
        resp.headers = {}
        resp.cookies = {}
        resp.text = "<html><title>Attention Required! | Cloudflare</title></html>"
        assert ChallengeDetector.is_challenge(resp) is True

    def test_non_challenge_403(self):
        """A 403 without challenge indicators is not a challenge."""
        resp = MagicMock()
        resp.status_code = 403
        resp.headers = {}
        resp.cookies = {}
        resp.text = "<html><title>Forbidden</title><body>You do not have permission.</body></html>"
        assert ChallengeDetector.is_challenge(resp) is False

    def test_dict_cookies(self):
        """Handle response.cookies as a dict-like."""
        resp = MagicMock()
        resp.status_code = 503
        resp.headers = {}
        # First iteration will raise TypeError, fallback to keys()
        resp.cookies = {"__cf_bm": "value123"}
        resp.text = "<html>Challenge</html>"
        assert ChallengeDetector.is_challenge(resp) is True


# ---------------------------------------------------------------------------
# PerDomainRateLimiter
# ---------------------------------------------------------------------------

class TestPerDomainRateLimiter:
    """Test the per-domain rate limiter."""

    def test_extract_domain(self):
        assert PerDomainRateLimiter._extract_domain("https://www.example.com/path") == "www.example.com"
        assert PerDomainRateLimiter._extract_domain("http://CITY.GOV/page") == "city.gov"
        assert PerDomainRateLimiter._extract_domain("https://data.city.gov:8080/api") == "data.city.gov:8080"

    def test_first_request_no_wait(self):
        """First request to a domain should not wait."""
        limiter = PerDomainRateLimiter(rpm=60, default_delay=0)
        t0 = time.monotonic()
        limiter.wait("https://example.com/page1")
        elapsed = time.monotonic() - t0
        assert elapsed < 0.1

    def test_different_domains_no_wait(self):
        """Requests to different domains should not wait."""
        limiter = PerDomainRateLimiter(rpm=60, default_delay=0)
        t0 = time.monotonic()
        limiter.wait("https://domain-a.com/page")
        limiter.wait("https://domain-b.com/page")
        elapsed = time.monotonic() - t0
        assert elapsed < 0.1

    def test_same_domain_rate_limited(self):
        """Sequential requests to the same domain should be rate-limited."""
        limiter = PerDomainRateLimiter(rpm=120, default_delay=0)  # 0.5s interval
        limiter.wait("https://example.com/page1")
        t0 = time.monotonic()
        limiter.wait("https://example.com/page2")
        elapsed = time.monotonic() - t0
        # Should wait approximately 0.5s (60/120 = 0.5)
        assert elapsed >= 0.4

    def test_high_rpm_no_noticeable_delay(self):
        """Very high RPM should have negligible delay."""
        limiter = PerDomainRateLimiter(rpm=6000, default_delay=0)
        limiter.wait("https://example.com/page1")
        t0 = time.monotonic()
        limiter.wait("https://example.com/page2")
        elapsed = time.monotonic() - t0
        assert elapsed < 0.05


# ---------------------------------------------------------------------------
# _PlaywrightResponse shim
# ---------------------------------------------------------------------------

class TestPlaywrightResponse:
    """Test the Playwright response shim."""

    def test_text_property(self):
        resp = _PlaywrightResponse(200, {}, b"Hello World", "https://example.com")
        assert resp.text == "Hello World"

    def test_status_code(self):
        resp = _PlaywrightResponse(404, {}, b"Not Found", "https://example.com")
        assert resp.status_code == 404

    def test_raise_for_status_ok(self):
        resp = _PlaywrightResponse(200, {}, b"OK", "https://example.com")
        resp.raise_for_status()  # Should not raise

    def test_raise_for_status_error(self):
        resp = _PlaywrightResponse(500, {}, b"Error", "https://example.com")
        with pytest.raises(Exception):
            resp.raise_for_status()

    def test_json(self):
        import json
        data = {"key": "value", "count": 42}
        resp = _PlaywrightResponse(200, {}, json.dumps(data).encode(), "https://example.com")
        assert resp.json() == data

    def test_cookies_empty(self):
        resp = _PlaywrightResponse(200, {}, b"", "https://example.com")
        assert resp.cookies == {}


# ---------------------------------------------------------------------------
# TieredHttpClient
# ---------------------------------------------------------------------------

class TestTieredHttpClient:
    """Test the tiered HTTP client."""

    def test_init_defaults(self):
        client = TieredHttpClient()
        assert client.max_tier == 2
        assert client.phase == "discovery"
        client.close()

    def test_set_phase(self):
        client = TieredHttpClient()
        client.set_phase("crawl")
        assert client.phase == "crawl"
        client.close()

    def test_set_entity(self):
        client = TieredHttpClient()
        client.set_entity("City of Example")
        assert client.entity == "City of Example"
        client.close()

    def test_user_agent_default(self):
        client = TieredHttpClient()
        assert "Mozilla" in client.headers.get("User-Agent", "")
        client.close()

    def test_user_agent_custom(self):
        client = TieredHttpClient(user_agent="TestBot/1.0")
        assert client.headers.get("User-Agent") == "TestBot/1.0"
        client.close()

    @patch("requests.Session.request")
    def test_tier1_request(self, mock_request):
        """Tier 1 uses requests.Session."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.headers = {}
        mock_resp.text = "<html>OK</html>"
        mock_resp.cookies = {}
        mock_request.return_value = mock_resp

        client = TieredHttpClient(max_tier=1)
        resp = client.get("https://example.com/page")
        assert resp.status_code == 200
        mock_request.assert_called_once()
        client.close()

    @patch("requests.Session.request")
    def test_no_tiers_raises(self, mock_request):
        """When all tiers fail, the last error is raised."""
        mock_request.side_effect = ConnectionError("Network error")

        client = TieredHttpClient(max_tier=1)
        with pytest.raises(ConnectionError):
            client.get("https://example.com/page")
        client.close()

    def test_close_idempotent(self):
        """Calling close() multiple times should not raise."""
        client = TieredHttpClient()
        client.close()
        client.close()
