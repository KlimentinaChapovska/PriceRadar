"""Basket and BasketItem models — saved shopping lists.

BasketItem references ProductMaster (not StoreProduct) because a basket
item represents "I want this product" — the comparison engine then finds
the cheapest store to buy it from. Chain selection happens at checkout
time, not at the point of adding to the basket.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.product_master import ProductMaster


class Basket(Base, PrimaryKeyMixin, TimestampMixin):
    """A named collection of products the user wants to price-compare."""

    __tablename__ = "baskets"
    __table_args__ = (
        Index("ix_baskets_session_id", "session_id"),
    )

    name: Mapped[str] = mapped_column(
        String(200), nullable=False, default="My Basket"
    )
    session_id: Mapped[str | None] = mapped_column(String(100))
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    items: Mapped[list[BasketItem]] = relationship(
        "BasketItem", back_populates="basket", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Basket id={self.id} name={self.name!r}>"


class BasketItem(Base, PrimaryKeyMixin, TimestampMixin):
    """One product line inside a Basket."""

    __tablename__ = "basket_items"
    __table_args__ = (
        UniqueConstraint("basket_id", "master_id", name="uq_basket_items_basket_master"),
        Index("ix_basket_items_basket_id", "basket_id"),
        Index("ix_basket_items_master_id", "master_id"),
    )

    basket_id: Mapped[int] = mapped_column(
        ForeignKey("baskets.id", ondelete="CASCADE"), nullable=False
    )
    master_id: Mapped[int] = mapped_column(
        ForeignKey("product_masters.id", ondelete="CASCADE"), nullable=False
    )

    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    notes: Mapped[str | None] = mapped_column(String(300))

    basket: Mapped[Basket] = relationship("Basket", back_populates="items")
    master: Mapped[ProductMaster] = relationship(
        "ProductMaster", back_populates="basket_items"
    )

    def __repr__(self) -> str:
        return (
            f"<BasketItem basket={self.basket_id} master={self.master_id} "
            f"qty={self.quantity}>"
        )
