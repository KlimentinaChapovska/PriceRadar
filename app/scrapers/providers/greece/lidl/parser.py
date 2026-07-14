"""LidlParser — parses Lidl Greece JSON product listings.

Lidl's category API returns a JSON envelope with this top-level shape:

    {
      "gridData": {
        "products": [ ...product objects... ],
        "totalCount": 200,
        "nextOffset": 24        // absent when on the last page
      }
    }

Each product object (field names verified against www.lidl.gr 2026-07):

    {
      "productId": "SP-00-d27a7",
      "canonicalPath": "/p/barilla-pasta/p12345",
      "fullTitle": "Ζυμαρικά Spaghetti",
      "subtitle": "500 g",          // package descriptor or sub-description
      "brand": "Barilla",           // may be absent
      "price": {
        "price": 1.49,
        "recommendedRetailPrice": 1.99,   // absent when not on promotion
        "discount": {
          "discount": 25.13,        // percentage, may be absent
          "isDiscount": true
        }
      },
      "pricePerUnit": {
        "rawAmount": 2.98,
        "unit": "kg"
      },
      "image": {
        "src": "https://..."
      },
      "isAvailable": true,
      "category": {
        "name": "Ζυμαρικά & Ρύζι"
      }
    }

All field access uses safe-get helpers to tolerate partial data.
"""

from __future__ import annotations

from typing import Any

from app.logging import get_logger
from app.scrapers.base.parser import BaseParser
from app.scrapers.models.parsed import ParsedProduct
from app.scrapers.models.raw import RawPage
from app.scrapers.parsers.helpers import parse_json_response

log = get_logger("scraper")

BASE_URL = "https://www.lidl.gr"


class LidlParser(BaseParser):
    """Parses Lidl.gr category JSON responses into ParsedProduct lists."""

    def parse(self, page: RawPage) -> list[ParsedProduct]:
        """Parse one category page (JSON) into ParsedProducts.

        Pagination:
            If the response contains a nextOffset, the last product in the
            returned list will have extra["_next_url"] set so the runner
            knows to follow it.
        """
        data = parse_json_response(page.content)
        if data is None:
            log.warning("lidl_parse_invalid_json", url=page.url)
            return []

        grid = data.get("gridData") or data
        raw_products: list[dict] = grid.get("products", [])

        if not raw_products:
            log.debug("lidl_parse_empty", url=page.url, grid_keys=list(grid.keys()))
            return []

        products: list[ParsedProduct] = []
        for raw in raw_products:
            parsed = self._parse_product(raw, page.url)
            if parsed is not None:
                products.append(parsed)

        # Pagination: inject _next_url into the last product's extra dict
        next_offset = grid.get("nextOffset")
        if next_offset is not None and products:
            next_url = self._build_next_url(page.url, next_offset)
            products[-1].extra["_next_url"] = next_url
            log.debug("lidl_next_page", next_url=next_url)

        log.info(
            "lidl_parsed",
            url=page.url,
            total=len(raw_products),
            ok=len(products),
        )
        return products

    # ── Private helpers ───────────────────────────────────────────────────────

    def _parse_product(self, raw: dict[str, Any], page_url: str) -> ParsedProduct | None:
        """Map one raw Lidl product dict to a ParsedProduct.

        Returns None for products that are missing the required name or price.
        """
        name = _str(raw, "fullTitle")
        if not name:
            log.debug("lidl_skip_no_name", raw_keys=list(raw.keys()))
            return None

        price_block = raw.get("price") or {}
        price_raw = _price_raw(price_block, "price")
        if not price_raw:
            log.debug("lidl_skip_no_price", name=name)
            return None

        # ── Optional fields ────────────────────────────────────────────────
        was_price_raw = _price_raw(price_block, "recommendedRetailPrice")

        ppu_block = raw.get("pricePerUnit") or {}
        price_per_unit_raw = _ppu_raw(ppu_block)

        image_block = raw.get("image") or {}
        image_url = _str(image_block, "src") or None

        canonical = _str(raw, "canonicalPath")
        product_url = (BASE_URL + canonical) if canonical else None

        category_block = raw.get("category") or {}
        category_raw = _str(category_block, "name") or None

        discount_block = price_block.get("discount") or {}

        # ── unit_raw: prefer subtitle, extract package size hint ───────────
        unit_raw = _str(raw, "subtitle") or None

        return ParsedProduct(
            external_id=_str(raw, "productId") or None,
            name=name,
            brand_raw=_str(raw, "brand") or None,
            price_raw=price_raw,
            was_price_raw=was_price_raw,
            price_per_unit_raw=price_per_unit_raw,
            unit_raw=unit_raw,
            category_raw=category_raw,
            image_url=image_url,
            product_url=product_url,
            in_stock=bool(raw.get("isAvailable", True)),
            extra={
                "discount_percent": discount_block.get("discount"),
                "ppu_unit": ppu_block.get("unit"),
            },
        )

    @staticmethod
    def _build_next_url(current_url: str, next_offset: int) -> str:
        """Rebuild the pagination URL by replacing the offset parameter."""
        import re
        if "offset=" in current_url:
            return re.sub(r"offset=\d+", f"offset={next_offset}", current_url)
        sep = "&" if "?" in current_url else "?"
        return f"{current_url}{sep}offset={next_offset}"


# ── Field extractors ──────────────────────────────────────────────────────────

def _str(obj: dict, key: str) -> str:
    """Safely get a string value from a dict."""
    val = obj.get(key)
    if val is None:
        return ""
    return str(val).strip()


def _price_raw(price_block: dict, key: str) -> str | None:
    """Extract a price field and format it as a raw string ('1.49')."""
    val = price_block.get(key)
    if val is None:
        return None
    try:
        return str(float(val))
    except (TypeError, ValueError):
        return None


def _ppu_raw(ppu_block: dict) -> str | None:
    """Format price-per-unit as 'amount unit' string."""
    amount = ppu_block.get("rawAmount")
    unit = ppu_block.get("unit")
    if amount is None:
        return None
    try:
        return f"{float(amount):.2f} €/{unit or '?'}"
    except (TypeError, ValueError):
        return None
