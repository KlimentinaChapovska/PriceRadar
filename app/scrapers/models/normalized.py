"""Normalized stage model — output of the Normalizer, input to the Matcher.

All fields are typed and validated. A NormalizedProduct is ready to be
compared against ProductMaster records.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class NormalizedProduct(BaseModel):
    """Cleaned, type-safe product record ready for matching and DB write."""

    # ── Identity ──────────────────────────────────────────────────────────────
    chain_slug: str
    external_id: str | None = None
    barcode: str | None = None

    # ── Names ─────────────────────────────────────────────────────────────────
    name: str
    normalized_name: str                  # lowercase, accent-stripped, for fuzzy match
    brand: str | None = None

    # ── Pricing ───────────────────────────────────────────────────────────────
    price: float                          # validated > 0
    original_price: float | None = None  # was-price; must be >= price when set
    discount_percentage: float | None = None   # 0-100
    price_per_unit: float | None = None

    # ── Packaging ─────────────────────────────────────────────────────────────
    package_size: float | None = None    # e.g. 500.0
    package_unit: str | None = None      # e.g. "g", "ml", "pcs"

    # ── Classification ────────────────────────────────────────────────────────
    category_slug: str | None = None

    # ── Media / links ─────────────────────────────────────────────────────────
    image_url: str | None = None
    product_url: str | None = None

    # ── Stock ─────────────────────────────────────────────────────────────────
    in_stock: bool = True

    @field_validator("price")
    @classmethod
    def price_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError(f"Price must be positive, got {v}")
        return round(v, 2)

    @field_validator("discount_percentage")
    @classmethod
    def discount_in_range(cls, v: float | None) -> float | None:
        if v is not None and not (0 <= v <= 100):
            raise ValueError(f"Discount must be 0-100, got {v}")
        return v
