"""FuelPrice model — tracked fuel prices per region."""

from __future__ import annotations

from sqlalchemy import DateTime, Float, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, PrimaryKeyMixin, TimestampMixin


class FuelPrice(Base, PrimaryKeyMixin, TimestampMixin):
    """A fuel price observation for a given region and fuel type."""

    __tablename__ = "fuel_prices"
    __table_args__ = (
        UniqueConstraint(
            "country_code", "region", "fuel_type", "observed_date",
            name="uq_fuel_prices_region_type_date",
        ),
        Index("ix_fuel_prices_observed_date", "observed_date"),
        Index("ix_fuel_prices_country_region", "country_code", "region"),
        Index("ix_fuel_prices_fuel_type", "fuel_type"),
    )

    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="GR")
    region: Mapped[str | None] = mapped_column(String(100))        # e.g. "Αττική"
    fuel_type: Mapped[str] = mapped_column(String(30), nullable=False)  # unleaded_95…

    price_eur_per_litre: Mapped[float] = mapped_column(Float, nullable=False)
    observed_date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD

    source: Mapped[str | None] = mapped_column(String(100))        # "fuelprices.gr" etc.

    def __repr__(self) -> str:
        return (
            f"<FuelPrice id={self.id} region={self.region!r} "
            f"type={self.fuel_type!r} price={self.price_eur_per_litre}>"
        )
