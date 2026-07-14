"""ProductAlias model — multilingual and alternative-name search terms.

Aliases belong to ProductMaster (the canonical product), not StoreProduct,
because the search layer resolves a query to a master record first, then
fans out to compare chain-specific prices.

Examples for ProductMaster "Τυρί Φέτα ΠΟΠ":
  - language="el", alias="φέτα"
  - language="el", alias="τυρί"
  - language="en", alias="feta cheese"
  - language="en", alias="white cheese"
  - language="mk", alias="сирење"
  - language="bg", alias="сирене"
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.product_master import ProductMaster


class ProductAlias(Base, PrimaryKeyMixin, TimestampMixin):
    """A searchable alias for a ProductMaster in a specific language."""

    __tablename__ = "product_aliases"
    __table_args__ = (
        UniqueConstraint(
            "master_id", "language", "alias",
            name="uq_product_aliases_master_lang_alias",
        ),
        Index("ix_aliases_alias_lang", "alias", "language"),
        Index("ix_aliases_master_id", "master_id"),
        Index("ix_aliases_language", "language"),
    )

    master_id: Mapped[int] = mapped_column(
        ForeignKey("product_masters.id", ondelete="CASCADE"), nullable=False
    )
    language: Mapped[str] = mapped_column(String(10), nullable=False)  # ISO 639-1
    alias: Mapped[str] = mapped_column(String(300), nullable=False)

    master: Mapped[ProductMaster] = relationship(
        "ProductMaster", back_populates="aliases"
    )

    def __repr__(self) -> str:
        return (
            f"<ProductAlias master={self.master_id} "
            f"lang={self.language!r} alias={self.alias!r}>"
        )
