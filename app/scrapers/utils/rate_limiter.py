"""Token-bucket rate limiter for polite scraping.

Usage::

    limiter = RateLimiter(requests_per_second=0.5)  # 1 request per 2 seconds

    with limiter:
        page = client.get(url)

Or as a standalone call::

    limiter.wait()
    page = client.get(url)
"""

from __future__ import annotations

import threading
import time

from app.logging import get_logger

log = get_logger("scraper")


class RateLimiter:
    """Thread-safe token-bucket rate limiter.

    Ensures no more than `requests_per_second` calls are made per second.
    Supports an optional `burst_size` to allow short-lived bursts.
    """

    def __init__(
        self,
        requests_per_second: float = 1.0,
        burst_size: int = 1,
    ) -> None:
        if requests_per_second <= 0:
            raise ValueError("requests_per_second must be positive")
        self._rps = requests_per_second
        self._burst = max(1, burst_size)
        self._tokens: float = float(self._burst)
        self._last_refill: float = time.monotonic()
        self._lock = threading.Lock()

    def _refill(self) -> None:
        """Add tokens based on elapsed time since last call (called under lock)."""
        now = time.monotonic()
        elapsed = now - self._last_refill
        new_tokens = elapsed * self._rps
        self._tokens = min(self._burst, self._tokens + new_tokens)
        self._last_refill = now

    def wait(self) -> None:
        """Block until one token is available, then consume it."""
        with self._lock:
            self._refill()
            if self._tokens >= 1.0:
                self._tokens -= 1.0
                return
            # Calculate how long to sleep to get the next token
            deficit = 1.0 - self._tokens
            sleep_for = deficit / self._rps

        log.debug("rate limiter: sleeping {s:.2f}s", s=sleep_for)
        time.sleep(sleep_for)

        with self._lock:
            self._refill()
            self._tokens -= 1.0

    def __enter__(self) -> RateLimiter:
        self.wait()
        return self

    def __exit__(self, *_) -> None:
        pass


class NoOpRateLimiter(RateLimiter):
    """Disables rate limiting — useful in tests and dry-run mode."""

    def __init__(self) -> None:
        pass

    def wait(self) -> None:
        pass
