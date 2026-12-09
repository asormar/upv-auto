"""Tests for the shared UPV limiter and the polite httpx transport.

The inner transport is always an `httpx.MockTransport`; timing is driven by
a fake clock whose `sleep` advances virtual time instantly, so the backoff
ladder is asserted exactly instead of being waited out.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from email.utils import format_datetime

import httpx
import pytest

from upv_auto.adapters.polite_transport import PoliteTransport, UpvLimiter

# A fixed wall-clock epoch the fake monotonic clock is anchored to, so an
# HTTP-date `Retry-After` can be expressed relative to the fake time.
WALL_EPOCH = datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp()


class FakeClock:
    """Monotonic clock + sleep + wall clock, all advancing together."""

    def __init__(self, start: float = 0.0) -> None:
        self._now = start
        self._lock = threading.Lock()
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        with self._lock:
            return self._now

    def wall_time(self) -> float:
        return WALL_EPOCH + self.monotonic()

    def sleep(self, seconds: float) -> None:
        with self._lock:
            self.sleeps.append(seconds)
            self._now += seconds


class SequenceHandler:
    """Replies with the scripted (status, headers) pairs, in order."""

    def __init__(self, specs: list[tuple[int, dict[str, str]]]) -> None:
        self._specs = specs
        self._lock = threading.Lock()
        self._index = 0
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        with self._lock:
            self.requests.append(request)
            status, headers = self._specs[min(self._index, len(self._specs) - 1)]
            self._index += 1
        return httpx.Response(status, headers=headers)


def fake_limiter(clock: FakeClock) -> UpvLimiter:
    return UpvLimiter(clock=clock.monotonic, sleep=clock.sleep, wall_clock=clock.wall_time)


def polite_client(
    limiter: UpvLimiter,
    handler: SequenceHandler,
    *,
    created: list[httpx.BaseTransport] | None = None,
) -> tuple[httpx.Client, PoliteTransport]:
    def factory() -> httpx.BaseTransport:
        transport = httpx.MockTransport(handler)
        if created is not None:
            created.append(transport)
        return transport

    transport = PoliteTransport(limiter, transport_factory=factory)
    client = httpx.Client(transport=transport, base_url="https://intranet.example.test")
    return client, transport


class ConcurrencyTracker:
    """Counts simultaneous requests; holds the first wave until it fills."""

    def __init__(self, full_at: int = 6) -> None:
        self._lock = threading.Lock()
        self._active = 0
        self._full_at = full_at
        self._full = threading.Event()
        self.max_active = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        with self._lock:
            self._active += 1
            self.max_active = max(self.max_active, self._active)
            if self._active >= self._full_at:
                self._full.set()
        try:
            # The first wave can only proceed once the cap is reached; the
            # timeout just keeps a regression from hanging the suite.
            self._full.wait(timeout=5)
            time.sleep(0.02)
            return httpx.Response(200)
        finally:
            with self._lock:
                self._active -= 1


def test_at_most_six_requests_in_flight_across_threads() -> None:
    limiter = UpvLimiter()
    tracker = ConcurrencyTracker(full_at=6)
    workers = 12
    barrier = threading.Barrier(workers)
    statuses: list[int] = []
    errors: list[str] = []

    def worker() -> None:
        try:
            barrier.wait(timeout=5)
            transport = PoliteTransport(
                limiter,
                transport_factory=lambda: httpx.MockTransport(tracker),
            )
            with httpx.Client(
                transport=transport, base_url="https://intranet.example.test"
            ) as client:
                statuses.append(client.get("/").status_code)
        except Exception as exc:  # noqa: BLE001 - collected and asserted below
            errors.append(repr(exc))

    threads = [threading.Thread(target=worker) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert errors == []
    assert statuses == [200] * workers
    assert tracker.max_active == 6


def test_429_with_retry_after_three_waits_three_seconds(
    caplog: pytest.LogCaptureFixture,
) -> None:
    clock = FakeClock()
    handler = SequenceHandler([(429, {"Retry-After": "3"}), (200, {})])
    client, _transport = polite_client(fake_limiter(clock), handler)

    with caplog.at_level(logging.WARNING), client:
        assert client.get("/book?code=SECRET-ID").status_code == 429
        assert clock.sleeps == []
        assert client.get("/").status_code == 200

    assert clock.sleeps == [3.0]
    warnings = [
        record.getMessage()
        for record in caplog.records
        if record.levelno == logging.WARNING
    ]
    assert warnings == ["UPV answered HTTP 429: slowing every request down for 3.0s"]
    # The warning carries no URL and nothing about the user.
    assert "SECRET-ID" not in caplog.text
    assert "intranet.example.test" not in caplog.text


def test_retry_after_thirty_is_capped_at_ten_seconds() -> None:
    clock = FakeClock()
    handler = SequenceHandler([(429, {"Retry-After": "30"}), (200, {})])
    client, _transport = polite_client(fake_limiter(clock), handler)

    with client:
        assert client.get("/").status_code == 429
        assert client.get("/").status_code == 200

    assert clock.sleeps == [10.0]


def test_retry_after_as_http_date_waits_until_that_date() -> None:
    clock = FakeClock()
    target = datetime.fromtimestamp(WALL_EPOCH + 4, tz=timezone.utc)
    handler = SequenceHandler(
        [(503, {"Retry-After": format_datetime(target, usegmt=True)}), (200, {})]
    )
    client, _transport = polite_client(fake_limiter(clock), handler)

    with client:
        assert client.get("/").status_code == 503
        assert client.get("/").status_code == 200

    assert clock.sleeps == [4.0]


def test_headerless_503_escalates_and_a_200_resets_the_ladder() -> None:
    clock = FakeClock()
    handler = SequenceHandler(
        [(503, {}), (503, {}), (503, {}), (503, {}), (503, {}), (200, {}), (503, {}), (200, {})]
    )
    client, _transport = polite_client(fake_limiter(clock), handler)

    with client:
        for _ in range(5):
            assert client.get("/").status_code == 503
        assert client.get("/").status_code == 200
        assert client.get("/").status_code == 503
        assert client.get("/").status_code == 200

    # 1.5 -> 3 -> 6 -> 10 -> 10 (capped), the 200 resets the ladder, and the
    # next complaint starts again at 1.5.
    assert clock.sleeps == [1.5, 3.0, 6.0, 10.0, 10.0, 1.5]


def test_a_lone_403_does_not_slow_down_but_two_in_a_row_do(
    caplog: pytest.LogCaptureFixture,
) -> None:
    clock = FakeClock()
    handler = SequenceHandler([(403, {}), (403, {}), (200, {})])
    client, _transport = polite_client(fake_limiter(clock), handler)

    with caplog.at_level(logging.WARNING), client:
        assert client.get("/").status_code == 403
        assert clock.sleeps == []  # a lone 403 does not brake
        assert client.get("/").status_code == 403
        assert clock.sleeps == []  # the brake applies to the *next* request
        assert client.get("/").status_code == 200

    assert clock.sleeps == [1.5]
    warnings = [
        record.getMessage()
        for record in caplog.records
        if record.levelno == logging.WARNING
    ]
    assert warnings == ["UPV answered HTTP 403: slowing every request down for 1.5s"]


def test_a_200_between_403s_resets_the_consecutive_count() -> None:
    clock = FakeClock()
    handler = SequenceHandler([(403, {}), (200, {}), (403, {}), (200, {})])
    client, _transport = polite_client(fake_limiter(clock), handler)

    with client:
        assert client.get("/").status_code == 403
        assert client.get("/").status_code == 200
        assert client.get("/").status_code == 403
        assert client.get("/").status_code == 200

    assert clock.sleeps == []


def test_a_different_client_sharing_the_limiter_notices_the_brake() -> None:
    clock = FakeClock()
    limiter = fake_limiter(clock)
    handler = SequenceHandler([(429, {"Retry-After": "3"}), (200, {})])

    client_a, _transport_a = polite_client(limiter, handler)
    client_b, _transport_b = polite_client(limiter, handler)

    with client_a:
        assert client_a.get("/").status_code == 429
    with client_b:
        assert client_b.get("/").status_code == 200

    assert clock.sleeps == [3.0]


def test_a_transport_closed_by_a_client_serves_the_next_client() -> None:
    clock = FakeClock()
    handler = SequenceHandler([(200, {})])
    created: list[httpx.BaseTransport] = []

    def factory() -> httpx.BaseTransport:
        transport = httpx.MockTransport(handler)
        created.append(transport)
        return transport

    transport = PoliteTransport(fake_limiter(clock), transport_factory=factory)

    # `httpx.Client` closes its transport on exit; the same PoliteTransport
    # handed to the next client must build a fresh inner transport.
    with httpx.Client(transport=transport) as client:
        assert client.get("https://intranet.example.test/").status_code == 200
    assert len(created) == 1

    with httpx.Client(transport=transport) as client:
        assert client.get("https://intranet.example.test/").status_code == 200
    assert len(created) == 2
