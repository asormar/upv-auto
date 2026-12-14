"""PyNaCl adapter: opens credentials sealed in the browser, seals and opens
stored UPV sessions with the same key pair, and a keygen helper.

Mirrors `web/src/seal.ts`: the browser seals `JSON.stringify({v, username,
password})` with `crypto_box_seal` against the public key, base64-encoded
with the standard padded alphabet (libsodium's `base64_variants.ORIGINAL`,
the same alphabet as Python's `base64.b64encode`). `SealedBoxOpener` reverses
that with PyNaCl's `SealedBox`, using the private key for the sealed
payload's `key_id` (see design.md's "Key rotation").

A stored UPV session is sealed exactly the same way, but by this runner: the
public key is derived from the private key of the job's `key_id`, so the
stored session (`upv_sessions.sealed_session`) and the credentials it
belongs to always share one key pair. The payload is versioned JSON holding
only what a later refresh needs to replay the login — each cookie's name,
value, domain and path, plus the user agent — and nothing else.
"""

from __future__ import annotations

import base64
import json

from nacl.exceptions import CryptoError
from nacl.public import PrivateKey, SealedBox

from upv_auto.domain.errors import CredentialsUnavailable
from upv_auto.domain.models import Credentials, Session

_SESSION_PAYLOAD_VERSION = 1


def _is_upv_domain(domain: object) -> bool:
    """True if `domain` is `upv.es` or a subdomain of it (a leading dot counts)."""
    if not isinstance(domain, str):
        return False
    normalized = domain.strip().lower().lstrip(".")
    return normalized == "upv.es" or normalized.endswith(".upv.es")


def _stored_cookie(cookie: object) -> dict[str, str] | None:
    """The storable shape of one session cookie, or None if it cannot be stored.

    Only name/value/domain/path survive (a Playwright cookie carries more),
    and only cookies for upv.es or a subdomain are accepted: a stored
    session must never replay a cookie UPV never set.
    """
    if not isinstance(cookie, dict):
        return None
    name = cookie.get("name")
    value = cookie.get("value")
    domain = cookie.get("domain")
    if not isinstance(name, str) or not name:
        return None
    if not isinstance(value, str):
        return None
    if not _is_upv_domain(domain):
        return None
    path = cookie.get("path")
    return {
        "name": name,
        "value": value,
        "domain": domain,  # type: ignore[dict-item] - str-checked by _is_upv_domain
        "path": path if isinstance(path, str) and path else "/",
    }


class SealedBoxOpener:
    """Unseals credentials for a known set of key ids, and seals/opens sessions.

    `private_keys` maps `key_id -> base64 private key`, mirroring the
    `SEAL_PRIVATE_KEYS` GitHub secret. A `key_id` not present here (rotated
    out, or never configured) raises `CredentialsUnavailable` rather than
    crashing: the caller records that one user's result and keeps going.

    Session sealing derives the public key from the same private key, so a
    stored session is bound to the credentials it was sealed alongside.
    """

    def __init__(self, private_keys: dict[str, str]) -> None:
        self._private_keys = private_keys

    def _private_key(self, key_id: str) -> PrivateKey:
        # `SEAL_PRIVATE_KEYS` is parsed from JSON by the caller, which may hand
        # over a list or a string. Checked here, per call, so a bad secret is
        # recorded per user like any other unusable key instead of surfacing
        # as an `AttributeError` in the batch's last-resort handler.
        if not isinstance(self._private_keys, dict):
            raise CredentialsUnavailable("SEAL_PRIVATE_KEYS must be a JSON object of key id to private key")
        private_key_b64 = self._private_keys.get(key_id)
        if private_key_b64 is None:
            raise CredentialsUnavailable(f"Unknown seal key id: {key_id!r}")
        if not isinstance(private_key_b64, str):
            raise CredentialsUnavailable(f"Seal key {key_id!r} is not a base64 string")
        try:
            return PrivateKey(base64.b64decode(private_key_b64))
        except ValueError as exc:
            raise CredentialsUnavailable(f"Seal key {key_id!r} is not a valid private key") from exc

    def open(self, sealed: str, key_id: str) -> Credentials:
        private_key = self._private_key(key_id)

        try:
            ciphertext = base64.b64decode(sealed)
            plaintext = SealedBox(private_key).decrypt(ciphertext)
            payload = json.loads(plaintext)
        except (CryptoError, ValueError) as exc:
            raise CredentialsUnavailable(f"Could not unseal credentials: {exc}") from exc

        username = payload.get("username") if isinstance(payload, dict) else None
        password = payload.get("password") if isinstance(payload, dict) else None
        if not username or not password:
            raise CredentialsUnavailable("Unsealed payload is missing username or password")

        return Credentials(username=username, password=password)

    def seal_session(self, session: Session, key_id: str) -> str:
        """Seal a fresh login session for storage, under the `key_id`'s public key.

        Raises `CredentialsUnavailable` for an unusable key, a session with
        no user agent, or one with no upv.es cookie worth storing: storing
        an empty session would only waste the next refresh's check.
        """
        private_key = self._private_key(key_id)
        if not isinstance(session.user_agent, str) or not session.user_agent:
            raise CredentialsUnavailable("Session has no user agent to store")
        cookies = [
            stored
            for stored in (_stored_cookie(cookie) for cookie in session.cookies)
            if stored is not None
        ]
        if not cookies:
            raise CredentialsUnavailable("Session has no upv.es cookies to store")
        payload = {"v": _SESSION_PAYLOAD_VERSION, "cookies": cookies, "user_agent": session.user_agent}
        plaintext = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        ciphertext = SealedBox(private_key.public_key).encrypt(plaintext)
        return base64.b64encode(ciphertext).decode("ascii")

    def open_session(self, sealed_session: str, key_id: str) -> Session | None:
        """Open a stored session, or None if there is no usable one.

        Never raises: an unknown key, corrupt ciphertext, a malformed
        payload or a session left with no upv.es cookie all read as "no
        stored session", so the refresh simply falls back to the password.
        A single malformed cookie also invalidates the whole payload —
        a half-trusted session is not stored-worthy — while a well-formed
        cookie for another domain is just discarded.
        """
        try:
            if not isinstance(sealed_session, str) or not sealed_session:
                return None
            private_key = self._private_key(key_id)
            ciphertext = base64.b64decode(sealed_session)
            plaintext = SealedBox(private_key).decrypt(ciphertext)
            payload = json.loads(plaintext)
        except Exception:  # noqa: BLE001 - any failure here means "no stored session"
            return None

        if not isinstance(payload, dict):
            return None
        version = payload.get("v")
        if type(version) is not int or version != _SESSION_PAYLOAD_VERSION:
            return None
        user_agent = payload.get("user_agent")
        if not isinstance(user_agent, str) or not user_agent:
            return None
        raw_cookies = payload.get("cookies")
        if not isinstance(raw_cookies, list):
            return None

        cookies: list[dict[str, str]] = []
        for raw in raw_cookies:
            if not isinstance(raw, dict):
                return None
            name = raw.get("name")
            value = raw.get("value")
            domain = raw.get("domain")
            path = raw.get("path")
            if not isinstance(name, str) or not name:
                return None
            if not isinstance(value, str) or not isinstance(domain, str):
                return None
            if path is not None and not isinstance(path, str):
                return None
            if not _is_upv_domain(domain):
                continue  # well-formed, but not a UPV cookie: discard it
            cookies.append(
                {"name": name, "value": value, "domain": domain, "path": path or "/"}
            )

        if not cookies:
            return None
        return Session(cookies=cookies, user_agent=user_agent)


def generate_keypair() -> tuple[str, str]:
    """Generate a fresh sealed-box key pair.

    Returns `(public_key_b64, private_key_b64)`, both base64 with the
    standard padded alphabet, ready for `VITE_SEAL_PUBLIC_KEY` and the
    `SEAL_PRIVATE_KEYS` secret respectively.
    """
    private_key = PrivateKey.generate()
    public_key_b64 = base64.b64encode(bytes(private_key.public_key)).decode("ascii")
    private_key_b64 = base64.b64encode(bytes(private_key)).decode("ascii")
    return public_key_b64, private_key_b64
