"""Centralized exception hierarchy for CartPilot.

All custom exceptions inherit from CartPilotError so callers can catch
the entire domain with a single except clause when needed.
"""

from __future__ import annotations


class CartPilotError(Exception):
    """Base exception for all CartPilot errors."""

    def __init__(self, message: str, detail: str | None = None) -> None:
        super().__init__(message)
        self.detail = detail

    def __str__(self) -> str:
        if self.detail:
            return f"{super().__str__()} — {self.detail}"
        return super().__str__()


# ── Configuration ─────────────────────────────────────────────────────────────

class ConfigurationError(CartPilotError):
    """Raised when the application is misconfigured."""


# ── Database ──────────────────────────────────────────────────────────────────

class DatabaseError(CartPilotError):
    """Raised when a database operation fails."""


class RecordNotFoundError(DatabaseError):
    """Raised when a requested record does not exist."""

    def __init__(self, model: str, identifier: str | int) -> None:
        super().__init__(
            f"{model} not found",
            detail=f"identifier={identifier}",
        )


class DuplicateRecordError(DatabaseError):
    """Raised when a unique constraint would be violated."""


# ── Scraping ──────────────────────────────────────────────────────────────────

class ScraperError(CartPilotError):
    """Base class for scraper failures."""


class ScraperTimeoutError(ScraperError):
    """Raised when a scraper request times out."""


class ScraperParseError(ScraperError):
    """Raised when scraped HTML/JSON cannot be parsed into expected structure."""


class ScraperBlockedError(ScraperError):
    """Raised when the target site appears to be blocking requests."""


class UnsupportedSupermarketError(ScraperError):
    """Raised when a scraper is requested for an unknown supermarket."""


# ── Validation ────────────────────────────────────────────────────────────────

class ValidationError(CartPilotError):
    """Raised when user-supplied or external data fails validation."""


class InvalidPriceError(ValidationError):
    """Raised when a price value is outside acceptable bounds."""

    def __init__(self, value: float) -> None:
        super().__init__(
            "Price is outside valid range",
            detail=f"value={value}",
        )


class InvalidProductError(ValidationError):
    """Raised when a product payload is incomplete or malformed."""


# ── AI ────────────────────────────────────────────────────────────────────────

class AIError(CartPilotError):
    """Base class for AI/LLM failures."""


class AINotConfiguredError(AIError):
    """Raised when an AI feature is used but no API key is set."""

    def __init__(self) -> None:
        super().__init__(
            "AI features are not configured",
            detail="Set OPENAI_API_KEY in your .env file",
        )


class AITimeoutError(AIError):
    """Raised when the LLM API call exceeds the configured timeout."""


class AIResponseError(AIError):
    """Raised when the LLM returns an unexpected or unparseable response."""


# ── Services ─────────────────────────────────────────────────────────────────

class ServiceError(CartPilotError):
    """Base class for business-logic service failures."""


class BasketError(ServiceError):
    """Raised for basket-related business rule violations."""


class NotificationError(ServiceError):
    """Raised when a notification cannot be delivered or processed."""


# ── Search ────────────────────────────────────────────────────────────────────

class SearchError(CartPilotError):
    """Raised when a search operation fails."""


class NoResultsError(SearchError):
    """Raised when a search returns zero results."""

    def __init__(self, query: str) -> None:
        super().__init__(
            "No results found",
            detail=f"query={query!r}",
        )
