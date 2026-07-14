"""Unit tests for the rate limiter."""

import time

import pytest

from app.scrapers.utils.rate_limiter import NoOpRateLimiter, RateLimiter


class TestNoOpRateLimiter:
    def test_wait_returns_immediately(self):
        limiter = NoOpRateLimiter()
        start = time.monotonic()
        limiter.wait()
        elapsed = time.monotonic() - start
        assert elapsed < 0.05  # should be nearly instant

    def test_context_manager(self):
        limiter = NoOpRateLimiter()
        with limiter:
            pass  # should not raise


class TestRateLimiter:
    def test_first_call_does_not_block(self):
        limiter = RateLimiter(requests_per_second=10.0, burst_size=1)
        start = time.monotonic()
        limiter.wait()
        elapsed = time.monotonic() - start
        assert elapsed < 0.05

    def test_context_manager(self):
        limiter = RateLimiter(requests_per_second=100.0, burst_size=5)
        with limiter:
            pass

    def test_burst_allows_multiple_immediate_calls(self):
        limiter = RateLimiter(requests_per_second=1.0, burst_size=3)
        start = time.monotonic()
        for _ in range(3):
            limiter.wait()
        elapsed = time.monotonic() - start
        # Three calls should all be served from the burst bucket quickly
        assert elapsed < 0.5
