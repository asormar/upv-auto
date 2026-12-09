"""Tests for the httpx CAS authenticator, against the saved anonymous CAS form
and a simulated CAS (httpx.MockTransport). No real login is performed."""

from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import parse_qs, quote

import httpx
import pytest

from upv_auto.adapters.httpx_cas_auth import (
    CasFormNotRecognized,
    FallbackAuthenticator,
    HttpxCasAuthenticator,
)
from upv_auto.adapters.httpx_session import build_client
from upv_auto.adapters.upv_urls import activity_table_url
from upv_auto.domain.errors import (
    AuthenticationBlocked,
    AuthenticationFailed,
    AuthenticationUnavailable,
)
from upv_auto.domain.models import Activity, Credentials, Session

FORM_HTML = (Path(__file__).parent / "fixtures" / "cas_login_form.html").read_text(encoding="utf-8")
ENTRY = "https://intranet.upv.es/pls/soalu/est_intranet.Ni_portal_n?P_IDIOMA=c"
CAS_LOGIN = "https://cas.upv.es/cas/login?service=https%3A%2F%2Fwww.upv.es%2Fpls%2Fsoalu%2Fsic_intracas.app_intranet%3FP_CUA%3Dmiupv"
USER = "sentinel_user_42"
PASSWORD = "S3ntinel!Pass"
CREDENTIALS = Credentials(USER, PASSWORD)

ACTIVITY = Activity(campus="V", tipoact="6894", codacti="21948")
TABLE_URL = activity_table_url(ACTIVITY)
TABLE_HTML = "<html><body>activity table</body></html>"
CAS_LOGIN_TABLE = "https://cas.upv.es/cas/login?service=" + quote(TABLE_URL, safe="")

ERROR_FORM = FORM_HTML.replace(
    '<div class="form-wrapper">',
    '<div class="form-wrapper"><div class="alert alert-danger" id="msg">'
    "Credenciales no válidas.</div>",
    1,
)
assert ERROR_FORM != FORM_HTML


class FakeCas:
    """A just-enough CAS: entry redirect, form, POST handling, ticket redirect."""

    def __init__(self, *, post_response=None, form_html: str = FORM_HTML, entry_status=None) -> None:
        self.requests: list[httpx.Request] = []
        self.posted: dict[str, list[str]] | None = None
        self._post_response = post_response
        self._form_html = form_html
        self._entry_status = entry_status

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = str(request.url)
        if request.method == "GET" and url == ENTRY:
            if self._entry_status:
                return httpx.Response(self._entry_status)
            return httpx.Response(
                302,
                headers={"location": CAS_LOGIN, "set-cookie": "UPV_IDIOMA=c; Domain=.upv.es; Path=/"},
            )
        if request.method == "GET" and url == CAS_LOGIN:
            return httpx.Response(200, html=self._form_html)
        if request.method == "POST" and url == "https://cas.upv.es/cas/login":
            self.posted = parse_qs(request.content.decode(), keep_blank_values=True)
            if self._post_response is not None:
                return self._post_response(request)
            return httpx.Response(
                302, headers={"location": "https://www.upv.es/pls/x?ticket=ST-1-abc"}
            )
        if url.startswith("https://www.upv.es/pls/x?ticket="):
            return httpx.Response(
                200,
                text="intranet",
                headers={"set-cookie": "UPV_SESSION=sess-123; Domain=.upv.es; Path=/; Secure"},
            )
        return httpx.Response(404, text=f"unexpected {request.method} {url}")


class FakeTableLandingCas:
    """CAS where the table URL is tried first.

    `first_try="redirect"`: the table URL bounces to the CAS with the table
    as service, and the ticket comes back to the table.
    `first_try="no_redirect"`: the table URL answers 200 without ever
    leaving intranet (no CAS), so the login must redo itself from ENTRY.
    `first_try="captcha_direct"`: the table URL itself shows a captcha.
    """

    def __init__(self, *, first_try: str = "redirect", table_form_html: str = FORM_HTML) -> None:
        self.requests: list[httpx.Request] = []
        self.posts = 0
        self.posted: dict[str, list[str]] | None = None
        self.table_form_html = table_form_html
        self._first_try = first_try
        self._cas_service = "entry"

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = str(request.url)
        if request.method == "GET" and url == TABLE_URL:
            if self._first_try == "network_error":
                raise httpx.ConnectError("connection reset", request=request)
            if self._first_try == "no_redirect":
                return httpx.Response(200, text="table without a session")
            if self._first_try == "captcha_direct":
                return httpx.Response(200, html='<html><body><div id="captcha"></div></body></html>')
            return httpx.Response(
                302,
                headers={"location": CAS_LOGIN_TABLE, "set-cookie": "UPV_IDIOMA=c; Domain=.upv.es; Path=/"},
            )
        if request.method == "GET" and url.startswith(TABLE_URL):
            return httpx.Response(
                200,
                text=TABLE_HTML,
                headers={"set-cookie": "UPV_SESSION=sess-123; Domain=.upv.es; Path=/; Secure"},
            )
        if request.method == "GET" and url == ENTRY:
            self._cas_service = "entry"
            return httpx.Response(302, headers={"location": CAS_LOGIN})
        if request.method == "GET" and url == CAS_LOGIN_TABLE:
            self._cas_service = "table"
            return httpx.Response(200, html=self.table_form_html)
        if request.method == "GET" and url == CAS_LOGIN:
            self._cas_service = "entry"
            return httpx.Response(200, html=FORM_HTML)
        if request.method == "POST" and url == "https://cas.upv.es/cas/login":
            self.posts += 1
            self.posted = parse_qs(request.content.decode(), keep_blank_values=True)
            location = (
                f"{TABLE_URL}&ticket=ST-table"
                if self._cas_service == "table"
                else "https://www.upv.es/pls/x?ticket=ST-1-abc"
            )
            return httpx.Response(302, headers={"location": location})
        if url.startswith("https://www.upv.es/pls/x?ticket="):
            return httpx.Response(
                200,
                text="intranet",
                headers={"set-cookie": "UPV_SESSION=sess-123; Domain=.upv.es; Path=/; Secure"},
            )
        return httpx.Response(404, text=f"unexpected {request.method} {url}")


def _login(fake: FakeCas) -> Session:
    return HttpxCasAuthenticator(ENTRY, transport=httpx.MockTransport(fake)).login(CREDENTIALS)


def test_successful_login_returns_session_with_cookies() -> None:
    fake = FakeCas()
    session = _login(fake)

    names = {c["name"]: c for c in session.cookies}
    assert names["UPV_SESSION"]["value"] == "sess-123"
    assert names["UPV_SESSION"]["domain"].endswith("upv.es")
    assert names["UPV_IDIOMA"]["value"] == "c"
    assert "Chrome" in session.user_agent

    # Round-trips through the httpx client the booking/table code builds.
    with build_client(session) as client:
        assert client.cookies.get("UPV_SESSION", domain=".upv.es") == "sess-123"
        assert client.headers["User-Agent"] == session.user_agent


def test_post_sends_credentials_and_all_hidden_fields_of_the_form() -> None:
    fake = FakeCas()
    _login(fake)

    assert fake.posted is not None
    assert fake.posted["username"] == [USER]
    assert fake.posted["password"] == [PASSWORD]
    assert fake.posted["execution"] == ["EXECUTION_TOKEN"]
    assert fake.posted["_eventId"] == ["submit"]
    assert fake.posted["geolocation"] == [""]
    # The Cl@ve form's fields must not leak into the login POST.
    assert "_csrf" not in fake.posted
    assert "client_name" not in fake.posted


def test_rejected_credentials_raise_authentication_failed_with_cas_message() -> None:
    fake = FakeCas(post_response=lambda r: httpx.Response(200, html=ERROR_FORM))
    with pytest.raises(AuthenticationFailed, match="Credenciales no válidas"):
        _login(fake)


def test_rejected_credentials_with_http_401_and_no_readable_error() -> None:
    fake = FakeCas(post_response=lambda r: httpx.Response(401, html=FORM_HTML))
    with pytest.raises(AuthenticationFailed):
        _login(fake)


def test_form_page_does_not_look_like_an_error_before_posting() -> None:
    # The fixture has an exclamation icon (class "fa-exclamation-triangle") but no
    # alert/error container, so a rejected login with the pristine form has no text.
    fake = FakeCas(post_response=lambda r: httpx.Response(200, html=FORM_HTML))
    with pytest.raises(AuthenticationFailed, match="still on cas.upv.es"):
        _login(fake)


@pytest.mark.parametrize("status", [500, 502, 503])
def test_server_error_opening_login_page_is_unavailable(status: int) -> None:
    with pytest.raises(AuthenticationUnavailable, match=str(status)):
        _login(FakeCas(entry_status=status))


def test_server_error_after_posting_is_unavailable() -> None:
    fake = FakeCas(post_response=lambda r: httpx.Response(503))
    with pytest.raises(AuthenticationUnavailable, match="503"):
        _login(fake)


def test_timeout_is_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(AuthenticationUnavailable):
        HttpxCasAuthenticator(ENTRY, transport=httpx.MockTransport(handler)).login(CREDENTIALS)


def test_connection_error_is_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    with pytest.raises(AuthenticationUnavailable):
        HttpxCasAuthenticator(ENTRY, transport=httpx.MockTransport(handler)).login(CREDENTIALS)


def test_unrecognised_form_raises_form_not_recognized() -> None:
    fake = FakeCas(form_html="<html><body><form id='other'><input name='q'></form></body></html>")
    with pytest.raises(CasFormNotRecognized):
        _login(fake)
    assert fake.posted is None  # nothing was submitted


def test_form_without_execution_field_is_not_recognized() -> None:
    html = FORM_HTML.replace('name="execution"', 'name="renamed"')
    with pytest.raises(CasFormNotRecognized):
        _login(FakeCas(form_html=html))


def test_entry_not_redirecting_to_cas_is_not_recognized() -> None:
    with pytest.raises(CasFormNotRecognized):
        _login(FakeCas(entry_status=200))


def test_first_try_url_redirecting_to_cas_lands_back_on_the_table(
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake = FakeTableLandingCas()
    authenticator = HttpxCasAuthenticator(
        ENTRY, first_try_url=TABLE_URL, transport=httpx.MockTransport(fake)
    )

    with caplog.at_level(logging.INFO):
        authenticator.login(CREDENTIALS)

    assert authenticator.last_landing is not None
    assert authenticator.last_landing.url == f"{TABLE_URL}&ticket=ST-table"
    assert authenticator.last_landing.content == TABLE_HTML.encode()
    # Also readable as a plain (url, content) pair.
    url, content = authenticator.last_landing
    assert (url, content) == (f"{TABLE_URL}&ticket=ST-table", TABLE_HTML.encode())
    # Table GET + CAS GET + POST + ticket GET: the table is not downloaded again.
    assert [r.method for r in fake.requests] == ["GET", "GET", "POST", "GET"]
    assert fake.posts == 1
    assert "Login landed on the activity table: yes" in caplog.text
    assert USER not in caplog.text
    assert PASSWORD not in caplog.text


def test_first_try_url_not_redirecting_to_cas_logs_in_via_entry_with_one_post(
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake = FakeTableLandingCas(first_try="no_redirect")
    authenticator = HttpxCasAuthenticator(
        ENTRY, first_try_url=TABLE_URL, transport=httpx.MockTransport(fake)
    )

    with caplog.at_level(logging.INFO):
        authenticator.login(CREDENTIALS)

    # The wasted first try, then the normal entry_url login, one POST total.
    assert [str(r.url) for r in fake.requests[:2]] == [TABLE_URL, ENTRY]
    assert [r.method for r in fake.requests] == ["GET", "GET", "GET", "POST", "GET"]
    assert fake.posts == 1
    assert authenticator.last_landing is not None
    assert authenticator.last_landing.url == "https://www.upv.es/pls/x?ticket=ST-1-abc"
    assert authenticator.last_landing.content == b"intranet"
    assert "Login landed on the activity table: no" in caplog.text


def test_first_try_url_that_cannot_be_fetched_logs_in_via_entry_with_one_post() -> None:
    fake = FakeTableLandingCas(first_try="network_error")
    authenticator = HttpxCasAuthenticator(
        ENTRY, first_try_url=TABLE_URL, transport=httpx.MockTransport(fake)
    )

    authenticator.login(CREDENTIALS)

    # The failed shortcut does not cost the login: it goes on from entry_url.
    assert [str(r.url) for r in fake.requests[:2]] == [TABLE_URL, ENTRY]
    assert fake.posts == 1
    assert authenticator.last_landing is not None
    assert authenticator.last_landing.url == "https://www.upv.es/pls/x?ticket=ST-1-abc"


@pytest.mark.parametrize("mode", ["cas_form", "direct"])
def test_first_try_url_with_captcha_is_blocked_and_nothing_is_posted(mode: str) -> None:
    if mode == "direct":
        fake = FakeTableLandingCas(first_try="captcha_direct")
    else:
        captcha_form = FORM_HTML.replace(
            '<div class="form-wrapper">', '<div class="form-wrapper"><div id="captcha"></div>', 1
        )
        fake = FakeTableLandingCas(table_form_html=captcha_form)
    authenticator = HttpxCasAuthenticator(
        ENTRY, first_try_url=TABLE_URL, transport=httpx.MockTransport(fake)
    )

    with pytest.raises(AuthenticationBlocked):
        authenticator.login(CREDENTIALS)

    assert fake.posts == 0
    assert authenticator.last_landing is None


def test_without_first_try_url_landing_is_the_entry_page_as_before(
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake = FakeCas()
    authenticator = HttpxCasAuthenticator(ENTRY, transport=httpx.MockTransport(fake))

    with caplog.at_level(logging.INFO):
        authenticator.login(CREDENTIALS)

    assert authenticator.last_landing == (
        "https://www.upv.es/pls/x?ticket=ST-1-abc",
        b"intranet",
    )
    assert [r.method for r in fake.requests] == ["GET", "GET", "POST", "GET"]
    assert "Login landed on the activity table: no" in caplog.text


def test_last_landing_is_cleared_at_the_start_of_each_login() -> None:
    fake = FakeTableLandingCas()
    authenticator = HttpxCasAuthenticator(
        ENTRY, first_try_url=TABLE_URL, transport=httpx.MockTransport(fake)
    )
    authenticator.login(CREDENTIALS)
    assert authenticator.last_landing is not None

    fake.table_form_html = FORM_HTML.replace(
        '<div class="form-wrapper">', '<div class="form-wrapper"><div id="captcha"></div>', 1
    )
    with pytest.raises(AuthenticationBlocked):
        authenticator.login(CREDENTIALS)
    assert authenticator.last_landing is None


@pytest.mark.parametrize(
    "snippet",
    [
        '<iframe src="https://www.google.com/recaptcha/api2/anchor"></iframe>',
        '<input name="otpCode">',
        '<input autocomplete="one-time-code" name="token">',
        '<div id="captcha"></div>',
    ],
)
def test_captcha_or_2fa_on_the_form_is_blocked_and_nothing_is_posted(snippet: str) -> None:
    html = FORM_HTML.replace('<div class="form-wrapper">', '<div class="form-wrapper">' + snippet, 1)
    fake = FakeCas(form_html=html)
    with pytest.raises(AuthenticationBlocked):
        _login(fake)
    assert fake.posted is None


def test_captcha_after_posting_is_blocked() -> None:
    html = ERROR_FORM.replace('<div class="form-wrapper">', '<div class="form-wrapper"><div id="captcha"></div>', 1)
    fake = FakeCas(post_response=lambda r: httpx.Response(200, html=html))
    with pytest.raises(AuthenticationBlocked):
        _login(fake)


def test_cas_page_without_login_form_after_posting_is_not_a_rejected_password() -> None:
    # A "you are signed in" page on the CAS (no fm1 form) must never read as a
    # wrong password: the user would be told to change a password that works.
    page = "<html><body><div class='alert alert-success'>Sesión iniciada</div></body></html>"
    fake = FakeCas(post_response=lambda r: httpx.Response(200, html=page))
    with pytest.raises(CasFormNotRecognized):
        _login(fake)


def test_unexpected_status_on_cas_after_posting_is_blocked_not_failed() -> None:
    fake = FakeCas(post_response=lambda r: httpx.Response(403, text="forbidden"))
    with pytest.raises(AuthenticationBlocked):
        _login(fake)


def test_intranet_error_after_ticket_is_unavailable_not_failed() -> None:
    class BrokenIntranet(FakeCas):
        def __call__(self, request):
            if str(request.url).startswith("https://www.upv.es/pls/x?ticket="):
                return httpx.Response(404, text="nope")
            return super().__call__(request)

    with pytest.raises(AuthenticationUnavailable):
        _login(BrokenIntranet())


@pytest.mark.parametrize(
    "case",
    ["ok", "rejected", "503", "timeout", "unrecognised", "captcha"],
)
def test_no_log_or_exception_contains_username_or_password(
    case: str, caplog: pytest.LogCaptureFixture
) -> None:
    def post(request):
        if case == "rejected":
            return httpx.Response(200, html=ERROR_FORM)
        if case == "503":
            return httpx.Response(503)
        if case == "timeout":
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(302, headers={"location": "https://www.upv.es/pls/x?ticket=ST-1"})

    html = FORM_HTML
    if case == "unrecognised":
        html = "<html></html>"
    if case == "captcha":
        html = FORM_HTML.replace('<div class="form-wrapper">', '<div id="captcha"></div>', 1)
    fake = FakeCas(post_response=post, form_html=html)
    authenticator = FallbackAuthenticator(
        HttpxCasAuthenticator(ENTRY, transport=httpx.MockTransport(fake)),
        lambda: (_ for _ in ()).throw(ImportError("no playwright")),
    )

    with caplog.at_level(logging.DEBUG):
        try:
            authenticator.login(CREDENTIALS)
        except Exception as exc:  # noqa: BLE001 - checking the message of whatever is raised
            assert USER not in str(exc)
            assert PASSWORD not in str(exc)
            assert USER not in repr(exc)
            assert PASSWORD not in repr(exc)

    assert USER not in caplog.text
    assert PASSWORD not in caplog.text


# ---- FallbackAuthenticator -------------------------------------------------


class _Fake:
    def __init__(self, result=None, error: Exception | None = None) -> None:
        self.calls = 0
        self._result = result
        self._error = error

    def login(self, credentials):
        self.calls += 1
        if self._error:
            raise self._error
        return self._result


SESSION = Session(cookies=[{"name": "a", "value": "b"}], user_agent="ua")


def test_fallback_not_built_when_primary_succeeds(caplog: pytest.LogCaptureFixture) -> None:
    built: list[int] = []
    primary = _Fake(result=SESSION)
    clock = iter([10.0, 12.34])
    auth = FallbackAuthenticator(primary, lambda: built.append(1), timer=lambda: next(clock))

    with caplog.at_level(logging.INFO):
        assert auth.login(CREDENTIALS) is SESSION

    assert built == []
    assert "Login took 2.3s" in caplog.text


@pytest.mark.parametrize(
    "error", [AuthenticationFailed("x"), AuthenticationBlocked("x"), AuthenticationUnavailable("x")]
)
def test_fallback_not_used_for_ordinary_errors(error: Exception) -> None:
    built: list[int] = []
    auth = FallbackAuthenticator(_Fake(error=error), lambda: built.append(1))
    with pytest.raises(type(error)):
        auth.login(CREDENTIALS)
    assert built == []


def test_fallback_used_when_form_not_recognized() -> None:
    fallback = _Fake(result=SESSION)
    auth = FallbackAuthenticator(_Fake(error=CasFormNotRecognized("changed")), lambda: fallback)
    assert auth.login(CREDENTIALS) is SESSION
    assert fallback.calls == 1


def test_fallback_auth_errors_propagate_unchanged() -> None:
    auth = FallbackAuthenticator(
        _Fake(error=CasFormNotRecognized("changed")),
        lambda: _Fake(error=AuthenticationFailed("bad password")),
    )
    with pytest.raises(AuthenticationFailed):
        auth.login(CREDENTIALS)


def test_missing_browser_fails_clean_as_unavailable_and_is_remembered(
    caplog: pytest.LogCaptureFixture,
) -> None:
    built: list[int] = []

    def factory():
        built.append(1)
        raise RuntimeError("Executable doesn't exist at /home/runner/.cache/ms-playwright/...")

    auth = FallbackAuthenticator(_Fake(error=CasFormNotRecognized("changed")), factory)
    with caplog.at_level(logging.ERROR):
        with pytest.raises(AuthenticationUnavailable, match="browser fallback is not available"):
            auth.login(CREDENTIALS)
        with pytest.raises(AuthenticationUnavailable, match="browser fallback is not available"):
            auth.login(CREDENTIALS)

    assert built == [1]  # the second attempt does not try to launch again
    assert "browser fallback is not available" in caplog.text
