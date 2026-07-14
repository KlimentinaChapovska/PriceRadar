"""UserPreference model — per-session settings and saved preferences."""

from __future__ import annotations

from sqlalchemy import Boolean, Float, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin


class UserPreference(Base, PrimaryKeyMixin, TimestampMixin):
    """Key-value store for per-session user preferences.

    Using session_id + key as the unique pair allows flexible extensibility
    without schema changes when new preference types are introduced.
    """

    __tablename__ = "user_preferences"
    __table_args__ = (
        UniqueConstraint("session_id", "preference_key", name="uq_user_pref_session_key"),
        Index("ix_user_pref_session_id", "session_id"),
    )

    session_id: Mapped[str] = mapped_column(String(100), nullable=False)
    preference_key: Mapped[str] = mapped_column(String(100), nullable=False)
    preference_value: Mapped[str | None] = mapped_column(String(500))

    # ── Common typed shortcuts (denormalised for fast reads) ──────────────────
    preferred_chains: Mapped[str | None] = mapped_column(String(500))  # JSON list
    home_latitude: Mapped[float | None] = mapped_column(Float)
    home_longitude: Mapped[float | None] = mapped_column(Float)
    preferred_fuel_type: Mapped[str | None] = mapped_column(String(30))
    vehicle_consumption: Mapped[float | None] = mapped_column(Float)
    notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    ui_language: Mapped[str] = mapped_column(String(5), default="el")
    currency: Mapped[str] = mapped_column(String(3), default="EUR")

    def __repr__(self) -> str:
        return f"<UserPreference session={self.session_id!r} key={self.preference_key!r}>"
