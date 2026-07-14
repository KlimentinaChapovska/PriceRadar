"""StoreProduct model — how a specific chain lists a canonical product.

Design note: StoreProduct links to StoreChain (not individual Store).
A product listing ("Coca Cola Zero PET 500ml") is chain-wide — AB lists
it the same way in all its branches. Price differs per branch and lives
in the Price table (Price.store_id → individual Store).

Hierarchy:
    ProductMaster  →  StoreProduct  →  Price
    (what it is)     (how listed)      (per-branch cost)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.price import Price
    from app.db.models.price_history import PriceHistory
    from app.db.models.product_master import ProductMaster
    from app.db.models.store_chain import StoreChain


class StoreProduct(Base, PrimaryKeyMixin, TimestampMixin):
    """A chain-specific product listing, mapped to a canonical ProductMaster.

    One StoreProduct exists per (chain, external_id) pair.
    Multiple Price rows (one per branch) reference this listing.
    """

    __tablename__ = "store_products"
    __table_args__ = (
        UniqueConstraint("chain_id", "external_id", name="uq_store_products_chain_external"),
        Index("ix_sp_master_id", "master_id"),
        Index("ix_sp_chain_id", "chain_id"),
        Index("ix_sp_external_id", "external_id"),
        Index("ix_sp_barcode", "barcode"),
        Index("ix_sp_is_active", "is_active"),
        Index("ix_sp_is_matched", "is_matched"),
    )

    master_id: Mapped[int] = mapped_column(
        ForeignKey("product_masters.id", ondelete="CASCADE"), nullable=False
    )
    chain_id: Mapped[int] = mapped_column(
        ForeignKey("store_chains.id", ondelete="CASCADE"), nullable=False
    )

    # ── Chain-specific identity ───────────────────────────────────────────────
    external_id: Mapped[str | None] = mapped_column(String(100))   # chain's own SKU / product ID
    sku: Mapped[str | None] = mapped_column(String(100))
    barcode: Mapped[str | None] = mapped_column(String(50))        # may differ from master barcode

    # ── Chain-specific display ────────────────────────────────────────────────
    name: Mapped[str] = mapped_column(String(300), nullable=False)  # as shown on chain's website
    image_url: Mapped[str | None] = mapped_column(String(500))      # chain-specific image
    product_url: Mapped[str | None] = mapped_column(String(500))

    # ── Matching status ───────────────────────────────────────────────────────
    is_matched: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )  # True once linked to a ProductMaster via the matching pipeline

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # ── Relationships ─────────────────────────────────────────────────────────
    master: Mapped[ProductMaster] = relationship(
        "ProductMaster", back_populates="store_products"
    )
    chain: Mapped[StoreChain] = relationship(
        "StoreChain", back_populates="store_products"
    )
    prices: Mapped[list[Price]] = relationship(
        "Price", back_populates="store_product", cascade="all, delete-orphan"
    )
    price_histories: Mapped[list[PriceHistory]] = relationship(
        "PriceHistory", back_populates="store_product"
    )

    def __repr__(self) -> str:
        return (
            f"<StoreProduct id={self.id} chain_id={self.chain_id} "
            f"name={self.name[:40]!r} matched={self.is_matched}>"
        )
