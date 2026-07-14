"""DEPRECATED — superseded by app/scrapers/base/ package (Phase 3).

This file is kept to avoid breaking any existing imports that reference
app.scrapers.base directly.  Python loads the app/scrapers/base/ package
in preference to this module, so it is effectively unreachable.

All base classes have moved to:
    app/scrapers/base/provider.py   → BaseProvider
    app/scrapers/base/fetcher.py    → BaseFetcher
    app/scrapers/base/parser.py     → BaseParser
    app/scrapers/base/normalizer.py → BaseNormalizer
    app/scrapers/base/matcher.py    → BaseMatcher
    app/scrapers/base/writer.py     → BaseWriter

Do NOT add new code here.
"""

from __future__ import annotations

import random
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.core.config import AppSettings, get_settings
from app.core.exceptions import ScraperError
from app.logging import get_logger
from app.utils.validators import ScrapedProductSchema

log = get_logger("scraper")


@dataclass
class ScraperResult:
    """Container returned by every scraper run."""

    chain: str
    country_code: str
    products: list[ScrapedProductSchema] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    pages_scraped: int = 0
    duration_seconds: float = 0.0

    @property
    def success_rate(self) -> float:
        total = len(self.products) + len(self.errors)
        if total == 0:
            return 0.0
        return len(self.products) / total


class BaseScraper(ABC):
    """Contract that all scrapers must fulfil.

    Subclasses implement ``scrape_category`` and ``scrape_product``.
    Rate limiting, retries, and logging are handled by this base.
    """

    #: Must be set by each subclass to match a key in SUPPORTED_SUPERMARKETS
    chain: str = ""
    country_code: str = "GR"

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or get_settings()
        self._session: Any = None   # requests.Session or Playwright page

    # ── Abstract interface ────────────────────────────────────────────────────

    @abstractmethod
    def scrape_all(self) -> ScraperResult:
        """Scrape the entire catalogue and return a ScraperResult."""

    @abstractmethod
    def scrape_category(self, category_url: str) -> list[dict[str, Any]]:
        """Scrape a single category page and return raw product dicts."""

    @abstractmethod
    def scrape_product(self, product_url: str) -> dict[str, Any] | None:
        """Scrape a single product detail page."""

    # ── Shared helpers ────────────────────────────────────────────────────────

    def _rate_limit(self) -> None:
        """Sleep a random amount between configured min/max delay."""
        delay = random.uniform(
            self._settings.scraper_delay_min,
            self._settings.scraper_delay_max,
        )
        log.debug("Rate limiting: sleeping {delay:.2f}s", delay=delay)
        time.sleep(delay)

    def _validate_products(
        self, raw: list[dict[str, Any]]
    ) -> tuple[list[ScrapedProductSchema], list[str]]:
        """Validate a list of raw dicts through ScrapedProductSchema.

        Returns (valid_products, error_messages).
        """
        valid: list[ScrapedProductSchema] = []
        errors: list[str] = []

        for item in raw:
            try:
                item.setdefault("chain", self.chain)
                product = ScrapedProductSchema(**item)
                valid.append(product)
            except Exception as exc:
                msg = f"Validation failed for {item.get('name', '?')!r}: {exc}"
                log.warning(msg)
                errors.append(msg)

        return valid, errors

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} chain={self.chain!r}>"


class BasePlaywrightScraper(BaseScraper):
    """Base for scrapers that need a real browser (JavaScript-heavy sites)."""

    def _get_browser_options(self) -> dict[str, Any]:
        return {
            "headless": self._settings.scraper_headless,
            "timeout": self._settings.scraper_timeout * 1000,  # Playwright uses ms
        }


class BaseRequestsScraper(BaseScraper):
    """Base for scrapers that work with plain HTTP requests."""

    def _build_headers(self) -> dict[str, str]:
        return {
            "User-Agent": self._settings.scraper_user_agent,
            "Accept-Language": "el-GR,el;q=0.9,en;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
