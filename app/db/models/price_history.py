"""PriceHistory model — immutable audit trail of all price observations.

Records are append-only. One row is inserted alongside every Price upsert.
The most recent row per (store_product_id, store_id) equals the current price
in the Price table — but querying history never needs to touch Price.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.store import Store
    from app.db.models.store_product import StoreProduct


class PriceHistory(Base, PrimaryKeyMixin, TimestampMixin):
    """A single immutable price observation for a StoreProduct at a Store branch."""

    __tablename__ = "price_history"
    __table_args__ = (
        Index("ix_ph_store_product_store", "store_product_id", "store_id"),
        Index("ix_ph_store_product_id", "store_product_id"),
        Index("ix_ph_store_id", "store_id"),
        Index("ix_ph_observed_at", "observed_at"),
    )

    store_product_id: Mapped[int] = mapped_column(
        ForeignKey("store_products.id", ondelete="CASCADE"), nullable=False
    )
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False
    )

    # ── Price snapshot ────────────────────────────────────────────────────────
    current_price: Mapped[float] = mapped_column(Float, nullable=False)
    original_price: Mapped[float | None] = mapped_column(Float)
    discount_percentage: Mapped[float | None] = mapped_column(Float)
    price_per_unit: Mapped[float | None] = mapped_column(Float)
    in_promotion: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # ── Source ────────────────────────────────────────────────────────────────
    observed_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    source: Mapped[str | None] = mapped_column(String(50))
    scraper_version: Mapped[str | None] = mapped_column(String(20))

    # ── Relationships ─────────────────────────────────────────────────────────
    store_product: Mapped[StoreProduct] = relationship(
        "StoreProduct", back_populates="price_histories"
    )
    store: Mapped[Store] = relationship("Store", back_populates="price_histories")

    def __repr__(self) -> str:
        return (
            f"<PriceHistory sp={self.store_product_id} store={self.store_id} "
            f"price={self.current_price} at={self.observed_at}>"
        )
