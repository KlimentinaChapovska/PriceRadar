"""Normalizer implementations and shared normalization utilities."""

from app.scrapers.normalizers.price import derive_discount, parse_discount, parse_price
from app.scrapers.normalizers.product import (
    derive_category_slug,
    extract_brand,
    normalize_name,
    parse_package,
)

__all__ = [
    "derive_discount",
    "parse_discount",
    "parse_price",
    "derive_category_slug",
    "extract_brand",
    "normalize_name",
    "parse_package",
]
