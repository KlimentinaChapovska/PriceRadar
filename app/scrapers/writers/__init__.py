"""Writer implementations — persist MatchResults to the database."""

from app.scrapers.writers.noop_writer import NoOpWriter
from app.scrapers.writers.product_writer import ProductWriter

__all__ = ["NoOpWriter", "ProductWriter"]
