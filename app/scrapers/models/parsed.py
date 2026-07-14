"""Parsed stage models — output of the Parser, input to the Normalizer.

All fields are strings or None because the Parser must never guess at
types — it just extracts what's on the page verbatim.  The Normalizer
is responsible for converting "2,49 €" to 2.49.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ParsedProduct(BaseModel):
    """Raw product data extracted from one HTML/JSON source.

    Fields are intentionally loose (str | None) — parsing is dumb extraction,
    normalization converts types and fills gaps.
    """

    # ── Identity ──────────────────────────────────────────────────────────────
    external_id: str | None = None        # chain's own SKU / product-id
    barcode: str | None = None            # EAN/UPC as found in the source
    sku: str | None = None

    # ── Name / description ────────────────────────────────────────────────────
    name: str                             # exactly as shown on the page
    brand_raw: str | None = None

    # ── Pricing (raw strings — NOT yet parsed to float) ───────────────────────
    price_raw: str                        # e.g. "2,49 €", "€ 2.49", "249"
    was_price_raw: str | None = None      # original/strikethrough price
    price_per_unit_raw: str | None = None # e.g. "4,98 €/kg"

    # ── Package (raw strings — NOT yet parsed) ────────────────────────────────
    unit_raw: str | None = None           # e.g. "500gr", "1lt", "6x330ml"

    # ── Category ──────────────────────────────────────────────────────────────
    category_raw: str | None = None       # as listed on chain's website

    # ── Media / links ────────────────────────────────────────────────────────
    image_url: str | None = None
    product_url: str | None = None

    # ── Stock ─────────────────────────────────────────────────────────────────
    in_stock: bool = True

    # ── Parser overflow ───────────────────────────────────────────────────────
    extra: dict[str, Any] = Field(default_factory=dict)
    # Parsers can store chain-specific fields here without changing the schema


class ParsedCategory(BaseModel):
    """A category entry extracted from a chain's navigation or sitemap."""

    name: str
    url: str
    parent_name: str | None = None
    slug: str | None = None
