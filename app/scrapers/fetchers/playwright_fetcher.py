"""PlaywrightFetcher — downloads pages using headless Chromium."""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.config import AppSettings, get_settings
from app.logging import get_logger
from app.scrapers.base.fetcher import BaseFetcher
from app.scrapers.cache.base import BaseCache
from app.scrapers.clients.playwright import PlaywrightClient
from app.scrapers.models.raw import RawPage
from app.scrapers.utils.logging import log_fetch
from app.scrapers.utils.rate_limiter import RateLimiter

log = get_logger("scraper")


class PlaywrightFetcher(BaseFetcher):
    """Fetches pages by running a headless Chromium browser.

    Suitable for:
      - JavaScript-rendered single-page applications
      - Sites using infinite scroll / AJAX pagination
      - Sites that block requests without browser fingerprints

    Not suitable for:
      - High-volume scraping (slower than HTTPFetcher)
      → use HTTPFetcher when the site renders server-side
    """

    fetcher_type = "playwright"

    def __init__(
        self,
        settings: AppSettings | None = None,
        cache: BaseCache | None = None,
        rate_limiter: RateLimiter | None = None,
        wait_until: str = "networkidle",
    ) -> None:
        super().__init__(cache=cache, rate_limiter=rate_limiter)
        self._settings = settings or get_settings()
        self._client = PlaywrightClient(settings=self._settings)
        self._wait_until = wait_until

    def fetch(self, url: str, **kwargs) -> RawPage:
        """Navigate to a URL with Playwright and return the rendered HTML.

        Cache key: "fetch:<url>"
        TTL: settings.cache_ttl_prices (default 1 hour)

        kwargs:
            wait_until: override default wait strategy for this request
        """
        cache_key = self._cache_key(url)

        # ── Cache hit ─────────────────────────────────────────────────────────
        cached = self._cache.get(cache_key)
        if cached is not None:
            log_fetch(chain="playwright", url=url, status=200, cached=True)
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
        wait_until = kwargs.pop("wait_until", self._wait_until)
        html = self._client.get_html(url, wait_until=wait_until, **kwargs)

        log_fetch(chain="playwright", url=url, status=200)

        # ── Cache store ───────────────────────────────────────────────────────
        self._cache.set(
            cache_key,
            html,
            ttl=self._settings.cache_ttl_prices,
        )

        return RawPage(
            url=url,
            content=html,
            status_code=200,
            fetched_at=datetime.now(timezone.utc),
        )

    def close(self) -> None:
        self._client.close()
