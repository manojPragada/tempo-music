"""Provider adapter contract (§6.1): token-bucket rate limiting, retry with
exponential backoff, a circuit breaker, usage accounting, and an 8 s timeout.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import TypeVar

from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.db.engine import session_scope
from app.db.models import ProviderUsage

T = TypeVar("T")

DEFAULT_TIMEOUT_S = 8.0
_MAX_TRIES = 3
_BACKOFF_BASE_S = 0.5
_BACKOFF_CAP_S = 4.0
_BREAKER_THRESHOLD = 5
_BREAKER_RESET_S = 60.0


class ProviderError(Exception):
    """A provider call failed after retries, or the circuit is open."""

    def __init__(self, message: str, *, degraded: bool = True) -> None:
        super().__init__(message)
        self.degraded = degraded


class RetryableError(Exception):
    """Wrap errors that should be retried (429, 5xx, network)."""


class TokenBucket:
    """Simple async token bucket: ``rps`` tokens/second with ±20% jitter."""

    def __init__(self, rps: float) -> None:
        self._interval = 1.0 / rps if rps > 0 else 0.0
        self._lock = asyncio.Lock()
        self._next_at = 0.0

    async def acquire(self) -> None:
        if self._interval <= 0:
            return
        async with self._lock:
            now = time.monotonic()
            wait = self._next_at - now
            if wait > 0:
                await asyncio.sleep(wait)
                now = time.monotonic()
            jitter = self._interval * random.uniform(-0.2, 0.2)
            self._next_at = now + self._interval + jitter


class CircuitBreaker:
    """Opens after N consecutive failures; half-opens after a cooldown."""

    def __init__(
        self, threshold: int = _BREAKER_THRESHOLD, reset_s: float = _BREAKER_RESET_S
    ) -> None:
        self._threshold = threshold
        self._reset_s = reset_s
        self._failures = 0
        self._opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        if time.monotonic() - self._opened_at >= self._reset_s:
            # Half-open: allow a trial call.
            self._opened_at = None
            self._failures = 0
            return False
        return True

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self._threshold:
            self._opened_at = time.monotonic()


def _today() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


def record_usage(provider: str, *, calls: int = 0, errors: int = 0, units: int = 0) -> None:
    """Upsert today's usage counters for a provider."""
    with session_scope() as db:
        stmt = sqlite_insert(ProviderUsage).values(
            provider=provider, day=_today(), calls=calls, errors=errors, units=units
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["provider", "day"],
            set_={
                "calls": ProviderUsage.calls + calls,
                "errors": ProviderUsage.errors + errors,
                "units": ProviderUsage.units + units,
            },
        )
        db.execute(stmt)


class Provider:
    """Base adapter. Subclasses set ``name`` and use :meth:`call`."""

    name: str = "provider"

    def __init__(self, rps: float, *, timeout_s: float = DEFAULT_TIMEOUT_S) -> None:
        self._bucket = TokenBucket(rps)
        self._breaker = CircuitBreaker()
        self._timeout_s = timeout_s

    @property
    def degraded(self) -> bool:
        return self._breaker.is_open

    async def call(
        self, fn: Callable[[], Awaitable[T]], *, units: int = 1, label: str = ""
    ) -> T:
        """Run ``fn`` with rate limiting, retry, breaker and usage accounting.

        ``fn`` must raise :class:`RetryableError` for transient failures.
        """
        if self._breaker.is_open:
            raise ProviderError(f"{self.name} circuit open ({label})")

        last_exc: Exception | None = None
        for attempt in range(_MAX_TRIES):
            await self._bucket.acquire()
            try:
                result = await asyncio.wait_for(fn(), timeout=self._timeout_s)
            except RetryableError as exc:
                last_exc = exc
                self._backoff_or_break(attempt)
                if attempt + 1 < _MAX_TRIES:
                    await asyncio.sleep(_backoff_delay(attempt))
                    continue
            except TimeoutError as exc:
                last_exc = exc
                self._backoff_or_break(attempt)
                if attempt + 1 < _MAX_TRIES:
                    await asyncio.sleep(_backoff_delay(attempt))
                    continue
            except Exception as exc:  # non-retryable (e.g. 4xx)
                record_usage(self.name, calls=1, errors=1, units=units)
                self._breaker.record_failure()
                raise ProviderError(f"{self.name} failed ({label}): {exc}") from exc
            else:
                record_usage(self.name, calls=1, units=units)
                self._breaker.record_success()
                return result

        record_usage(self.name, calls=1, errors=1, units=units)
        raise ProviderError(f"{self.name} failed after retries ({label}): {last_exc}")

    def _backoff_or_break(self, attempt: int) -> None:
        if attempt + 1 >= _MAX_TRIES:
            self._breaker.record_failure()


def _backoff_delay(attempt: int) -> float:
    delay = min(_BACKOFF_BASE_S * (2**attempt), _BACKOFF_CAP_S)
    return delay + random.uniform(0, delay * 0.2)
