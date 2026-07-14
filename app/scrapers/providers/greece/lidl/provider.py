"""LidlProvider — reference implementation for Lidl Greece.

This is the first concrete provider in CartPilot and serves as the
template for all future chain implementations.

# Architecture overview

The provider has two required methods:

  get_category_urls() → list[str]
      Returns the list of category API URLs to scrape.  The runner fetches
      each URL in turn and passes the raw page to parse_category_page().

  parse_category_page(page: RawPage) → list[ParsedProduct]
      Delegates to LidlParser.  The runner calls this once per fetched page.

Everything else (retry, caching, rate limiting, normalization, matching,
writing) is handled by the engine — this class contains ZERO engine logic.

# Lidl.gr product API

Category product listing endpoint (verified 2026-07):

    GET https://www.lidl.gr/p/{category-slug}/c{category-id}
        ?offset=0
        &limit=24
        &sort=price_asc

Returns JSON with shape: {"gridData": {"products": [...], "nextOffset": 24}}

The full category URL list is built from the CATEGORIES constant below.
To add or remove categories, edit that constant only.

# How to add a second supermarket (e.g. Sklavenitis)

1. Create app/scrapers/providers/greece/sklavenitis/
2. Copy this file structure (provider + parser + normalizer)
3. Change chain_slug = "sklavenitis"
4. Implement get_category_urls() with Sklavenitis URLs
5. Implement parse_category_page() using SklavenitiParser
6. @register does the rest — no engine changes needed
"""

from __future__ import annotations

from app.logging import get_logger
from app.scrapers.base.provider import BaseProvider
from app.scrapers.models.parsed import ParsedProduct
from app.scrapers.models.raw import RawPage
from app.scrapers.providers.registry import register
from app.scrapers.providers.greece.lidl.parser import LidlParser

log = get_logger("scraper")

BASE_URL = "https://www.lidl.gr"
PAGE_SIZE = 24

# Category API paths for Lidl Greece.
# Format: (display_name, category_path)
# Verified against www.lidl.gr as of 2026-07.
# If a category returns 0 products, the path may have changed — check site.
CATEGORIES: list[tuple[str, str]] = [
    ("Γαλακτοκομικά & Αυγά",   "/p/galaktokomikakai-avga/c1131"),
    ("Αλλαντικά & Τυριά",      "/p/allantikakai-tyria/c1133"),
    ("Κρέας & Πουλερικά",      "/p/kreaskai-poulerikakai/c1132"),
    ("Ψωμί & Αρτοποιία",       "/p/psomiartopoia/c1134"),
    ("Φρούτα & Λαχανικά",      "/p/froytakai-lachanika/c1135"),
    ("Κατεψυγμένα",            "/p/katepsygmena/c1136"),
    ("Ζυμαρικά & Ρύζι",        "/p/zymarika-ryzi/c1141"),
    ("Κονσέρβες & Παντοπωλείο","/p/konserveskai-pantopoleio/c1142"),
    ("Αναψυκτικά & Χυμοί",     "/p/anapsyktika-xymoi/c1143"),
    ("Καφές & Ροφήματα",       "/p/kafes-rofimata/c1144"),
    ("Σνακ & Γλυκά",           "/p/snakkai-glyka/c1145"),
    ("Είδη Οικιακής Χρήσης",   "/p/oikiaka/c1150"),
    ("Προσωπική Φροντίδα",     "/p/prosopiki-frontida/c1151"),
]


@register
class LidlProvider(BaseProvider):
    """Scrapes all product listings from Lidl Greece (www.lidl.gr).

    fetcher_type = "http" because Lidl's product API responds to plain
    HTTP requests with the right Accept/x-requested-with headers.
    If Lidl adds Cloudflare or changes to a SPA, switch to "playwright"
    without touching the parser or normalizer.
    """

    chain_slug = "lidl"
    country_code = "GR"
    fetcher_type = "http"
    requests_per_second = 0.5  # 1 request every 2 seconds

    default_headers = {
        "Accept": "application/json, text/plain, */*",
        "x-requested-with": "XMLHttpRequest",
        "Referer": BASE_URL + "/",
        "Origin": BASE_URL,
    }

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._parser = LidlParser()

    def get_category_urls(self) -> list[str]:
        """Return paginated API URLs for all Lidl product categories.

        Each URL targets the first page (offset=0) of one category.
        Subsequent pages are discovered automatically via the nextOffset
        field in the response (emitted as _next_url in ParsedProduct.extra).
        """
        urls = []
        for _name, path in CATEGORIES:
            url = f"{BASE_URL}{path}?offset=0&limit={PAGE_SIZE}&sort=price_asc"
            urls.append(url)
        log.debug("lidl_category_urls", count=len(urls))
        return urls

    def parse_category_page(self, page: RawPage) -> list[ParsedProduct]:
        """Parse one Lidl category page using LidlParser.

        The runner calls this for each URL returned by get_category_urls(),
        and again for each pagination URL found in ParsedProduct.extra._next_url.
        """
        return self._parser.parse(page)

    def get_base_url(self) -> str:
        return BASE_URL
