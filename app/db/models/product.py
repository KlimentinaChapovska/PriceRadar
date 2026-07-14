"""DEPRECATED — replaced by ProductMaster + StoreProduct in Phase 2.5.

The original monolithic Product model conflated two concerns:
  1. What a product IS (canonical definition)       → now: ProductMaster
  2. How a specific chain LISTS that product        → now: StoreProduct

This file is kept to preserve git history but defines no SQLAlchemy models.
Do not import from this module.
"""
