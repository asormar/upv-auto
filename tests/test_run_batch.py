"""Tests for `app.run_batch` (weekly-batch-booking spec: "Per-User Failure
Isolation", "Per-User Result Recording", "Per-User Email Notification";
booking-queue spec: "Empty Queue Is Valid", "Parallel Multi-User Run").
"""

from __future__ import annotations

import threading
import time
from contextlib import nullcontext
from datetime import datetime
from zoneinfo import ZoneInfo

from fakes import FakeActivityTableClient, FakeAuthenticator, FakeClock, FakeNotifier, FakeVerifier, error, sanctioned, table

from upv_auto.app.run_batch import CREDENTIALS_REJECTED_SKIP_NOTE, BufferedNotifier, run_batch
from upv_auto.config import AppConfig, UpvConfig, WindowConfig
from upv_auto.app.book_slot import _MAX_MISSING_ROUNDS
from upv_auto.domain.errors import AuthenticationBlocked, AuthenticationFailed, AuthenticationUnavailable
from upv_auto.domain.models import Activity, BookingTarget, Credentials, Slot, UserRecord

TZ = ZoneInfo("Europe/Madrid")
RUN_ID = "run-123"
SLOT = Slot(group_code="MUS074")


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
    """In-memory `UserDirectory`: records every `record_result` call for assertions."""

    def __init__(self, roster: list[UserRecord]) -> None:
        self._roster = roster
        self.results: list[tuple[str, str, str, str]] = []
        # Per-user override of the "current" queue, or an exception to raise instead.
        self.current: dict[str, list[BookingTarget] | Exception] = {}
        self.current_calls: list[tuple[str, datetime]] = []
        self.clock: FakeClock | None = None
        self.marked_rejected: list[tuple[str, str]] = []
        self.mark_error: Exception | None = None

    def roster(self) -> list[UserRecord]:
        return list(self._roster)

    def current_bookings(self, user_id: str) -> list[BookingTarget]:
        if self.clock is not None:
            self.current_calls.append((user_id, self.clock.now()))
        override = self.current.get(user_id)
        if isinstance(override, Exception):
            raise override
        if override is not None:
            return override
        return next(user.bookings for user in self._roster if user.user_id == user_id)

    def record_result(self, user_id: str, run_id: str, status: str, summary: str) -> None:
        self.results.append((user_id, run_id, status, summary))

    def mark_credentials_rejected(self, user_id: str, sealed: str) -> bool:
        self.marked_rejected.append((user_id, sealed))
        if self.mark_error is not None:
            raise self.mark_error
        return True

    def claim_request(self, request_id: str):  # pragma: no cover - not exercised here
        raise NotImplementedError

    def save_schedule(self, user_id: str, groups) -> None:  # pragma: no cover
        raise NotImplementedError

    def finish_request(self, request_id: str, ok: bool, error_code: str | None) -> None:  # pragma: no cover
        raise NotImplementedError


class FakeCredentialOpener:
    """Deterministically "unseals" a test sealed value into a matching username."""

    def __init__(self) -> None:
        self.opened: list[str] = []

    def open(self, sealed: str, key_id: str) -> Credentials:
        self.opened.append(sealed)
        return Credentials(username=f"user-{sealed}", password="pw")


def make_user(user_id: str, sealed: str, *, credentials_rejected: bool = False) -> UserRecord:
    return UserRecord(
        user_id=user_id,
        email=f"{user_id}@example.test",
        sealed_credentials=sealed,
        key_id="k1",
        bookings=[BookingTarget((SLOT,))],
        credentials_rejected=credentials_rejected,
    )


def make_factories(*, failing_username: str | None = None):
    """Build authenticator/verifier/table_client factories.

    `failing_username` (if set) makes that one user's login raise
    `AuthenticationFailed`; every other user logs in and books successfully.
    """

    def authenticator_factory(config: AppConfig) -> FakeAuthenticator:
        if config.credentials.username == failing_username:
            return FakeAuthenticator(error=AuthenticationFailed("bad credentials"))
        return FakeAuthenticator()

    def verifier_factory(config: AppConfig) -> FakeVerifier:
        return FakeVerifier(valid=True)

    def table_client_factory(config: AppConfig):
        client = FakeActivityTableClient(
            fetch_results=[table(MUS074="BOOKABLE")],
            follow_results={"MUS074": [table(MUS074="ENROLLED")]},
        )
        return nullcontext(client)

    return authenticator_factory, verifier_factory, table_client_factory


def test_one_users_login_failure_does_not_block_the_others():
    """weekly-batch-booking: "A failure while processing one user's booking
    ... MUST NOT abort or skip processing for any other user in the batch."
    """
    users = [make_user("u-a", "a"), make_user("u-b", "b"), make_user("u-c", "c")]
    directory = FakeUserDirectory(users)
    authenticator_factory, verifier_factory, table_client_factory = make_factories(
        failing_username="user-b"
    )
    sent: dict[str, FakeNotifier] = {}

    def notifier_factory(user: UserRecord) -> FakeNotifier:
        notifier = FakeNotifier()
        sent[user.user_id] = notifier
        return notifier

    result = run_batch(
        base_config(),
        directory,
        FakeCredentialOpener(),
        authenticator_factory,
        verifier_factory,
        table_client_factory,
        notifier_factory,
        FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)),
        RUN_ID,
        skip_wait=True,
    )

    assert result == 0  # rejected credentials are B's own result, not a failed run
    statuses = {user_id: status for user_id, _, status, _ in directory.results}
    assert statuses == {"u-a": "booked", "u-b": "credentials_rejected", "u-c": "booked"}
    assert directory.marked_rejected == [("u-b", "b")]  # B's refused sealed value, exactly
    # Every user was still recorded and still emailed — B's failure was isolated.
    assert set(sent.keys()) == {"u-a", "u-b", "u-c"}
    assert sent["u-b"].messages  # got a message describing its own failure
    assert any("rejected your username or password" in m for m in sent["u-b"].messages)
    assert not any("rejected your username" in m for m in sent["u-a"].messages + sent["u-c"].messages)
    assert sent["u-a"].messages and sent["u-c"].messages  # A and C got their own outcome too


def test_all_users_succeed_returns_zero():
    users = [make_user("u-a", "a"), make_user("u-b", "b")]
    directory = FakeUserDirectory(users)
    authenticator_factory, verifier_factory, table_client_factory = make_factories()

    result = run_batch(
        base_config(),
        directory,
        FakeCredentialOpener(),
        authenticator_factory,
        verifier_factory,
        table_client_factory,
        lambda user: FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)),
        RUN_ID,
        skip_wait=True,
    )

    assert result == 0
    assert {user_id for user_id, *_ in directory.results} == {"u-a", "u-b"}
    assert all(status == "booked" for *_, status, _ in directory.results)


def test_empty_roster_produces_no_result_and_no_email():
    """booking-queue: "Empty Queue Is Valid" — a roster with nobody in it (every
    queue was empty) makes no booking attempt, no result row, and no email."""
    directory = FakeUserDirectory([])  # matches `batch_roster()` excluding empty queues
    notifier_calls: list[UserRecord] = []

    def notifier_factory(user: UserRecord) -> FakeNotifier:
        notifier_calls.append(user)
        return FakeNotifier()

    result = run_batch(
        base_config(),
        directory,
        FakeCredentialOpener(),
        *make_factories(),
        notifier_factory,
        FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)),
        RUN_ID,
        skip_wait=True,
    )

    assert result == 0
    assert directory.results == []
    assert notifier_calls == []


def test_credentials_unavailable_is_isolated_and_recorded():
    class FailingOpener:
        def open(self, sealed: str, key_id: str) -> Credentials:
            from upv_auto.domain.errors import CredentialsUnavailable

            if sealed == "bad":
                raise CredentialsUnavailable("unknown key")
            return Credentials(username=f"user-{sealed}", password="pw")

    users = [make_user("u-good", "good"), make_user("u-bad", "bad")]
    directory = FakeUserDirectory(users)
    authenticator_factory, verifier_factory, table_client_factory = make_factories()

    result = run_batch(
        base_config(),
        directory,
        FailingOpener(),
        authenticator_factory,
        verifier_factory,
        table_client_factory,
        lambda user: FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)),
        RUN_ID,
        skip_wait=True,
    )

    assert result == 0  # the user has to re-enter them: their result, not a system failure
    statuses = {user_id: status for user_id, _, status, _ in directory.results}
    assert statuses == {"u-good": "booked", "u-bad": "credentials_unavailable"}


def test_a_result_that_cannot_be_recorded_fails_the_run_but_not_the_other_users(caplog):
    class RecordFailsForB(FakeUserDirectory):
        def record_result(self, user_id: str, run_id: str, status: str, summary: str) -> None:
            if user_id == "u-b":
                raise RuntimeError("PostgREST 500 for u-b@example.test")
            super().record_result(user_id, run_id, status, summary)

    users = [make_user("u-a", "a"), make_user("u-b", "b")]
    directory = RecordFailsForB(users)
    sent: dict[str, FakeNotifier] = {}

    def notifier_factory(user: UserRecord) -> FakeNotifier:
        notifier = FakeNotifier()
        sent[user.user_id] = notifier
        return notifier

    with caplog.at_level("ERROR"):
        result = run_batch(
            base_config(),
            directory,
            FakeCredentialOpener(),
            *make_factories(),
            notifier_factory,
            FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)),
            RUN_ID,
            skip_wait=True,
        )

    assert result == 1  # the lost record must not look like a clean run
    assert [user_id for user_id, *_ in directory.results] == ["u-a"]
    # Both users still get their email: the booking outcome does not depend on the record.
    assert set(sent) == {"u-a", "u-b"}
    assert sent["u-b"].messages and sent["u-a"].messages
    assert "Failed to send the batch email" not in caplog.text
    # The log names the user only by an opaque index, and never echoes the error text.
    assert "could not record the result: RuntimeError" in caplog.text
    assert "u-b" not in caplog.text and "example.test" not in caplog.text


def run_one(directory: FakeUserDirectory, clock: FakeClock, table_client, *, skip_wait: bool, caplog=None):
    """Run a one-user batch whose table client is `table_client`; returns the user's notifier."""
    sent = FakeNotifier()
    authenticator_factory, verifier_factory, _ = make_factories()
    result = run_batch(
        base_config(),
        directory,
        FakeCredentialOpener(),
        authenticator_factory,
        verifier_factory,
        lambda config: nullcontext(table_client),
        lambda user: sent,
        clock,
        RUN_ID,
        skip_wait=skip_wait,
    )
    return result, sent


def test_a_queue_edited_after_the_batch_started_is_the_one_booked():
    directory = FakeUserDirectory([make_user("u-a", "a")])
    directory.current["u-a"] = [BookingTarget((Slot(group_code="MUS075"),))]
    client = FakeActivityTableClient(
        fetch_results=[table(MUS074="BOOKABLE", MUS075="BOOKABLE")],
        follow_results={"MUS075": [table(MUS074="BOOKABLE", MUS075="ENROLLED")]},
    )

    result, _ = run_one(
        directory, FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)), client, skip_wait=True
    )

    assert result == 0
    assert ("follow", "MUS075") in client.calls and ("follow", "MUS074") not in client.calls
    assert [status for *_, status, _ in directory.results] == ["booked"]


def test_the_queue_is_re_read_a_minute_before_the_window_opens_and_booking_starts_on_time():
    directory = FakeUserDirectory([make_user("u-a", "a")])
    clock = FakeClock(datetime(2024, 1, 6, 9, 46, 0, tzinfo=TZ))
    directory.clock = clock
    client = FakeActivityTableClient(
        fetch_results=[table(MUS074="BOOKABLE")],
        follow_results={"MUS074": [table(MUS074="ENROLLED")]},
    )

    result, _ = run_one(directory, clock, client, skip_wait=False)

    assert result == 0
    [(_, read_at)] = directory.current_calls
    assert read_at == datetime(2024, 1, 6, 9, 59, 0, tzinfo=TZ)  # opens_at 10:00 minus the lead
    assert clock.now() >= datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)  # nothing was fetched before


def test_a_failed_re_read_falls_back_to_the_snapshot(caplog):
    directory = FakeUserDirectory([make_user("u-a", "a")])
    directory.current["u-a"] = RuntimeError("PostgREST 500 for u-a@example.test")
    client = FakeActivityTableClient(
        fetch_results=[table(MUS074="BOOKABLE")],
        follow_results={"MUS074": [table(MUS074="ENROLLED")]},
    )

    with caplog.at_level("INFO"):
        result, _ = run_one(
            directory, FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)), client, skip_wait=True
        )

    assert result == 0
    assert ("follow", "MUS074") in client.calls
    assert "using the batch-start snapshot" in caplog.text
    assert "u-a" not in caplog.text and "example.test" not in caplog.text


def test_a_queue_emptied_after_the_batch_started_books_nothing_and_is_recorded():
    directory = FakeUserDirectory([make_user("u-a", "a")])
    directory.current["u-a"] = []
    client = FakeActivityTableClient(fetch_results=[])  # any fetch would raise

    result, notifier = run_one(
        directory, FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)), client, skip_wait=True
    )

    assert result == 0
    assert client.calls == []
    [(user_id, _, status, summary)] = directory.results
    assert (user_id, status) == ("u-a", "booked")
    assert "nothing was booked" in summary and notifier.messages


# -- exit code: only system failures turn the run red ----------------------------


def run_with(authenticator_error=None, client=None, directory=None, caplog=None, bookings=None):
    """One-user batch; returns (exit code, directory, notifier, authenticator list)."""
    directory = directory or FakeUserDirectory([make_user("u-a", "a")])
    notifier = FakeNotifier()
    authenticators: list[FakeAuthenticator] = []

    def authenticator_factory(config: AppConfig) -> FakeAuthenticator:
        authenticator = FakeAuthenticator(error=authenticator_error)
        authenticators.append(authenticator)
        return authenticator

    client = client or FakeActivityTableClient(fetch_results=[table(MUS074="BOOKABLE")], follow_results={"MUS074": [table(MUS074="ENROLLED")]})
    result = run_batch(
        base_config(),
        directory,
        FakeCredentialOpener(),
        authenticator_factory,
        lambda config: FakeVerifier(valid=True),
        lambda config: nullcontext(client),
        lambda user: notifier,
        FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)),
        RUN_ID,
        skip_wait=True,
    )
    return result, directory, notifier, authenticators


def test_a_user_who_books_everything_is_green():
    result, directory, _, _ = run_with()
    assert result == 0 and [s for *_, s, _ in directory.results] == ["booked"]


def test_rejected_credentials_stay_green_are_not_retried_and_the_email_says_why(caplog):
    with caplog.at_level("INFO"):
        result, directory, notifier, authenticators = run_with(
            authenticator_error=AuthenticationFailed("CAS login rejected: Credenciales inválidas.")
        )

    assert result == 0
    [(_, _, status, summary)] = directory.results
    assert status == "credentials_rejected"
    assert directory.marked_rejected == [("u-a", "a")]  # marked with the exact sealed value refused
    assert authenticators[0].calls == 1  # no second login attempt in this run
    assert "rejected your username or password" in summary
    assert "update your UPV credentials" in summary
    assert "user 1/1: finished with status credentials_rejected" in caplog.text
    assert "u-a" not in caplog.text and "example.test" not in caplog.text


def test_a_user_whose_credentials_were_already_rejected_is_skipped_without_opening_or_logging_in(caplog):
    directory = FakeUserDirectory([make_user("u-a", "a", credentials_rejected=True)])
    opener = FakeCredentialOpener()
    authenticators: list[FakeAuthenticator] = []
    client = FakeActivityTableClient(fetch_results=[])  # any fetch would raise
    sent = FakeNotifier()

    def authenticator_factory(config: AppConfig) -> FakeAuthenticator:
        authenticator = FakeAuthenticator()
        authenticators.append(authenticator)
        return authenticator

    with caplog.at_level("WARNING"):
        result = run_batch(
            base_config(),
            directory,
            opener,
            authenticator_factory,
            lambda config: FakeVerifier(valid=True),
            lambda config: nullcontext(client),
            lambda user: sent,
            FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)),
            RUN_ID,
            skip_wait=True,
        )

    assert result == 0  # the user's own fixable outcome: the run stays green
    assert opener.opened == []  # the sealed credentials are never even opened
    assert authenticators == []  # and no login is attempted against them
    assert client.calls == []
    assert directory.marked_rejected == []  # already marked: nothing new to mark
    [(user_id, _, status, summary)] = directory.results
    assert (user_id, status) == ("u-a", "credentials_rejected")
    expected_note = (
        "La UPV rechazó tu contraseña la última vez, así que esta semana no hemos entrado ni reservado. "
        "Cámbiala con el botón de la llave en la web y el próximo sábado volverá a reservar."
    )
    assert summary == expected_note == CREDENTIALS_REJECTED_SKIP_NOTE
    assert sent.messages == [expected_note]
    assert "credentials already rejected; skipping login" in caplog.text
    assert "u-a" not in caplog.text and "example.test" not in caplog.text


def test_a_failure_to_mark_newly_rejected_credentials_turns_the_run_red(caplog):
    directory = FakeUserDirectory([make_user("u-a", "a")])
    directory.mark_error = RuntimeError("PostgREST 500 for u-a@example.test")

    with caplog.at_level("ERROR"):
        result, directory, notifier, _ = run_with(
            authenticator_error=AuthenticationFailed("CAS login rejected: Credenciales inválidas."),
            directory=directory,
        )

    assert result == 1  # the protection was not put in place: a system failure
    assert [s for *_, s, _ in directory.results] == ["credentials_rejected"]
    assert directory.marked_rejected == [("u-a", "a")]  # the mark was attempted, with the exact sealed value
    assert "could not mark the credentials as rejected: RuntimeError" in caplog.text
    assert "u-a" not in caplog.text and "example.test" not in caplog.text


def test_a_group_missing_for_ten_rounds_stays_green():
    client = FakeActivityTableClient(fetch_results=[table(MUS999="BOOKABLE") for _ in range(_MAX_MISSING_ROUNDS)])
    result, directory, notifier, _ = run_with(client=client)

    assert result == 0
    assert [s for *_, s, _ in directory.results] == ["incomplete"]
    assert any("not in the UPV table" in m for m in notifier.messages)


def test_no_places_left_stays_green():
    result, directory, notifier, _ = run_with(client=FakeActivityTableClient(fetch_results=[table(MUS074="FULL")]))
    assert result == 0 and [s for *_, s, _ in directory.results] == ["incomplete"]


def test_a_sanctioned_user_stays_green():
    client = FakeActivityTableClient(
        fetch_results=[table(MUS074="BOOKABLE")], follow_results={"MUS074": [sanctioned()]}
    )
    result, directory, _, _ = run_with(client=client)
    assert result == 0 and [s for *_, s, _ in directory.results] == ["incomplete"]


def test_upv_unavailable_for_every_login_attempt_turns_the_run_red_but_is_still_recorded_and_emailed():
    result, directory, notifier, authenticators = run_with(
        authenticator_error=AuthenticationUnavailable("Browser error during login: Timeout 30000ms exceeded.")
    )

    assert result == 1
    assert authenticators[0].calls == 5
    assert [s for *_, s, _ in directory.results] == ["incomplete"]
    assert notifier.messages  # the user still hears about it


def test_a_blocked_login_turns_the_run_red():
    result, *_ = run_with(authenticator_error=AuthenticationBlocked("captcha"))
    assert result == 1


def test_a_table_that_errors_until_the_window_closes_turns_the_run_red():
    result, *_ = run_with(client=FakeActivityTableClient(fetch_results=[error() for _ in range(500)]))
    assert result == 1


def test_an_unexpected_exception_turns_the_run_red_and_the_user_is_recorded_as_error(caplog):
    class Boom:
        def fetch_groups(self, session):
            raise RuntimeError("kaboom for u-a@example.test")

    with caplog.at_level("ERROR"):
        result, directory, notifier, _ = run_with(client=Boom())

    assert result == 1
    assert [s for *_, s, _ in directory.results] == ["error"]
    assert notifier.messages
    assert "unexpected error: RuntimeError" in caplog.text
    assert "example.test" not in caplog.text


def test_one_users_system_failure_makes_the_run_red_even_if_the_others_are_fine():
    directory = FakeUserDirectory([make_user("u-a", "a"), make_user("u-b", "b")])

    def authenticator_factory(config: AppConfig) -> FakeAuthenticator:
        if config.credentials.username == "user-b":
            return FakeAuthenticator(error=AuthenticationUnavailable("down"))
        return FakeAuthenticator()

    result = run_batch(
        base_config(),
        directory,
        FakeCredentialOpener(),
        authenticator_factory,
        lambda config: FakeVerifier(valid=True),
        make_factories()[2],
        lambda user: FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)),
        RUN_ID,
        skip_wait=True,
    )

    assert result == 1
    assert {u: s for u, _, s, _ in directory.results} == {"u-a": "booked", "u-b": "incomplete"}


# -- every user runs at the same time ---------------------------------------------


def _run_three_users(authenticator_factory, verifier_factory, table_client_factory) -> tuple[int, FakeUserDirectory]:
    users = [make_user("u-a", "a"), make_user("u-b", "b"), make_user("u-c", "c")]
    directory = FakeUserDirectory(users)
    result = run_batch(
        base_config(),
        directory,
        FakeCredentialOpener(),
        authenticator_factory,
        verifier_factory,
        table_client_factory,
        lambda user: FakeNotifier(),
        FakeClock(datetime(2024, 1, 6, 10, 0, 0, tzinfo=TZ)),
        RUN_ID,
        skip_wait=True,
    )
    return result, directory


def test_every_user_reads_the_table_and_books_at_the_same_time():
    """weekly-batch-booking: "Parallel Multi-User Run". Each table read waits
    on a barrier that only opens once all three users are reading at once: a
    batch that booked users one after another would never get past it.
    """
    barrier = threading.Barrier(3, timeout=5)

    class BarrierTable(FakeActivityTableClient):
        def fetch_groups(self, session):
            barrier.wait()
            return super().fetch_groups(session)

    def table_client_factory(config: AppConfig):
        return nullcontext(
            BarrierTable(
                fetch_results=[table(MUS074="BOOKABLE")],
                follow_results={"MUS074": [table(MUS074="ENROLLED")]},
            )
        )

    result, directory = _run_three_users(
        lambda config: FakeAuthenticator(), lambda config: FakeVerifier(valid=True), table_client_factory
    )

    assert result == 0
    assert not barrier.broken
    assert {u: s for u, _, s, _ in directory.results} == {"u-a": "booked", "u-b": "booked", "u-c": "booked"}


def test_logins_and_session_checks_never_overlap_between_users():
    """Logins stay one at a time even though booking is parallel: the CAS
    never sees two of our logins at the same moment."""
    active = 0
    most_active = 0
    counter = threading.Lock()

    def step() -> None:
        nonlocal active, most_active
        with counter:
            active += 1
            most_active = max(most_active, active)
        time.sleep(0.02)  # wide enough for an overlap to show if the lock were missing
        with counter:
            active -= 1

    class CountingAuthenticator(FakeAuthenticator):
        def login(self, credentials):
            step()
            return super().login(credentials)

    class CountingVerifier(FakeVerifier):
        def is_valid(self, session):
            step()
            return super().is_valid(session)

    result, directory = _run_three_users(
        lambda config: CountingAuthenticator(), lambda config: CountingVerifier(valid=True), make_factories()[2]
    )

    assert result == 0
    assert most_active == 1
    assert {u: s for u, _, s, _ in directory.results} == {"u-a": "booked", "u-b": "booked", "u-c": "booked"}


# -- BufferedNotifier ---------------------------------------------------------------


def test_buffered_notifier_buffers_instead_of_sending():
    notifier = BufferedNotifier()

    notifier.notify("first message")
    notifier.notify("second message")

    assert notifier.messages == ["first message", "second message"]
    assert notifier.combined() == "first message\n\nsecond message"


def test_buffered_notifier_combined_is_empty_for_no_messages():
    assert BufferedNotifier().combined() == ""
