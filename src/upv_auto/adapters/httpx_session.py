"""httpx adapters: build an authenticated client from a Session, and verify sessions."""

from __future__ import annotations

import httpx

from upv_auto.domain.models import Session

DEFAULT_TIMEOUT = httpx.Timeout(10.0, connect=5.0)


def build_client(
    session: Session,
    *,
    timeout: httpx.Timeout = DEFAULT_TIMEOUT,
    transport: httpx.BaseTransport | None = None,
) -> httpx.Client:
    """Build an httpx.Client carrying the cookies and user agent from a login Session.

    `transport` is injectable for tests (e.g. `httpx.MockTransport`); left as
    `None` it falls back to httpx's normal network transport.
    """
    client = httpx.Client(
        headers={"User-Agent": session.user_agent},
        timeout=timeout,
        follow_redirects=True,
        transport=transport,
    )
    for cookie in session.cookies:
        client.cookies.set(
            cookie["name"],
            cookie["value"],
            domain=cookie.get("domain") or "",
            path=cookie.get("path") or "/",
        )
    return client


class HttpxSessionVerifier:
    """Checks that a session is still authenticated by hitting a known UPV page."""

    def __init__(
        self,
        session_check_url: str,
        *,
        cas_host: str = "cas.upv.es",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._session_check_url = session_check_url
        self._cas_host = cas_host
        self._transport = transport

    def is_valid(self, session: Session) -> bool:
        with build_client(session, transport=self._transport) as client:
            try:
                response = client.get(self._session_check_url)
            except httpx.HTTPError:
                return False

        if response.status_code >= 400:
            return False
        return httpx.URL(str(response.url)).host != self._cas_host


class StrictHttpxSessionVerifier:
    """Checks a *stored* session the strict way: no hop may pass through CAS.

    `HttpxSessionVerifier` only looks at where the check ends up, which is
    right for the Saturday batch (it checks a login it just made). A stored
    session is different: if the entry page bounces the request through
    `cas.upv.es` and the CAS hands out a fresh ticket on the way back, the
    final page loads fine and the loose check would call the stored cookies
    valid — but those cookies are exactly what did *not* work, and the
    activity table would then serve its public, logged-out version. So a
    stored session is valid only when the final response is below 400 and
    neither any redirect hop (`response.history`) nor the final URL is the
    CAS host. The cookies a CAS round-trip may set along the way are
    discarded, never adopted: only the stored ones get to fetch the table.

    The activity table itself is never used for this check: it answers 200
    without any session (every group UNAVAILABLE, no ENROLLED), so it
    cannot tell a live session from a dead one.
    """

    def __init__(
        self,
        session_check_url: str,
        *,
        cas_host: str = "cas.upv.es",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._session_check_url = session_check_url
        self._cas_host = cas_host
        self._transport = transport

    def is_valid(self, session: Session) -> bool:
        with build_client(session, transport=self._transport) as client:
            try:
                response = client.get(self._session_check_url)
            except httpx.HTTPError:
                return False

        if response.status_code >= 400:
            return False
        hops = [httpx.URL(str(hop.url)).host for hop in response.history]
        hops.append(httpx.URL(str(response.url)).host)
        return self._cas_host not in hops


class LoginLandingVerifier:
    """Accepts every session: the login itself was the session check.

    `HttpxCasAuthenticator` only returns a Session after following the CAS
    redirect back to `entry_url` and landing off cas.upv.es with a status
    below 400, which is exactly what `HttpxSessionVerifier` checks, on the
    same page (`session_check_url` equals `entry_url` in config.yaml). The
    refresh uses this instead of re-downloading that page, saving about 1.4 s
    per refresh. If the session were somehow bad, the table download reports
    it as an expired session and the refresh fails cleanly, so nothing is
    ever saved from a bad session.
    """

    def is_valid(self, session: Session) -> bool:
        return True
