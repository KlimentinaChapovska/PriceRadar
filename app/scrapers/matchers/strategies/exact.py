"""ExactNameStrategy — exact match on unit-normalized name.

Confidence: 1.0 (deterministic after normalization)

After normalize_for_matching(), unit variants collapse to the same string:
    "Coca-Cola Zero 0.5L"   →  "coca cola zero 500ml"
    "Coca Cola Zero 500ml"  →  "coca cola zero 500ml"
    → identical → exact match

Candidate pre-filtering:
  1. If brand is known → filter ProductMasters by brand first (fast, selective)
  2. Otherwise → compare against all active ProductMasters (acceptable for
     databases of < 50 000 products; add a full-text index for larger scale)
"""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.logging import get_logger
from app.scrapers.matchers.normalizer import normalize_for_matching, normalize_brand
from app.scrapers.matchers.strategies.base import BaseMatchStrategy
from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.result import MatchResult

log = get_logger("scraper")


class ExactNameStrategy(BaseMatchStrategy):
    """Match when unit-normalized product names are identical."""

    name = "exact"

    def match(
        self,
        product: NormalizedProduct,
        session: Session,
    ) -> MatchResult | None:
        from app.db.models.product_master import ProductMaster

        query_norm = normalize_for_matching(product.name)
        if not query_norm:
            return None

        # ── Candidate pre-filter ──────────────────────────────────────────────
        q = session.query(ProductMaster).filter(ProductMaster.is_active.is_(True))

        if product.brand:
            brand_norm = normalize_brand(product.brand)
            if brand_norm:
                q = q.filter(
                    func.lower(ProductMaster.brand).contains(brand_norm[:10])
                )

        candidates = q.limit(2000).all()

        # ── Exact comparison in Python (handles unit variants transparently) ──
        for master in candidates:
            candidate_norm = normalize_for_matching(master.name)
            if candidate_norm == query_norm:
                log.debug(
                    "match_exact", query=query_norm[:60], master_id=master.id
                )
                return MatchResult(
                    normalized=product,
                    master_id=master.id,
                    confidence=1.0,
                    match_method="exact",
                )

        return None
