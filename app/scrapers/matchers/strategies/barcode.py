"""BarcodeStrategy — exact EAN/UPC barcode lookup.

Confidence: 1.0 (deterministic)

A barcode match is authoritative: two products with the same EAN are the
same product.  No fuzzy logic is needed or appropriate here.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.logging import get_logger
from app.scrapers.matchers.strategies.base import BaseMatchStrategy
from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.result import MatchResult

log = get_logger("scraper")


class BarcodeStrategy(BaseMatchStrategy):
    """Match by EAN-13 / UPC-A barcode — fastest possible match."""

    name = "barcode"

    def match(
        self,
        product: NormalizedProduct,
        session: Session,
    ) -> MatchResult | None:
        if not product.barcode:
            return None  # nothing to look up

        from app.db.models.product_master import ProductMaster

        row = (
            session.query(ProductMaster)
            .filter(
                ProductMaster.barcode == product.barcode,
                ProductMaster.is_active.is_(True),
            )
            .first()
        )
        if row is None:
            return None

        log.debug("match_barcode", barcode=product.barcode, master_id=row.id)
        return MatchResult(
            normalized=product,
            master_id=row.id,
            confidence=1.0,
            match_method="barcode",
        )
