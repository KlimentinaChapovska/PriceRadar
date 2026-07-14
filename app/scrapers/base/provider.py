"""BaseProvider — abstract contract for a supermarket chain scraper.

A Provider defines WHAT to scrape and HOW to parse it.
The Runner (scheduler/runner.py) defines WHEN and drives the pipeline.

Implementing a new supermarket requires:
  1. Subclass BaseProvider
  2. Set chain_slug, fetcher_type, country_code
  3. Implement get_category_urls() → list[str]
  4. Implement parse_category_page(page) → list[ParsedProduct]
  5. Register in providers/registry.py

Everything else (retry, caching, normalization, matching, DB write)
is handled by the engine.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar, Literal

from app.core.config import AppSettings, get_settings
from app.logging import get_logger
from app.scrapers.models.parsed import ParsedCategory, ParsedProduct
from app.scrapers.models.raw import RawPage


class BaseProvider(ABC):
    """Defines one supermarket chain's scraping configuration and parsing logic.

    Class variables (override in every subclass):
        chain_slug:   Matches StoreChain.slug in the database ("lidl", "ab_vassilopoulos").
        country_code: ISO 3166-1 alpha-2 ("GR").
        fetcher_type: "http" for plain HTML/REST,  "playwright" for JS-heavy SPAs.

    Why class variables instead of __init__ parameters?
    These are properties of the chain, not of a specific run.
    The registry uses them for introspection without instantiating providers.
    """

    chain_slug: ClassVar[str] = ""
    country_code: ClassVar[str] = "GR"
    fetcher_type: ClassVar[Literal["http", "playwright"]] = "http"

    # Override to inject custom headers (e.g. API keys, session cookies)
    default_headers: ClassVar[dict[str, str]] = {}

    # Rate limit for this specific chain (requests per second)
    requests_per_second: ClassVar[float] = 0.5

    def __init__(self, settings: AppSettings | None = None) -> None:
        if not self.chain_slug:
            raise ValueError(
                f"{self.__class__.__name__} must define a non-empty chain_slug"
            )
        self._settings = settings or get_settings()
        self._log = get_logger("scraper")

    # ── Abstract interface ────────────────────────────────────────────────────

    @abstractmethod
    def get_category_urls(self) -> list[str]:
        """Return the list of category page URLs to scrape.

        These URLs are passed to the Fetcher one by one.
        Return a stable, deterministic list — do not include pagination
        URLs here; handle pagination inside parse_category_page().
        """

    @abstractmethod
    def parse_category_page(self, page: RawPage) -> list[ParsedProduct]:
        """Extract all products visible on one category page.

        This is the core chain-specific logic.  The method receives the
        raw downloaded page and must return ParsedProduct instances with
        raw (un-normalised) field values.

        Pagination:
          If the page has a "next page" link, include it in the returned
          products' extra dict as {"_next_url": "https://..."} — the Runner
          will detect and enqueue it automatically.
        """

    # ── Optional overrides ────────────────────────────────────────────────────

    def get_product_urls(self, page: RawPage) -> list[str]:
        """For detail-page scrapers: extract individual product URLs.

        Default returns empty list (listing-page scrapers don't need this).
        Override when the category page only shows thumbnails and full product
        data requires visiting each product's own URL.
        """
        return []

    def parse_product_page(self, page: RawPage) -> ParsedProduct | None:
        """For detail-page scrapers: parse one product detail page.

        Default returns None.  Override alongside get_product_urls().
        """
        return None

    def parse_categories(self, page: RawPage) -> list[ParsedCategory]:
        """Discover all category URLs from a sitemap or navigation page.

        Default returns empty list.  Override for chains whose category
        list changes frequently and should be discovered dynamically.
        """
        return []

    def get_base_url(self) -> str:
        """Return the chain's website root URL (for building relative links)."""
        return ""

    # ── Introspection ─────────────────────────────────────────────────────────

    @classmethod
    def describe(cls) -> dict:
        """Return a summary of this provider's configuration."""
        return {
            "chain_slug": cls.chain_slug,
            "country_code": cls.country_code,
            "fetcher_type": cls.fetcher_type,
            "requests_per_second": cls.requests_per_second,
            "class": cls.__name__,
        }

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} chain={self.chain_slug!r}>"
