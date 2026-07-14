"""Production logging configuration using Loguru.

Separate rotating log files per concern:
  - app.log       — general application events
  - scraper.log   — all scraper activity
  - database.log  — SQL and DB lifecycle events
  - ai.log        — LLM calls and responses
  - error.log     — WARNING and above (all sources)
"""

from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

from app.core.constants import LOG_AI, LOG_APP, LOG_DB, LOG_ERROR, LOG_SCRAPER

_CONFIGURED = False

# ── Console format (developer-friendly) ──────────────────────────────────────
_CONSOLE_FORMAT = (
    "<green>{time:HH:mm:ss}</green> "
    "<level>{level: <8}</level> "
    "<cyan>{extra[source]: <10}</cyan> "
    "| {message}"
)

# ── File format (machine-parseable, includes full timestamp + location) ───────
_FILE_FORMAT = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} "
    "{level: <8} "
    "[{extra[source]}] "
    "{name}:{function}:{line} "
    "— {message}"
)


def _source_filter(source: str):
    """Return a Loguru filter function that accepts only records matching source."""

    def _filter(record: dict) -> bool:  # type: ignore[type-arg]
        return record["extra"].get("source") == source

    return _filter


def _error_filter(record: dict) -> bool:  # type: ignore[type-arg]
    """Accept WARNING and above from any source."""
    return record["level"].no >= logger.level("WARNING").no


def setup_logging(
    log_dir: str | Path = "logs",
    log_level: str = "DEBUG",
    rotation: str = "10 MB",
    retention: str = "30 days",
) -> None:
    """Configure Loguru sinks.  Call once at application startup."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    # Remove the default Loguru sink
    logger.remove()

    # ── Console sink ─────────────────────────────────────────────────────────
    logger.add(
        sys.stdout,
        format=_CONSOLE_FORMAT,
        level=log_level,
        colorize=True,
        backtrace=False,
        diagnose=False,
    )

    # ── Per-source rotating file sinks ────────────────────────────────────────
    _add_file_sink(log_path, LOG_APP, _source_filter(LOG_APP), rotation, retention)
    _add_file_sink(log_path, LOG_SCRAPER, _source_filter(LOG_SCRAPER), rotation, retention)
    _add_file_sink(log_path, LOG_DB, _source_filter(LOG_DB), rotation, retention)
    _add_file_sink(log_path, LOG_AI, _source_filter(LOG_AI), rotation, retention)

    # ── Error log collects WARNING+ from ALL sources ──────────────────────────
    logger.add(
        log_path / "error.log",
        format=_FILE_FORMAT,
        level="WARNING",
        filter=_error_filter,
        rotation=rotation,
        retention=retention,
        encoding="utf-8",
        backtrace=True,
        diagnose=True,
    )

    _CONFIGURED = True
    logger.bind(source=LOG_APP).info(
        "Logging initialised — level={level}, dir={dir}",
        level=log_level,
        dir=str(log_path.resolve()),
    )


def _add_file_sink(
    log_path: Path,
    source: str,
    filter_fn,  # type: ignore[type-arg]
    rotation: str,
    retention: str,
) -> None:
    logger.add(
        log_path / f"{source}.log",
        format=_FILE_FORMAT,
        level="DEBUG",
        filter=filter_fn,
        rotation=rotation,
        retention=retention,
        encoding="utf-8",
        backtrace=True,
        diagnose=False,
    )


def get_logger(source: str = LOG_APP):
    """Return a Loguru logger bound to the given source channel.

    Usage::

        log = get_logger("scraper")
        log.info("Fetching {url}", url=url)
    """
    return logger.bind(source=source)
