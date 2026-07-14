# CartPilot — Architecture Overview

## Design Principles

- **Clean Architecture** — UI, business logic, database, and external services are fully separated
- **Single Responsibility** — every module does one thing
- **Dependency Injection** — services receive their dependencies (DB session, settings) via constructor
- **No global state** — configuration is injected, not imported as a global
- **PostgreSQL-ready** — SQLAlchemy ORM ensures easy migration from SQLite to PostgreSQL

---

## Folder Structure

```
cartpilot/
│
├── app/                        ← Main application package
│   ├── main.py                 ← Streamlit entry point
│   │
│   ├── core/                   ← Foundation layer
│   │   ├── config.py           ← Pydantic settings (reads .env)
│   │   ├── constants.py        ← App-wide constants (no secrets)
│   │   ├── exceptions.py       ← Custom exception hierarchy
│   │   └── security.py         ← Input sanitization & validation
│   │
│   ├── db/                     ← Database layer
│   │   ├── base.py             ← SQLAlchemy declarative base & mixins
│   │   ├── session.py          ← Engine factory, session context manager
│   │   └── models/             ← One file per domain entity
│   │       ├── product.py
│   │       ├── store.py
│   │       ├── category.py
│   │       ├── price_history.py
│   │       ├── basket.py
│   │       ├── search_history.py
│   │       ├── notification.py
│   │       ├── user_preference.py
│   │       ├── location.py
│   │       ├── route.py
│   │       └── fuel_price.py
│   │
│   ├── services/               ← Business logic (to be implemented)
│   │   └── base.py             ← BaseService with session injection
│   │
│   ├── scrapers/               ← Web scrapers
│   │   ├── base.py             ← Abstract scraper contract + helpers
│   │   └── greece/             ← One module per Greek supermarket chain
│   │
│   ├── ai/                     ← LLM integration layer
│   │   └── base.py             ← Abstract AI client
│   │
│   ├── analytics/              ← Price trends, charts, reports
│   │   └── base.py             ← Abstract analytics base
│   │
│   ├── utils/                  ← Shared utilities
│   │   ├── helpers.py          ← Formatting, date, distance, collections
│   │   └── validators.py       ← Pydantic schemas for external data
│   │
│   ├── logging/                ← Loguru configuration
│   │   └── logger.py           ← setup_logging() + get_logger()
│   │
│   └── ui/                     ← Streamlit UI layer
│       ├── navigation.py       ← Page router
│       ├── components/         ← Reusable UI components
│       │   ├── cards.py        ← metric_card, price_card, hero_banner…
│       │   └── sidebar.py      ← render_sidebar()
│       ├── pages/              ← One file per page
│       │   └── home.py
│       └── styles/
│           └── theme.css       ← Full Mediterranean design system
│
├── cli/
│   └── main.py                 ← Typer CLI (db init, config, etc.)
│
├── tests/
│   ├── conftest.py             ← Shared fixtures (in-memory DB session)
│   ├── unit/                   ← Pure function tests (no DB)
│   └── integration/            ← Tests that use the DB session fixture
│
├── logs/                       ← Rotating log files (gitignored)
├── data/sqlite/                ← SQLite database file (gitignored)
├── docs/                       ← Documentation
├── .streamlit/config.toml      ← Streamlit theme & server config
├── .env                        ← Local secrets (gitignored)
├── .env.example                ← Template for .env
├── requirements.txt
└── pyproject.toml
```

---

## Data Flow

```
User (Browser)
     │
     ▼
Streamlit UI (app/ui/)
     │ calls
     ▼
Services (app/services/)
     │ reads/writes via
     ▼
SQLAlchemy Session (app/db/session.py)
     │
     ▼
SQLite / PostgreSQL

Scrapers (app/scrapers/) ──► Services ──► DB
AI Client (app/ai/)      ──► Services ──► UI
Analytics (app/analytics/) ◄── DB
```

---

## Logging Architecture

| File | Content |
|---|---|
| `logs/app.log` | General application events |
| `logs/scraper.log` | All scraper requests and results |
| `logs/database.log` | SQL queries and DB lifecycle |
| `logs/ai.log` | LLM prompts and responses |
| `logs/error.log` | WARNING+ from all sources |

All logs rotate at 10 MB and are retained for 30 days by default (configurable in `.env`).

---

## Adding a New Supermarket

1. Create `app/scrapers/greece/<chain_key>.py`
2. Subclass `BasePlaywrightScraper` or `BaseRequestsScraper`
3. Implement `scrape_all()`, `scrape_category()`, `scrape_product()`
4. Add the chain key to `constants.py` → `Supermarket` and `SUPERMARKET_DISPLAY_NAMES`
5. Add the domain to `security.py` → `_ALLOWED_DOMAINS`

---

## Adding a New Country

1. Create `app/scrapers/<country_code>/` package
2. Add the country constant to `constants.py` → `SUPPORTED_COUNTRIES`
3. Add stores for that country (the `Store.country_code` column handles filtering)
