"""ABProvider — AB Vassilopoulos (www.ab.gr) scraper.

AB Vassilopoulos is one of Greece's largest supermarket chains.
Their product catalogue is exposed through a paginated JSON REST API.

# Architecture

This provider follows the same structure as LidlProvider:
  get_category_urls() → list of initial category page URLs
  parse_category_page(page) → delegates to ABParser

Pagination is handled automatically by the runner:
  ABParser emits _next_url in ParsedProduct.extra whenever
  has_next_page=true in the API response.

# AB.gr product API

Category product listing endpoint (verified 2026-07):

    GET https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts
        ?format=json
        &sortby=top_sellers
        &page=1
        &page_size=24
        &cat_path=/c/{category-slug}/

Response:
    {
      "products": [...],
      "total_count": 150,
      "has_next_page": true,
      "next_page": 2,
      "page": 1
    }

# Differences from Lidl

  | Feature         | Lidl                | AB                          |
  |-----------------|---------------------|-----------------------------|
  | Prices          | float in JSON       | comma-decimal string        |
  | Brand           | nested brand obj    | flat string field           |
  | Image           | image.src           | thumb (absolute URL)        |
  | Pagination      | offset-based        | page-number-based           |
  | Availability    | isAvailable         | available                   |
  | Package hint    | subtitle            | qty                         |
  | Discount        | price.discount.pct  | derived from price/was      |
  | Next page key   | nextOffset          | has_next_page + next_page   |
"""

from __future__ import annotations

from app.logging import get_logger
from app.scrapers.base.provider import BaseProvider
from app.scrapers.models.parsed import ParsedProduct
from app.scrapers.models.raw import RawPage
from app.scrapers.providers.registry import register
from app.scrapers.providers.greece.ab.parser import ABParser

log = get_logger("scraper")

BASE_URL = "https://www.ab.gr"
PAGE_SIZE = 24

# AB Vassilopoulos category paths.
# Format: (display_name, category_path)
# Verified against www.ab.gr as of 2026-07.
CATEGORIES: list[tuple[str, str]] = [
    ("Γαλακτοκομικά & Αυγά",        "/c/galaktokomika-avga/"),
    ("Κρέας & Πουλερικά",            "/c/kreas-pouleriaka/"),
    ("Αλλαντικά & Τυριά",            "/c/allantika-tyria/"),
    ("Ψάρια & Θαλασσινά",            "/c/psaria-thalassina/"),
    ("Φρούτα & Λαχανικά",            "/c/frouta-lachanika/"),
    ("Αρτοποιεία & Ζαχαροπλαστεία", "/c/artopoieia/"),
    ("Κατεψυγμένα",                  "/c/katepsygmena/"),
    ("Ζυμαρικά & Ρύζι",             "/c/zymarika-ryzi/"),
    ("Ελαιόλαδο & Σπορέλαια",       "/c/elaiolado/"),
    ("Κονσέρβες & Τρόφιμα",         "/c/konserves-trofima/"),
    ("Αναψυκτικά & Χυμοί",          "/c/anapsyktika-xymoi/"),
    ("Νερά",                         "/c/nera/"),
    ("Καφές & Ροφήματα",             "/c/kafes-rofimata/"),
    ("Σνακ & Γλυκά",                 "/c/snak-glyka/"),
    ("Νοικοκυριό",                   "/c/noikokyrio/"),
    ("Προσωπική Φροντίδα",           "/c/prosopiki-frontida/"),
]


@register
class ABProvider(BaseProvider):
    """Scrapes all product listings from AB Vassilopoulos (www.ab.gr).

    fetcher_type = "http" — AB's product API responds to plain HTTP
    requests with the correct Accept/x-requested-with headers.
    """

    chain_slug = "ab"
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
        self._parser = ABParser()

    def get_category_urls(self) -> list[str]:
        """Return the first-page API URL for each AB product category.

        Subsequent pages are discovered automatically via has_next_page
        in the response (emitted as _next_url in ParsedProduct.extra).
        """
        urls = []
        for _name, path in CATEGORIES:
            url = (
                f"{BASE_URL}/api/2.0/page/custom-ajax/categoryproducts"
                f"?format=json&sortby=top_sellers&page=1"
                f"&page_size={PAGE_SIZE}&cat_path={path}"
            )
            urls.append(url)
        log.debug("ab_category_urls", count=len(urls))
        return urls

    def parse_category_page(self, page: RawPage) -> list[ParsedProduct]:
        """Parse one AB category page using ABParser."""
        return self._parser.parse(page)

    def get_base_url(self) -> str:
        return BASE_URL
