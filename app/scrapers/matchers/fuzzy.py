"""FuzzyMatcher — production matching engine (delegates to ChainMatcher).

This class preserves the public interface used by ScrapeRunner:
    matcher = FuzzyMatcher(session)
    result  = matcher.match(product)

The implementation is now fully delegated to ChainMatcher which runs a
prioritised strategy chain:
    Barcode → Exact name → Brand+size → RapidFuzz → AI stub → (optional) Create new

See app/scrapers/matchers/pipeline.py for the full architecture.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.scrapers.base.matcher import BaseMatcher
from app.scrapers.matchers.pipeline import ChainMatcher
from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.result import MatchResult


class FuzzyMatcher(BaseMatcher):
    """Production matcher — thin wrapper around ChainMatcher.

    Kept as the public entry point so ScrapeRunner needs no changes.
    Pass auto_create=True to enable automatic ProductMaster creation for
    products that don't match any existing master.
    """

    min_confidence: float = 0.78

    def __init__(self, session: Session, auto_create: bool = False) -> None:
        super().__init__(session)
        self._chain = ChainMatcher(session, auto_create=auto_create)

    def match(self, product: NormalizedProduct) -> MatchResult:
        return self._chain.match(product)

    def match_many(self, products: list[NormalizedProduct]) -> list[MatchResult]:
        return self._chain.match_many(products)
