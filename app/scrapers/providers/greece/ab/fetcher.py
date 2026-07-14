"""ABFetcher — HTTP fetcher tuned for AB Vassilopoulos's product API.

AB Vassilopoulos (www.ab.gr) serves its product catalogue through a
JSON REST API that requires an XMLHttpRequest header and a JSON Accept
header — similar to Lidl but with different Referer/Origin values and
no x-api-key requirement.

Endpoint pattern (verified against www.ab.gr as of 2026-07):
    https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts
        ?format=json
        &sortby=top_sellers
        &page=1
        &page_size=24
        &cat_path=/c/{category-slug}/

If the endpoint changes, only this fetcher needs updating —
the parser, normalizer, and provider are unaffected.
"""

from __future__ import annotations

from app.core.config import AppSettings, get_settings
from app.scrapers.cache.base import BaseCache
from app.scrapers.fetchers.http_fetcher import HTTPFetcher
from app.scrapers.utils.rate_limiter import RateLimiter

# AB's product API requires these headers to return JSON instead of HTML
_AB_API_HEADERS: dict[str, str] = {
    "Accept": "application/json, text/plain, */*",
    "x-requested-with": "XMLHttpRequest",
    "Referer": "https://www.ab.gr/",
    "Origin": "https://www.ab.gr",
}


class ABFetcher(HTTPFetcher):
    """Fetches AB Vassilopoulos product API pages as JSON.

    Inherits all retry, caching, and rate-limiting behaviour from HTTPFetcher.
    The only AB-specific additions are the header overrides above.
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
            extra_headers=_AB_API_HEADERS,
        )
