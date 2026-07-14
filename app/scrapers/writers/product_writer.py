"""ProductWriter — persists MatchResults to Price / PriceHistory / StoreProduct.

Write semantics:
  1. For each MatchResult where master_id is set:
     a. UPSERT StoreProduct (create if new, update name/image if existing)
     b. UPSERT Price  (one row per store_product_id + store_id; update in-place)
     c. INSERT PriceHistory  (append-only audit trail)
  2. For unmatched products (master_id is None):
     a. UPSERT StoreProduct with is_matched=False
     b. UPSERT Price  (price still tracked even without a master)
     c. INSERT PriceHistory
  3. Update the ScrapeJob row with final counts and status.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.exceptions import DatabaseError
from app.logging import get_logger
from app.scrapers.base.writer import BaseWriter
from app.scrapers.models.result import MatchResult, ScrapeResult

log = get_logger("scraper")


class ProductWriter(BaseWriter):
    """Upserts StoreProduct, Price, and PriceHistory for each MatchResult."""

    def __init__(self, session: Session, dry_run: bool = False) -> None:
        super().__init__(session=session, dry_run=dry_run)

    def write(
        self,
        results: list[MatchResult],
        chain_slug: str,
        store_id: int,
    ) -> int:
        """Persist all match results for one batch.

        Returns the number of Price rows written (upserted).
        """
        if self._dry_run:
            return 0

        from app.db.models.price import Price
        from app.db.models.price_history import PriceHistory
        from app.db.models.store_chain import StoreChain
        from app.db.models.store_product import StoreProduct

        # Resolve chain_id once for all products in this batch
        chain = (
            self._session.query(StoreChain)
            .filter(StoreChain.slug == chain_slug)
            .first()
        )
        if chain is None:
            raise DatabaseError(
                f"StoreChain with slug={chain_slug!r} not found. "
                "Ensure the chain row exists before running the writer."
            )
        chain_id = chain.id

        written = 0
        now = datetime.now(timezone.utc)

        for mr in results:
            n = mr.normalized
            try:
                # ── 1. Upsert StoreProduct ────────────────────────────────────
                sp = self._upsert_store_product(
                    chain_id=chain_id,
                    master_id=mr.master_id,
                    normalized=n,
                )

                # ── 2. Upsert Price ───────────────────────────────────────────
                self._upsert_price(sp_id=sp.id, store_id=store_id, mr=mr, now=now)

                # ── 3. Append PriceHistory ────────────────────────────────────
                hist = PriceHistory(
                    store_product_id=sp.id,
                    store_id=store_id,
                    current_price=n.price,
                    original_price=n.original_price,
                    discount_percentage=n.discount_percentage,
                    price_per_unit=n.price_per_unit,
                    in_promotion=n.original_price is not None,
                    observed_at=now,
                    source=chain_slug,
                )
                self._session.add(hist)
                written += 1

            except Exception as exc:
                log.error(
                    "write_product_failed",
                    chain=chain_slug,
                    name=n.name,
                    error=str(exc),
                )
                self._session.rollback()
                continue

        try:
            self._session.commit()
        except Exception as exc:
            self._session.rollback()
            raise DatabaseError(f"Batch commit failed: {exc}") from exc

        log.info("write_batch_done", chain=chain_slug, written=written)
        return written

    def finalize_job(self, result: ScrapeResult) -> None:
        """Update the ScrapeJob row with final stats."""
        if result.job_id is None:
            return

        from app.db.models.scrape_job import ScrapeJob

        job = self._session.get(ScrapeJob, result.job_id)
        if job is None:
            return

        job.finished_at = result.finished_at
        job.status = result.status
        job.products_found = result.total_parsed
        job.products_updated = result.total_written
        job.errors_count = result.error_count
        if result.errors:
            job.error_log = "\n".join(
                f"[{e.stage}] {e.message}" for e in result.errors[:50]
            )
        try:
            self._session.commit()
        except Exception:
            self._session.rollback()

    # ── Private helpers ───────────────────────────────────────────────────────

    def _upsert_store_product(
        self,
        chain_id: int,
        master_id: int | None,
        normalized,
    ):
        from app.db.models.store_product import StoreProduct

        sp = (
            self._session.query(StoreProduct)
            .filter(
                StoreProduct.chain_id == chain_id,
                StoreProduct.external_id == normalized.external_id,
            )
            .first()
        )

        if sp is None:
            sp = StoreProduct(
                master_id=master_id,
                chain_id=chain_id,
                external_id=normalized.external_id,
                name=normalized.name,
                image_url=normalized.image_url,
                product_url=normalized.product_url,
                is_matched=master_id is not None,
                is_active=normalized.in_stock,
            )
            self._session.add(sp)
            self._session.flush()
        else:
            # Refresh fields that may have changed
            sp.name = normalized.name
            if normalized.image_url:
                sp.image_url = normalized.image_url
            if master_id and not sp.master_id:
                sp.master_id = master_id
                sp.is_matched = True
            sp.is_active = normalized.in_stock

        return sp

    def _upsert_price(
        self,
        sp_id: int,
        store_id: int,
        mr: MatchResult,
        now: datetime,
    ) -> None:
        from app.db.models.price import Price

        n = mr.normalized
        price_row = (
            self._session.query(Price)
            .filter(
                Price.store_product_id == sp_id,
                Price.store_id == store_id,
            )
            .first()
        )

        if price_row is None:
            price_row = Price(
                store_product_id=sp_id,
                store_id=store_id,
                current_price=n.price,
                original_price=n.original_price,
                discount_percentage=n.discount_percentage,
                price_per_unit=n.price_per_unit,
                currency="EUR",
                in_stock=n.in_stock,
                last_updated=now,
                source="scraper",
            )
            self._session.add(price_row)
        else:
            price_row.current_price = n.price
            price_row.original_price = n.original_price
            price_row.discount_percentage = n.discount_percentage
            price_row.price_per_unit = n.price_per_unit
            price_row.in_stock = n.in_stock
            price_row.last_updated = now
