"""BrandSizeStrategy — match on brand + canonical package size.

Confidence: 0.95

When two products share the same brand AND the same package size after
unit conversion (500ml == 0.5L), they are very likely the same product.

Example:
    Product:  brand="Barilla", package_size=500, package_unit="g"
    Master:   brand="Barilla", package_size=500, package_unit="g"
    → match (confidence 0.95)

    Product:  brand="Delta",   package_size=1,   package_unit="l"
    Master:   brand="Delta",   package_size=1000, package_unit="ml"
    → match (500ml == 0.5L after are_equivalent()) (confidence 0.95)

This strategy fires only when:
  - product.brand is set (non-empty)
  - product.package_size AND product.package_unit are both set

When these are absent, fall through to RapidFuzz.
"""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.logging import get_logger
from app.scrapers.matchers.normalizer import normalize_brand
from app.scrapers.matchers.strategies.base import BaseMatchStrategy
from app.scrapers.matchers.units import are_equivalent
from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.result import MatchResult

log = get_logger("scraper")


class BrandSizeStrategy(BaseMatchStrategy):
    """Match on identical brand + equivalent package size."""

    name = "brand_size"

    def match(
        self,
        product: NormalizedProduct,
        session: Session,
    ) -> MatchResult | None:
        # Both brand and package dimensions must be known
        if not product.brand:
            return None
        if product.package_size is None or not product.package_unit:
            return None

        from app.db.models.product_master import ProductMaster

        brand_norm = normalize_brand(product.brand)
        if not brand_norm:
            return None

        # Filter by brand first (SQLite LIKE is case-insensitive by default)
        candidates = (
            session.query(ProductMaster)
            .filter(
                ProductMaster.is_active.is_(True),
                func.lower(ProductMaster.brand) == brand_norm,
                ProductMaster.package_size.isnot(None),
                ProductMaster.package_unit.isnot(None),
            )
            .all()
        )

        for master in candidates:
            if are_equivalent(
                product.package_size,
                product.package_unit,
                master.package_size,
                master.package_unit,
            ):
                log.debug(
                    "match_brand_size",
                    brand=brand_norm,
                    size=f"{product.package_size}{product.package_unit}",
                    master_id=master.id,
                )
                return MatchResult(
                    normalized=product,
                    master_id=master.id,
                    confidence=0.95,
                    match_method="brand_size",
                )

        return None
