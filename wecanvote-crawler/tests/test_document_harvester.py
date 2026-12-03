"""Tests for document_harvester URL rewriting logic."""
from __future__ import annotations

import pytest

from crawler.zoning_crawl.document_harvester import _rewrite_download_url


class TestRewriteDownloadUrl:
    """Tests for _rewrite_download_url()."""

    def test_documentcenter_view_appends_file(self):
        url = "https://www.example.gov/DocumentCenter/View/12345"
        assert _rewrite_download_url(url) == "https://www.example.gov/DocumentCenter/View/12345/file"

    def test_documentcenter_already_has_file_suffix(self):
        url = "https://www.example.gov/DocumentCenter/View/12345/file"
        # Should NOT double-append /file
        assert _rewrite_download_url(url) == url

    def test_documentcenter_case_insensitive(self):
        url = "https://www.example.gov/documentcenter/view/99999"
        assert _rewrite_download_url(url) == "https://www.example.gov/documentcenter/view/99999/file"

    def test_http_to_https_for_gov(self):
        url = "http://www.springfield.gov/docs/zoning.pdf"
        result = _rewrite_download_url(url)
        assert result.startswith("https://")
        assert "springfield.gov" in result

    def test_http_preserved_for_non_gov(self):
        url = "http://www.example.org/docs/zoning.pdf"
        result = _rewrite_download_url(url)
        assert result.startswith("http://")

    def test_spaces_encoded_in_path(self):
        url = "https://www.casper.gov/docs/zoning code/chapter 1.pdf"
        result = _rewrite_download_url(url)
        assert " " not in result
        assert "%20" in result

    def test_normal_pdf_url_unchanged(self):
        url = "https://www.example.com/documents/zoning-ordinance.pdf"
        assert _rewrite_download_url(url) == url

    def test_documentcenter_with_gov_http(self):
        """DocumentCenter on HTTP .gov should get both rewrites."""
        url = "http://www.springfield.gov/DocumentCenter/View/5678"
        result = _rewrite_download_url(url)
        assert result.startswith("https://")
        assert result.endswith("/file")

    def test_https_gov_no_scheme_change(self):
        url = "https://www.springfield.gov/docs/zoning.pdf"
        result = _rewrite_download_url(url)
        assert result == url

    def test_query_params_preserved(self):
        url = "https://www.example.gov/DocumentCenter/View/123?extra=1"
        # Has query param so path doesn't end with digits — no /file append
        result = _rewrite_download_url(url)
        assert "extra=1" in result
