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

import pytest

from fakes import FakeActivityTableClient, FakeAuthenticator, FakeClock, FakeNotifier, FakeVerifier, error, expired, table

from upv_auto.__main__ import _sync_settings, main
from upv_auto.adapters.httpx_session import LoginLandingVerifier
from upv_auto.app.refresh_user import refresh_user
from upv_auto.config import AppConfig, UpvConfig, WindowConfig
from upv_auto.domain.errors import CredentialsUnavailable
from upv_auto.domain.models import Activity, Credentials, RefreshJob, Session, StoredUpvSession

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
        self.stored_session: StoredUpvSession | None = None
        self.load_error: Exception | None = None
        self.saved_sessions: list[tuple[str, str, str, str]] = []
        self.save_session_error: Exception | None = None
        self.save_session_result = True
        self.deleted_sessions: list[str] = []
        self.delete_error: Exception | None = None
        self.events: list[str] = []

    def roster(self):  # pragma: no cover - not exercised here
        raise NotImplementedError

    def current_bookings(self, user_id):  # pragma: no cover - not exercised here
        raise NotImplementedError

    def record_result(self, user_id, run_id, status, summary):  # pragma: no cover
        raise NotImplementedError

    def claim_request(self, request_id: str) -> RefreshJob | None:
        return self._job

    def save_schedule(self, user_id: str, groups) -> None:
        self.events.append("save_schedule")
        self.saved.append((user_id, groups))

    def finish_request(self, request_id: str, ok: bool, error_code: str | None) -> None:
        self.events.append("finish_request")
        self.finished.append((request_id, ok, error_code))

    def load_upv_session(self, user_id: str) -> StoredUpvSession | None:
        self.events.append("load_upv_session")
        if self.load_error is not None:
            raise self.load_error
        return self.stored_session

    def save_upv_session(
        self, user_id: str, sealed_credentials: str, sealed_session: str, key_id: str
    ) -> bool:
        self.events.append("save_upv_session")
        self.saved_sessions.append((user_id, sealed_credentials, sealed_session, key_id))
        if self.save_session_error is not None:
            raise self.save_session_error
        return self.save_session_result

    def delete_upv_session(self, user_id: str) -> None:
        self.events.append("delete_upv_session")
        self.deleted_sessions.append(user_id)
        if self.delete_error is not None:
            raise self.delete_error

    def mark_credentials_rejected(self, user_id: str, sealed: str) -> bool:
        self.marked_rejected.append((user_id, sealed))
        if self.mark_error is not None:
            raise self.mark_error
        return True


class FailingOpener:
    def open(self, sealed: str, key_id: str) -> Credentials:
        raise CredentialsUnavailable("unknown key")


class WorkingOpener:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def open(self, sealed: str, key_id: str) -> Credentials:
        self.calls.append((sealed, key_id))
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
        super().__init__()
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


# -- app.refresh_user: stored UPV session reuse --------------------------------
#
# The stored session (sealed by an earlier refresh) is only ever an
# optimisation: reuse it when it verifies and downloads an authenticated
# table, otherwise fall back to exactly the password flow above. A failure
# anywhere on the stored path must never change the outcome.


class FakeSessionBox:
    """In-memory `UpvSessionBox`: opens one canned session, seals to a marker."""

    def __init__(
        self,
        opened: Session | None = None,
        *,
        open_error: Exception | None = None,
        seal_error: Exception | None = None,
    ) -> None:
        self._opened = opened
        self._open_error = open_error
        self._seal_error = seal_error
        self.open_calls: list[tuple[str, str]] = []
        self.seal_calls: list[tuple[Session, str]] = []

    def open_session(self, sealed_session: str, key_id: str) -> Session | None:
        self.open_calls.append((sealed_session, key_id))
        if self._open_error is not None:
            raise self._open_error
        return self._opened

    def seal_session(self, session: Session, key_id: str) -> str:
        self.seal_calls.append((session, key_id))
        if self._seal_error is not None:
            raise self._seal_error
        return "sealed-new-session"


class CookieAuthenticator(FakeAuthenticator):
    """Logs in with a session carrying a recognisable cookie value."""

    def login(self, credentials) -> Session:
        self.calls += 1
        return Session(
            cookies=[{"name": "UPV_SESSION", "value": "fresh-cookie-secret", "domain": ".upv.es", "path": "/"}],
            user_agent="fresh-agent",
        )


def _stored_session() -> Session:
    return Session(
        cookies=[{"name": "UPV_SESSION", "value": "stored-cookie-secret", "domain": ".upv.es", "path": "/"}],
        user_agent="stored-agent",
    )


def _stored_row() -> StoredUpvSession:
    return StoredUpvSession(sealed_session="sealed-stored-secret", key_id="k1")


def _run_refresh(
    directory: FakeUserDirectory,
    *,
    authenticator=None,
    table_client=None,
    session_box=None,
    stored_valid: bool = True,
    opener=None,
    on_session=None,
    on_credentials_opened=None,
    notifier=None,
    clock=None,
) -> int:
    return refresh_user(
        REQUEST_ID,
        base_config(),
        directory,
        opener if opener is not None else WorkingOpener(),
        authenticator if authenticator is not None else FakeAuthenticator(),
        FakeVerifier(valid=True),
        notifier if notifier is not None else FakeNotifier(),
        clock if clock is not None else FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
        table_client
        if table_client is not None
        else FakeActivityTableClient(fetch_results=[table(MUS074="BOOKABLE")]),
        on_credentials_opened=on_credentials_opened,
        session_box=session_box,
        stored_session_verifier=FakeVerifier(valid=stored_valid) if session_box is not None else None,
        on_session=on_session,
    )


def _stored_status_lines(caplog) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.getMessage().startswith("Stored UPV session:")
    ]


def test_a_valid_stored_session_reuses_it_without_opening_the_password(caplog):
    directory = FakeUserDirectory(job=make_job())
    directory.stored_session = _stored_row()
    stored = _stored_session()
    box = FakeSessionBox(opened=stored)
    authenticator = FakeAuthenticator()
    opener = WorkingOpener()
    opened_credentials: list[Credentials] = []
    sessions_seen: list[Session] = []

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = _run_refresh(
            directory,
            authenticator=authenticator,
            session_box=box,
            opener=opener,
            on_session=sessions_seen.append,
            on_credentials_opened=opened_credentials.append,
        )

    assert result == 0
    assert authenticator.calls == 0  # no password login at all
    assert opener.calls == []  # the password was never even unsealed
    assert opened_credentials == []
    assert box.open_calls == [("sealed-stored-secret", "k1")]
    assert box.seal_calls == []  # a reused session is not stored again
    assert sessions_seen == [stored]
    assert directory.finished == [(REQUEST_ID, True, None)]
    [(user_id, groups)] = directory.saved
    assert user_id == "u-1"
    assert groups["MUS074"].state.name == "BOOKABLE"
    assert directory.saved_sessions == []
    assert directory.deleted_sessions == []
    assert _stored_status_lines(caplog) == ["Stored UPV session: reused"]
    # Public logs: no cookie value and no sealed text, ever.
    assert "stored-cookie-secret" not in caplog.text
    assert "sealed-stored-secret" not in caplog.text


def test_an_expired_stored_session_falls_back_to_the_password_and_stores_the_new_one(caplog):
    directory = FakeUserDirectory(job=make_job())
    directory.stored_session = _stored_row()
    box = FakeSessionBox(opened=_stored_session())
    authenticator = CookieAuthenticator()
    opener = WorkingOpener()
    sessions_seen: list[Session] = []

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = _run_refresh(
            directory,
            authenticator=authenticator,
            session_box=box,
            stored_valid=False,
            opener=opener,
            on_session=sessions_seen.append,
        )

    assert result == 0
    assert authenticator.calls == 1
    assert opener.calls == [("sealed", "k1")]
    # The fresh login session is reported (for log hygiene) and the one sealed.
    assert [session.user_agent for session in sessions_seen] == ["stored-agent", "fresh-agent"]
    assert box.seal_calls == [(sessions_seen[1], "k1")]
    assert directory.saved_sessions == [("u-1", "sealed", "sealed-new-session", "k1")]
    assert directory.deleted_sessions == []  # replaced, so nothing stale to delete
    # The new session is stored only after the request has been finished.
    assert directory.events.index("save_schedule") < directory.events.index("finish_request")
    assert directory.events.index("finish_request") < directory.events.index("save_upv_session")
    assert _stored_status_lines(caplog) == ["Stored UPV session: expired"]
    assert "stored-cookie-secret" not in caplog.text
    assert "fresh-cookie-secret" not in caplog.text
    assert "sealed-stored-secret" not in caplog.text
    assert "sealed-new-session" not in caplog.text


@pytest.mark.parametrize(
    "first_snapshot",
    [
        pytest.param(error("HTTP 503"), id="download-error"),
        pytest.param(expired(), id="session-expired"),
        pytest.param(table(), id="empty-table"),
        pytest.param(table(MUS074="UNAVAILABLE"), id="public-table"),
    ],
)
def test_an_unusable_stored_download_falls_back_without_saving_it(first_snapshot, caplog):
    # A 200 table with every group UNAVAILABLE is the public, logged-out
    # version: it must never be cached as this user's schedule.
    directory = FakeUserDirectory(job=make_job())
    directory.stored_session = _stored_row()
    box = FakeSessionBox(opened=_stored_session())
    authenticator = FakeAuthenticator()
    clock = FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ))
    table_client = FakeActivityTableClient(
        fetch_results=[first_snapshot, table(MUS074="BOOKABLE")]
    )

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = _run_refresh(
            directory,
            authenticator=authenticator,
            table_client=table_client,
            session_box=box,
            clock=clock,
        )

    assert result == 0
    assert authenticator.calls == 1  # fell back to the password login
    assert table_client.calls == [("fetch",), ("fetch",)]  # stored try + password try, no retries
    assert clock.sleep_calls == []  # no long retries on the stored path
    assert len(directory.saved) == 1  # only the password login's table was cached
    assert directory.saved[0][1]["MUS074"].state.name == "BOOKABLE"
    assert directory.saved_sessions == [("u-1", "sealed", "sealed-new-session", "k1")]
    assert _stored_status_lines(caplog) == ["Stored UPV session: expired"]


def test_no_stored_session_uses_the_password_exactly_as_before(caplog):
    directory = FakeUserDirectory(job=make_job())  # stored_session stays None
    box = FakeSessionBox(opened=_stored_session())
    authenticator = FakeAuthenticator()

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = _run_refresh(directory, authenticator=authenticator, session_box=box)

    assert result == 0
    assert box.open_calls == []  # nothing stored: nothing opened
    assert authenticator.calls == 1
    assert directory.saved_sessions == [("u-1", "sealed", "sealed-new-session", "k1")]
    assert _stored_status_lines(caplog) == ["Stored UPV session: none"]


def test_a_failure_to_load_the_stored_session_only_warns_and_uses_the_password(caplog):
    # Includes "the upv_sessions table does not exist yet" (migration not
    # applied): only the exception type may reach the log.
    directory = FakeUserDirectory(job=make_job())
    directory.load_error = RuntimeError("secret-load-detail")
    box = FakeSessionBox(opened=_stored_session())
    authenticator = FakeAuthenticator()

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = _run_refresh(directory, authenticator=authenticator, session_box=box)

    assert result == 0
    assert authenticator.calls == 1
    assert directory.finished == [(REQUEST_ID, True, None)]
    assert directory.saved_sessions == [("u-1", "sealed", "sealed-new-session", "k1")]
    assert "Could not load the stored UPV session: RuntimeError" in caplog.text
    assert "secret-load-detail" not in caplog.text
    assert _stored_status_lines(caplog) == ["Stored UPV session: none"]


@pytest.mark.parametrize("opened", [None, RuntimeError("secret-open-detail")], ids=["corrupt", "raises"])
def test_an_unopenable_stored_session_is_unusable_and_uses_the_password(opened, caplog):
    # opened=None is the sealed box's answer for corrupt ciphertext, an
    # unknown key_id or a malformed payload; a raising box must read the
    # same way and never break the refresh.
    directory = FakeUserDirectory(job=make_job())
    directory.stored_session = _stored_row()
    box = FakeSessionBox(opened=None, open_error=opened if isinstance(opened, Exception) else None)
    authenticator = FakeAuthenticator()

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = _run_refresh(directory, authenticator=authenticator, session_box=box)

    assert result == 0
    assert authenticator.calls == 1
    assert _stored_status_lines(caplog) == ["Stored UPV session: unusable"]
    assert "secret-open-detail" not in caplog.text
    assert "sealed-stored-secret" not in caplog.text


def test_a_failure_to_save_the_new_session_only_warns_and_deletes_the_stale_one(caplog):
    directory = FakeUserDirectory(job=make_job())
    directory.stored_session = _stored_row()
    directory.save_session_error = RuntimeError("secret-save-detail")
    box = FakeSessionBox(opened=_stored_session())

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = _run_refresh(directory, session_box=box, stored_valid=False)

    assert result == 0  # the refresh itself already succeeded
    assert directory.finished == [(REQUEST_ID, True, None)]
    assert len(directory.saved) == 1
    assert directory.deleted_sessions == ["u-1"]  # stale session could not be replaced
    assert directory.events.index("finish_request") < directory.events.index("save_upv_session")
    assert directory.events.index("save_upv_session") < directory.events.index("delete_upv_session")
    assert "Could not save the new UPV session: RuntimeError" in caplog.text
    assert "secret-save-detail" not in caplog.text
    assert "sealed-new-session" not in caplog.text


def test_save_upv_session_returning_false_deletes_the_stale_session(caplog):
    # False = the stored credentials changed (or were rejected) while this
    # refresh ran, so the session just sealed must not be kept.
    directory = FakeUserDirectory(job=make_job())
    directory.stored_session = _stored_row()
    directory.save_session_result = False
    box = FakeSessionBox(opened=_stored_session())

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = _run_refresh(directory, session_box=box, stored_valid=False)

    assert result == 0
    assert directory.deleted_sessions == ["u-1"]
    assert "was not stored" in caplog.text


def test_a_rejected_password_still_marks_and_exits_zero_with_an_expired_stored_session(caplog):
    from upv_auto.domain.errors import AuthenticationFailed

    directory = FakeUserDirectory(job=make_job())
    directory.stored_session = _stored_row()
    box = FakeSessionBox(opened=_stored_session())

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = _run_refresh(
            directory,
            authenticator=FakeAuthenticator(error=AuthenticationFailed("bad credentials")),
            session_box=box,
            stored_valid=False,
        )

    assert result == 0
    assert directory.finished == [(REQUEST_ID, False, "credentials_rejected")]
    assert directory.marked_rejected == [("u-1", "sealed")]
    assert directory.saved_sessions == []  # no login, nothing new to store
    assert _stored_status_lines(caplog) == ["Stored UPV session: expired"]


def test_a_failing_on_session_callback_never_breaks_the_refresh(caplog):
    def broken_callback(session: Session) -> None:
        raise RuntimeError("mask-detail")

    directory = FakeUserDirectory(job=make_job())
    directory.stored_session = _stored_row()
    box = FakeSessionBox(opened=_stored_session())
    authenticator = FakeAuthenticator()

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = _run_refresh(
            directory,
            authenticator=authenticator,
            session_box=box,
            on_session=broken_callback,
        )

    assert result == 0
    assert authenticator.calls == 0
    assert "Could not register the UPV session: RuntimeError" in caplog.text
    assert "mask-detail" not in caplog.text
    assert "stored-cookie-secret" not in caplog.text


def test_the_stored_session_check_counts_as_login_time(caplog):
    perf_counter = FakePerfCounter()

    class TimedSessionBox(FakeSessionBox):
        def open_session(self, sealed_session: str, key_id: str) -> Session | None:
            perf_counter.advance(0.1)
            return super().open_session(sealed_session, key_id)

    class TimedStoredVerifier(FakeVerifier):
        def is_valid(self, session: Session) -> bool:
            perf_counter.advance(1.8)
            return super().is_valid(session)

    directory = TimedSaveDirectory(perf_counter, job=make_job())
    directory.stored_session = _stored_row()

    with caplog.at_level(logging.INFO, logger="upv_auto.app.refresh_user"):
        result = refresh_user(
            REQUEST_ID,
            base_config(),
            directory,
            WorkingOpener(),
            FakeAuthenticator(),
            FakeVerifier(valid=True),
            FakeNotifier(),
            FakeClock(datetime(2024, 1, 6, 9, 0, 0, tzinfo=TZ)),
            TimedTableClient(perf_counter, fetch_results=[table(MUS074="BOOKABLE")]),
            session_box=TimedSessionBox(opened=_stored_session()),
            stored_session_verifier=TimedStoredVerifier(valid=True),
            perf_counter=perf_counter,
        )

    assert result == 0
    (line,) = _timing_lines(caplog)
    assert line == "Refresh timings: credentials 0.1s, login 1.8s, fetch 3.0s, save 0.4s, total 5.3s"
