"""Use case: the Saturday multi-user batch (weekly-batch-booking spec).

Processes every user with a non-empty queue in one GitHub Actions run.
`BookSlotUseCase` is reused untouched, once per user, each in its own
thread, and every thread runs at the same time: all users wait for the
window and book in parallel, each with its own UPV session, so the last user
in the roster books as early as the first. Logins are the exception: they
happen well before the window, so they still go one at a time
(`_OneAtATimeLogin`), which keeps the CAS seeing exactly the login pattern
the batch has always had. A failure in one user's
thread — login rejected, an unsealable credential, an unexpected exception —
is recorded for that user only and never aborts the others (per-user
failure isolation). Each user's outcome is buffered (`BufferedNotifier`) and
only actually sent, one at a time, after every thread has joined, so SMTP
stays out of the booking window. The roster is read once at the start,
so each user's queue is re-read right before they book (see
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
from upv_auto.config import AppConfig
from upv_auto.domain.errors import CredentialsUnavailable
from upv_auto.domain.models import BookingTarget, Credentials, Session, UserRecord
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

# Approved copy for a user whose stored password was already rejected in an
# earlier run: this week no login is attempted at all, so the note says so
# (and that saving new credentials in the web re-enables booking).
CREDENTIALS_REJECTED_SKIP_NOTE = (
    "La UPV rechazó tu contraseña la última vez, así que esta semana no hemos entrado ni reservado. "
    "Cámbiala con el botón de la llave en la web y el próximo sábado volverá a reservar."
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

    notifiers: dict[str, BufferedNotifier] = {}
    all_ok = True
    lock = threading.Lock()
    login_lock = threading.Lock()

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
                login_lock=login_lock,
                directory=directory,
                credential_opener=credential_opener,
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
    # outside the booking window (design.md's "Notification" decision).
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


class BufferedNotifier:
    """Buffers `notify()` calls instead of sending them immediately.

    One per user during the batch: SMTP must stay out of the booking window
    (design.md's "Notification" decision), so each user's outcome is buffered
    here and the real send happens once, after every thread has joined.
    """

    def __init__(self) -> None:
        self.messages: list[str] = []

    def notify(self, text: str) -> None:
        self.messages.append(text)

    def combined(self) -> str:
        """All buffered messages, most recent last, joined for a single email."""
        return "\n\n".join(self.messages)


class _OneAtATimeLogin:
    """Wraps a user's authenticator and verifier so no two users log in at once.

    The batch books in parallel, but logins (CAS form, then the session
    check) take a shared lock: the CAS never sees several logins at the same
    moment from the runner's IP, only the one-after-another pattern it has
    always seen. The lock is held only for each request, never across the
    retry waits, so one user's failing login never holds up the others.
    """

    def __init__(self, authenticator: Authenticator, verifier: SessionVerifier, lock: threading.Lock) -> None:
        self._authenticator = authenticator
        self._verifier = verifier
        self._lock = lock

    def login(self, credentials: Credentials) -> Session:
        with self._lock:
            return self._authenticator.login(credentials)

    def is_valid(self, session: Session) -> bool:
        with self._lock:
            return self._verifier.is_valid(session)


def _process_user(
    user: UserRecord,
    index: int,
    total: int,
    *,
    notifier: BufferedNotifier,
    config: AppConfig,
    login_lock: threading.Lock,
    directory: UserDirectory,
    credential_opener: CredentialOpener,
    clock: Clock,
    authenticator_factory: AuthenticatorFactory,
    verifier_factory: VerifierFactory,
    table_client_factory: TableClientFactory,
    run_id: str,
    skip_wait: bool,
    on_credentials_opened: OnCredentialsOpened | None,
) -> bool:
    """Process one user end to end. Always tries to record a result; never raises.

    Returns False only for a failure of the system, which makes the run exit
    non-zero: an unexpected exception, a result that cannot be recorded (e.g. a
    Supabase error), or a booking that UPV's unavailability prevented. What
    happened *to the user* (rejected or unreadable credentials — including a
    stored password already rejected in an earlier run, which is skipped
    without unsealing it or logging in — a sanction, a group that is full or
    hidden by a holiday) is recorded and emailed to them but returns True:
    the run stays green.

    `label` names the user only as an opaque index (platform-operations
    spec's "Public Log Hygiene"): logs never carry `user.user_id` or
    `user.email` directly.
    """
    label = f"user {index}/{total}"
    status = "error"
    ok = False

    try:
        if user.credentials_rejected:
            # The CAS already refused this exact stored password in an earlier
            # run: do not unseal it or send another login against it. The user
            # saving new credentials in the web clears the mark, so the next
            # run processes them normally again.
            logger.warning("%s: credentials already rejected; skipping login", label)
            status = "credentials_rejected"
            ok = True  # the user's own fixable outcome, not a system failure
            notifier.notify(CREDENTIALS_REJECTED_SKIP_NOTE)
        else:
            credentials = credential_opener.open(user.sealed_credentials, user.key_id)
            if on_credentials_opened is not None:
                on_credentials_opened(credentials)

            user_config = dataclasses.replace(
                config, credentials=credentials, bookings=user.bookings, email=None
            )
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
                login = _OneAtATimeLogin(
                    authenticator_factory(user_config), verifier_factory(user_config), login_lock
                )
                use_case = BookSlotUseCase(
                    authenticator=login,
                    verifier=login,
                    table_client=table_client,
                    notifier=notifier,
                    clock=clock,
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
                    status = "credentials_rejected"
                    try:
                        # Stop this password being sent again next week (and in
                        # refreshes): mark it rejected as long as the stored
                        # row still holds the sealed value just refused.
                        directory.mark_credentials_rejected(user.user_id, user.sealed_credentials)
                    except Exception as exc:
                        logger.error(
                            "%s: could not mark the credentials as rejected: %s",
                            label,
                            type(exc).__name__,
                        )
                        ok = False  # the protection is not in place: a system failure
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

    logger.info("%s: finished with status %s", label, status)
    try:
        directory.record_result(user.user_id, run_id, status, notifier.combined())
    except Exception as exc:  # the booking already happened; losing its record is still a failed run
        logger.error("%s: could not record the result: %s", label, type(exc).__name__)
        return False
    return ok
