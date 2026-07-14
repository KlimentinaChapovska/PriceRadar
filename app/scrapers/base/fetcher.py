"""BaseFetcher — abstract contract for page/response downloaders."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from app.scrapers.cache.base import BaseCache, NoOpCache
from app.scrapers.models.raw import RawPage, RawResponse
from app.scrapers.utils.rate_limiter import NoOpRateLimiter, RateLimiter


class BaseFetcher(ABC):
    """Downloads pages and JSON responses.  One concrete class per transport.

    Concrete implementations:
      - HTTPFetcher   — uses requests/httpx (for REST APIs and plain HTML)
      - PlaywrightFetcher — uses Playwright (for JS-heavy SPAs)

    Both accept the same interface so Providers don't know or care which
    transport is used underneath.
    """

    fetcher_type: Literal["http", "playwright"] = "http"

    def __init__(
        self,
        cache: BaseCache | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        self._cache = cache or NoOpCache()
        self._rate_limiter = rate_limiter or NoOpRateLimiter()

    @abstractmethod
    def fetch(self, url: str, **kwargs) -> RawPage:
        """Fetch a single URL and return a RawPage.

        Implementations must:
          1. Check the cache before making a network call.
          2. Respect the rate limiter before each request.
          3. Apply retry logic on transient failures.
          4. Store the result in cache after a successful fetch.
        """

    def fetch_many(self, urls: list[str], **kwargs) -> list[RawPage]:
        """Fetch multiple URLs sequentially.

        Subclasses may override this to parallelize when safe to do so.
        """
        results: list[RawPage] = []
        for url in urls:
            try:
                results.append(self.fetch(url, **kwargs))
            except Exception as exc:
                from app.logging import get_logger
                get_logger("scraper").warning(
                    "fetch_many: skipping {url} due to {exc}",
                    url=url,
                    exc=exc,
                )
        return results

    @abstractmethod
    def close(self) -> None:
        """Release any held resources (browser, connection pool)."""

    def __enter__(self) -> BaseFetcher:
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def _cache_key(self, url: str) -> str:
        return f"fetch:{url}"
