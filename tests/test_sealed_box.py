"""Interop and error-path tests for `adapters.sealed_box.SealedBoxOpener`.

The interop fixture (`tests/fixtures/sealed_credentials_interop.json`) was
sealed with the real `libsodium-wrappers` package (the same one `web/src/seal.ts`
uses), not PyNaCl — this is what actually proves the browser and the runner
agree on the wire format, rather than PyNaCl round-tripping with itself.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from upv_auto.adapters.sealed_box import SealedBoxOpener, generate_keypair
from upv_auto.domain.errors import CredentialsUnavailable
from upv_auto.domain.models import Session

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sealed_credentials_interop.json"


def load_fixture() -> dict:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_opens_a_payload_sealed_by_libsodium_wrappers():
    fixture = load_fixture()
    opener = SealedBoxOpener({fixture["key_id"]: fixture["private_key"]})

    credentials = opener.open(fixture["sealed"], fixture["key_id"])

    assert credentials.username == fixture["username"]
    assert credentials.password == fixture["password"]


def test_unknown_key_id_raises_credentials_unavailable():
    fixture = load_fixture()
    opener = SealedBoxOpener({})  # no keys registered: as if the key was rotated out

    with pytest.raises(CredentialsUnavailable):
        opener.open(fixture["sealed"], fixture["key_id"])


@pytest.mark.parametrize("bad_keys", [["a", "b"], "just-a-string", 42, None])
def test_non_object_key_config_raises_credentials_unavailable(bad_keys):
    """A `SEAL_PRIVATE_KEYS` secret that parses as JSON but is not an object."""
    fixture = load_fixture()
    opener = SealedBoxOpener(bad_keys)

    with pytest.raises(CredentialsUnavailable, match="JSON object"):
        opener.open(fixture["sealed"], fixture["key_id"])


def test_non_string_private_key_raises_credentials_unavailable():
    fixture = load_fixture()
    opener = SealedBoxOpener({fixture["key_id"]: 12345})

    with pytest.raises(CredentialsUnavailable):
        opener.open(fixture["sealed"], fixture["key_id"])


def test_wrong_private_key_raises_credentials_unavailable():
    fixture = load_fixture()
    other_public, other_private = generate_keypair()
    assert other_public  # generated, unused here — only the mismatch matters
    opener = SealedBoxOpener({fixture["key_id"]: other_private})

    with pytest.raises(CredentialsUnavailable):
        opener.open(fixture["sealed"], fixture["key_id"])


def test_corrupt_ciphertext_raises_credentials_unavailable():
    fixture = load_fixture()
    opener = SealedBoxOpener({fixture["key_id"]: fixture["private_key"]})

    with pytest.raises(CredentialsUnavailable):
        opener.open("not-valid-base64!!!", fixture["key_id"])


def test_generate_keypair_round_trips_through_sealed_box_opener():
    """Exercises `generate_keypair` end to end using PyNaCl's own `crypto_box_seal`
    (not an interop concern — that's covered by the libsodium fixture above)."""
    from nacl.public import PublicKey, SealedBox
    import base64

    public_key_b64, private_key_b64 = generate_keypair()
    public_key = PublicKey(base64.b64decode(public_key_b64))
    payload = json.dumps({"v": 1, "username": "alice", "password": "hunter2"}).encode("utf-8")
    ciphertext = SealedBox(public_key).encrypt(payload)
    sealed = base64.b64encode(ciphertext).decode("ascii")

    opener = SealedBoxOpener({"kid": private_key_b64})
    credentials = opener.open(sealed, "kid")

    assert credentials.username == "alice"
    assert credentials.password == "hunter2"


# -- Stored UPV sessions -----------------------------------------------------


def _session_with_cookies(cookies: list[dict]) -> Session:
    return Session(cookies=cookies, user_agent="test-agent")


def _seal_payload(public_key_b64: str, payload: object) -> str:
    """Seal an arbitrary payload the way `seal_session` would (for crafted cases)."""
    from nacl.public import PublicKey, SealedBox
    import base64

    public_key = PublicKey(base64.b64decode(public_key_b64))
    ciphertext = SealedBox(public_key).encrypt(json.dumps(payload).encode("utf-8"))
    return base64.b64encode(ciphertext).decode("ascii")


def test_sealed_session_round_trips_only_the_essential_upv_cookies():
    public_key_b64, private_key_b64 = generate_keypair()
    opener = SealedBoxOpener({"kid": private_key_b64})
    session = _session_with_cookies(
        [
            {
                "name": "UPV_SESSION",
                "value": "sess-value",
                "domain": ".upv.es",
                "path": "/",
                "expires": 1234567890,  # Playwright extras must not be stored
                "httpOnly": True,
            },
            {"name": "INTRA", "value": "i", "domain": "intranet.upv.es", "path": "/pls"},
            {"name": "EVIL", "value": "evil", "domain": "evil.example", "path": "/"},
            {"name": "LOOKALIKE", "value": "x", "domain": "notupv.es", "path": "/"},
        ]
    )

    sealed = opener.seal_session(session, "kid")
    reopened = opener.open_session(sealed, "kid")

    assert reopened is not None
    assert reopened.user_agent == "test-agent"
    assert reopened.cookies == [
        {"name": "UPV_SESSION", "value": "sess-value", "domain": ".upv.es", "path": "/"},
        {"name": "INTRA", "value": "i", "domain": "intranet.upv.es", "path": "/pls"},
    ]


def test_open_session_discards_a_well_formed_cookie_for_another_domain():
    # Sealed by hand, bypassing seal_session's own filter: opening must
    # still refuse to replay a cookie UPV never set.
    public_key_b64, private_key_b64 = generate_keypair()
    opener = SealedBoxOpener({"kid": private_key_b64})
    sealed = _seal_payload(
        public_key_b64,
        {
            "v": 1,
            "user_agent": "test-agent",
            "cookies": [
                {"name": "OK", "value": "1", "domain": "upv.es", "path": "/"},
                {"name": "EVIL", "value": "2", "domain": "example.com", "path": "/"},
            ],
        },
    )

    reopened = opener.open_session(sealed, "kid")

    assert reopened is not None
    assert [cookie["name"] for cookie in reopened.cookies] == ["OK"]


def test_open_session_returns_none_for_corrupt_unknown_key_and_bad_config():
    public_key_b64, private_key_b64 = generate_keypair()
    opener = SealedBoxOpener({"kid": private_key_b64})
    sealed = opener.seal_session(
        _session_with_cookies([{"name": "A", "value": "1", "domain": "upv.es", "path": "/"}]),
        "kid",
    )

    assert opener.open_session("not-valid-base64!!!", "kid") is None
    assert opener.open_session(sealed[:-8], "kid") is None  # truncated ciphertext
    assert opener.open_session(sealed, "rotated-out") is None  # unknown key id
    assert opener.open_session("", "kid") is None
    assert SealedBoxOpener({}).open_session(sealed, "kid") is None
    assert SealedBoxOpener("not-an-object").open_session(sealed, "kid") is None  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "payload",
    [
        {"v": 2, "user_agent": "ua", "cookies": [{"name": "A", "value": "1", "domain": "upv.es", "path": "/"}]},
        {"v": 1, "cookies": [{"name": "A", "value": "1", "domain": "upv.es", "path": "/"}]},  # no user agent
        {"v": 1, "user_agent": "", "cookies": [{"name": "A", "value": "1", "domain": "upv.es", "path": "/"}]},
        {"v": 1, "user_agent": "ua", "cookies": "not-a-list"},
        {"v": 1, "user_agent": "ua", "cookies": [{"name": "A", "domain": "upv.es", "path": "/"}]},  # no value
        {"v": 1, "user_agent": "ua", "cookies": [{"name": "", "value": "1", "domain": "upv.es", "path": "/"}]},
        {"v": 1, "user_agent": "ua", "cookies": [{"name": "A", "value": 3, "domain": "upv.es", "path": "/"}]},
        {"v": 1, "user_agent": "ua", "cookies": ["not-a-cookie"]},
        {"v": 1, "user_agent": "ua", "cookies": []},
        {"v": 1, "user_agent": "ua", "cookies": [{"name": "A", "value": "1", "domain": "example.com", "path": "/"}]},
        ["not", "a", "payload"],
    ],
)
def test_open_session_returns_none_for_a_malformed_payload(payload):
    public_key_b64, private_key_b64 = generate_keypair()
    opener = SealedBoxOpener({"kid": private_key_b64})
    sealed = _seal_payload(public_key_b64, payload)

    assert opener.open_session(sealed, "kid") is None


def test_seal_session_raises_for_an_unknown_key_or_no_upv_cookies():
    _, private_key_b64 = generate_keypair()
    opener = SealedBoxOpener({"kid": private_key_b64})
    session = _session_with_cookies([{"name": "A", "value": "1", "domain": "upv.es", "path": "/"}])

    with pytest.raises(CredentialsUnavailable):
        opener.seal_session(session, "rotated-out")

    only_foreign = _session_with_cookies(
        [{"name": "EVIL", "value": "1", "domain": "example.com", "path": "/"}]
    )
    with pytest.raises(CredentialsUnavailable):
        opener.seal_session(only_foreign, "kid")
