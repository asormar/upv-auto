"""Tests for `adapters.httpx_session`'s verifiers."""

from __future__ import annotations

import httpx

from upv_auto.adapters.httpx_session import HttpxSessionVerifier, LoginLandingVerifier
from upv_auto.domain.models import Session

SESSION = Session(cookies=[], user_agent="test-agent")


def test_login_landing_verifier_trusts_the_login_without_any_request():
    assert LoginLandingVerifier().is_valid(SESSION) is True


def test_session_verifier_rejects_a_redirect_to_the_cas(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "intranet.example.test":
            return httpx.Response(302, headers={"Location": "https://cas.upv.es/login"})
        return httpx.Response(200, text="login form")

    import upv_auto.adapters.httpx_session as module

    real_build = module.build_client
    monkeypatch.setattr(
        module, "build_client", lambda session: real_build(session, transport=httpx.MockTransport(handler))
    )

    verifier = HttpxSessionVerifier("https://intranet.example.test/portal")
    assert verifier.is_valid(SESSION) is False
