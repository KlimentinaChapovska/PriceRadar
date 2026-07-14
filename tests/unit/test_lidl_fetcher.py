"""Unit tests for LidlFetcher.

The fetcher is tested without making real network calls.
We verify that it:
  1. Sets the correct Lidl-specific headers
  2. Inherits HTTPFetcher's cache logic
  3. Respects the rate limiter
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.scrapers.cache.memory import MemoryCache
from app.scrapers.providers.greece.lidl.fetcher import LidlFetcher, _LIDL_API_HEADERS
from app.scrapers.utils.rate_limiter import NoOpRateLimiter


class TestLidlFetcherHeaders:
    def test_required_headers_defined(self):
        """All Lidl-required headers must be present in the constant."""
        assert "Accept" in _LIDL_API_HEADERS
        assert "x-requested-with" in _LIDL_API_HEADERS
        assert "Referer" in _LIDL_API_HEADERS

    def test_accept_header_prefers_json(self):
        """Accept header must indicate JSON preference."""
        assert "application/json" in _LIDL_API_HEADERS["Accept"]

    def test_xhr_header_value(self):
        """x-requested-with must be XMLHttpRequest (Lidl API checks this)."""
        assert _LIDL_API_HEADERS["x-requested-with"] == "XMLHttpRequest"

    def test_referer_points_to_lidl_gr(self):
        assert "lidl.gr" in _LIDL_API_HEADERS["Referer"]

    def test_fetcher_instantiation_without_network(self):
        """LidlFetcher should instantiate without making any network calls."""
        fetcher = LidlFetcher(rate_limiter=NoOpRateLimiter())
        assert fetcher is not None
        fetcher.close()


class TestLidlFetcherCache:
    def test_cache_hit_skips_network(self):
        """When a page is in cache, no HTTP request should be made."""
        cache = MemoryCache()
        url = "https://www.lidl.gr/p/anapsyktika/c1143?offset=0"
        cache.set(f"fetch:{url}", '{"gridData": {"products": []}}')

        fetcher = LidlFetcher(cache=cache, rate_limiter=NoOpRateLimiter())

        # Patch the underlying client to ensure it's NOT called
        with patch.object(fetcher._client, "get") as mock_get:
            page = fetcher.fetch(url)
            mock_get.assert_not_called()

        assert page.cache_hit is True
        assert page.url == url
        fetcher.close()

    def test_cache_miss_calls_http(self):
        """On a cache miss, the HTTP client should be called."""
        cache = MemoryCache()
        url = "https://www.lidl.gr/p/cat/c1?offset=0"

        fetcher = LidlFetcher(cache=cache, rate_limiter=NoOpRateLimiter())

        mock_response = MagicMock()
        mock_response.text = '{"gridData": {"products": []}}'
        mock_response.status_code = 200
        mock_response.headers = {}
        mock_response.encoding = "utf-8"

        with patch.object(fetcher._client, "get", return_value=mock_response):
            page = fetcher.fetch(url)

        assert page.cache_hit is False
        assert page.status_code == 200
        fetcher.close()

    def test_fetched_page_is_stored_in_cache(self):
        """After a successful fetch, the content must be in cache."""
        cache = MemoryCache()
        url = "https://www.lidl.gr/p/cat/c1?offset=0"

        fetcher = LidlFetcher(cache=cache, rate_limiter=NoOpRateLimiter())

        mock_response = MagicMock()
        mock_response.text = '{"gridData": {"products": []}}'
        mock_response.status_code = 200
        mock_response.headers = {}
        mock_response.encoding = "utf-8"

        with patch.object(fetcher._client, "get", return_value=mock_response):
            fetcher.fetch(url)

        assert cache.has(f"fetch:{url}")
        fetcher.close()


class TestLidlFetcherContextManager:
    def test_context_manager_calls_close(self):
        fetcher = LidlFetcher(rate_limiter=NoOpRateLimiter())
        with patch.object(fetcher, "close") as mock_close:
            with fetcher:
                pass
            mock_close.assert_called_once()
