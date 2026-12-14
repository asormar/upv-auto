"""Tests for `adapters.httpx_session`'s verifiers."""

from __future__ import annotations

import httpx

from upv_auto.adapters.httpx_session import (
    HttpxSessionVerifier,
    LoginLandingVerifier,
    StrictHttpxSessionVerifier,
)
from upv_auto.domain.models import Session

SESSION = Session(cookies=[], user_agent="test-agent")


def test_login_landing_verifier_trusts_the_login_without_any_request():
    assert LoginLandingVerifier().is_valid(SESSION) is True


def test_session_verifier_rejects_a_redirect_to_the_cas():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "intranet.example.test":
            return httpx.Response(302, headers={"Location": "https://cas.upv.es/login"})
        return httpx.Response(200, text="login form")

    verifier = HttpxSessionVerifier(
        "https://intranet.example.test/portal",
        transport=httpx.MockTransport(handler),
    )
    assert verifier.is_valid(SESSION) is False


def test_session_verifier_uses_the_transport_it_is_given():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, text="portal")

    verifier = HttpxSessionVerifier(
        "https://intranet.example.test/portal",
        transport=httpx.MockTransport(handler),
    )

    assert verifier.is_valid(SESSION) is True
    assert [str(request.url) for request in seen] == ["https://intranet.example.test/portal"]


# -- StrictHttpxSessionVerifier (stored sessions only) ------------------------

PORTAL = "https://intranet.example.test/portal"


def _strict_verifier(handler) -> StrictHttpxSessionVerifier:
    return StrictHttpxSessionVerifier(PORTAL, transport=httpx.MockTransport(handler))


def test_strict_verifier_accepts_a_direct_200():
    verifier = _strict_verifier(lambda request: httpx.Response(200, text="portal"))

    assert verifier.is_valid(SESSION) is True


def test_strict_verifier_accepts_a_redirect_chain_that_never_touches_cas():
    def handler(request: httpx.Request) -> httpx.Response:
        if "ticket=" in str(request.url):
            return httpx.Response(200, text="portal")
        return httpx.Response(302, headers={"Location": f"{PORTAL}?ticket=ST-1"})

    assert _strict_verifier(handler).is_valid(SESSION) is True


def test_strict_verifier_rejects_a_cas_round_trip_even_when_it_ends_in_200():
    # The trap the strict check exists for: the stored cookies are ignored,
    # the entry page bounces through cas.upv.es, the CAS issues a fresh
    # ticket and the final page loads — the loose verifier (Saturday
    # batch) calls that valid, the strict one must not, because the
    # *stored* cookies are what failed.
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == PORTAL:
            return httpx.Response(302, headers={"Location": "https://cas.upv.es/login?service=x"})
        if url.startswith("https://cas.upv.es/login"):
            return httpx.Response(302, headers={"Location": f"{PORTAL}?ticket=ST-1"})
        if url.startswith(f"{PORTAL}?ticket="):
            return httpx.Response(200, text="portal")
        return httpx.Response(404)  # pragma: no cover - defensive

    assert _strict_verifier(handler).is_valid(SESSION) is False
    loose = HttpxSessionVerifier(PORTAL, transport=httpx.MockTransport(handler))
    assert loose.is_valid(SESSION) is True


def test_strict_verifier_rejects_ending_on_the_cas():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "cas.upv.es":
            return httpx.Response(200, text="login form")
        return httpx.Response(302, headers={"Location": "https://cas.upv.es/login"})

    assert _strict_verifier(handler).is_valid(SESSION) is False


def test_strict_verifier_rejects_an_error_status_and_a_network_failure():
    assert _strict_verifier(lambda request: httpx.Response(500)).is_valid(SESSION) is False

    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    assert _strict_verifier(broken).is_valid(SESSION) is False
