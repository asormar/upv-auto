"""Use case: refresh one user's cached schedule (schedule-refresh spec).

Runs once per claimed `refresh_requests` row: reuse that user's stored UPV
session if one was sealed by an earlier refresh and still verifies,
otherwise unseal that user's own credentials and log in, then fetch the UPV
activity table, cache the result, and mark the request `done` or `failed`.
Reused by the `refresh` CLI command, invoked by `refresh.yml` with only the
opaque `request_id` GitHub Actions input that
`supabase/functions/refresh/index.ts` dispatches (design.md's "Refresh
dispatch" decision) — this use case never receives a user id or email as an
argument; it learns both from `directory.claim_request(request_id)`.

The stored session is only ever an optimisation: every failure to load,
open, verify or download with it falls back to exactly the password login
this use case always did, so nothing here can break a refresh that worked
before stored sessions existed.
"""

from __future__ import annotations

import dataclasses
import logging
import time
from typing import Callable

from upv_auto.app.fetch_schedule import DEFAULT_RETRY_DELAYS_SECONDS, fetch_schedule
from upv_auto.config import AppConfig
from upv_auto.domain.errors import CredentialsUnavailable
from upv_auto.domain.models import Credentials, GroupAvailability, GroupState, Session
from upv_auto.ports import (
    ActivityTableClient,
    Authenticator,
    Clock,
    CredentialOpener,
    Notifier,
    SessionVerifier,
    UpvSessionBox,
    UserDirectory,
)

logger = logging.getLogger(__name__)

OnCredentialsOpened = Callable[[Credentials], None]
OnSession = Callable[[Session], None]


class _TimingTableClient:
    """Delegate that stamps the moment the table download starts.

    The first `fetch_groups` call — whether it downloads with a stored
    session or after a password login — is the boundary between the login
    phase (the stored-session check, or authenticate with its retries and
    session verification) and the download phase.
    """

    def __init__(
        self,
        inner: ActivityTableClient,
        marks: dict[str, float],
        perf_counter: Callable[[], float],
    ) -> None:
        self._inner = inner
        self._marks = marks
        self._perf_counter = perf_counter

    def fetch_groups(self, session):
        self._marks.setdefault("fetch_started", self._perf_counter())
        return self._inner.fetch_groups(session)

    def follow_booking(self, session, group):
        return self._inner.follow_booking(session, group)


def _has_authenticated_group(groups: dict[str, GroupAvailability]) -> bool:
    """True if a table download looks like the authenticated version.

    The activity table also answers 200 with no session at all (its public
    version: every group UNAVAILABLE, none ENROLLED, no booking links), so
    a downloaded table whose groups are all UNAVAILABLE — or which came
    back empty — must never be cached as this user's schedule.
    """
    return bool(groups) and any(
        group.state is not GroupState.UNAVAILABLE for group in groups.values()
    )


def _log_refresh_timings(
    start: float, marks: dict[str, float], perf_counter: Callable[[], float]
) -> None:
    """Log one INFO line with the duration of each refresh phase.

    Only durations are logged: never a request id, user id, email, or group
    code, so the line is safe for the public workflow logs.
    """
    now = perf_counter()
    credentials_end = marks.get("credentials", now)
    fetch_done = marks.get("fetch_done", now)
    fetch_started = marks.get("fetch_started")
    save_started = marks.get("save_started")
    credentials = max(0.0, credentials_end - start)
    login = max(0.0, marks.get("fetch_started", fetch_done) - credentials_end)
    fetch = max(0.0, fetch_done - fetch_started) if fetch_started is not None else 0.0
    save = (
        max(0.0, marks.get("save_done", now) - save_started) if save_started is not None else 0.0
    )
    logger.info(
        "Refresh timings: credentials %.1fs, login %.1fs, fetch %.1fs, save %.1fs, total %.1fs",
        credentials,
        login,
        fetch,
        save,
        max(0.0, now - start),
    )


def refresh_user(
    request_id: str,
    config: AppConfig,
    directory: UserDirectory,
    credential_opener: CredentialOpener,
    authenticator: Authenticator,
    verifier: SessionVerifier,
    notifier: Notifier,
    clock: Clock,
    table_client: ActivityTableClient,
    *,
    on_credentials_opened: OnCredentialsOpened | None = None,
    session_box: UpvSessionBox | None = None,
    stored_session_verifier: SessionVerifier | None = None,
    on_session: OnSession | None = None,
    perf_counter: Callable[[], float] = time.perf_counter,
) -> int:
    """Fetch and cache one user's schedule for an already-claimed refresh request.

    Returns 0 on success or when the UPV rejected the user's own password
    (a user-fixable outcome, not a system failure: the workflow run must not
    go red for it), and 1 otherwise. Never raises: every outcome —
    including one this function did not anticipate, such as a failing
    Supabase call — ends by calling `directory.finish_request(...)`, so the
    frontend's Realtime hook (`useRefreshStatus.ts`) never sees a request
    stuck `pending` forever. If `finish_request` itself fails there is
    nothing left to try: it is logged and the request expires on its own.

    `on_credentials_opened` mirrors `app.run_batch`'s hook of the same name:
    called the moment credentials are unsealed, before any login attempt, so
    the CLI can register the plaintext with `RedactingFilter` and emit
    GitHub Actions `::add-mask::` lines without this use case importing any
    adapter.

    `session_box` and `stored_session_verifier` enable stored-session reuse
    (both or neither): after claiming the job, the sealed session stored by
    an earlier refresh is opened and checked strictly (no hop through the
    CAS — see `adapters.httpx_session.StrictHttpxSessionVerifier`), and only
    a session that passes *and* downloads an authenticated-looking table is
    used, with no retries on that path. Any failure there — including the
    store being unreachable — is logged (exception type only, never a cookie
    value or sealed text) and falls through to the password login below,
    without opening the credentials. When neither is given, no stored
    session is even loaded. After a successful password login, the fresh
    session is sealed and stored *after* the schedule is saved and the
    request finished, so reusing sessions never delays the web; failing to
    store it only logs a warning. Exactly one INFO line reports what
    happened to the stored session (`Stored UPV session:
    reused|expired|none|unusable`): `expired` means a stored session was
    opened but did not verify or did not download an authenticated table,
    `unusable` means one was stored but could not be opened, and `none`
    means there was nothing usable to load (including a load failure).

    `on_session` mirrors `on_credentials_opened`: called with the session
    (stored or freshly logged in) before it is used, so the CLI can register
    its cookie values for log hygiene without this use case importing any
    adapter.

    `perf_counter` is the monotonic clock used for the single
    `Refresh timings:` INFO line logged at the end of every run (success or
    failure); the `Clock` port has no monotonic reading, so it is injectable
    here to let tests control the reported durations.
    """
    start = perf_counter()
    marks: dict[str, float] = {}
    # Set once the job is claimed; stays None (and logs nothing) for a
    # request that was never ours to refresh.
    stored_status: str | None = None
    had_stored_session = False
    new_sessions: list[Session] = []

    def notify_session(session: Session) -> None:
        # Log-hygiene registration is best effort: a failing callback must
        # never break a refresh (nothing here logs the session either way).
        if on_session is None:
            return
        try:
            on_session(session)
        except Exception as exc:
            logger.warning("Could not register the UPV session: %s", type(exc).__name__)

    def capture_new_session(session: Session) -> None:
        new_sessions.append(session)
        notify_session(session)

    try:
        try:
            job = directory.claim_request(request_id)
        except CredentialsUnavailable:
            # Signed up, no UPV credentials saved yet (the sign-in refresh can
            # reach this before the credentials form is submitted). Close the
            # request so the web stops showing a pending refresh.
            marks["credentials"] = perf_counter()
            logger.warning("No stored credentials for this refresh request")
            _finish(directory, request_id, ok=False, error_code="credentials_unavailable")
            return 1
        except Exception as exc:  # e.g. a PostgREST error: the request is still ours to close
            marks["credentials"] = perf_counter()
            logger.error("Could not claim the refresh request: %s", type(exc).__name__)
            _finish(directory, request_id, ok=False, error_code="error")
            return 1
        if job is None:
            marks["credentials"] = perf_counter()
            logger.error("Refresh request not found or already finished")
            return 1

        stored_status = "none"
        timing_table_client = _TimingTableClient(table_client, marks, perf_counter)
        groups: dict[str, GroupAvailability] | None = None
        using_stored_session = False
        login_failure: list[str] = []

        # Stored-session reuse (best effort only): load and open the session
        # an earlier refresh sealed, check it strictly, and download the
        # table with it once — no long retries on this path. Anything that
        # goes wrong at any step falls through to the password login below,
        # which is exactly the flow this use case always had. The stored
        # session check counts as login time in the timings line: the
        # credentials mark is set when it opens, so the check is what the
        # login phase measures on this path.
        if session_box is not None and stored_session_verifier is not None:
            stored_row = None
            try:
                stored_row = directory.load_upv_session(job.user_id)
            except Exception as exc:  # includes "table not migrated yet"
                logger.warning(
                    "Could not load the stored UPV session: %s", type(exc).__name__
                )
            if stored_row is not None:
                had_stored_session = True
                stored_session: Session | None = None
                try:
                    stored_session = session_box.open_session(
                        stored_row.sealed_session, stored_row.key_id
                    )
                except Exception as exc:  # the port promises None, never raise
                    logger.warning(
                        "Could not open the stored UPV session: %s", type(exc).__name__
                    )
                if stored_session is None:
                    stored_status = "unusable"
                else:
                    notify_session(stored_session)
                    marks["credentials"] = perf_counter()
                    try:
                        session_valid = stored_session_verifier.is_valid(stored_session)
                    except Exception as exc:
                        logger.warning(
                            "Could not verify the stored UPV session: %s",
                            type(exc).__name__,
                        )
                        session_valid = False
                    if not session_valid:
                        stored_status = "expired"
                    else:
                        snapshot = None
                        try:
                            snapshot = timing_table_client.fetch_groups(stored_session)
                        except Exception as exc:
                            logger.warning(
                                "Stored session table download failed: %s",
                                type(exc).__name__,
                            )
                        downloaded_ok = False
                        if (
                            snapshot is not None
                            and snapshot.failure is None
                            and snapshot.groups is not None
                        ):
                            try:
                                downloaded_ok = _has_authenticated_group(snapshot.groups)
                            except Exception as exc:
                                logger.warning(
                                    "Stored session table was unreadable: %s",
                                    type(exc).__name__,
                                )
                        if downloaded_ok and snapshot is not None and snapshot.groups is not None:
                            groups = snapshot.groups
                            using_stored_session = True
                            stored_status = "reused"
                            marks["fetch_done"] = perf_counter()
                        else:
                            # Expired mid-download, a failed/empty download,
                            # or the public table (all groups UNAVAILABLE):
                            # none of it may be cached as this user's
                            # schedule, so fall back to the password.
                            stored_status = "expired"
                            logger.warning(
                                "Stored UPV session did not return a usable activity table"
                            )
                            marks.pop("fetch_started", None)

        if not using_stored_session:
            try:
                credentials = credential_opener.open(job.sealed_credentials, job.key_id)
            except CredentialsUnavailable:
                marks["credentials"] = perf_counter()
                logger.warning("Could not unseal credentials for this refresh request")
                _finish(directory, request_id, ok=False, error_code="credentials_unavailable")
                return 1
            marks["credentials"] = perf_counter()

            if on_credentials_opened is not None:
                on_credentials_opened(credentials)

            # No bookings, no email: a refresh only reads the activity table.
            user_config = dataclasses.replace(config, credentials=credentials, email=None)

            try:
                groups = fetch_schedule(
                    user_config,
                    authenticator,
                    verifier,
                    notifier,
                    clock,
                    timing_table_client,
                    on_login_failure=login_failure.append,
                    on_session=capture_new_session,
                    # A one-off UPV 404/5xx on the activity table must not fail the
                    # refresh: retry the download twice (5s, 15s, via the injected
                    # clock) before reporting a fetch failure.
                    retry_delays_seconds=DEFAULT_RETRY_DELAYS_SECONDS,
                )
            except Exception as exc:  # one user's refresh must never crash the runner
                marks["fetch_done"] = perf_counter()
                logger.error("Unexpected error while refreshing: %s", type(exc).__name__)
                _finish(directory, request_id, ok=False, error_code="error")
                return 1
            marks["fetch_done"] = perf_counter()

        if groups is None:
            # Wrong UPV credentials are the user's to fix, so they must not read
            # as "the UPV is down, we will retry".
            reason = login_failure[0] if login_failure else ""
            error_code = "credentials_rejected" if reason in ("rejected", "blocked") else "fetch_failed"
            finished = _finish(directory, request_id, ok=False, error_code=error_code)
            if reason == "rejected":
                # The UPV rejected this user's password ("Login failed: ..." was
                # already notified by `authenticate`, and the request is closed
                # as failed above so the web shows the fix-your-credentials
                # message). Mark the stored password rejected so it is not sent
                # again (by a refresh or the Saturday batch) until the user
                # saves new credentials. That is not a system failure, so the
                # run exits 0 and `refresh.yml` stays green; only if closing the
                # request itself failed (a Supabase error) or the mark could
                # not be set is this a 1. A captcha/2FA block ("blocked") and
                # every system failure still return 1.
                marked = True
                try:
                    directory.mark_credentials_rejected(job.user_id, job.sealed_credentials)
                except Exception as exc:
                    logger.error(
                        "Could not mark the credentials as rejected: %s", type(exc).__name__
                    )
                    marked = False
                return 0 if finished and marked else 1
            return 1

        marks["save_started"] = perf_counter()
        try:
            directory.save_schedule(job.user_id, groups)
        except Exception as exc:  # the fetch worked but caching it did not: report a failed refresh
            marks["save_done"] = perf_counter()
            logger.error("Could not cache the schedule: %s", type(exc).__name__)
            _finish(directory, request_id, ok=False, error_code="error")
            return 1
        marks["save_done"] = perf_counter()

        if not _finish(directory, request_id, ok=True, error_code=None):
            return 1

        if not using_stored_session:
            # Store the session this login left behind for the next refresh,
            # only now that the schedule is cached and the request closed —
            # the web must not wait on it. Best effort: sealing or saving
            # failing (or the stored credentials having changed under us,
            # which the save reports as False) only logs a warning and never
            # changes the exit code. A stored session that did not validate
            # and could not be replaced above is deleted instead, so the
            # next refresh does not spend a check on it again.
            saved_new_session = False
            if session_box is not None and new_sessions:
                try:
                    sealed_new_session = session_box.seal_session(
                        new_sessions[-1], job.key_id
                    )
                    saved_new_session = directory.save_upv_session(
                        job.user_id,
                        job.sealed_credentials,
                        sealed_new_session,
                        job.key_id,
                    )
                    if not saved_new_session:
                        logger.warning(
                            "New UPV session was not stored: stored credentials changed"
                        )
                except Exception as exc:
                    logger.warning(
                        "Could not save the new UPV session: %s", type(exc).__name__
                    )
            if not saved_new_session and had_stored_session:
                try:
                    directory.delete_upv_session(job.user_id)
                except Exception as exc:
                    logger.warning(
                        "Could not delete the stale stored UPV session: %s",
                        type(exc).__name__,
                    )

        logger.info("Refresh finished: schedule cached")
        return 0
    finally:
        if stored_status is not None:
            logger.info("Stored UPV session: %s", stored_status)
        _log_refresh_timings(start, marks, perf_counter)


def _finish(directory: UserDirectory, request_id: str, *, ok: bool, error_code: str | None) -> bool:
    """Close the request without ever raising. Returns whether it was actually closed."""
    try:
        directory.finish_request(request_id, ok=ok, error_code=error_code)
    except Exception as exc:
        logger.error("Could not finish the refresh request: %s", type(exc).__name__)
        return False
    return True
