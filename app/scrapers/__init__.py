"""Scrapers package — modular scraping engine for CartPilot.

Pipeline stages:
    Provider → Fetcher → Parser → Normalizer → Matcher → Writer

Key sub-packages:
    base/        Abstract base classes (one per pipeline stage)
    models/      Pydantic data contracts flowing between stages
    clients/     HTTP and Playwright transport clients
    fetchers/    Concrete fetcher implementations + factory
    parsers/     HTML/JSON parsing helpers (no chain-specific logic here)
    normalizers/ Price and product field normalizers
    matchers/    ProductMaster resolution strategies
    providers/   Chain-specific BaseProvider subclasses (Phase 4+)
    scheduler/   Run orchestration and scheduling
    cache/       Pluggable cache backends
    utils/       Retry, rate limiting, scraper logging

To add a new supermarket:
    1. Create providers/greece/<chain_slug>.py
    2. Subclass BaseProvider; set chain_slug, fetcher_type, requests_per_second
    3. Implement get_category_urls() and parse_category_page()
    4. Decorate with @register
    5. Import the module in providers/__init__.py
"""
