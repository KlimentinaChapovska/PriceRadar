"""Store model — a single physical supermarket branch."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Float, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.price import Price
    from app.db.models.price_history import PriceHistory
    from app.db.models.route import Route
    from app.db.models.store_chain import StoreChain


class Store(Base, PrimaryKeyMixin, TimestampMixin):
    """A physical branch of a supermarket chain.

    The parent brand lives in StoreChain.
    Each branch has its own address, coordinates, and price rows in Price.
    """

    __tablename__ = "stores"
    __table_args__ = (
        UniqueConstraint("chain_id", "external_id", name="uq_stores_chain_external"),
        Index("ix_stores_chain_id", "chain_id"),
        Index("ix_stores_is_active", "is_active"),
        Index("ix_stores_city", "city"),
    )

    # ── Parent chain ──────────────────────────────────────────────────────────
    chain_id: Mapped[int] = mapped_column(
        ForeignKey("store_chains.id", ondelete="CASCADE"), nullable=False
    )
    external_id: Mapped[str | None] = mapped_column(String(100))   # chain's own branch ID

    # ── Display ───────────────────────────────────────────────────────────────
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    # ── Location ──────────────────────────────────────────────────────────────
    address: Mapped[str | None] = mapped_column(String(300))
    city: Mapped[str | None] = mapped_column(String(100))
    postal_code: Mapped[str | None] = mapped_column(String(10))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)

    # ── Contact ───────────────────────────────────────────────────────────────
    phone: Mapped[str | None] = mapped_column(String(30))

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # ── Relationships ─────────────────────────────────────────────────────────
    chain: Mapped[StoreChain] = relationship("StoreChain", back_populates="stores")
    prices: Mapped[list[Price]] = relationship(
        "Price", back_populates="store", cascade="all, delete-orphan"
    )
    price_histories: Mapped[list[PriceHistory]] = relationship(
        "PriceHistory", back_populates="store"
    )
    routes: Mapped[list[Route]] = relationship("Route", back_populates="store")

    def __repr__(self) -> str:
        return f"<Store id={self.id} chain_id={self.chain_id} name={self.name!r}>"
