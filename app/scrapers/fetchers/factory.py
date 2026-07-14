"""FetcherFactory — creates the right fetcher for a given provider."""

from __future__ import annotations

from app.core.config import AppSettings, get_settings
from app.scrapers.base.fetcher import BaseFetcher
from app.scrapers.base.provider import BaseProvider
from app.scrapers.cache.base import BaseCache, NoOpCache
from app.scrapers.fetchers.http_fetcher import HTTPFetcher
from app.scrapers.fetchers.playwright_fetcher import PlaywrightFetcher
from app.scrapers.utils.rate_limiter import NoOpRateLimiter, RateLimiter


class FetcherFactory:
    """Creates BaseFetcher instances appropriate for a provider's fetcher_type.

    Usage:
        fetcher = FetcherFactory.create(provider, cache=disk_cache)
        with fetcher:
            page = fetcher.fetch("https://example.com/category")
    """

    @staticmethod
    def create(
        provider: BaseProvider,
        cache: BaseCache | None = None,
        rate_limiter: RateLimiter | None = None,
        settings: AppSettings | None = None,
    ) -> BaseFetcher:
        """Instantiate the correct fetcher for the provider.

        Args:
            provider:     Provider whose fetcher_type and default_headers guide selection.
            cache:        Cache backend to use (defaults to NoOpCache).
            rate_limiter: Rate limiter to use (defaults to provider's rps via RateLimiter).
            settings:     App settings (defaults to get_settings()).

        Returns:
            Configured HTTPFetcher or PlaywrightFetcher.

        Raises:
            ValueError: if provider.fetcher_type is unrecognised.
        """
        resolved_settings = settings or get_settings()
        resolved_cache = cache if cache is not None else NoOpCache()
        resolved_limiter = rate_limiter or RateLimiter(
            requests_per_second=provider.requests_per_second
        )

        if provider.fetcher_type == "http":
            return HTTPFetcher(
                settings=resolved_settings,
                cache=resolved_cache,
                rate_limiter=resolved_limiter,
                extra_headers=provider.default_headers or None,
            )

        if provider.fetcher_type == "playwright":
            return PlaywrightFetcher(
                settings=resolved_settings,
                cache=resolved_cache,
                rate_limiter=resolved_limiter,
            )

        raise ValueError(
            f"Unknown fetcher_type {provider.fetcher_type!r} on "
            f"{provider.__class__.__name__}. Expected 'http' or 'playwright'."
        )
