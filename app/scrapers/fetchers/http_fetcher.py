"""HTTPFetcher — downloads pages using the requests-based HTTPClient."""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.config import AppSettings, get_settings
from app.logging import get_logger
from app.scrapers.base.fetcher import BaseFetcher
from app.scrapers.cache.base import BaseCache, NoOpCache
from app.scrapers.clients.http import HTTPClient
from app.scrapers.models.raw import RawPage
from app.scrapers.utils.logging import log_fetch
from app.scrapers.utils.rate_limiter import NoOpRateLimiter, RateLimiter

log = get_logger("scraper")


class HTTPFetcher(BaseFetcher):
    """Fetches pages via plain HTTP requests.

    Suitable for:
      - Static HTML pages
      - JSON REST APIs
      - Sites that render content server-side

    Not suitable for:
      - Single-page applications that need JavaScript execution
      → use PlaywrightFetcher for those
    """

    fetcher_type = "http"

    def __init__(
        self,
        settings: AppSettings | None = None,
        cache: BaseCache | None = None,
        rate_limiter: RateLimiter | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(cache=cache, rate_limiter=rate_limiter)
        self._settings = settings or get_settings()
        self._client = HTTPClient(settings=self._settings)
        if extra_headers:
            self._client.update_headers(extra_headers)

    def fetch(self, url: str, **kwargs) -> RawPage:
        """Fetch a URL with cache check, rate limiting, and retry.

        Cache key: "fetch:<url>"
        TTL: settings.cache_ttl_prices (default 1 hour)
        """
        cache_key = self._cache_key(url)

        # ── Cache hit ─────────────────────────────────────────────────────────
        cached = self._cache.get(cache_key)
        if cached is not None:
            log_fetch(chain="http", url=url, status=200, cached=True)
            return RawPage(
                url=url,
                content=cached,
                status_code=200,
                fetched_at=datetime.now(timezone.utc),
                cache_hit=True,
            )

        # ── Rate limit ────────────────────────────────────────────────────────
        self._rate_limiter.wait()

        # ── Fetch ─────────────────────────────────────────────────────────────
        response = self._client.get(url, **kwargs)
        content = response.text

        log_fetch(chain="http", url=url, status=response.status_code)

        # ── Cache store ───────────────────────────────────────────────────────
        self._cache.set(
            cache_key,
            content,
            ttl=self._settings.cache_ttl_prices,
        )

        return RawPage(
            url=url,
            content=content,
            status_code=response.status_code,
            headers=dict(response.headers),
            fetched_at=datetime.now(timezone.utc),
            encoding=response.encoding or "utf-8",
        )

    def close(self) -> None:
        self._client.close()
