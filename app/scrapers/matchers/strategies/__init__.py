"""Matching strategy implementations."""

from app.scrapers.matchers.strategies.ai_placeholder import AIMatchStrategy
from app.scrapers.matchers.strategies.barcode import BarcodeStrategy
from app.scrapers.matchers.strategies.brand_size import BrandSizeStrategy
from app.scrapers.matchers.strategies.create_new import CreateNewMasterStrategy
from app.scrapers.matchers.strategies.exact import ExactNameStrategy
from app.scrapers.matchers.strategies.fuzzy_text import RapidFuzzStrategy

__all__ = [
    "AIMatchStrategy",
    "BarcodeStrategy",
    "BrandSizeStrategy",
    "CreateNewMasterStrategy",
    "ExactNameStrategy",
    "RapidFuzzStrategy",
]
