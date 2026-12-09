"""Tests for `adapters.httpx_session`'s verifiers."""

from __future__ import annotations

import httpx

from upv_auto.adapters.httpx_session import HttpxSessionVerifier, LoginLandingVerifier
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
