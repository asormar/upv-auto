"""Ports: the interfaces the application core depends on.

Adapters implement these Protocols; the application layer (app/) only ever
talks to these shapes, never to a concrete adapter class.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from upv_auto.domain.models import (
    BookingTarget,
    Credentials,
    GroupAvailability,
    RefreshJob,
    Session,
    StoredUpvSession,
    TableSnapshot,
    UserRecord,
)


class Authenticator(Protocol):
    def login(self, credentials: Credentials) -> Session: ...


class SessionVerifier(Protocol):
    def is_valid(self, session: Session) -> bool: ...


class ActivityTableClient(Protocol):
    def fetch_groups(self, session: Session) -> TableSnapshot: ...

    def follow_booking(self, session: Session, group: GroupAvailability) -> TableSnapshot: ...


class Notifier(Protocol):
    def notify(self, text: str) -> None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...

    def sleep(self, seconds: float) -> None: ...


class UserDirectory(Protocol):
    """Multi-user persistence: the Supabase-backed roster, results, and refresh jobs.

    Implemented by `adapters.supabase_rest`, with the service-role key.
    """

    def roster(self) -> list[UserRecord]:
        """Every user with a non-empty booking queue, for this week's batch."""
        ...

    def current_bookings(self, user_id: str) -> list[BookingTarget]:
        """What to book for one user right now, their group's hours included (empty if nothing).

        Raises on a transport error or unparseable data; the batch then falls
        back to the roster snapshot.
        """
        ...

    def record_result(self, user_id: str, run_id: str, status: str, summary: str) -> None:
        """Record one user's outcome for this batch run."""
        ...

    def mark_credentials_rejected(self, user_id: str, sealed: str) -> bool:
        """Mark the user's stored UPV credentials as rejected by the CAS.

        The mark only lands while the stored row still holds this exact
        `sealed` value: if the user has already saved new credentials, nothing
        is marked and this returns False. Returns True when the mark was set —
        from then on the stored password must not be sent to the CAS again
        until the user saves different credentials.
        """
        ...

    def claim_request(self, request_id: str) -> RefreshJob | None:
        """Load the job data for an already-claimed schedule-refresh request."""
        ...

    def save_schedule(self, user_id: str, groups: dict[str, GroupAvailability]) -> None:
        """Cache a user's freshly fetched activity groups."""
        ...

    def finish_request(self, request_id: str, ok: bool, error_code: str | None) -> None:
        """Mark a refresh request `done` or `failed`."""
        ...

    def load_upv_session(self, user_id: str) -> StoredUpvSession | None:
        """Load one user's sealed UPV session, or None if none was stored.

        Raises on a transport error or unparseable data (including a missing
        table before the `upv_sessions` migration is applied): the refresh
        treats any such failure as "no stored session" and falls back to a
        password login, so this must never crash a refresh.
        """
        ...

    def save_upv_session(
        self, user_id: str, sealed_credentials: str, sealed_session: str, key_id: str
    ) -> bool:
        """Store a freshly sealed UPV session for reuse by later refreshes.

        The save only lands while the user's stored credentials are still
        exactly `sealed_credentials` and not marked rejected (the
        `save_upv_session()` RPC enforces that atomically): if the user has
        saved different credentials in the meantime, nothing is stored and
        this returns False. Raises on a transport error.
        """
        ...

    def delete_upv_session(self, user_id: str) -> None:
        """Delete one user's stored UPV session, if any. Raises on a transport error."""
        ...


class CredentialOpener(Protocol):
    """Unseals credentials sealed in the browser (see `web/src/seal.ts`)."""

    def open(self, sealed: str, key_id: str) -> Credentials:
        """Return the unsealed credentials, or raise `CredentialsUnavailable`."""
        ...


class UpvSessionBox(Protocol):
    """Seals and opens a stored UPV session with the credential key pair.

    The refresh runner seals the session a password login leaves behind and
    opens it on a later refresh, always under the `key_id` of that user's
    stored credentials. `open_session` never raises: an unknown key, corrupt
    ciphertext or a malformed payload all read as "no stored session" (None),
    so a stored session can only ever *replace* a password login, never
    break one. `seal_session` may raise `CredentialsUnavailable` for an
    unusable key; saving a session is best effort and its caller swallows
    that.
    """

    def seal_session(self, session: Session, key_id: str) -> str:
        """Seal a fresh login `Session` for storage under `key_id`."""
        ...

    def open_session(self, sealed_session: str, key_id: str) -> Session | None:
        """Open a stored sealed session, or None if it cannot be used."""
        ...
