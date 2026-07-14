"""BaseMatcher — abstract contract for linking NormalizedProduct to ProductMaster.

Matching is the hardest problem in price intelligence:
  "Coca Cola Zero PET 500ml" (AB) == "Coca-Cola Zero 0.5L" (Lidl)?

The interface here makes no assumption about HOW matching works.
Concrete implementations (planned, not yet built):
  - BarcodeMatcher  — exact EAN lookup in product_masters.barcode (fastest)
  - ExactMatcher    — case-insensitive name+brand+size match
  - FuzzyMatcher    — RapidFuzz token_sort_ratio on normalized_name
  - ManualMatcher   — admin-confirmed mappings stored in a separate table

Matchers can be chained: try barcode first, fall back to fuzzy.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from sqlalchemy.orm import Session

from app.scrapers.models.result import MatchResult
from app.scrapers.models.normalized import NormalizedProduct


class BaseMatcher(ABC):
    """Links a NormalizedProduct to a ProductMaster row in the database."""

    # Minimum confidence score (0.0–1.0) to accept a match.
    # Subclasses should set a sensible default for their algorithm.
    min_confidence: float = 0.0

    def __init__(self, session: Session) -> None:
        self._session = session

    @abstractmethod
    def match(self, product: NormalizedProduct) -> MatchResult:
        """Attempt to find a matching ProductMaster.

        Returns a MatchResult with:
          - master_id = None and match_method = "unmatched" when no match found
          - confidence = 1.0 for deterministic matches (barcode, exact)
          - confidence = 0.0-1.0 for probabilistic matches (fuzzy)
        """

    def match_many(self, products: list[NormalizedProduct]) -> list[MatchResult]:
        """Match a batch of products.

        Default implementation iterates sequentially.  Override to batch
        DB queries for performance.
        """
        return [self.match(p) for p in products]
