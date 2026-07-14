"""Base AI client — thin wrapper around the OpenAI-compatible API."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.core.config import AppSettings, get_settings
from app.core.exceptions import AINotConfiguredError, AIResponseError, AITimeoutError
from app.logging import get_logger

log = get_logger("ai")


class BaseAIClient(ABC):
    """Contract for AI clients.  Concrete implementations go in this package."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or get_settings()
        if not self._settings.ai_configured:
            log.warning(
                "AI client instantiated without API key — calls will fail at runtime"
            )

    @abstractmethod
    def complete(self, prompt: str, system: str | None = None) -> str:
        """Send a prompt and return the model's text response."""

    @abstractmethod
    def complete_json(self, prompt: str, system: str | None = None) -> dict[str, Any]:
        """Send a prompt and parse the response as JSON."""

    def _require_api_key(self) -> None:
        if not self._settings.ai_configured:
            raise AINotConfiguredError()
