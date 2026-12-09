"""Tests for `LandingTableClient`: reusing the login landing page as the
activity table, exactly once and only when it really is this activity's
table. The real fixture page is served as iso-8859-15 bytes, as UPV sends
it."""

from __future__ import annotations

from pathlib import Path

import pytest

from upv_auto.adapters.httpx_cas_auth import LandingPage
from upv_auto.adapters.landing_table import LandingTableClient
from upv_auto.adapters.upv_urls import activity_table_url
from upv_auto.domain.models import (
    Activity,
    GroupAvailability,
    GroupState,
    Session,
    TableSnapshot,
)

FIXTURE_TEXT = (Path(__file__).parent / "fixtures" / "activities_musculacion.html").read_text(
    encoding="utf-8"
)
# The fixture is stored as UTF-8; UPV serves the table in iso-8859-15, so
# hand the client the same characters as iso-8859-15 bytes.
FIXTURE_BYTES = FIXTURE_TEXT.encode("iso-8859-15")

ACTIVITY = Activity(campus="V", tipoact="6894", codacti="21948", name="MUSCULACION")
TABLE_URL = activity_table_url(ACTIVITY)
OTHER_TABLE_URL = activity_table_url(
    Activity(campus="V", tipoact="6894", codacti="99999", name="OTHER")
)
PORTAL_URL = "https://intranet.upv.es/pls/soalu/est_intranet.Ni_portal_n?P_IDIOMA=c"
CAS_URL = "https://cas.upv.es/cas/login?service=" + TABLE_URL
SESSION = Session(cookies=[], user_agent="ua")

INNER_GROUPS = {
    "MUS999": GroupAvailability(
        code="MUS999", state=GroupState.FULL, day="Lunes", time="12:30-13:30"
    )
}


class FakeTableClient:
    """The wrapped client: records every call, returns a fixed snapshot."""

    def __init__(self) -> None:
        self.fetch_calls = 0
        self.follow_calls: list[GroupAvailability] = []
        self.snapshot = TableSnapshot(groups=dict(INNER_GROUPS))

    def fetch_groups(self, session: Session) -> TableSnapshot:
        self.fetch_calls += 1
        return self.snapshot

    def follow_booking(self, session: Session, group: GroupAvailability) -> TableSnapshot:
        self.follow_calls.append(group)
        return self.snapshot


def _client(landing, inner: FakeTableClient | None = None) -> tuple[LandingTableClient, FakeTableClient]:
    inner = inner or FakeTableClient()
    source = landing if callable(landing) else lambda: landing
    return LandingTableClient(inner, source, ACTIVITY), inner


def test_landing_page_is_used_once_without_downloading() -> None:
    calls = {"source": 0}

    def source() -> LandingPage:
        calls["source"] += 1
        return LandingPage(url=f"{TABLE_URL}&ticket=ST-1", content=FIXTURE_BYTES)

    client, inner = _client(source)

    snapshot = client.fetch_groups(SESSION)

    assert inner.fetch_calls == 0
    assert calls["source"] == 1
    assert snapshot.failure is None
    assert snapshot.groups is not None
    assert snapshot.groups["MUS075"].state is GroupState.BOOKABLE
    assert snapshot.groups["MUS075"].free_places == 20


def test_second_fetch_groups_always_delegates() -> None:
    calls = {"source": 0}

    def source() -> LandingPage:
        calls["source"] += 1
        return LandingPage(url=TABLE_URL, content=FIXTURE_BYTES)

    client, inner = _client(source)
    client.fetch_groups(SESSION)

    snapshot = client.fetch_groups(SESSION)

    assert inner.fetch_calls == 1
    assert snapshot.groups == INNER_GROUPS
    # The landing is not even consulted again.
    assert calls["source"] == 1


@pytest.mark.parametrize(
    "landing",
    [
        LandingPage(url=OTHER_TABLE_URL, content=FIXTURE_BYTES),
        LandingPage(url=PORTAL_URL, content=FIXTURE_BYTES),
        LandingPage(url=CAS_URL, content=FIXTURE_BYTES),
        LandingPage(url=TABLE_URL, content=b"<html><body>no groups here</body></html>"),
        LandingPage(url=TABLE_URL, content=b""),
        None,
        (TABLE_URL, b"<html><body>still no groups</body></html>"),
    ],
)
def test_delegates_when_landing_is_not_this_activitys_table_with_groups(landing) -> None:
    client, inner = _client(landing)

    snapshot = client.fetch_groups(SESSION)

    assert inner.fetch_calls == 1
    assert snapshot.groups == INNER_GROUPS


def test_landing_and_second_call_with_a_plain_tuple_landing() -> None:
    client, inner = _client((TABLE_URL, FIXTURE_BYTES))

    first = client.fetch_groups(SESSION)
    second = client.fetch_groups(SESSION)

    assert inner.fetch_calls == 1
    assert first.groups is not None and "MUS075" in first.groups
    assert second.groups == INNER_GROUPS


def test_landing_bytes_are_decoded_as_iso_8859_15() -> None:
    # Guard the premise: the iso-8859-15 bytes are not valid UTF-8 soup for
    # the accented words, so a client decoding them the wrong way would
    # mangle or drop the accented weekday names below.
    assert b"Mi\xe9rcoles" in FIXTURE_BYTES
    client, inner = _client(LandingPage(url=TABLE_URL, content=FIXTURE_BYTES))

    snapshot = client.fetch_groups(SESSION)

    assert inner.fetch_calls == 0
    assert snapshot.groups is not None
    days = {group.day for group in snapshot.groups.values()}
    assert "Miércoles" in days
    assert all("�" not in (day or "") for day in days)


def test_follow_booking_always_delegates() -> None:
    group = GroupAvailability(code="MUS075", state=GroupState.BOOKABLE)
    client, inner = _client(LandingPage(url=TABLE_URL, content=FIXTURE_BYTES))

    snapshot = client.follow_booking(SESSION, group)

    assert inner.follow_calls == [group]
    assert inner.fetch_calls == 0
    assert snapshot.groups == INNER_GROUPS
