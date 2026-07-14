"""Domain validators — Pydantic models for validating external data payloads."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.constants import (
    MAX_VALID_PRICE,
    MIN_VALID_PRICE,
    SUPPORTED_SUPERMARKETS,
    SUPPORTED_UNITS,
)
from app.core.security import sanitize_product_name, validate_price


class ScrapedProductSchema(BaseModel):
    """Validates a raw product dict coming from any scraper."""

    chain: str
    external_id: str | None = None
    barcode: str | None = None
    name: str
    brand: str | None = None
    price: float
    was_price: float | None = None
    discount_pct: float | None = None
    quantity: float | None = None
    unit: str | None = None
    image_url: str | None = None
    product_url: str | None = None
    category_slug: str | None = None
    observed_at: datetime | None = None

    @field_validator("chain")
    @classmethod
    def chain_must_be_known(cls, v: str) -> str:
        if v not in SUPPORTED_SUPERMARKETS:
            raise ValueError(f"Unknown supermarket chain: {v!r}")
        return v

    @field_validator("name")
    @classmethod
    def name_must_be_non_empty(cls, v: str) -> str:
        cleaned = sanitize_product_name(v)
        if not cleaned:
            raise ValueError("Product name must not be empty after sanitisation")
        return cleaned

    @field_validator("price", "was_price", mode="before")
    @classmethod
    def price_must_be_valid(cls, v: object) -> float | None:
        if v is None:
            return None
        return validate_price(v)

    @field_validator("unit")
    @classmethod
    def unit_must_be_known(cls, v: str | None) -> str | None:
        if v is not None and v not in SUPPORTED_UNITS:
            return None   # silently drop unknown units rather than reject
        return v

    @model_validator(mode="after")
    def discount_consistency(self) -> ScrapedProductSchema:
        if self.was_price and self.was_price < self.price:
            # was_price should be >= current price
            self.was_price = None
            self.discount_pct = None
        return self


class PriceAlertRequestSchema(BaseModel):
    """Validates a user's request to set a price alert."""

    product_id: int = Field(gt=0)
    threshold_price: float = Field(gt=0)
    chain: str | None = None

    @field_validator("threshold_price")
    @classmethod
    def threshold_in_range(cls, v: float) -> float:
        if not (MIN_VALID_PRICE <= v <= MAX_VALID_PRICE):
            raise ValueError(f"Threshold must be between {MIN_VALID_PRICE} and {MAX_VALID_PRICE}")
        return round(v, 2)


class BasketItemRequestSchema(BaseModel):
    """Validates an item being added to a basket."""

    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=99)
    notes: str | None = Field(default=None, max_length=300)
