"""Tests for `refresh --request-id` (schedule-refresh spec) and the
`app.refresh_user` use case it calls.

The CLI test is the threat-matrix RED test task 4.1 asks for: a non-UUID
`--request-id` must be rejected before it reaches Supabase, GitHub, or the
UPV login flow (threat matrix: workflow-input injection — `request_id` is a
GitHub Actions `workflow_dispatch` input, so the CLI must never trust it).
"""

from __future__ import annotations

import logging
from contextlib import nullcontext
from datetime import datetime
from zoneinfo import ZoneInfo

from fakes import FakeActivityTableClient, FakeAuthenticator, FakeClock, FakeNotifier, FakeVerifier, error, expired, table

from upv_auto.__main__ import _sync_settings, main
from upv_auto.adapters.httpx_session import LoginLandingVerifier
from upv_auto.app.refresh_user import refresh_user
from upv_auto.config import AppConfig, UpvConfig, WindowConfig
from upv_auto.domain.errors import CredentialsUnavailable
from upv_auto.domain.models import Activity, Credentials, RefreshJob, Session

TZ = ZoneInfo("Europe/Madrid")
REQUEST_ID = "5c1f6f0a-2b3c-4d5e-8f9a-1234567890ab"


def base_config() -> AppConfig:
    return AppConfig(
        timezone="Europe/Madrid",
        upv=UpvConfig(entry_url="https://example.test/entry", session_check_url="https://example.test/entry"),
        window=WindowConfig(
            weekday="saturday", opens_at="10:00:00", closes_at="10:03:00", retry_interval_seconds=0.01
        ),
        activity=Activity(campus="V", tipoact="6894", codacti="21948", name="MUSCULACION"),
        bookings=[],
        credentials=Credentials(username="placeholder", password="placeholder"),
        email=None,
    )


class FakeUserDirectory:
    """In-memory `UserDirectory`: only the methods `refresh_user` calls are wired."""

    def __init__(self, job: RefreshJob | None) -> None:
        self._job = job
        self.saved: list[tuple[str, dict]] = []
        self.finished: list[tuple[str, bool, str | None]] = []
        self.marked_rejected: list[tuple[str, str]] = []
        self.mark_error: Exception | None = None

    def roster(self):  # pragma: no cover - not exercised here
        raise NotImplementedError

    def current_bookings(self, user_id):  # pragma: no cover - not exercised here
        raise NotImplementedError

    def record_result(self, user_id, run_id, status, summary):  # pragma: no cover
        raise NotImplementedError

    def claim_request(self, request_id: str) -> RefreshJob | None:
        return self._job

    def save_schedule(self, user_id: str, groups) -> None:
        self.saved.append((user_id, groups))

    def finish_request(self, request_id: str, ok: bool, error_code: str | None) -> None:
        self.finished.append((request_id, ok, error_code))

    def mark_credentials_rejected(self, user_id: str, sealed: str) -> bool:
        self.marked_rejected.append((user_id, sealed))
        if self.mark_error is not None:
            raise self.mark_error
        return True


class FailingOpener:
    def open(self, sealed: str, key_id: str) -> Credentials:
        raise CredentialsUnavailable("unknown key")


class WorkingOpener:
    def open(self, sealed: str, key_id: str) -> Credentials:
        return Credentials(username=f"user-{sealed}", password="pw")


def make_job() -> RefreshJob:
    return RefreshJob(request_id=REQUEST_ID, user_id="u-1", sealed_credentials="sealed", key_id="k1")


# -- CLI: threat-matrix RED test (task 4.1) -------------------------------


def test_cli_rejects_a_non_uuid_request_id(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no config.yaml here: proves we never get that far
    exit_code = main(["refresh", "--request-id", "'; DROP TABLE refresh_requests; --"])
    assert exit_code == 1


def test_cli_rejects_an_empty_request_id():
    assert main(["refresh", "--request-id", ""]) == 1


# -- app.refresh_user: state transitions -----------------------------------


def test_claim_miss_returns_error_without_touching_credentials():
    directory = FakeUserDirectory(job=None)

    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(),
        FakeVerifier(valid=True),
        FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        FakeActivityTableClient(fetch_results=[]),
    )

    assert result == 1
    assert directory.finished == []  # nothing to finish: the request was never claimed
    assert directory.saved == []


def test_credentials_unavailable_finishes_the_request_as_failed():
    directory = FakeUserDirectory(job=make_job())

    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        FailingOpener(),
        FakeAuthenticator(),
        FakeVerifier(valid=True),
        FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        FakeActivityTableClient(fetch_results=[]),
    )

    assert result == 1
    assert directory.finished == [(REQUEST_ID, False, "credentials_unavailable")]
    assert directory.saved == []


def test_fetch_failure_finishes_the_request_as_failed_after_retries():
    directory = FakeUserDirectory(job=make_job())
    clock = FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ))
    notifier = FakeNotifier()
    table_client = FakeActivityTableClient(
        fetch_results=[error("HTTP 404"), error("HTTP 404"), error("HTTP 404")]
    )

    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(),
        FakeVerifier(valid=True),
        notifier,
        clock,
        table_client,
    )

    assert result == 1
    assert directory.finished == [(REQUEST_ID, False, "fetch_failed")]
    assert directory.saved == []
    assert table_client.calls == [("fetch",), ("fetch",), ("fetch",)]
    # Waits go through the injected clock (5s, then 15s), never real time.
    assert clock.sleep_calls == [5.0, 15.0]
    # The user is only notified once, after the last attempt fails.
    assert len(notifier.messages) == 1
    assert "Failed to fetch activity table: HTTP 404" in notifier.messages[0]


def test_a_transient_404_then_200_refreshes_the_schedule():
    directory = FakeUserDirectory(job=make_job())
    clock = FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ))
    notifier = FakeNotifier()
    table_client = FakeActivityTableClient(
        fetch_results=[error("HTTP 404"), table(MUS074="BOOKABLE")]
    )

    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(),
        FakeVerifier(valid=True),
        notifier,
        clock,
        table_client,
    )

    assert result == 0
    assert directory.finished == [(REQUEST_ID, True, None)]
    [(user_id, groups)] = directory.saved
    assert user_id == "u-1"
    assert "MUS074" in groups
    assert table_client.calls == [("fetch",), ("fetch",)]
    assert clock.sleep_calls == [5.0]  # virtual wait only: no real sleeping in tests
    assert notifier.messages == []  # an intermediate failure notifies nobody


def test_successful_refresh_saves_the_schedule_and_finishes_ok():
    directory = FakeUserDirectory(job=make_job())
    opened: list[Credentials] = []

    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(),
        FakeVerifier(valid=True),
        FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        FakeActivityTableClient(fetch_results=[table(MUS074="BOOKABLE")]),
        on_credentials_opened=opened.append,
    )

    assert result == 0
    assert directory.finished == [(REQUEST_ID, True, None)]
    [(user_id, groups)] = directory.saved
    assert user_id == "u-1"
    assert "MUS074" in groups
    assert len(opened) == 1  # credentials were reported for log-hygiene registration


def test_login_failure_finishes_the_request_as_failed():
    directory = FakeUserDirectory(job=make_job())
    from upv_auto.domain.errors import AuthenticationFailed

    notifier = FakeNotifier()
    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(error=AuthenticationFailed("bad credentials")),
        FakeVerifier(valid=True),
        notifier,
        FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        FakeActivityTableClient(fetch_results=[]),
    )

    # The UPV rejected the user's own password: that is the user's to fix, not
    # a system failure, so the run exits 0 (never red in `refresh.yml`) — but
    # the request still finishes as failed with its own code, and the user is
    # still notified exactly as before.
    assert result == 0
    assert directory.finished == [(REQUEST_ID, False, "credentials_rejected")]
    assert directory.marked_rejected == [("u-1", "sealed")]  # so the refused password is not sent again
    assert directory.saved == []
    assert any("Login failed: bad credentials" in m for m in notifier.messages)


def test_blocked_login_still_returns_error():
    # Only a rejected password exits 0: a captcha/2FA block is not the user's
    # wrong password, so it stays a (system) failure.
    directory = FakeUserDirectory(job=make_job())
    from upv_auto.domain.errors import AuthenticationBlocked

    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(error=AuthenticationBlocked("captcha")),
        FakeVerifier(valid=True),
        FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        FakeActivityTableClient(fetch_results=[]),
    )

    assert result == 1
    assert directory.finished == [(REQUEST_ID, False, "credentials_rejected")]
    assert directory.marked_rejected == []  # a captcha block is not a rejected password: no mark
    assert directory.saved == []


def test_a_failure_to_mark_rejected_credentials_returns_error(caplog):
    directory = FakeUserDirectory(job=make_job())
    directory.mark_error = RuntimeError("PostgREST 500")
    from upv_auto.domain.errors import AuthenticationFailed

    with caplog.at_level(logging.ERROR, logger="upv_auto.app.refresh_user"):
        result = refresh_user(
            REQUEST_ID,
            base_config(),
            directory,
            WorkingOpener(),
            FakeAuthenticator(error=AuthenticationFailed("bad credentials")),
            FakeVerifier(valid=True),
            FakeNotifier(),
            FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
            FakeActivityTableClient(fetch_results=[]),
        )

    # The protection was not put in place, so the refresh reports failure —
    # but the request is still closed with its own code for the web.
    assert result == 1
    assert directory.finished == [(REQUEST_ID, False, "credentials_rejected")]
    assert directory.marked_rejected == [("u-1", "sealed")]  # attempted, with the job's exact sealed value
    assert "Could not mark the credentials as rejected: RuntimeError" in caplog.text
    assert "u-1" not in caplog.text


class NoCredentialsDirectory(FakeUserDirectory):
    """A user who signed up but never saved UPV credentials: the adapter
    raises instead of returning a job (`SupabaseRestUserDirectory`)."""

    def claim_request(self, request_id: str) -> RefreshJob:
        raise CredentialsUnavailable("no stored credentials")


def test_missing_stored_credentials_finishes_the_request():
    # Otherwise the row stays `pending` for the full 15-minute expiry and the
    # web shows a refresh that never ends.
    directory = NoCredentialsDirectory(job=None)

    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(),
        FakeVerifier(valid=True),
        FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        FakeActivityTableClient(fetch_results=[]),
    )

    assert result == 1
    assert directory.finished == [(REQUEST_ID, False, "credentials_unavailable")]


class SaveFailsDirectory(FakeUserDirectory):
    def save_schedule(self, user_id: str, groups) -> None:
        raise RuntimeError("PostgREST 500")


def test_a_failed_save_finishes_the_request_as_failed_instead_of_raising():
    directory = SaveFailsDirectory(job=make_job())

    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(),
        FakeVerifier(valid=True),
        FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        FakeActivityTableClient(fetch_results=[table(MUS074="BOOKABLE")]),
    )

    assert result == 1
    assert directory.finished == [(REQUEST_ID, False, "error")]


class SaveAndFinishFailDirectory(SaveFailsDirectory):
    def finish_request(self, request_id: str, ok: bool, error_code: str | None) -> None:
        raise RuntimeError("PostgREST down")


def test_a_failing_finish_request_is_logged_and_never_raised():
    directory = SaveAndFinishFailDirectory(job=make_job())

    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(),
        FakeVerifier(valid=True),
        FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        FakeActivityTableClient(fetch_results=[table(MUS074="BOOKABLE")]),
    )

    assert result == 1
    assert directory.finished == []


class ClaimFailsDirectory(FakeUserDirectory):
    def claim_request(self, request_id: str) -> RefreshJob | None:
        raise RuntimeError("PostgREST 500")


def test_a_failing_claim_finishes_the_request_as_failed_instead_of_raising():
    directory = ClaimFailsDirectory(job=None)

    result = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(),
        FakeVerifier(valid=True),
        FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        FakeActivityTableClient(fetch_results=[]),
    )

    assert result == 1
    assert directory.finished == [(REQUEST_ID, False, "error")]


def test_a_failing_settings_sync_only_logs_a_warning(caplog):
    class SettingsFail:
        def upsert_settings(self, settings: dict) -> None:
            raise RuntimeError("PostgREST 500")

    with caplog.at_level("WARNING"):
        _sync_settings(SettingsFail(), base_config())  # must not raise

    assert "Could not sync app_settings" in caplog.text


# -- app.refresh_user: phase timings ---------------------------------------


class FakePerfCounter:
    """Monotonic fake: time only moves when a collaborator advances it."""

    def __init__(self) -> None:
        self.value = 0.0

    def __call__(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += seconds


class TimedWorkingOpener(WorkingOpener):
    def __init__(self, perf_counter: FakePerfCounter) -> None:
        self._perf_counter = perf_counter

    def open(self, sealed: str, key_id: str) -> Credentials:
        self._perf_counter.advance(0.1)
        return super().open(sealed, key_id)


class TimedAuthenticator(FakeAuthenticator):
    def __init__(self, perf_counter: FakePerfCounter, **kwargs) -> None:
        super().__init__(**kwargs)
        self._perf_counter = perf_counter

    def login(self, credentials) -> Session:
        self._perf_counter.advance(2.0)
        return super().login(credentials)


class TimedTableClient(FakeActivityTableClient):
    def __init__(self, perf_counter: FakePerfCounter, **kwargs) -> None:
        super().__init__(**kwargs)
        self._perf_counter = perf_counter

    def fetch_groups(self, session):
        self._perf_counter.advance(3.0)
        return super().fetch_groups(session)


class TimedSaveDirectory(FakeUserDirectory):
    def __init__(self, perf_counter: FakePerfCounter, job: RefreshJob) -> None:
        super().__init__(job)
        self._perf_counter = perf_counter

    def save_schedule(self, user_id: str, groups) -> None:
        self._perf_counter.advance(0.4)
        super().save_schedule(user_id, groups)


def _timing_lines(caplog) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.getMessage().startswith("Refresh timings:")
    ]


def test_refresh_logs_phase_timings_on_success(caplog):
    perf_counter = FakePerfCounter()
    directory = TimedSaveDirectory(perf_counter, job=make_job())

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = refresh_user(
            REQUEST_ID,
            base_config(),
            directory,
            TimedWorkingOpener(perf_counter),
            TimedAuthenticator(perf_counter),
            FakeVerifier(valid=True),
            FakeNotifier(),
            FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
            TimedTableClient(perf_counter, fetch_results=[table(MUS074="BOOKABLE")]),
            perf_counter=perf_counter,
        )

    assert result == 0
    (line,) = _timing_lines(caplog)
    assert line == "Refresh timings: credentials 0.1s, login 2.0s, fetch 3.0s, save 0.4s, total 5.5s"
    # Public logs: no request/user id or group code may leak into the line.
    assert REQUEST_ID not in line
    assert "u-1" not in line
    assert "MUS074" not in line


def test_refresh_logs_phase_timings_on_failure(caplog):
    from upv_auto.domain.errors import AuthenticationFailed

    perf_counter = FakePerfCounter()
    directory = FakeUserDirectory(job=make_job())

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = refresh_user(
            REQUEST_ID,
            base_config(),
            directory,
            TimedWorkingOpener(perf_counter),
            TimedAuthenticator(perf_counter, error=AuthenticationFailed("bad credentials")),
            FakeVerifier(valid=True),
            FakeNotifier(),
            FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
            TimedTableClient(perf_counter, fetch_results=[]),
            perf_counter=perf_counter,
        )

    assert result == 0  # rejected password: user-fixable, still a failed request
    assert directory.finished == [(REQUEST_ID, False, "credentials_rejected")]
    (line,) = _timing_lines(caplog)
    assert line == "Refresh timings: credentials 0.1s, login 2.0s, fetch 0.0s, save 0.0s, total 2.1s"
    assert REQUEST_ID not in line


def test_a_bad_session_with_the_login_landing_verifier_saves_nothing_and_fails_cleanly():
    """The refresh skips the separate session check (`LoginLandingVerifier`):
    if the session were bad anyway, the table download says so and the
    request closes as a failed fetch, with nothing cached."""
    directory = FakeUserDirectory(make_job())

    exit_code = refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        WorkingOpener(),
        FakeAuthenticator(),
        LoginLandingVerifier(),
        FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        FakeActivityTableClient(fetch_results=[expired()]),
    )

    assert exit_code == 1
    assert directory.saved == []
    assert directory.finished == [(REQUEST_ID, False, "fetch_failed")]
