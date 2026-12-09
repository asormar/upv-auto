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


class LoginLandingVerifier:
    """Accepts every session: the login itself was the session check.

    `HttpxCasAuthenticator` only returns a Session after following the CAS
    redirect back to the page it started from (`entry_url`, or the activity
    table when the refresh tries that first) and landing off cas.upv.es with
    a status below 400, which is what `HttpxSessionVerifier` checks
    (`session_check_url` equals `entry_url` in config.yaml). The
    refresh uses this instead of re-downloading that page, saving about 1.4 s
    per refresh. If the session were somehow bad, the table download reports
    it as an expired session and the refresh fails cleanly, so nothing is
    ever saved from a bad session.
    """

    def is_valid(self, session: Session) -> bool:
        return True
