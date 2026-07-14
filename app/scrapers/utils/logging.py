"""Structured scraper logging helpers.

Provides a context manager that adds chain/stage/url to every log line
within its scope, without requiring callers to pass these as arguments.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from app.logging import get_logger

_log = get_logger("scraper")


@contextmanager
def scrape_context(
    chain: str,
    stage: str = "",
    url: str = "",
) -> Generator[None, None, None]:
    """Context manager that prefixes log output with chain/stage/url."""
    prefix = f"[{chain}]"
    if stage:
        prefix += f"[{stage}]"
    if url:
        prefix += f" {url[:60]}"
    _log.debug("{prefix} — enter", prefix=prefix)
    try:
        yield
    except Exception as exc:
        _log.error("{prefix} — unhandled: {exc}", prefix=prefix, exc=exc)
        raise
    finally:
        _log.debug("{prefix} — exit", prefix=prefix)


def log_fetch(chain: str, url: str, status: int, cached: bool = False) -> None:
    suffix = " (cache)" if cached else ""
    _log.info(
        "[{chain}] fetch {status}{suffix} {url}",
        chain=chain,
        status=status,
        suffix=suffix,
        url=url,
    )


def log_parse(chain: str, url: str, count: int) -> None:
    _log.info(
        "[{chain}] parsed {count} products from {url}",
        chain=chain,
        count=count,
        url=url[:80],
    )


def log_normalize_skip(chain: str, name: str, reason: str) -> None:
    _log.warning(
        "[{chain}] skip normalize: {reason} — {name}",
        chain=chain,
        reason=reason,
        name=name[:60],
    )


def log_match(chain: str, name: str, method: str, confidence: float) -> None:
    _log.debug(
        "[{chain}] match {method}({conf:.2f}) — {name}",
        chain=chain,
        method=method,
        conf=confidence,
        name=name[:60],
    )


def log_write(chain: str, written: int, total: int) -> None:
    _log.info(
        "[{chain}] wrote {written}/{total} prices to DB",
        chain=chain,
        written=written,
        total=total,
    )


def log_job_start(chain: str, job_id: int | None, dry_run: bool) -> None:
    mode = "DRY-RUN" if dry_run else "LIVE"
    _log.info(
        "[{chain}] scrape job {job_id} started ({mode})",
        chain=chain,
        job_id=job_id or "?",
        mode=mode,
    )


def log_job_end(chain: str, job_id: int | None, status: str, duration: float | None) -> None:
    _log.info(
        "[{chain}] scrape job {job_id} {status} in {dur:.1f}s",
        chain=chain,
        job_id=job_id or "?",
        status=status,
        dur=duration or 0.0,
    )
