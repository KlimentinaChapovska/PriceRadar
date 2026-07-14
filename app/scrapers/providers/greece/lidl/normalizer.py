"""LidlNormalizer — converts LidlParser output to NormalizedProduct.

This normalizer delegates all heavy lifting to the shared utility functions
in app.scrapers.normalizers — it provides only the Lidl-specific field
mapping logic on top.

Field mapping (ParsedProduct → NormalizedProduct):
  external_id         → external_id          (passthrough)
  name                → name + normalized_name
  brand_raw           → brand                (stripped, None if empty)
  price_raw           → price                (via parse_price — handles "1.49")
  was_price_raw       → original_price       (via parse_price)
  extra.discount_pct  → discount_percentage  (prefer direct API value over derived)
  price_per_unit_raw  → price_per_unit       (numeric portion only)
  unit_raw            → package_size + package_unit (via parse_package)
  category_raw        → category_slug        (via derive_category_slug)
  image_url           → image_url
  product_url         → product_url
  in_stock            → in_stock

Note on price_raw format:
  Lidl's API returns prices as floats: price.price = 1.49 (not "1,49 €").
  The parser converts them to string ("1.49") so parse_price() handles
  them uniformly.  parse_price("1.49") → 1.49 ✓
"""

from __future__ import annotations

from app.logging import get_logger
from app.scrapers.base.normalizer import BaseNormalizer
from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.parsed import ParsedProduct
from app.scrapers.normalizers.price import derive_discount, parse_price
from app.scrapers.normalizers.product import (
    derive_category_slug,
    normalize_name,
    parse_package,
)
from app.scrapers.utils.logging import log_normalize_skip

log = get_logger("scraper")


class LidlNormalizer(BaseNormalizer):
    """Maps ParsedProduct from LidlParser to NormalizedProduct."""

    def normalize(
        self,
        product: ParsedProduct,
        chain_slug: str,
    ) -> NormalizedProduct | None:
        """Normalize one Lidl product.

        Returns None (and logs the reason) if:
          - name is empty
          - price cannot be parsed or is <= 0
        """
        # ── Name ─────────────────────────────────────────────────────────────
        name = product.name.strip()
        if not name:
            log_normalize_skip(chain=chain_slug, name=product.name or "(empty)", reason="empty name")
            return None

        # ── Price ─────────────────────────────────────────────────────────────
        price = parse_price(product.price_raw)
        if price is None:
            log_normalize_skip(
                chain=chain_slug,
                name=name,
                reason=f"unparseable price: {product.price_raw!r}",
            )
            return None

        # ── Original price + discount ─────────────────────────────────────────
        original_price = parse_price(product.was_price_raw) if product.was_price_raw else None

        # Prefer the API-provided discount % over a derived one (more precise)
        api_discount = product.extra.get("discount_percent")
        if api_discount is not None:
            try:
                discount_pct = round(float(api_discount), 2)
                if not (0 < discount_pct <= 100):
                    discount_pct = None
            except (TypeError, ValueError):
                discount_pct = None
        else:
            discount_pct = (
                derive_discount(price, original_price)
                if original_price is not None
                else None
            )

        # ── Price per unit ────────────────────────────────────────────────────
        price_per_unit = _extract_ppu(product.price_per_unit_raw)

        # ── Package size/unit ────────────────────────────────────────────────
        package_size, package_unit = parse_package(product.unit_raw)

        # If no unit in unit_raw, try extracting from the product name itself
        if package_size is None:
            package_size, package_unit = parse_package(product.name)

        # ── Brand ─────────────────────────────────────────────────────────────
        brand: str | None = None
        if product.brand_raw:
            brand = product.brand_raw.strip() or None

        # ── Category ─────────────────────────────────────────────────────────
        category_slug = derive_category_slug(product.category_raw)

        # ── Normalized name (for fuzzy matching) ─────────────────────────────
        normalized_name = normalize_name(name)

        return NormalizedProduct(
            chain_slug=chain_slug,
            external_id=product.external_id,
            barcode=product.barcode,
            name=name,
            normalized_name=normalized_name,
            brand=brand,
            price=price,
            original_price=original_price,
            discount_percentage=discount_pct,
            price_per_unit=price_per_unit,
            package_size=package_size,
            package_unit=package_unit,
            category_slug=category_slug,
            image_url=product.image_url,
            product_url=product.product_url,
            in_stock=product.in_stock,
        )


def _extract_ppu(raw: str | None) -> float | None:
    """Extract the numeric amount from a price-per-unit raw string.

    Examples:
        "2.98 €/kg"  → 2.98
        "1.20 €/l"   → 1.20
        None          → None
    """
    if not raw:
        return None
    import re
    m = re.search(r"(\d+(?:[.,]\d+)?)", raw)
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", "."))
    except ValueError:
        return None
