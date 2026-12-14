"""Use case: log in and read the configured activity's weekly group table.

Returns the parsed groups so callers can print them (`list_groups`) or serve
them (the web adapter). Failures are logged and notified here, and reported to
the caller as `None`.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from upv_auto.app.authenticate import authenticate
from upv_auto.config import AppConfig
from upv_auto.domain.models import BookingOutcome, GroupAvailability, Session
from upv_auto.ports import ActivityTableClient, Authenticator, Clock, Notifier, SessionVerifier

logger = logging.getLogger(__name__)

# Waits between activity-table fetch attempts, for callers that opt in to
# retrying (the schedule refresh does; interactive callers do not). A transient
# UPV 404/5xx (mapped to `BookingOutcome.ERROR` by the HTTP adapter, like a
# network error) is given two more chances after 5s and 15s before the fetch
# is reported as failed. Mirrors `app.authenticate`'s retry pattern: log each
# attempt, sleep through the injected clock, notify only once at the end.
DEFAULT_RETRY_DELAYS_SECONDS: tuple[float, ...] = (5.0, 15.0)


def fetch_schedule(
    config: AppConfig,
    authenticator: Authenticator,
    verifier: SessionVerifier,
    notifier: Notifier,
    clock: Clock,
    table_client: ActivityTableClient,
    *,
    on_login_failure: Callable[[str], None] | None = None,
    on_session: Callable[[Session], None] | None = None,
    retry_delays_seconds: tuple[float, ...] = (),
) -> dict[str, GroupAvailability] | None:
    """Log in and fetch the activity table, or return None if that failed.

    `on_login_failure` is passed straight to `authenticate`, so a caller can
    distinguish credentials the UPV rejected from the UPV being down.

    `on_session`, when given, is called once with the verified login session
    before the table is downloaded: a caller that needs the session itself
    (the refresh stores it for the next refresh, and registers its cookie
    values for log hygiene) gets it here instead of a changed return type.
    Callers that pass nothing (`list_groups`, the web adapter) are
    unaffected.

    `retry_delays_seconds` holds the waits between fetch attempts: with
    `(5.0, 15.0)` the table download is tried 3 times in total, sleeping on the
    injected `clock` between attempts. The default (no retries) keeps the
    interactive callers (`list_groups`, the web adapter) exactly as they were.
    Only `BookingOutcome.ERROR` snapshots (HTTP 4xx/5xx, network errors) are
    retried; a session that expired mid-fetch is not, since re-downloading
    with the same session cannot fix it. A failure is notified once, after
    the final attempt.
    """
    session = authenticate(
        config.credentials, authenticator, verifier, notifier, clock, on_failure=on_login_failure
    )
    if session is None:
        return None

    if on_session is not None:
        on_session(session)

    max_attempts = len(retry_delays_seconds) + 1
    for attempt in range(1, max_attempts + 1):
        snapshot = table_client.fetch_groups(session)

        if snapshot.failure is BookingOutcome.SESSION_EXPIRED:
            logger.error("Session expired while fetching the activity table")
            notifier.notify("Session expired while fetching the activity table.")
            return None

        if snapshot.failure is BookingOutcome.ERROR:
            if attempt < max_attempts:
                logger.warning(
                    "Fetch attempt %d/%d failed (%s); retrying in %.0fs",
                    attempt,
                    max_attempts,
                    snapshot.message,
                    retry_delays_seconds[attempt - 1],
                )
                clock.sleep(retry_delays_seconds[attempt - 1])
                continue
            logger.error("Failed to fetch activity table: %s", snapshot.message)
            notifier.notify(f"Failed to fetch activity table: {snapshot.message}")
            return None

        return snapshot.groups

    return None  # pragma: no cover - the loop always returns
