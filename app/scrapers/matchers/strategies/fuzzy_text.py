"""RapidFuzzStrategy — fuzzy string similarity on unit-normalized names.

Confidence: 0.78–0.92 (proportional to similarity score)

Uses RapidFuzz token_sort_ratio which handles word-order differences:
    "Cola Zero Coca 500ml" ≈ "Coca Cola Zero 500ml" → score 100

Pipeline:
  1. Normalize query with normalize_for_matching() (unit-aware)
  2. Fetch candidate ProductMasters (brand-filtered or category-filtered)
  3. Normalize each candidate name
  4. Score with token_sort_ratio (handles reordering)
  5. Return best match above MIN_SCORE threshold

Candidate pre-filtering strategy (prevents O(N) full-table scans):
  - Try 1: brand match  → most selective, small set
  - Try 2: category match → medium set
  - Fallback: most recent 500 ProductMasters

Confidence mapping (score 0–100 → confidence 0.0–1.0):
  score ≥ 95  → 0.92
  score ≥ 90  → 0.88
  score ≥ 85  → 0.83
  score ≥ 80  → 0.78
  score < 80  → None (no match)
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.logging import get_logger
from app.scrapers.matchers.normalizer import normalize_brand, normalize_for_matching
from app.scrapers.matchers.strategies.base import BaseMatchStrategy
from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.result import MatchResult

log = get_logger("scraper")

MIN_SCORE: float = 80.0
MAX_CANDIDATES: int = 500

_CONFIDENCE_MAP: list[tuple[float, float]] = [
    (95.0, 0.92),
    (90.0, 0.88),
    (85.0, 0.83),
    (80.0, 0.78),
]


def _score_to_confidence(score: float) -> float:
    for threshold, confidence in _CONFIDENCE_MAP:
        if score >= threshold:
            return confidence
    return 0.0


class RapidFuzzStrategy(BaseMatchStrategy):
    """Fuzzy text matching using RapidFuzz token_sort_ratio."""

    name = "fuzzy"

    def match(
        self,
        product: NormalizedProduct,
        session: Session,
    ) -> MatchResult | None:
        try:
            from rapidfuzz import process, fuzz
        except ImportError:
            log.error("rapidfuzz_not_installed", hint="pip install rapidfuzz")
            return None

        from app.db.models.product_master import ProductMaster

        query_norm = normalize_for_matching(product.name)
        if not query_norm:
            return None

        # ── Candidate pre-filter ──────────────────────────────────────────────
        candidates = self._fetch_candidates(product, session, ProductMaster)
        if not candidates:
            return None

        # ── Build choices dict: master_id → normalized name ───────────────────
        choices: dict[int, str] = {}
        for master in candidates:
            norm = normalize_for_matching(master.name)
            if norm:
                choices[master.id] = norm

        if not choices:
            return None

        # ── RapidFuzz: find best match above threshold ────────────────────────
        results = process.extractOne(
            query=query_norm,
            choices=choices,
            scorer=fuzz.token_sort_ratio,
            score_cutoff=MIN_SCORE,
        )

        if results is None:
            log.debug(
                "fuzzy_no_match",
                query=query_norm[:60],
                candidates=len(choices),
            )
            return None

        best_name, score, best_id = results
        confidence = _score_to_confidence(score)

        log.debug(
            "fuzzy_match",
            query=query_norm[:60],
            matched=best_name[:60],
            score=score,
            confidence=confidence,
            master_id=best_id,
        )

        return MatchResult(
            normalized=product,
            master_id=best_id,
            confidence=confidence,
            match_method="fuzzy",
        )

    # ── Candidate fetching ────────────────────────────────────────────────────

    def _fetch_candidates(
        self,
        product: NormalizedProduct,
        session: Session,
        ProductMaster,
    ) -> list:
        """Return a manageable set of candidate ProductMasters."""
        from sqlalchemy import func

        base_q = session.query(ProductMaster).filter(
            ProductMaster.is_active.is_(True)
        )

        # Try 1: brand filter (most selective)
        if product.brand:
            brand_norm = normalize_brand(product.brand)
            if brand_norm:
                brand_candidates = (
                    base_q.filter(
                        func.lower(ProductMaster.brand).contains(brand_norm[:10])
                    )
                    .limit(MAX_CANDIDATES)
                    .all()
                )
                if brand_candidates:
                    return brand_candidates

        # Try 2: category filter
        if product.category_slug:
            from app.db.models.category import Category
            cat_candidates = (
                base_q.join(
                    Category,
                    ProductMaster.category_id == Category.id,
                    isouter=True,
                )
                .filter(Category.slug == product.category_slug)
                .limit(MAX_CANDIDATES)
                .all()
            )
            if cat_candidates:
                return cat_candidates

        # Fallback: most recent ProductMasters
        return (
            base_q.order_by(ProductMaster.id.desc())
            .limit(MAX_CANDIDATES)
            .all()
        )
