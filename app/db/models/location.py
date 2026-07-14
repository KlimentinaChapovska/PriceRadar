"""Location model — geocoded places used for route and distance calculations."""

from __future__ import annotations

from sqlalchemy import Float, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin


class Location(Base, PrimaryKeyMixin, TimestampMixin):
    """A geocoded address, either a user's home or a waypoint."""

    __tablename__ = "locations"
    __table_args__ = (
        Index("ix_locations_session_id", "session_id"),
        Index("ix_locations_location_type", "location_type"),
    )

    session_id: Mapped[str | None] = mapped_column(String(100))
    location_type: Mapped[str] = mapped_column(
        String(30), nullable=False, default="waypoint"
    )  # "home" | "work" | "waypoint" | "store"

    label: Mapped[str | None] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(String(400))
    city: Mapped[str | None] = mapped_column(String(100))
    postal_code: Mapped[str | None] = mapped_column(String(10))
    country_code: Mapped[str] = mapped_column(String(2), default="GR")

    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    accuracy_meters: Mapped[float | None] = mapped_column(Float)

    def __repr__(self) -> str:
        return f"<Location id={self.id} type={self.location_type!r} label={self.label!r}>"
