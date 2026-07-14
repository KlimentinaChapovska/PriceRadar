"""Application settings loaded from environment variables via Pydantic."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    """Top-level application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ───────────────────────────────────────────────────────────
    app_name: str = Field(default="CartPilot")
    app_env: str = Field(default="development")
    app_debug: bool = Field(default=False)
    app_version: str = Field(default="0.1.0")
    secret_key: str = Field(default="change-me")

    # ── Database ──────────────────────────────────────────────────────────────
    database_url: str = Field(default="sqlite:///data/sqlite/cartpilot.db")
    database_echo: bool = Field(default=False)

    # ── Logging ───────────────────────────────────────────────────────────────
    log_level: str = Field(default="INFO")
    log_dir: str = Field(default="logs")
    log_rotation: str = Field(default="10 MB")
    log_retention: str = Field(default="30 days")

    # ── AI / LLM ─────────────────────────────────────────────────────────────
    openai_api_key: str = Field(default="")
    openai_api_base: str = Field(default="https://api.openai.com/v1")
    openai_model: str = Field(default="gpt-4o-mini")
    openai_timeout: int = Field(default=30)
    openai_max_tokens: int = Field(default=2048)

    # ── Scraping ─────────────────────────────────────────────────────────────
    scraper_timeout: int = Field(default=30)
    scraper_delay_min: float = Field(default=1.0)
    scraper_delay_max: float = Field(default=3.0)
    scraper_max_retries: int = Field(default=3)
    scraper_user_agent: str = Field(default="CartPilot/0.1")
    scraper_headless: bool = Field(default=True)

    # ── Fuel ─────────────────────────────────────────────────────────────────
    default_fuel_price_eur: float = Field(default=1.85)
    fuel_consumption_l_per_100km: float = Field(default=7.0)

    # ── Cache ─────────────────────────────────────────────────────────────────
    cache_ttl_prices: int = Field(default=3600)
    cache_ttl_stores: int = Field(default=86400)

    # ── Streamlit ─────────────────────────────────────────────────────────────
    streamlit_port: int = Field(default=8501)

    # ── Derived properties ────────────────────────────────────────────────────
    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def log_dir_path(self) -> Path:
        return Path(self.log_dir)

    @property
    def ai_configured(self) -> bool:
        return bool(self.openai_api_key)

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in allowed:
            raise ValueError(f"log_level must be one of {allowed}")
        return upper

    @field_validator("app_env")
    @classmethod
    def validate_env(cls, v: str) -> str:
        allowed = {"development", "staging", "production"}
        lower = v.lower()
        if lower not in allowed:
            raise ValueError(f"app_env must be one of {allowed}")
        return lower


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return the cached singleton settings instance."""
    return AppSettings()
