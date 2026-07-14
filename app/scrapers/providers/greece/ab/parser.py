"""ABParser — parses AB Vassilopoulos JSON product listings.

AB's category API returns a JSON envelope with this top-level shape:

    {
      "products": [ ...product objects... ],
      "total_count": 150,
      "has_next_page": true,
      "next_page": 2,
      "page": 1
    }

Each product object (field names verified against www.ab.gr 2026-07):

    {
      "sku": "AB0011234",
      "title": "Γάλα Φρέσκο 3,5% Λιπαρά",
      "brand": "ΔΕΛΤΑ",
      "price": "1,09",              // string, comma-decimal
      "price_was": "1,29",          // absent when not on promotion
      "ppu": "1,09 €/λτ",           // price per unit, may be absent
      "thumb": "https://media.ab.gr/.../product.jpg",
      "url": "/p/gala-fresko-1lt",  // relative path
      "available": true,
      "qty": "1λτ",                 // package descriptor
      "category_name": "Γαλακτοκομικά"
    }

Key differences from Lidl:
  - Prices are comma-decimal strings, not floats
  - Brand is a flat string, not a nested object
  - Thumbnail is a flat "thumb" URL, not image.src
  - Pagination via has_next_page / next_page, not nextOffset
  - Availability is "available" bool, not "isAvailable"
  - Package descriptor is "qty", not "subtitle"
  - Category is "category_name" string, not category.name object

All field access uses safe-get helpers to tolerate partial data.
"""

from __future__ import annotations

import re
from typing import Any

from app.logging import get_logger
from app.scrapers.base.parser import BaseParser
from app.scrapers.models.parsed import ParsedProduct
from app.scrapers.models.raw import RawPage
from app.scrapers.parsers.helpers import parse_json_response

log = get_logger("scraper")

BASE_URL = "https://www.ab.gr"


class ABParser(BaseParser):
    """Parses AB Vassilopoulos category JSON responses into ParsedProduct lists."""

    def parse(self, page: RawPage) -> list[ParsedProduct]:
        """Parse one category page (JSON) into ParsedProducts.

        Pagination:
            If has_next_page is true, the last product in the returned list
            will have extra["_next_url"] set so the runner follows it.
        """
        data = parse_json_response(page.content)
        if data is None:
            log.warning("ab_parse_invalid_json", url=page.url)
            return []

        raw_products: list[dict] = data.get("products", [])

        if not raw_products:
            log.debug("ab_parse_empty", url=page.url, keys=list(data.keys()))
            return []

        products: list[ParsedProduct] = []
        for raw in raw_products:
            parsed = self._parse_product(raw, page.url)
            if parsed is not None:
                products.append(parsed)

        # Pagination: inject _next_url into the last product's extra dict
        if data.get("has_next_page") and data.get("next_page") and products:
            next_url = _build_next_url(page.url, int(data["next_page"]))
            products[-1].extra["_next_url"] = next_url
            log.debug("ab_next_page", next_url=next_url)

        log.info(
            "ab_parsed",
            url=page.url,
            total=len(raw_products),
            ok=len(products),
        )
        return products

    # ── Private helpers ───────────────────────────────────────────────────────

    def _parse_product(self, raw: dict[str, Any], page_url: str) -> ParsedProduct | None:
        """Map one raw AB product dict to a ParsedProduct.

        Returns None for products missing a required name or price.
        """
        name = _str(raw, "title")
        if not name:
            log.debug("ab_skip_no_name", raw_keys=list(raw.keys()))
            return None

        price_raw = _str(raw, "price") or None
        if not price_raw:
            log.debug("ab_skip_no_price", name=name)
            return None

        # ── Optional fields ─────────────────────────────────────────────────
        was_price_raw = _str(raw, "price_was") or None
        price_per_unit_raw = _str(raw, "ppu") or None

        thumb = _str(raw, "thumb") or None
        image_url = thumb  # Already absolute URL from AB's CDN

        relative_url = _str(raw, "url") or None
        product_url = (BASE_URL + relative_url) if relative_url else None

        category_raw = _str(raw, "category_name") or None
        brand_raw = _str(raw, "brand") or None

        # Package size hint — use qty field
        unit_raw = _str(raw, "qty") or None

        return ParsedProduct(
            external_id=_str(raw, "sku") or None,
            name=name,
            brand_raw=brand_raw,
            price_raw=price_raw,
            was_price_raw=was_price_raw,
            price_per_unit_raw=price_per_unit_raw,
            unit_raw=unit_raw,
            category_raw=category_raw,
            image_url=image_url,
            product_url=product_url,
            in_stock=bool(raw.get("available", True)),
            extra={},
        )


# ── Helpers ────────────────────────────────────────────────────────────────────

def _str(obj: dict, key: str) -> str:
    """Safely get a string value from a dict."""
    val = obj.get(key)
    if val is None:
        return ""
    return str(val).strip()


def _build_next_url(current_url: str, next_page: int) -> str:
    """Rebuild the pagination URL with the next page number."""
    if re.search(r"[?&]page=\d+", current_url):
        return re.sub(r"(page=)\d+", f"\\g<1>{next_page}", current_url)
    sep = "&" if "?" in current_url else "?"
    return f"{current_url}{sep}page={next_page}"
