"""StoreChain model — a supermarket retail brand (chain-level entity).

Separating the chain from individual Store branches lets us:
  - Scrape and compare at the chain level (one scraper per chain)
  - Display chain branding (logo, website) independently of branch data
  - Query "all Lidl prices" without string-matching on a text field
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.scrape_job import ScrapeJob
    from app.db.models.store import Store
    from app.db.models.store_product import StoreProduct


class StoreChain(Base, PrimaryKeyMixin, TimestampMixin):
    """A supermarket retail brand operating in one country.

    Examples: Σκλαβενίτης (GR), Lidl (GR), METRO (GR).
    One chain has many Store branches and many StoreProducts.
    """

    __tablename__ = "store_chains"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_store_chains_slug"),
        Index("ix_store_chains_country", "country"),
        Index("ix_store_chains_is_active", "is_active"),
    )

    # ── Identity ──────────────────────────────────────────────────────────────
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)   # "sklavenitis", "lidl"
    country: Mapped[str] = mapped_column(String(2), nullable=False, default="GR")

    # ── Branding ──────────────────────────────────────────────────────────────
    logo_url: Mapped[str | None] = mapped_column(String(500))
    website: Mapped[str | None] = mapped_column(String(300))

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # ── Relationships ─────────────────────────────────────────────────────────
    stores: Mapped[list[Store]] = relationship("Store", back_populates="chain")
    store_products: Mapped[list[StoreProduct]] = relationship(
        "StoreProduct", back_populates="chain"
    )
    scrape_jobs: Mapped[list[ScrapeJob]] = relationship(
        "ScrapeJob", back_populates="chain"
    )

    def __repr__(self) -> str:
        return f"<StoreChain id={self.id} slug={self.slug!r} country={self.country!r}>"
