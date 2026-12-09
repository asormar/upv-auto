"""Use case: refresh one user's cached schedule (schedule-refresh spec).

Runs once per claimed `refresh_requests` row: unseal that user's own
credentials, log in, fetch the UPV activity table, cache the result, and
mark the request `done` or `failed`. Reused by the `refresh` CLI command,
invoked by `refresh.yml` with only the opaque `request_id` GitHub Actions
input that `supabase/functions/refresh/index.ts` dispatches (design.md's
"Refresh dispatch" decision) — this use case never receives a user id or
email as an argument; it learns both from
`directory.claim_request(request_id)`.
"""

from __future__ import annotations

import dataclasses
import logging
from typing import Callable

from upv_auto.app.fetch_schedule import DEFAULT_RETRY_DELAYS_SECONDS, fetch_schedule
from upv_auto.config import AppConfig
from upv_auto.domain.errors import CredentialsUnavailable
from upv_auto.domain.models import Credentials
from upv_auto.ports import (
    ActivityTableClient,
    Authenticator,
    Clock,
    CredentialOpener,
    Notifier,
    SessionVerifier,
    UserDirectory,
)

logger = logging.getLogger(__name__)

OnCredentialsOpened = Callable[[Credentials], None]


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
    """
    try:
        job = directory.claim_request(request_id)
    except CredentialsUnavailable:
        # Signed up, no UPV credentials saved yet (the sign-in refresh can
        # reach this before the credentials form is submitted). Close the
        # request so the web stops showing a pending refresh.
        logger.warning("No stored credentials for this refresh request")
        _finish(directory, request_id, ok=False, error_code="credentials_unavailable")
        return 1
    except Exception as exc:  # e.g. a PostgREST error: the request is still ours to close
        logger.error("Could not claim the refresh request: %s", type(exc).__name__)
        _finish(directory, request_id, ok=False, error_code="error")
        return 1
    if job is None:
        logger.error("Refresh request not found or already finished")
        return 1

    try:
        credentials = credential_opener.open(job.sealed_credentials, job.key_id)
    except CredentialsUnavailable:
        logger.warning("Could not unseal credentials for this refresh request")
        _finish(directory, request_id, ok=False, error_code="credentials_unavailable")
        return 1

    if on_credentials_opened is not None:
        on_credentials_opened(credentials)

    # No bookings, no email: a refresh only reads the activity table.
    user_config = dataclasses.replace(config, credentials=credentials, email=None)

    login_failure: list[str] = []

    try:
        groups = fetch_schedule(
            user_config,
            authenticator,
            verifier,
            notifier,
            clock,
            table_client,
            on_login_failure=login_failure.append,
            # A one-off UPV 404/5xx on the activity table must not fail the
            # refresh: retry the download twice (5s, 15s, via the injected
            # clock) before reporting a fetch failure.
            retry_delays_seconds=DEFAULT_RETRY_DELAYS_SECONDS,
        )
    except Exception as exc:  # one user's refresh must never crash the runner
        logger.error("Unexpected error while refreshing: %s", type(exc).__name__)
        _finish(directory, request_id, ok=False, error_code="error")
        return 1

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
            # message). That is not a system failure, so the run exits 0 and
            # `refresh.yml` stays green; only if closing the request itself
            # failed (a Supabase error) is this a 1. A captcha/2FA block
            # ("blocked") and every system failure still return 1.
            return 0 if finished else 1
        return 1

    try:
        directory.save_schedule(job.user_id, groups)
    except Exception as exc:  # the fetch worked but caching it did not: report a failed refresh
        logger.error("Could not cache the schedule: %s", type(exc).__name__)
        _finish(directory, request_id, ok=False, error_code="error")
        return 1

    if not _finish(directory, request_id, ok=True, error_code=None):
        return 1
    logger.info("Refresh finished: schedule cached")
    return 0


def _finish(directory: UserDirectory, request_id: str, *, ok: bool, error_code: str | None) -> bool:
    """Close the request without ever raising. Returns whether it was actually closed."""
    try:
        directory.finish_request(request_id, ok=ok, error_code=error_code)
    except Exception as exc:
        logger.error("Could not finish the refresh request: %s", type(exc).__name__)
        return False
    return True
