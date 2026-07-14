"""Category model — hierarchical product taxonomy."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.product_master import ProductMaster


class Category(Base, PrimaryKeyMixin, TimestampMixin):
    """Product category — supports one level of nesting (parent → child)."""

    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_categories_slug"),
        Index("ix_categories_parent_id", "parent_id"),
    )

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(150), nullable=False)
    name_el: Mapped[str | None] = mapped_column(String(150))   # Greek name
    icon: Mapped[str | None] = mapped_column(String(50))        # emoji or icon key
    sort_order: Mapped[int] = mapped_column(default=0)

    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"),
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    parent: Mapped[Category | None] = relationship(
        "Category", remote_side="Category.id", back_populates="children"
    )
    children: Mapped[list[Category]] = relationship(
        "Category", back_populates="parent"
    )
    products: Mapped[list[ProductMaster]] = relationship(
        "ProductMaster", back_populates="category"
    )

    def __repr__(self) -> str:
        return f"<Category id={self.id} slug={self.slug!r}>"
