"""BaseNormalizer — abstract contract for ParsedProduct → NormalizedProduct."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.parsed import ParsedProduct


class BaseNormalizer(ABC):
    """Transforms a ParsedProduct into a clean, typed NormalizedProduct.

    The normalizer is the boundary between chain-specific raw data and
    chain-agnostic clean data.  It must:
      - Parse price strings ("2,49 €") into floats
      - Split unit strings ("500gr") into (500, "g")
      - Compute discount_percentage when both prices are known
      - Normalize product names for fuzzy matching
      - Return None for products that cannot be salvaged (missing name/price)

    The base class ships a default implementation of common normalization
    tasks.  Concrete classes can override individual methods for chain
    quirks (e.g. a chain that uses "/" as decimal separator).
    """

    @abstractmethod
    def normalize(
        self,
        product: ParsedProduct,
        chain_slug: str,
    ) -> NormalizedProduct | None:
        """Normalize one ParsedProduct.

        Returns None if the product is too malformed to be useful
        (missing name, invalid price, etc.).
        """
