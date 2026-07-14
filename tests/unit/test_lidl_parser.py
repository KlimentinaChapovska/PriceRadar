"""Unit tests for LidlParser.

All tests use offline mock data — no network access.
The mock JSON structure reflects the actual Lidl.gr API response format.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from app.scrapers.models.raw import RawPage
from app.scrapers.providers.greece.lidl.parser import LidlParser

# ── Mock data factory ─────────────────────────────────────────────────────────


def _raw_product(
    product_id: str = "SP-00-abc1",
    title: str = "Coca-Cola Zero Αναψυκτικό",
    brand: str = "Coca-Cola",
    price: float = 0.89,
    recommended_price: float | None = None,
    discount_pct: float | None = None,
    ppu_amount: float | None = 2.70,
    ppu_unit: str = "l",
    subtitle: str = "330 ml",
    image: str = "https://lidl-cdn.com/img/coca-cola.jpg",
    canonical: str = "/p/coca-cola-zero/p12345",
    available: bool = True,
    category: str = "Αναψυκτικά",
) -> dict:
    """Build a single Lidl product dict matching the API response structure."""
    obj: dict = {
        "productId": product_id,
        "fullTitle": title,
        "brand": brand,
        "subtitle": subtitle,
        "image": {"src": image},
        "canonicalPath": canonical,
        "isAvailable": available,
        "category": {"name": category},
        "price": {"price": price},
        "pricePerUnit": {"rawAmount": ppu_amount, "unit": ppu_unit},
    }
    if recommended_price is not None:
        obj["price"]["recommendedRetailPrice"] = recommended_price
        obj["price"]["discount"] = {
            "discount": discount_pct or 0.0,
            "isDiscount": True,
        }
    return obj


def _make_page(products: list[dict], next_offset: int | None = None, url: str = "https://www.lidl.gr/p/anapsyktika/c1143?offset=0") -> RawPage:
    """Build a RawPage containing a Lidl JSON listing response."""
    grid: dict = {"products": products, "totalCount": len(products)}
    if next_offset is not None:
        grid["nextOffset"] = next_offset

    content = json.dumps({"gridData": grid})
    return RawPage(
        url=url,
        content=content,
        status_code=200,
        fetched_at=datetime.now(timezone.utc),
    )


# ── Parser tests ──────────────────────────────────────────────────────────────

class TestLidlParserBasic:
    def setup_method(self):
        self.parser = LidlParser()

    def test_parses_single_product(self):
        page = _make_page([_raw_product()])
        products = self.parser.parse(page)
        assert len(products) == 1

    def test_product_name(self):
        page = _make_page([_raw_product(title="Ζυμαρικά Linguine")])
        products = self.parser.parse(page)
        assert products[0].name == "Ζυμαρικά Linguine"

    def test_product_external_id(self):
        page = _make_page([_raw_product(product_id="SP-00-xyz9")])
        products = self.parser.parse(page)
        assert products[0].external_id == "SP-00-xyz9"

    def test_product_brand(self):
        page = _make_page([_raw_product(brand="Barilla")])
        products = self.parser.parse(page)
        assert products[0].brand_raw == "Barilla"

    def test_price_raw_is_string(self):
        page = _make_page([_raw_product(price=1.49)])
        products = self.parser.parse(page)
        assert products[0].price_raw == "1.49"

    def test_was_price_raw_when_on_promotion(self):
        page = _make_page([_raw_product(price=0.89, recommended_price=1.09, discount_pct=18.35)])
        products = self.parser.parse(page)
        assert products[0].was_price_raw == "1.09"
        assert products[0].extra.get("discount_percent") == pytest.approx(18.35, rel=0.01)

    def test_was_price_raw_none_when_no_promotion(self):
        page = _make_page([_raw_product(price=1.49)])
        products = self.parser.parse(page)
        assert products[0].was_price_raw is None

    def test_price_per_unit_raw(self):
        page = _make_page([_raw_product(ppu_amount=2.70, ppu_unit="l")])
        products = self.parser.parse(page)
        assert "2.70" in products[0].price_per_unit_raw
        assert "/l" in products[0].price_per_unit_raw

    def test_unit_raw_from_subtitle(self):
        page = _make_page([_raw_product(subtitle="500 g")])
        products = self.parser.parse(page)
        assert products[0].unit_raw == "500 g"

    def test_image_url(self):
        page = _make_page([_raw_product(image="https://cdn.lidl.gr/img/test.jpg")])
        products = self.parser.parse(page)
        assert products[0].image_url == "https://cdn.lidl.gr/img/test.jpg"

    def test_product_url_built_from_canonical(self):
        page = _make_page([_raw_product(canonical="/p/coca-cola/p1")])
        products = self.parser.parse(page)
        assert products[0].product_url == "https://www.lidl.gr/p/coca-cola/p1"

    def test_availability_true(self):
        page = _make_page([_raw_product(available=True)])
        products = self.parser.parse(page)
        assert products[0].in_stock is True

    def test_availability_false(self):
        page = _make_page([_raw_product(available=False)])
        products = self.parser.parse(page)
        assert products[0].in_stock is False

    def test_category(self):
        page = _make_page([_raw_product(category="Κατεψυγμένα")])
        products = self.parser.parse(page)
        assert products[0].category_raw == "Κατεψυγμένα"

    def test_multiple_products(self):
        raw = [_raw_product(product_id=f"SP-{i}", title=f"Product {i}", price=float(i+1))
               for i in range(5)]
        page = _make_page(raw)
        products = self.parser.parse(page)
        assert len(products) == 5


class TestLidlParserPagination:
    def setup_method(self):
        self.parser = LidlParser()

    def test_no_pagination_on_last_page(self):
        page = _make_page([_raw_product()], next_offset=None)
        products = self.parser.parse(page)
        assert "_next_url" not in products[-1].extra

    def test_next_url_injected_on_paginated_page(self):
        raw = [_raw_product(product_id=f"SP-{i}", title=f"P{i}", price=float(i+1)) for i in range(3)]
        page = _make_page(raw, next_offset=24, url="https://www.lidl.gr/p/anapsyktika/c1143?offset=0&limit=24")
        products = self.parser.parse(page)
        assert "_next_url" in products[-1].extra
        assert "offset=24" in products[-1].extra["_next_url"]

    def test_next_url_replaces_existing_offset(self):
        raw = [_raw_product()]
        page = _make_page(raw, next_offset=48, url="https://www.lidl.gr/p/cat/c1?offset=24&limit=24")
        products = self.parser.parse(page)
        next_url = products[-1].extra["_next_url"]
        assert "offset=48" in next_url
        assert "offset=24" not in next_url


class TestLidlParserEdgeCases:
    def setup_method(self):
        self.parser = LidlParser()

    def test_empty_products_list(self):
        page = _make_page([])
        products = self.parser.parse(page)
        assert products == []

    def test_invalid_json_returns_empty(self):
        page = RawPage(
            url="https://www.lidl.gr/p/cat/c1",
            content="<html>not json</html>",
            status_code=200,
            fetched_at=datetime.now(timezone.utc),
        )
        products = self.parser.parse(page)
        assert products == []

    def test_product_without_name_is_skipped(self):
        raw = _raw_product()
        raw["fullTitle"] = ""
        page = _make_page([raw])
        products = self.parser.parse(page)
        assert products == []

    def test_product_without_price_is_skipped(self):
        raw = _raw_product()
        del raw["price"]
        page = _make_page([raw])
        products = self.parser.parse(page)
        assert products == []

    def test_product_without_brand_is_still_parsed(self):
        raw = _raw_product()
        del raw["brand"]
        page = _make_page([raw])
        products = self.parser.parse(page)
        assert len(products) == 1
        assert products[0].brand_raw is None

    def test_product_without_image_is_still_parsed(self):
        raw = _raw_product()
        del raw["image"]
        page = _make_page([raw])
        products = self.parser.parse(page)
        assert len(products) == 1
        assert products[0].image_url is None

    def test_product_without_ppu_is_still_parsed(self):
        raw = _raw_product()
        del raw["pricePerUnit"]
        page = _make_page([raw])
        products = self.parser.parse(page)
        assert len(products) == 1
        assert products[0].price_per_unit_raw is None

    def test_flat_json_without_griddata_wrapper(self):
        """Parser falls back to treating root dict as grid when gridData absent."""
        data = {
            "products": [_raw_product()],
            "totalCount": 1,
        }
        page = RawPage(
            url="https://www.lidl.gr/p/cat/c1",
            content=json.dumps(data),
            status_code=200,
            fetched_at=datetime.now(timezone.utc),
        )
        products = self.parser.parse(page)
        assert len(products) == 1
