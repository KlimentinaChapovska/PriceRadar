"""ScrapeJob model — audit log for every scraper execution.

Used for:
  - Monitoring scraper health (success rates, duration trends)
  - Debugging failed runs (error_log JSON)
  - Deciding when the next run is due (last finished_at per chain)
  - Displaying "data freshness" to users in the UI
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin

if TYPE_CHECKING:
    from app.db.models.store_chain import StoreChain


class ScrapeJob(Base, PrimaryKeyMixin):
    """A single scraper execution record.

    Status values:
      "running"   — job is currently executing
      "completed" — finished without fatal error
      "failed"    — terminated due to unrecoverable error
      "cancelled" — manually stopped
    """

    __tablename__ = "scrape_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('running','completed','failed','cancelled')",
            name="ck_scrape_jobs_status",
        ),
        Index("ix_sj_chain_id", "chain_id"),
        Index("ix_sj_status", "status"),
        Index("ix_sj_started_at", "started_at"),
    )

    # ── What was scraped ──────────────────────────────────────────────────────
    chain_id: Mapped[int | None] = mapped_column(
        ForeignKey("store_chains.id", ondelete="SET NULL")
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    # "playwright" | "requests" | "api" — the technical scraping method

    # ── Timing ────────────────────────────────────────────────────────────────
    started_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    finished_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True))
    duration_seconds: Mapped[float | None] = mapped_column(Float)

    # ── Outcome ───────────────────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="running"
    )
    products_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    products_updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    errors_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_log: Mapped[str | None] = mapped_column(Text)   # JSON array of error messages

    # ── Relationships ─────────────────────────────────────────────────────────
    chain: Mapped[StoreChain | None] = relationship(
        "StoreChain", back_populates="scrape_jobs"
    )

    def __repr__(self) -> str:
        return (
            f"<ScrapeJob id={self.id} chain_id={self.chain_id} "
            f"status={self.status!r} products={self.products_found}>"
        )
