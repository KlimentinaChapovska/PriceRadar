"""CreateNewMasterStrategy — auto-create a ProductMaster when nothing matches.

Confidence: 1.0 (trivially — we just created the master so it's a perfect match)
match_method: "created"

When all previous strategies fail, this strategy inserts a new ProductMaster
row using the NormalizedProduct's fields.  This makes the catalog self-building:
  - First scrape of "Barilla Spaghetti 500g" → creates ProductMaster #1
  - Second scrape (different chain, "Barilla Spaghetti No.5 500g") →
    RapidFuzzStrategy picks up master #1 BEFORE reaching this strategy

Safety guardrails:
  - Only creates masters for in_stock=True products (no phantom rows for
    out-of-stock items that may just be data artifacts)
  - Resolves category_id from category_slug before inserting
  - Skips silently if a name is empty (should never reach this strategy then)

Opt-in: disabled by default in ChainMatcher.  Enable via:
    ChainMatcher(session, auto_create=True)
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.logging import get_logger
from app.scrapers.matchers.normalizer import normalize_for_matching
from app.scrapers.matchers.strategies.base import BaseMatchStrategy
from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.result import MatchResult

log = get_logger("scraper")


class CreateNewMasterStrategy(BaseMatchStrategy):
    """Create a new ProductMaster when no existing master matches."""

    name = "create_new"

    def match(
        self,
        product: NormalizedProduct,
        session: Session,
    ) -> MatchResult | None:
        if not product.name.strip():
            return None
        if not product.in_stock:
            # Don't create ghost masters for out-of-stock unknowns
            return None

        from app.db.models.product_master import ProductMaster

        # Resolve category_id from slug
        category_id = self._resolve_category(product.category_slug, session)

        master = ProductMaster(
            name=product.name,
            normalized_name=normalize_for_matching(product.name),
            brand=product.brand,
            barcode=product.barcode,
            category_id=category_id,
            package_size=product.package_size,
            package_unit=product.package_unit,
            image_url=product.image_url,
            is_active=True,
            is_organic=False,
        )
        session.add(master)
        session.flush()  # assigns master.id without committing

        log.info(
            "master_created",
            name=product.name[:60],
            brand=product.brand,
            master_id=master.id,
        )

        return MatchResult(
            normalized=product,
            master_id=master.id,
            confidence=1.0,
            match_method="created",
        )

    @staticmethod
    def _resolve_category(slug: str | None, session: Session) -> int | None:
        if not slug:
            return None
        from app.db.models.category import Category
        cat = session.query(Category).filter(Category.slug == slug).first()
        return cat.id if cat else None
