"""Provider package — registry, manager, and chain-specific scraper modules.

To register a new supermarket provider:
  1. Create app/scrapers/providers/greece/<chain_slug>/
  2. Subclass BaseProvider and set chain_slug, fetcher_type, etc.
  3. Decorate with @register (from app.scrapers.providers.registry)
  4. Import the class in providers/greece/__init__.py

Importing providers/greece triggers all @register decorators.
"""

import app.scrapers.providers.greece  # noqa: F401  # triggers all @register calls
