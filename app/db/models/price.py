"""Price model — current live price for a StoreProduct at a specific branch.

Design intent
─────────────
Exactly ONE row per (store_product_id, store_id).
Every scrape upserts this table; PriceHistory receives a matching insert.

    StoreProduct  →  Price  ←  Store
    (chain listing)  (branch price)  (branch)

Field naming follows the spec:
  current_price       — what the customer pays today
  original_price      — crossed-out / "was" price (None if no promotion)
  discount_percentage — 0-100, derived from original vs current (None if none)
  price_per_unit      — normalised: per kg, per litre, per piece
  currency            — ISO 4217, default EUR
  in_stock            — False when scraper detects "out of stock"
  last_updated        — auto-updated on every upsert
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin

if TYPE_CHECKING:
    from app.db.models.store import Store
    from app.db.models.store_product import StoreProduct


class Price(Base, PrimaryKeyMixin):
    """Current price of a StoreProduct at one branch (Store)."""

    __tablename__ = "prices"
    __table_args__ = (
        UniqueConstraint(
            "store_product_id", "store_id",
            name="uq_prices_store_product_store",
        ),
        CheckConstraint("current_price > 0", name="ck_prices_current_positive"),
        CheckConstraint(
            "original_price IS NULL OR original_price > 0",
            name="ck_prices_original_positive",
        ),
        CheckConstraint(
            "discount_percentage IS NULL OR (discount_percentage >= 0 AND discount_percentage <= 100)",
            name="ck_prices_discount_range",
        ),
        Index("ix_prices_store_product_id", "store_product_id"),
        Index("ix_prices_store_id", "store_id"),
        Index("ix_prices_in_stock", "in_stock"),
        Index("ix_prices_current_price", "current_price"),
        Index("ix_prices_last_updated", "last_updated"),
    )

    store_product_id: Mapped[int] = mapped_column(
        ForeignKey("store_products.id", ondelete="CASCADE"), nullable=False
    )
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False
    )

    # ── Price fields ──────────────────────────────────────────────────────────
    current_price: Mapped[float] = mapped_column(Float, nullable=False)
    original_price: Mapped[float | None] = mapped_column(Float)        # "was" / crossed-out price
    discount_percentage: Mapped[float | None] = mapped_column(Float)   # 0–100
    price_per_unit: Mapped[float | None] = mapped_column(Float)        # per kg / litre / piece
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR")
    in_stock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # ── Provenance ─────────────────────────────────────────────────────────────
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    source: Mapped[str | None] = mapped_column(String(50))             # "scraper" | "api"

    # ── Relationships ──────────────────────────────────────────────────────────
    store_product: Mapped[StoreProduct] = relationship(
        "StoreProduct", back_populates="prices"
    )
    store: Mapped[Store] = relationship("Store", back_populates="prices")

    def __repr__(self) -> str:
        promo = f" (was {self.original_price})" if self.original_price else ""
        return (
            f"<Price sp={self.store_product_id} store={self.store_id} "
            f"price={self.current_price}{promo} {self.currency}>"
        )
