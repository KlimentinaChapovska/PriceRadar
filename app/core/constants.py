"""Application-wide constants. Nothing environment-specific lives here."""

from __future__ import annotations

# ── Application ───────────────────────────────────────────────────────────────
APP_NAME = "CartPilot"
APP_TAGLINE = "Smart Grocery Shopping in Greece"

# ── Supported Countries ───────────────────────────────────────────────────────
COUNTRY_GREECE = "GR"
SUPPORTED_COUNTRIES = [COUNTRY_GREECE]

# ── Supported Supermarkets (Greece) ───────────────────────────────────────────
class Supermarket:
    AB_VASSILOPOULOS = "ab_vassilopoulos"
    SKLAVENITIS = "sklavenitis"
    MY_MARKET = "my_market"
    METRO = "metro"
    LIDL = "lidl"
    MASOUTIS = "masoutis"
    KRITIKOS = "kritikos"

SUPERMARKET_DISPLAY_NAMES: dict[str, str] = {
    Supermarket.AB_VASSILOPOULOS: "ΑΒ Βασιλόπουλος",
    Supermarket.SKLAVENITIS: "Σκλαβενίτης",
    Supermarket.MY_MARKET: "My Market",
    Supermarket.METRO: "METRO",
    Supermarket.LIDL: "Lidl",
    Supermarket.MASOUTIS: "Μασούτης",
    Supermarket.KRITIKOS: "Κρητικός",
}

SUPPORTED_SUPERMARKETS = list(SUPERMARKET_DISPLAY_NAMES.keys())

# ── Currency ─────────────────────────────────────────────────────────────────
CURRENCY_EUR = "EUR"
CURRENCY_SYMBOL = "€"
DEFAULT_LOCALE = "el_GR"

# ── Price Constraints ─────────────────────────────────────────────────────────
MIN_VALID_PRICE = 0.01       # EUR — anything below is suspicious
MAX_VALID_PRICE = 9_999.99   # EUR — anything above is suspicious

# ── Fuel ─────────────────────────────────────────────────────────────────────
FUEL_TYPES = ["unleaded_95", "unleaded_98", "diesel", "lpg"]
DEFAULT_FUEL_TYPE = "unleaded_95"

# ── Units of Measure ─────────────────────────────────────────────────────────
UNIT_KG = "kg"
UNIT_G = "g"
UNIT_L = "l"
UNIT_ML = "ml"
UNIT_PIECE = "pcs"
UNIT_PACK = "pack"
SUPPORTED_UNITS = [UNIT_KG, UNIT_G, UNIT_L, UNIT_ML, UNIT_PIECE, UNIT_PACK]

# ── Search ────────────────────────────────────────────────────────────────────
MAX_SEARCH_RESULTS = 100
MIN_FUZZY_SCORE = 60         # RapidFuzz score threshold (0–100)
MAX_BASKET_ITEMS = 200

# ── Notification Types ────────────────────────────────────────────────────────
class NotificationType:
    PRICE_DROP = "price_drop"
    PRICE_RISE = "price_rise"
    STOCK_ALERT = "stock_alert"
    WEEKLY_SUMMARY = "weekly_summary"

NOTIFICATION_TYPES = [
    NotificationType.PRICE_DROP,
    NotificationType.PRICE_RISE,
    NotificationType.STOCK_ALERT,
    NotificationType.WEEKLY_SUMMARY,
]

# ── Pagination ────────────────────────────────────────────────────────────────
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

# ── Date / Time ───────────────────────────────────────────────────────────────
DATE_FORMAT = "%Y-%m-%d"
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DISPLAY_DATE_FORMAT = "%d/%m/%Y"

# ── Log names ────────────────────────────────────────────────────────────────
LOG_APP = "app"
LOG_SCRAPER = "scraper"
LOG_DB = "database"
LOG_AI = "ai"
LOG_ERROR = "error"
