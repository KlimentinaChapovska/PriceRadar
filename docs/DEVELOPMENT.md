# CartPilot — Development Guide

## Environment Setup

```bash
# 1. Clone and enter project
cd C:\MADA\marketi

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows PowerShell
# source .venv/bin/activate   # macOS / Linux

# 3. Install all dependencies
pip install -r requirements.txt

# 4. Install Playwright browsers (needed for JS-heavy scrapers)
playwright install chromium

# 5. Copy and edit environment file
copy .env.example .env
# Open .env in your editor and fill in API keys

# 6. Initialise the database
python -m cli.main db init

# 7. Start the application
streamlit run app/main.py
```

---

## Common Commands

### Application
```bash
streamlit run app/main.py              # Start the UI
streamlit run app/main.py --server.port 8502  # Custom port
```

### CLI
```bash
python -m cli.main --help              # List all commands
python -m cli.main db init             # Create tables
python -m cli.main db reset -y         # Wipe & recreate DB
python -m cli.main db status           # Check DB health
python -m cli.main config              # Show current settings
```

### Testing
```bash
pytest                                 # Run all tests
pytest tests/unit/                     # Unit tests only
pytest tests/integration/              # Integration tests only
pytest -k "test_price"                 # Run tests matching a keyword
pytest --cov=app --cov-report=term     # With coverage
```

### Code Quality
```bash
black app/ cli/ tests/                 # Format code
```

---

## Adding a New Page

1. Create `app/ui/pages/<page_key>.py` with a `render()` function
2. Add the route mapping in `app/ui/navigation.py`
3. Add the nav entry in `app/ui/components/sidebar.py` → `_navigation()`

## Adding a New Service

1. Create `app/services/<domain>.py`
2. Subclass `BaseService`
3. Inject `session` via `__init__`
4. Add unit + integration tests in `tests/`

## Adding a New Model

1. Create `app/db/models/<model_name>.py`
2. Inherit from `Base`, `PrimaryKeyMixin`, `TimestampMixin`
3. Import it in `app/db/models/__init__.py`
4. Run `python -m cli.main db init` to apply

---

## Log Files

Log files are in the `logs/` directory:

```bash
# Follow the app log in real time
Get-Content logs\app.log -Wait    # PowerShell
tail -f logs/app.log              # Bash
```

---

## Environment Variables Reference

See `.env.example` for the full list with descriptions.

Key variables:
- `DATABASE_URL` — change to `postgresql+psycopg2://...` to switch to PostgreSQL
- `OPENAI_API_KEY` — required for AI features
- `LOG_LEVEL` — `DEBUG` during development, `INFO` in production
- `SCRAPER_HEADLESS` — set `false` to watch the browser during scraper development
