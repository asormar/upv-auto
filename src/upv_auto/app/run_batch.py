"""Use case: the Saturday multi-user batch (weekly-batch-booking spec).

Processes every user with a non-empty queue in one GitHub Actions run.
`BookSlotUseCase` is reused untouched, once per user, each in its own
thread; `TurnScheduler`/`TurnTakingClock` (see `app.turns`) make sure no two
users ever interact with UPV at the same time. A failure in one user's
thread — login rejected, an unsealable credential, an unexpected exception —
is recorded for that user only and never aborts the others (per-user
failure isolation). Each user's outcome is buffered (`BufferedNotifier`) and
only actually sent, one at a time, after every thread has joined, so SMTP
stays out of the turn-taking window. The roster is read once at the start,
so each user's queue is re-read right before their booking turn (see
`QUEUE_REREAD_LEAD_SECONDS`); a user who cleared it meanwhile books nothing
and is recorded as `booked` (nothing left to get), the closest allowed status.
"""

from __future__ import annotations

import dataclasses
import logging
import threading
from contextlib import AbstractContextManager
from typing import Callable

from upv_auto.app.book_slot import BookSlotUseCase, FailureKind
from upv_auto.app.turns import BufferedNotifier, TurnScheduler, TurnTakingClock
from upv_auto.config import AppConfig
from upv_auto.domain.errors import CredentialsUnavailable
from upv_auto.domain.models import BookingTarget, Credentials, UserRecord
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

AuthenticatorFactory = Callable[[AppConfig], Authenticator]
VerifierFactory = Callable[[AppConfig], SessionVerifier]
TableClientFactory = Callable[[AppConfig], AbstractContextManager[ActivityTableClient]]
NotifierFactory = Callable[[UserRecord], Notifier]
OnCredentialsOpened = Callable[[Credentials], None]

CREDENTIALS_REJECTED_NOTE = (
    "UPV rejected your username or password, so nothing was booked. "
    "Please update your UPV credentials in the web app; the booking was not retried."
)


def run_batch(
    config: AppConfig,
    directory: UserDirectory,
    credential_opener: CredentialOpener,
    authenticator_factory: AuthenticatorFactory,
    verifier_factory: VerifierFactory,
    table_client_factory: TableClientFactory,
    notifier_factory: NotifierFactory,
    clock: Clock,
    run_id: str,
    *,
    skip_wait: bool = False,
    on_credentials_opened: OnCredentialsOpened | None = None,
) -> int:
    """Run the batch. Returns 1 only if the system failed for some user, else 0.

    A user who ends up with less than they queued (rejected credentials, a full
    or holiday-hidden group, a sanction) is their own result, recorded and
    emailed, not a failed run. See `_process_user` for what counts as a system
    failure.

    `on_credentials_opened` is called the moment a user's credentials are
    unsealed (before any login attempt) — the CLI uses it to register the
    plaintext with `RedactingFilter` and emit GitHub Actions `::add-mask::`
    lines, keeping this use case free of any adapter import.
    """
    roster = directory.roster()
    total = len(roster)
    if total == 0:
        logger.info("Batch roster is empty: nothing to do")
        return 0

    scheduler = TurnScheduler([user.user_id for user in roster])
    notifiers: dict[str, BufferedNotifier] = {}
    all_ok = True
    lock = threading.Lock()

    def worker(user: UserRecord, index: int) -> None:
        nonlocal all_ok
        notifier = BufferedNotifier()
        ok = False
        try:
            ok = _process_user(
                user,
                index,
                total,
                notifier=notifier,
                config=config,
                directory=directory,
                credential_opener=credential_opener,
                scheduler=scheduler,
                clock=clock,
                authenticator_factory=authenticator_factory,
                verifier_factory=verifier_factory,
                table_client_factory=table_client_factory,
                run_id=run_id,
                skip_wait=skip_wait,
                on_credentials_opened=on_credentials_opened,
            )
        except Exception as exc:  # last resort: a crashed worker is a system failure
            logger.error("user %d/%d: worker crashed: %s", index, total, type(exc).__name__)
        with lock:
            notifiers[user.user_id] = notifier
            if not ok:
                all_ok = False

    threads = [
        threading.Thread(target=worker, args=(user, index))
        for index, user in enumerate(roster, start=1)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    # SMTP happens here, sequentially, one real send per user, entirely
    # outside the turn-taking window (design.md's "Notification" decision).
    for index, user in enumerate(roster, start=1):
        buffered = notifiers.get(user.user_id)
        if buffered is None:
            logger.error("user %d/%d: no outcome to email", index, total)
            continue
        try:
            notifier_factory(user).notify(buffered.combined())
        except Exception as exc:  # a failed send must not hide the others
            logger.error("Failed to send the batch email for one user: %s", type(exc).__name__)

    return 0 if all_ok else 1


def _process_user(
    user: UserRecord,
    index: int,
    total: int,
    *,
    notifier: BufferedNotifier,
    config: AppConfig,
    directory: UserDirectory,
    credential_opener: CredentialOpener,
    scheduler: TurnScheduler,
    clock: Clock,
    authenticator_factory: AuthenticatorFactory,
    verifier_factory: VerifierFactory,
    table_client_factory: TableClientFactory,
    run_id: str,
    skip_wait: bool,
    on_credentials_opened: OnCredentialsOpened | None,
) -> bool:
    """Process one user's turn end to end. Always tries to record a result; never raises.

    Returns False only for a failure of the system, which makes the run exit
    non-zero: an unexpected exception, a result that cannot be recorded (e.g. a
    Supabase error), or a booking that UPV's unavailability prevented. What
    happened *to the user* (rejected or unreadable credentials, a sanction, a
    group that is full or hidden by a holiday) is recorded and emailed to them
    but returns True: the run stays green.

    `label` names the user only as an opaque index (platform-operations
    spec's "Public Log Hygiene"): logs never carry `user.user_id` or
    `user.email` directly.
    """
    label = f"user {index}/{total}"
    status = "error"
    ok = False

    try:
        credentials = credential_opener.open(user.sealed_credentials, user.key_id)
        if on_credentials_opened is not None:
            on_credentials_opened(credentials)

        user_config = dataclasses.replace(
            config, credentials=credentials, bookings=user.bookings, email=None
        )
        turn_clock = TurnTakingClock(user.user_id, scheduler, clock)

        def refresh_bookings() -> list[BookingTarget] | None:
            # The roster is a snapshot from batch start, but the web autosaves
            # every queue edit: re-read just before this user books. Booking
            # the old queue beats not booking, so any failure keeps the snapshot.
            try:
                fresh = directory.current_bookings(user.user_id)
            except Exception as exc:
                logger.warning(
                    "%s: could not re-read the queue (%s); using the batch-start snapshot",
                    label,
                    type(exc).__name__,
                )
                return None
            logger.info(
                "%s: queue re-read, %s",
                label,
                "unchanged" if fresh == user.bookings else "changed since the batch started",
            )
            return fresh

        with table_client_factory(user_config) as table_client:
            authenticator = authenticator_factory(user_config)
            verifier = verifier_factory(user_config)

            # The turn is acquired here (covers login too) and released
            # internally by `turn_clock.sleep()` for the rest of the run.
            scheduler.acquire(user.user_id)
            use_case = BookSlotUseCase(
                authenticator=authenticator,
                verifier=verifier,
                table_client=table_client,
                notifier=notifier,
                clock=turn_clock,
                config=user_config,
                refresh_bookings=refresh_bookings,
            )
            exit_code = use_case.execute(skip_wait=skip_wait)

        if exit_code == 0:
            status = "booked"
            ok = True
        else:
            # Not booking everything is the user's own result unless the
            # system failed (UPV down/blocking us, a table that kept erroring):
            # only that makes the run red.
            status = "incomplete"
            ok = use_case.failure_kind is not FailureKind.SYSTEM
            if use_case.login_rejected:
                logger.warning("%s: UPV rejected the credentials; not retrying", label)
                notifier.notify(CREDENTIALS_REJECTED_NOTE)
    except CredentialsUnavailable:
        logger.warning("%s: credentials unavailable, skipping", label)
        status = "credentials_unavailable"
        ok = True  # the user must re-enter them: a result for them, not a system failure
        notifier.notify(
            "Could not unseal your UPV credentials (unknown or rotated key). "
            "Please re-enter them."
        )
    except Exception as exc:  # per-user isolation: one bad user must not abort the batch
        logger.error("%s: unexpected error: %s", label, type(exc).__name__)
        status = "error"
        notifier.notify(f"Unexpected error while processing your booking: {type(exc).__name__}.")
    finally:
        # Always leave the rotation, whether or not this user ever acquired
        # a turn — otherwise a user who fails before `scheduler.acquire()`
        # would permanently block whoever is queued behind them.
        scheduler.finish(user.user_id)

    logger.info("%s: finished with status %s", label, status)
    try:
        directory.record_result(user.user_id, run_id, status, notifier.combined())
    except Exception as exc:  # the booking already happened; losing its record is still a failed run
        logger.error("%s: could not record the result: %s", label, type(exc).__name__)
        return False
    return ok
