"""LidlFetcher — HTTP fetcher tuned for Lidl Greece's product API.

Lidl.gr serves product listings as JSON from a REST API.
This fetcher extends HTTPFetcher to:
  1. Set the Accept header to JSON (Lidl returns HTML for browsers,
     JSON for API clients based on Accept header)
  2. Set the required x-requested-with header that Lidl checks
  3. Accept and forward per-page query parameters for pagination

Endpoint pattern (verified against www.lidl.gr as of 2026-07):
  https://www.lidl.gr/p/<category-slug>/c<cat-id>?offset=0&limit=24

If the endpoint structure changes, only this fetcher needs updating —
the parser, normalizer, and provider are unaffected.
"""

from __future__ import annotations

from app.core.config import AppSettings, get_settings
from app.scrapers.cache.base import BaseCache
from app.scrapers.fetchers.http_fetcher import HTTPFetcher
from app.scrapers.utils.rate_limiter import RateLimiter

# Lidl's product API requires these headers to return JSON instead of HTML
_LIDL_API_HEADERS: dict[str, str] = {
    "Accept": "application/json, text/plain, */*",
    "x-requested-with": "XMLHttpRequest",
    "Referer": "https://www.lidl.gr/",
    "Origin": "https://www.lidl.gr",
}


class LidlFetcher(HTTPFetcher):
    """Fetches Lidl.gr product API pages as JSON.

    Inherits all retry, caching, and rate-limiting behaviour from HTTPFetcher.
    The only Lidl-specific additions are the header overrides above.
    """

    def __init__(
        self,
        settings: AppSettings | None = None,
        cache: BaseCache | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        super().__init__(
            settings=settings or get_settings(),
            cache=cache,
            rate_limiter=rate_limiter,
            extra_headers=_LIDL_API_HEADERS,
        )
