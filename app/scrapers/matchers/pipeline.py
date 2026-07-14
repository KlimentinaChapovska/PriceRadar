"""ChainMatcher — the production matching engine.

Runs a configurable list of strategies in order.
The first strategy to return a non-None MatchResult wins.

Default chain (in order):
  1. BarcodeStrategy        confidence 1.00  — EAN/UPC exact lookup
  2. ExactNameStrategy      confidence 1.00  — unit-normalised name equality
  3. BrandSizeStrategy      confidence 0.95  — same brand + equivalent package size
  4. RapidFuzzStrategy      confidence 0.78–0.92  — token_sort_ratio similarity
  5. AIMatchStrategy        confidence N/A   — stub; fires only if can_use_ai=True
  6. CreateNewMasterStrategy confidence 1.00  — fires only if auto_create=True

Usage:
    matcher = ChainMatcher(session)
    result = matcher.match(normalized_product)
    print(result.match_method, result.confidence)

Enabling auto-create:
    matcher = ChainMatcher(session, auto_create=True)
    # Products with no match will have a new ProductMaster created for them.
    # Use with caution in production — verify match quality first.

Logging:
    Every stage logs to the "scraper" logger.
    A summary log at the end of each chain run shows the chosen strategy.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.logging import get_logger
from app.scrapers.base.matcher import BaseMatcher
from app.scrapers.matchers.strategies.ai_placeholder import AIMatchStrategy
from app.scrapers.matchers.strategies.barcode import BarcodeStrategy
from app.scrapers.matchers.strategies.brand_size import BrandSizeStrategy
from app.scrapers.matchers.strategies.create_new import CreateNewMasterStrategy
from app.scrapers.matchers.strategies.exact import ExactNameStrategy
from app.scrapers.matchers.strategies.fuzzy_text import RapidFuzzStrategy
from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.result import MatchResult

log = get_logger("scraper")


class ChainMatcher(BaseMatcher):
    """Production matching engine — runs strategies in priority order.

    Each strategy is tried in turn.  The chain stops at the first match.
    If no strategy matches, returns MatchResult with match_method="unmatched".
    """

    min_confidence: float = 0.78

    def __init__(
        self,
        session: Session,
        auto_create: bool = False,
    ) -> None:
        super().__init__(session)
        self._auto_create = auto_create
        self._strategies = self._build_chain()

    def _build_chain(self):
        """Return the ordered list of strategies for this matcher instance."""
        chain = [
            BarcodeStrategy(),
            ExactNameStrategy(),
            BrandSizeStrategy(),
            RapidFuzzStrategy(),
            AIMatchStrategy(),   # stub — always returns None until AI is wired
        ]
        if self._auto_create:
            chain.append(CreateNewMasterStrategy())
        return chain

    def match(self, product: NormalizedProduct) -> MatchResult:
        """Run the full strategy chain and return the best result."""
        for strategy in self._strategies:
            result = strategy.match(product, self._session)
            if result is not None:
                log.info(
                    "product_matched",
                    strategy=strategy.name,
                    confidence=result.confidence,
                    master_id=result.master_id,
                    name=product.name[:50],
                )
                return result

        log.debug("product_unmatched", name=product.name[:50])
        return MatchResult(
            normalized=product,
            master_id=None,
            confidence=0.0,
            match_method="unmatched",
        )

    def match_many(self, products: list[NormalizedProduct]) -> list[MatchResult]:
        """Match a batch of products, logging a summary at the end."""
        results = [self.match(p) for p in products]

        if results:
            method_counts: dict[str, int] = {}
            for r in results:
                method_counts[r.match_method] = method_counts.get(r.match_method, 0) + 1
            log.info("match_batch_summary", total=len(results), **method_counts)

        return results
