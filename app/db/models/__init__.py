"""Database models package.

Importing this package registers all models with SQLAlchemy's metadata
so create_all() and Alembic autogenerate see the complete schema.

Model hierarchy (Phase 2.5):

    StoreChain
        └── Store  (branch of a chain)
        └── StoreProduct  (chain-specific product listing)
                └── Price  (live price per branch)
                └── PriceHistory  (immutable audit trail)

    ProductMaster  (canonical product definition)
        └── StoreProduct  (via master_id)
        └── ProductAlias  (multilingual search terms)
        └── BasketItem
        └── Notification

    Basket → BasketItem → ProductMaster
    ScrapeJob → StoreChain
"""

from app.db.models.basket import Basket, BasketItem
from app.db.models.category import Category
from app.db.models.fuel_price import FuelPrice
from app.db.models.location import Location
from app.db.models.notification import Notification
from app.db.models.price import Price
from app.db.models.price_history import PriceHistory
from app.db.models.product_alias import ProductAlias
from app.db.models.product_master import ProductMaster
from app.db.models.route import Route
from app.db.models.scrape_job import ScrapeJob
from app.db.models.search_history import SearchHistory
from app.db.models.store import Store
from app.db.models.store_chain import StoreChain
from app.db.models.store_product import StoreProduct
from app.db.models.user_preference import UserPreference

__all__ = [
    "Basket",
    "BasketItem",
    "Category",
    "FuelPrice",
    "Location",
    "Notification",
    "Price",
    "PriceHistory",
    "ProductAlias",
    "ProductMaster",
    "Route",
    "ScrapeJob",
    "SearchHistory",
    "Store",
    "StoreChain",
    "StoreProduct",
    "UserPreference",
]
