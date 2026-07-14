"""ProductMaster model — the canonical, chain-agnostic product record.

Architecture
────────────
ProductMaster answers: "What IS this product?"
  → Coca-Cola Zero 500ml (canonical name, brand, barcode, category)

StoreProduct answers: "How does chain X list this product?"
  → "Coca Cola Zero PET 500ml" (AB)
  → "Coca-Cola Zero 0.5L" (Sklavenitis)

Price answers: "What does branch Y of chain X charge right now?"

This separation enables cross-chain price comparison:
  user searches "Cola Zero 500ml"
        ↓ fuzzy-match on ProductMaster.normalized_name + ProductAlias
  resolves to one ProductMaster
        ↓
  JOIN StoreProduct → Price → Store
  returns ranked cheapest stores
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.basket import BasketItem
    from app.db.models.category import Category
    from app.db.models.notification import Notification
    from app.db.models.product_alias import ProductAlias
    from app.db.models.store_product import StoreProduct


class ProductMaster(Base, PrimaryKeyMixin, TimestampMixin):
    """Canonical product definition — shared across all supermarket chains."""

    __tablename__ = "product_masters"
    __table_args__ = (
        UniqueConstraint("barcode", name="uq_product_masters_barcode"),
        Index("ix_pm_category_id", "category_id"),
        Index("ix_pm_brand", "brand"),
        Index("ix_pm_barcode", "barcode"),
        Index("ix_pm_is_active", "is_active"),
        Index("ix_pm_normalized_name", "normalized_name"),
    )

    # ── Identity ──────────────────────────────────────────────────────────────
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    normalized_name: Mapped[str | None] = mapped_column(String(300))  # lowercased, accent-stripped
    brand: Mapped[str | None] = mapped_column(String(150))
    barcode: Mapped[str | None] = mapped_column(String(50))           # EAN-13 / UPC-A

    # ── Classification ────────────────────────────────────────────────────────
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL")
    )

    # ── Packaging ─────────────────────────────────────────────────────────────
    package_size: Mapped[float | None] = mapped_column(Float)         # e.g. 500
    package_unit: Mapped[str | None] = mapped_column(String(20))      # e.g. "ml", "g", "pcs"

    # ── Media ─────────────────────────────────────────────────────────────────
    image_url: Mapped[str | None] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)

    # ── Meta ──────────────────────────────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_organic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # ── Relationships ─────────────────────────────────────────────────────────
    category: Mapped[Category | None] = relationship(
        "Category", back_populates="products"
    )
    store_products: Mapped[list[StoreProduct]] = relationship(
        "StoreProduct", back_populates="master", cascade="all, delete-orphan"
    )
    aliases: Mapped[list[ProductAlias]] = relationship(
        "ProductAlias", back_populates="master", cascade="all, delete-orphan"
    )
    basket_items: Mapped[list[BasketItem]] = relationship(
        "BasketItem", back_populates="master"
    )
    notifications: Mapped[list[Notification]] = relationship(
        "Notification", back_populates="master"
    )

    def __repr__(self) -> str:
        return f"<ProductMaster id={self.id} name={self.name[:50]!r}>"
