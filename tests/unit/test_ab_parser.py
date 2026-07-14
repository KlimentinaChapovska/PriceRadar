"""Unit tests for ABParser.

All tests use offline mock data — no network access.
The mock JSON structure reflects the actual AB Vassilopoulos API response format.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from app.scrapers.models.raw import RawPage
from app.scrapers.providers.greece.ab.parser import ABParser, _build_next_url


# ── Mock data factory ──────────────────────────────────────────────────────────


def _raw_product(
    sku: str = "AB0011234",
    title: str = "Γάλα Φρέσκο 3,5% Λιπαρά",
    brand: str = "ΔΕΛΤΑ",
    price: str = "1,09",
    price_was: str | None = None,
    ppu: str | None = "1,09 €/λτ",
    thumb: str = "https://media.ab.gr/img/delta-milk.jpg",
    url: str = "/p/gala-fresko-delta-1lt",
    available: bool = True,
    qty: str = "1λτ",
    category_name: str = "Γαλακτοκομικά",
) -> dict:
    """Build a single AB product dict matching the API response structure."""
    obj: dict = {
        "sku": sku,
        "title": title,
        "brand": brand,
        "price": price,
        "thumb": thumb,
        "url": url,
        "available": available,
        "qty": qty,
        "category_name": category_name,
    }
    if price_was is not None:
        obj["price_was"] = price_was
    if ppu is not None:
        obj["ppu"] = ppu
    return obj


def _make_page(
    products: list[dict],
    has_next_page: bool = False,
    next_page: int | None = None,
    page: int = 1,
    url: str = "https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts?format=json&page=1&cat_path=/c/galaktokomika-avga/",
) -> RawPage:
    """Build a RawPage containing an AB JSON listing response."""
    data: dict = {
        "products": products,
        "total_count": len(products),
        "page": page,
        "has_next_page": has_next_page,
    }
    if next_page is not None:
        data["next_page"] = next_page

    return RawPage(
        url=url,
        content=json.dumps(data),
        status_code=200,
        fetched_at=datetime.now(timezone.utc),
    )


# ── Basic parsing ──────────────────────────────────────────────────────────────


class TestABParserBasic:
    def setup_method(self):
        self.parser = ABParser()

    def test_parses_single_product(self):
        page = _make_page([_raw_product()])
        products = self.parser.parse(page)
        assert len(products) == 1

    def test_product_name(self):
        page = _make_page([_raw_product(title="Φέτα ΠΟΠ Δωδώνη")])
        products = self.parser.parse(page)
        assert products[0].name == "Φέτα ΠΟΠ Δωδώνη"

    def test_product_sku(self):
        page = _make_page([_raw_product(sku="AB9998887")])
        products = self.parser.parse(page)
        assert products[0].external_id == "AB9998887"

    def test_product_brand(self):
        page = _make_page([_raw_product(brand="ΔΩΔΩΝΗ")])
        products = self.parser.parse(page)
        assert products[0].brand_raw == "ΔΩΔΩΝΗ"

    def test_price_raw_is_string(self):
        page = _make_page([_raw_product(price="2,49")])
        products = self.parser.parse(page)
        assert products[0].price_raw == "2,49"

    def test_was_price_when_on_sale(self):
        page = _make_page([_raw_product(price="1,09", price_was="1,29")])
        products = self.parser.parse(page)
        assert products[0].price_raw == "1,09"
        assert products[0].was_price_raw == "1,29"

    def test_was_price_none_when_not_on_sale(self):
        page = _make_page([_raw_product(price_was=None)])
        products = self.parser.parse(page)
        assert products[0].was_price_raw is None

    def test_price_per_unit_raw(self):
        page = _make_page([_raw_product(ppu="4,98 €/kg")])
        products = self.parser.parse(page)
        assert products[0].price_per_unit_raw == "4,98 €/kg"

    def test_unit_raw_from_qty(self):
        page = _make_page([_raw_product(qty="500g")])
        products = self.parser.parse(page)
        assert products[0].unit_raw == "500g"

    def test_image_url_is_absolute(self):
        page = _make_page([_raw_product(thumb="https://media.ab.gr/img/product.jpg")])
        products = self.parser.parse(page)
        assert products[0].image_url == "https://media.ab.gr/img/product.jpg"

    def test_product_url_built_from_relative(self):
        page = _make_page([_raw_product(url="/p/delta-milk")])
        products = self.parser.parse(page)
        assert products[0].product_url == "https://www.ab.gr/p/delta-milk"

    def test_availability_true(self):
        page = _make_page([_raw_product(available=True)])
        products = self.parser.parse(page)
        assert products[0].in_stock is True

    def test_availability_false(self):
        page = _make_page([_raw_product(available=False)])
        products = self.parser.parse(page)
        assert products[0].in_stock is False

    def test_category(self):
        page = _make_page([_raw_product(category_name="Κατεψυγμένα")])
        products = self.parser.parse(page)
        assert products[0].category_raw == "Κατεψυγμένα"

    def test_multiple_products(self):
        raw = [_raw_product(sku=f"AB{i}", title=f"Product {i}", price=str(i + 1)) for i in range(5)]
        page = _make_page(raw)
        products = self.parser.parse(page)
        assert len(products) == 5


# ── Pagination ─────────────────────────────────────────────────────────────────


class TestABParserPagination:
    def setup_method(self):
        self.parser = ABParser()

    def test_no_next_url_on_last_page(self):
        page = _make_page([_raw_product()], has_next_page=False)
        products = self.parser.parse(page)
        assert "_next_url" not in products[-1].extra

    def test_next_url_injected_when_has_next_page(self):
        raw = [_raw_product(sku=f"AB{i}", title=f"P{i}", price="1,00") for i in range(3)]
        page = _make_page(
            raw,
            has_next_page=True,
            next_page=2,
            url="https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts?format=json&page=1&cat_path=/c/galaktokomika-avga/",
        )
        products = self.parser.parse(page)
        assert "_next_url" in products[-1].extra
        assert "page=2" in products[-1].extra["_next_url"]

    def test_next_url_replaces_existing_page_param(self):
        raw = [_raw_product()]
        page = _make_page(
            raw,
            has_next_page=True,
            next_page=3,
            url="https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts?format=json&page=2&cat_path=/c/galaktokomika-avga/",
        )
        products = self.parser.parse(page)
        next_url = products[-1].extra["_next_url"]
        assert "page=3" in next_url
        assert "page=2" not in next_url

    def test_next_url_appended_when_no_page_param(self):
        raw = [_raw_product()]
        page = _make_page(
            raw,
            has_next_page=True,
            next_page=2,
            url="https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts?format=json&cat_path=/c/test/",
        )
        products = self.parser.parse(page)
        next_url = products[-1].extra["_next_url"]
        assert "page=2" in next_url


class TestBuildNextUrl:
    def test_replaces_existing_page(self):
        url = "https://www.ab.gr/api?page=1&cat_path=/c/test/"
        assert _build_next_url(url, 2) == "https://www.ab.gr/api?page=2&cat_path=/c/test/"

    def test_appends_page_when_absent(self):
        url = "https://www.ab.gr/api?cat_path=/c/test/"
        result = _build_next_url(url, 2)
        assert "page=2" in result

    def test_appends_with_question_mark_when_no_params(self):
        url = "https://www.ab.gr/api"
        result = _build_next_url(url, 2)
        assert "?" in result
        assert "page=2" in result


# ── Edge cases ─────────────────────────────────────────────────────────────────


class TestABParserEdgeCases:
    def setup_method(self):
        self.parser = ABParser()

    def test_empty_products_list(self):
        page = _make_page([])
        products = self.parser.parse(page)
        assert products == []

    def test_invalid_json_returns_empty(self):
        page = RawPage(
            url="https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts?page=1",
            content="<html>503 Service Unavailable</html>",
            status_code=503,
            fetched_at=datetime.now(timezone.utc),
        )
        products = self.parser.parse(page)
        assert products == []

    def test_product_without_title_is_skipped(self):
        raw = _raw_product()
        raw["title"] = ""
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
        del raw["thumb"]
        page = _make_page([raw])
        products = self.parser.parse(page)
        assert len(products) == 1
        assert products[0].image_url is None

    def test_product_without_ppu_is_still_parsed(self):
        raw = _raw_product(ppu=None)
        page = _make_page([raw])
        products = self.parser.parse(page)
        assert len(products) == 1
        assert products[0].price_per_unit_raw is None

    def test_product_without_qty_is_still_parsed(self):
        raw = _raw_product()
        del raw["qty"]
        page = _make_page([raw])
        products = self.parser.parse(page)
        assert len(products) == 1
        assert products[0].unit_raw is None

    def test_product_without_url_has_none_product_url(self):
        raw = _raw_product()
        del raw["url"]
        page = _make_page([raw])
        products = self.parser.parse(page)
        assert products[0].product_url is None
