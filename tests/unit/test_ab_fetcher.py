"""Unit tests for ABFetcher.

Verifies that ABFetcher sends the correct headers for AB's product API
and that caching/rate-limiting plumbing works as expected.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.scrapers.cache.memory import MemoryCache
from app.scrapers.providers.greece.ab.fetcher import ABFetcher, _AB_API_HEADERS
from app.scrapers.utils.rate_limiter import NoOpRateLimiter


class TestABFetcherHeaders:
    def test_has_json_accept_header(self):
        assert "application/json" in _AB_API_HEADERS["Accept"]

    def test_has_xml_http_request_header(self):
        assert _AB_API_HEADERS.get("x-requested-with") == "XMLHttpRequest"

    def test_has_ab_referer(self):
        assert "ab.gr" in _AB_API_HEADERS.get("Referer", "")

    def test_has_ab_origin(self):
        assert "ab.gr" in _AB_API_HEADERS.get("Origin", "")

    def test_fetcher_inherits_headers(self):
        fetcher = ABFetcher(rate_limiter=NoOpRateLimiter())
        merged = fetcher._client._session.headers
        assert merged.get("x-requested-with") == "XMLHttpRequest"

    def test_headers_are_different_from_lidl(self):
        from app.scrapers.providers.greece.lidl.fetcher import _LIDL_API_HEADERS
        assert _AB_API_HEADERS["Referer"] != _LIDL_API_HEADERS["Referer"]
        assert _AB_API_HEADERS["Origin"] != _LIDL_API_HEADERS["Origin"]


class TestABFetcherCache:
    def test_cache_hit_skips_http(self):
        cache = MemoryCache()
        fetcher = ABFetcher(cache=cache, rate_limiter=NoOpRateLimiter())
        url = "https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts?page=1"

        mock_response = MagicMock()
        mock_response.text = '{"products": []}'
        mock_response.status_code = 200
        mock_response.headers = {}
        mock_response.encoding = "utf-8"

        with patch.object(fetcher._client, "get", return_value=mock_response) as mock_get:
            fetcher.fetch(url)
            fetcher.fetch(url)  # second call — should hit cache
            assert mock_get.call_count == 1  # HTTP called only once

    def test_context_manager_works(self):
        with ABFetcher(rate_limiter=NoOpRateLimiter()) as fetcher:
            assert fetcher is not None
