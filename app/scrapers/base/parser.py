"""BaseParser — abstract contract for HTML/JSON → ParsedProduct conversion."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.scrapers.models.parsed import ParsedCategory, ParsedProduct
from app.scrapers.models.raw import RawPage


class BaseParser(ABC):
    """Converts a RawPage into a list of ParsedProducts.

    One concrete Parser per supermarket chain (chain-specific HTML/JSON
    structure lives here and nowhere else in the engine).

    A Parser must:
      - Be stateless (no instance variables that accumulate state between calls)
      - Never raise — return an empty list on parse failure
      - Never validate data types — leave that to the Normalizer
      - Extract raw strings exactly as found in the source
    """

    @abstractmethod
    def parse(self, page: RawPage) -> list[ParsedProduct]:
        """Extract all products from a listing or detail page.

        Args:
            page: The downloaded page (HTML or JSON string in .content).

        Returns:
            A list of ParsedProduct with raw (un-validated) field values.
            Empty list if no products found or parsing fails.
        """

    def parse_categories(self, page: RawPage) -> list[ParsedCategory]:
        """Extract category links from a navigation or sitemap page.

        Override in parsers that need to discover categories dynamically.
        Default returns empty list.
        """
        return []

    def _safe_text(self, element, default: str = "") -> str:
        """Extract text from a BeautifulSoup element safely."""
        if element is None:
            return default
        return element.get_text(strip=True)

    def _safe_attr(self, element, attr: str, default: str = "") -> str:
        """Extract an attribute from a BeautifulSoup element safely."""
        if element is None:
            return default
        return element.get(attr, default) or default
