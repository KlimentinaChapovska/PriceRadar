"""Tests for configuration loading."""

from __future__ import annotations

import os

import pytest


def test_settings_load_defaults(monkeypatch):
    """Settings should load with sensible defaults."""
    # Patch env so we don't depend on .env file during tests
    monkeypatch.setenv("APP_NAME", "TestPilot")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")

    # Clear lru_cache to get fresh instance
    from app.core.config import get_settings
    get_settings.cache_clear()

    settings = get_settings()
    assert settings.app_name == "TestPilot"
    assert settings.is_development is True
    assert settings.is_production is False

    get_settings.cache_clear()


def test_invalid_log_level_raises():
    """An invalid LOG_LEVEL should raise ValueError."""
    from pydantic import ValidationError
    from app.core.config import AppSettings

    with pytest.raises(ValidationError):
        AppSettings(log_level="VERBOSE")


def test_invalid_env_raises():
    """An invalid APP_ENV should raise ValueError."""
    from pydantic import ValidationError
    from app.core.config import AppSettings

    with pytest.raises(ValidationError):
        AppSettings(app_env="local")


def test_ai_not_configured_without_key():
    """ai_configured should be False when API key is empty."""
    from app.core.config import AppSettings

    settings = AppSettings(openai_api_key="")
    assert settings.ai_configured is False


def test_ai_configured_with_key():
    from app.core.config import AppSettings

    settings = AppSettings(openai_api_key="sk-test-key")
    assert settings.ai_configured is True
