"""Notification model — price alerts and system messages."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.product_master import ProductMaster
    from app.db.models.store_chain import StoreChain


class Notification(Base, PrimaryKeyMixin, TimestampMixin):
    """A price alert or system notification for a session."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notif_master_id", "master_id"),
        Index("ix_notif_chain_id", "chain_id"),
        Index("ix_notif_session_id", "session_id"),
        Index("ix_notif_is_read", "is_read"),
        Index("ix_notif_notification_type", "notification_type"),
    )

    session_id: Mapped[str | None] = mapped_column(String(100))
    notification_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str | None] = mapped_column(String(1000))

    # ── Product & chain context ────────────────────────────────────────────────
    master_id: Mapped[int | None] = mapped_column(
        ForeignKey("product_masters.id", ondelete="SET NULL")
    )
    chain_id: Mapped[int | None] = mapped_column(
        ForeignKey("store_chains.id", ondelete="SET NULL")
    )

    # ── Price-alert specific ───────────────────────────────────────────────────
    threshold_price: Mapped[float | None] = mapped_column(Float)
    triggered_price: Mapped[float | None] = mapped_column(Float)

    # ── Delivery ──────────────────────────────────────────────────────────────
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    read_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True))

    # ── Relationships ─────────────────────────────────────────────────────────
    master: Mapped[ProductMaster | None] = relationship(
        "ProductMaster", back_populates="notifications"
    )
    chain: Mapped[StoreChain | None] = relationship("StoreChain")

    def __repr__(self) -> str:
        return (
            f"<Notification id={self.id} type={self.notification_type!r} "
            f"read={self.is_read}>"
        )
