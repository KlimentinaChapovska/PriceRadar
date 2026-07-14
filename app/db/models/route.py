"""Route model — a calculated shopping trip between a user's location and a store."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.store import Store


class Route(Base, PrimaryKeyMixin, TimestampMixin):
    """A computed route from a user's origin to a supermarket store.

    Distance and duration are stored on creation so they can be displayed
    without re-calling a mapping API.
    """

    __tablename__ = "routes"
    __table_args__ = (
        Index("ix_routes_store_id", "store_id"),
        Index("ix_routes_session_id", "session_id"),
    )

    session_id: Mapped[str | None] = mapped_column(String(100))
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False
    )

    # ── Origin ────────────────────────────────────────────────────────────────
    origin_address: Mapped[str | None] = mapped_column(String(400))
    origin_latitude: Mapped[float | None] = mapped_column(Float)
    origin_longitude: Mapped[float | None] = mapped_column(Float)

    # ── Computed route stats ──────────────────────────────────────────────────
    distance_km: Mapped[float | None] = mapped_column(Float)
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    fuel_cost_eur: Mapped[float | None] = mapped_column(Float)
    fuel_price_used_eur: Mapped[float | None] = mapped_column(Float)
    consumption_l_per_100km: Mapped[float | None] = mapped_column(Float)

    # ── Validity ──────────────────────────────────────────────────────────────
    calculated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True))
    routing_provider: Mapped[str | None] = mapped_column(String(50))  # "osrm" | "google"

    store: Mapped[Store] = relationship("Store", back_populates="routes")

    def __repr__(self) -> str:
        return (
            f"<Route id={self.id} store_id={self.store_id} "
            f"distance={self.distance_km}km>"
        )
