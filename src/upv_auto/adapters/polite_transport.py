"""A polite httpx transport for talking to UPV.

Every adapter that talks to UPV wraps its traffic in a `PoliteTransport`
sharing one `UpvLimiter` per process. The limiter caps how many requests are
in flight at once and, when UPV pushes back (HTTP 429/503, or two 403s in a
row), holds every following request until a shared deadline. That way one
user's retry loop cannot turn into a burst against UPV from many users at
once.

`httpx.Client` closes its transport when the client is closed, and the
adapters create short-lived clients constantly (one per login, one per
session check, one after a re-login). A `PoliteTransport` therefore survives
being closed: `close()` closes the inner transport, and the next request
creates a fresh one through the factory. Only the `UpvLimiter` is shared.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Mapping
from datetime import timezone
from email.utils import parsedate_to_datetime

import httpx

logger = logging.getLogger(__name__)

MAX_CONCURRENT_REQUESTS = 6
MAX_DELAY_SECONDS = 10.0
_BACKOFF_SECONDS = (1.5, 3.0, 6.0, 10.0)
_COMPLAINT_STATUSES = frozenset({429, 503})


def _retry_after_value(headers: Mapping[str, str] | None) -> str | None:
    if not headers:
        return None
    value = headers.get("Retry-After")
    if value is not None:
        return value
    for name, header_value in headers.items():
        if name.lower() == "retry-after":
            return header_value
    return None


def _parse_retry_after(value: str | None, *, wall_now: float) -> float | None:
    """Seconds from `Retry-After` (delta-seconds or HTTP-date), or None."""
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.timestamp() - wall_now


class UpvLimiter:
    """Shared, thread-safe brake and concurrency cap for all UPV traffic.

    At most `MAX_CONCURRENT_REQUESTS` requests are in flight at once. A 429
    or 503 (or the second consecutive 403) is a complaint: every following
    request waits until `not_before`, which is the response's `Retry-After`
    when present and the escalating 1.5s -> 3s -> 6s -> 10s backoff
    otherwise, never more than 10s. Any other response resets the escalation
    and the consecutive-403 count; a lone 403 only increments that count.

    `clock`, `sleep` and `wall_clock` are injectable for tests. The wall
    clock is separate from the monotonic `clock` because an HTTP-date
    `Retry-After` is expressed in wall time; only differences are ever used,
    so the two clocks just have to advance at the same rate.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        wall_clock: Callable[[], float] = time.time,
        max_concurrent_requests: int = MAX_CONCURRENT_REQUESTS,
    ) -> None:
        self._clock = clock
        self._sleep = sleep
        self._wall_clock = wall_clock
        self._semaphore = threading.BoundedSemaphore(max_concurrent_requests)
        self._lock = threading.Lock()
        self._not_before = 0.0
        self._backoff_index = 0
        self._consecutive_403 = 0

    def wait_until_allowed(self) -> None:
        """Sleep until the shared brake deadline, if one is in the future."""
        while True:
            with self._lock:
                remaining = self._not_before - self._clock()
            if remaining <= 0:
                return
            self._sleep(remaining)

    def acquire(self) -> None:
        self._semaphore.acquire()

    def release(self) -> None:
        self._semaphore.release()

    def record_response(
        self, status_code: int, headers: Mapping[str, str] | None = None
    ) -> None:
        """Update the brake from a response's status and headers.

        Only the status code is ever logged: no URL (booking URLs carry
        identifiers) and no user data.
        """
        delay: float | None = None
        lone_403 = False
        with self._lock:
            if status_code == 403:
                self._consecutive_403 += 1
                if self._consecutive_403 < 2:
                    lone_403 = True
                else:
                    delay = self._apply_brake_locked(headers)
            elif status_code in _COMPLAINT_STATUSES:
                # A non-403 complaint breaks any run of consecutive 403s.
                self._consecutive_403 = 0
                delay = self._apply_brake_locked(headers)
            else:
                self._consecutive_403 = 0
                self._backoff_index = 0
        if lone_403:
            logger.info("UPV answered HTTP 403 (first consecutive); not slowing down yet")
        elif delay is not None:
            logger.warning(
                "UPV answered HTTP %d: slowing every request down for %.1fs",
                status_code,
                delay,
            )

    def _apply_brake_locked(self, headers: Mapping[str, str] | None) -> float:
        """Set `not_before` from a complaint; caller must hold the lock.

        A `Retry-After` is honoured as given (clamped to the maximum) and
        does not advance the escalating ladder; without one, the ladder
        provides the next step.
        """
        delay = _parse_retry_after(_retry_after_value(headers), wall_now=self._wall_clock())
        if delay is None:
            delay = _BACKOFF_SECONDS[min(self._backoff_index, len(_BACKOFF_SECONDS) - 1)]
            self._backoff_index += 1
        delay = max(0.0, min(delay, MAX_DELAY_SECONDS))
        deadline = self._clock() + delay
        if deadline > self._not_before:
            self._not_before = deadline
        return delay


class PoliteTransport(httpx.BaseTransport):
    """An `httpx.BaseTransport` that routes every request through an `UpvLimiter`.

    The inner transport is created lazily through `transport_factory`
    (default `httpx.HTTPTransport`). `close()` closes and forgets it, so the
    next request builds a new one: one `PoliteTransport` can be handed to
    many short-lived `httpx.Client`s (each of which closes its transport)
    and keeps working for the next client.
    """

    def __init__(
        self,
        limiter: UpvLimiter,
        transport_factory: Callable[[], httpx.BaseTransport] | None = None,
    ) -> None:
        self._limiter = limiter
        self._transport_factory = transport_factory or httpx.HTTPTransport
        self._inner: httpx.BaseTransport | None = None
        self._inner_lock = threading.Lock()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self._limiter.wait_until_allowed()
        self._limiter.acquire()
        try:
            response = self._inner_transport().handle_request(request)
        finally:
            self._limiter.release()
        self._limiter.record_response(response.status_code, response.headers)
        return response

    def _inner_transport(self) -> httpx.BaseTransport:
        with self._inner_lock:
            if self._inner is None:
                self._inner = self._transport_factory()
            return self._inner

    def close(self) -> None:
        with self._inner_lock:
            inner = self._inner
            self._inner = None
        if inner is not None:
            inner.close()
