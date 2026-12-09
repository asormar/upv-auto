"""CAS login over plain HTTP (httpx), no browser.

The UPV CAS (Apereo CAS) login is a classic server-rendered form: GET the
entry URL, follow the redirect to `cas.upv.es/cas/login?service=...`, read the
`fm1` form (username, password and a few hidden fields, `execution` above all),
POST it, and follow the redirect chain carrying the service ticket back to the
intranet. The cookies that chain leaves behind are the same ones the Playwright
authenticator exports, so the result is an identical `Session`.

Used by the schedule refresh to skip the browser (about 20 s of runner setup).
If the form is not the one this adapter knows (CAS changed), it raises
`CasFormNotRecognized`, which `FallbackAuthenticator` turns into a fallback to
the Playwright authenticator. Captcha/2FA is never bypassed: it raises
`AuthenticationBlocked` and the fallback does not run.

Neither the username nor the password is ever logged or put in an exception.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import httpx

from upv_auto.domain.errors import (
    AuthenticationBlocked,
    AuthenticationFailed,
    AuthenticationUnavailable,
)
from upv_auto.domain.models import Credentials, Session
from upv_auto.ports import Authenticator

logger = logging.getLogger(__name__)

DEFAULT_ENTRY_URL = "https://intranet.upv.es/pls/soalu/est_intranet.Ni_portal_n?P_IDIOMA=c"
CAS_HOST = "cas.upv.es"
LOGIN_FORM_ID = "fm1"
# A plain desktop Chrome UA: it travels in the exported Session and is replayed
# by the httpx table client, exactly as the Playwright path does with its own.
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
DEFAULT_TIMEOUT = httpx.Timeout(20.0, connect=8.0)

# Same markers the Playwright authenticator treats as "cannot proceed safely".
_ERROR_IDS = {"msg", "loginerrorspanel"}
_ERROR_CLASSES = {"alert", "errors", "error"}
_VOID_TAGS = {"input", "br", "img", "hr", "meta", "link"}


class CasFormNotRecognized(AuthenticationUnavailable):
    """The CAS page is not the login form this adapter knows how to fill in.

    An `AuthenticationUnavailable`, so a caller that does not handle it
    specially still treats it as a retryable, non-credential problem.
    """


class _CasPage(HTMLParser):
    """Collects the `fm1` form's fields, any blocking marker and error texts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.form_action: str | None = None
        self.fields: dict[str, str] = {}
        self.blocked_marker: str | None = None
        self.error_texts: list[str] = []
        self._in_form = False
        self._error_depth: list[int] = []  # open-tag depth stack of error containers
        self._depth = 0
        self._buffers: list[list[str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "form":
            if a.get("id") == LOGIN_FORM_ID and self.form_action is None:
                self._in_form = True
                self.form_action = a.get("action", "")
            return
        if tag == "input":
            self._check_blocked_input(a)
            if self._in_form and a.get("name"):
                self.fields.setdefault(a["name"], a.get("value", ""))
            return
        if tag == "iframe" and "recaptcha" in (a.get("src", "") + a.get("title", "")).lower():
            self.blocked_marker = self.blocked_marker or "iframe[recaptcha]"
        if a.get("id", "").lower() == "captcha":
            self.blocked_marker = self.blocked_marker or "#captcha"
        if tag in _VOID_TAGS:
            return
        self._depth += 1
        classes = set(a.get("class", "").lower().split())
        if a.get("id", "").lower() in _ERROR_IDS or classes & _ERROR_CLASSES:
            self._error_depth.append(self._depth)
            self._buffers.append([])

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self._in_form = False
            return
        if tag in _VOID_TAGS:
            return
        if self._error_depth and self._error_depth[-1] == self._depth:
            self._error_depth.pop()
            text = " ".join("".join(self._buffers.pop()).split())
            if text:
                self.error_texts.append(text)
        self._depth = max(0, self._depth - 1)

    def handle_data(self, data: str) -> None:
        for buffer in self._buffers:
            buffer.append(data)

    def _check_blocked_input(self, a: dict[str, str]) -> None:
        name = a.get("name", "").lower()
        if "otp" in name or "2fa" in name or a.get("autocomplete", "").lower() == "one-time-code":
            self.blocked_marker = self.blocked_marker or "input[otp/2fa]"


def _parse(html: str) -> _CasPage:
    page = _CasPage()
    page.feed(html)
    page.close()
    return page


class HttpxCasAuthenticator:
    """Logs into the UPV CAS with httpx and returns the resulting `Session`."""

    def __init__(
        self,
        entry_url: str = DEFAULT_ENTRY_URL,
        *,
        timeout: httpx.Timeout = DEFAULT_TIMEOUT,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._entry_url = entry_url
        self._timeout = timeout
        self._transport = transport

    def login(self, credentials: Credentials) -> Session:
        with httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=self._timeout,
            follow_redirects=True,
            transport=self._transport,
        ) as client:
            try:
                return self._do_login(client, credentials)
            except httpx.HTTPError as exc:
                # Timeouts, connection errors, redirect loops. The exception
                # text can contain the URL but never the form body.
                raise AuthenticationUnavailable(
                    f"HTTP error during login: {type(exc).__name__}"
                ) from exc

    def _do_login(self, client: httpx.Client, credentials: Credentials) -> Session:
        form_page = client.get(self._entry_url)
        if form_page.status_code >= 500:
            raise AuthenticationUnavailable(
                f"UPV returned HTTP {form_page.status_code} when opening the login page"
            )
        form_url = str(form_page.url)
        if urlparse(form_url).hostname != CAS_HOST:
            raise CasFormNotRecognized("Entry URL did not redirect to the CAS login page")

        page = _parse(form_page.text)
        if page.blocked_marker:
            raise AuthenticationBlocked(
                f"Unexpected verification step detected ({page.blocked_marker}); refusing to proceed."
            )
        if page.form_action is None or not {"execution", "_eventId"} <= page.fields.keys():
            raise CasFormNotRecognized("CAS login form (fm1 with execution/_eventId) not found")

        data = dict(page.fields)
        data["username"] = credentials.username
        data["password"] = credentials.password
        response = client.post(urljoin(form_url, page.form_action), data=data)

        if response.status_code >= 500:
            raise AuthenticationUnavailable(
                f"UPV returned HTTP {response.status_code} after submitting credentials"
            )

        if urlparse(str(response.url)).hostname == CAS_HOST:
            self._raise_for_cas_page(response)

        if response.status_code >= 400:
            # Landed on the intranet (a ticket was issued) but the page itself
            # errored. Not a credential problem; transient from our side.
            raise AuthenticationUnavailable(
                f"UPV returned HTTP {response.status_code} after the login redirect"
            )

        cookies = [
            {"name": c.name, "value": c.value, "domain": c.domain, "path": c.path}
            for c in client.cookies.jar
        ]
        return Session(cookies=cookies, user_agent=USER_AGENT)

    @staticmethod
    def _raise_for_cas_page(response: httpx.Response) -> None:
        """The POST ended on cas.upv.es again: rejected, blocked or unexpected."""
        page = _parse(response.text)
        if page.blocked_marker:
            raise AuthenticationBlocked(
                f"Unexpected verification step detected ({page.blocked_marker}); refusing to proceed."
            )
        if response.status_code in (200, 401) and page.form_action is None:
            # Still on the CAS but without the login form (e.g. a "you are
            # signed in" page if the service was lost): not proof that the
            # password is wrong, so never tell the user to change it.
            raise CasFormNotRecognized(
                f"Unexpected CAS page (HTTP {response.status_code}) after submitting credentials"
            )
        if response.status_code in (200, 401):
            # CAS shows the form again (status 200, or 401 in some CAS versions).
            # Treated as non-retryable so bad credentials never get hammered.
            error_text = (page.error_texts[0] if page.error_texts else "")[:200]
            raise AuthenticationFailed(
                f"CAS login rejected: {error_text or 'still on cas.upv.es'}"
            )
        raise AuthenticationBlocked(
            f"Unexpected CAS response (HTTP {response.status_code}) after submitting credentials"
        )


class FallbackAuthenticator:
    """Tries `primary`; if it reports the CAS form as unrecognised, uses `fallback`.

    `fallback_factory` is called lazily, only when needed, so the browser
    adapter is never imported/launched on the happy path. A fallback that cannot
    run at all (no browser on this machine) fails clean as
    `AuthenticationUnavailable` with a one-line explanation.

    Logs how long the whole login took (`Login took X.Xs`), nothing else about
    the user.
    """

    def __init__(
        self,
        primary: Authenticator,
        fallback_factory: Callable[[], Authenticator],
        *,
        timer: Callable[[], float] = time.monotonic,
    ) -> None:
        self._primary = primary
        self._fallback_factory = fallback_factory
        self._timer = timer
        self._fallback_unusable: str | None = None

    def login(self, credentials: Credentials) -> Session:
        started = self._timer()
        try:
            try:
                return self._primary.login(credentials)
            except CasFormNotRecognized as exc:
                logger.warning("HTTP login not possible (%s); falling back to the browser", exc)
                return self._login_with_fallback(credentials)
        finally:
            logger.info("Login took %.1fs", self._timer() - started)

    def _login_with_fallback(self, credentials: Credentials) -> Session:
        if self._fallback_unusable is not None:
            raise AuthenticationUnavailable(self._fallback_unusable)
        try:
            fallback = self._fallback_factory()
            return fallback.login(credentials)
        except (AuthenticationFailed, AuthenticationBlocked, AuthenticationUnavailable):
            raise
        except Exception as exc:  # Playwright not installed / browser missing / launch failure
            message = (
                "CAS form changed and the browser fallback is not available on this "
                f"machine ({type(exc).__name__}); cannot log in"
            )
            self._fallback_unusable = message
            logger.error(message)
            raise AuthenticationUnavailable(message) from exc
