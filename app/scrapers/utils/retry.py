"""Retry decorator with exponential backoff and jitter.

Usage::

    from app.scrapers.utils.retry import retry

    @retry(max_attempts=3, backoff_factor=2.0, exceptions=(requests.Timeout,))
    def fetch_page(url: str) -> str:
        ...
"""

from __future__ import annotations

import functools
import random
import time
from typing import Callable, Type, TypeVar

from app.logging import get_logger

log = get_logger("scraper")

F = TypeVar("F", bound=Callable)


def retry(
    max_attempts: int = 3,
    backoff_factor: float = 2.0,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    jitter: bool = True,
    exceptions: tuple[Type[Exception], ...] = (Exception,),
) -> Callable[[F], F]:
    """Decorator: retry `func` up to `max_attempts` times on matching exceptions.

    Delay between attempts follows exponential backoff:
        delay = min(initial_delay * backoff_factor^(attempt - 1), max_delay)

    When jitter=True, a random fraction (0–50%) is added to the delay to
    prevent thundering-herd when many workers retry simultaneously.
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_exc: Exception | None = None

            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:
                    last_exc = exc

                    if attempt == max_attempts:
                        log.warning(
                            "retry exhausted after {n} attempts on {fn}: {exc}",
                            n=max_attempts,
                            fn=func.__qualname__,
                            exc=exc,
                        )
                        raise

                    delay = min(
                        initial_delay * (backoff_factor ** (attempt - 1)),
                        max_delay,
                    )
                    if jitter:
                        delay += random.uniform(0, delay * 0.5)

                    log.debug(
                        "retry {attempt}/{max} for {fn} in {delay:.2f}s — {exc}",
                        attempt=attempt,
                        max=max_attempts,
                        fn=func.__qualname__,
                        delay=delay,
                        exc=exc,
                    )
                    time.sleep(delay)

            # unreachable — raises inside the loop, but keeps type checkers happy
            raise last_exc  # type: ignore[misc]

        return wrapper  # type: ignore[return-value]

    return decorator


def retry_on_status(
    status_codes: tuple[int, ...] = (429, 500, 502, 503, 504),
    max_attempts: int = 3,
    backoff_factor: float = 2.0,
) -> Callable[[F], F]:
    """Retry when the wrapped function raises an HTTPStatusError with a retryable code.

    Requires the exception to have a `.response.status_code` attribute
    (compatible with requests and httpx).
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_exc: Exception | None = None

            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as exc:
                    status = getattr(
                        getattr(exc, "response", None), "status_code", None
                    )
                    if status not in status_codes:
                        raise

                    last_exc = exc
                    if attempt == max_attempts:
                        raise

                    delay = backoff_factor ** (attempt - 1)
                    # Respect Retry-After header when available
                    retry_after = getattr(
                        getattr(exc, "response", None), "headers", {}
                    ).get("Retry-After")
                    if retry_after:
                        try:
                            delay = float(retry_after)
                        except ValueError:
                            pass

                    log.debug(
                        "HTTP {status} — retry {attempt}/{max} in {delay:.1f}s",
                        status=status,
                        attempt=attempt,
                        max=max_attempts,
                        delay=delay,
                    )
                    time.sleep(delay)

            raise last_exc  # type: ignore[misc]

        return wrapper  # type: ignore[return-value]

    return decorator
