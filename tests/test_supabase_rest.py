"""Focused tests for `adapters.supabase_rest.SupabaseRestUserDirectory`.

Each test asserts the exact PostgREST request shape (method, path, params or
body) rather than hitting a real Supabase project — this is a REST client,
not the SQL layer itself (that is the manual `supabase start` checklist).
"""

from __future__ import annotations

import json

import httpx
import pytest

from upv_auto.adapters.supabase_rest import SupabaseRestUserDirectory
from upv_auto.domain.models import GroupAvailability, GroupState, StoredUpvSession

BASE_URL = "https://example.supabase.co"
SERVICE_KEY = "service-role-test-key"


def make_directory(handler) -> SupabaseRestUserDirectory:
    transport = httpx.MockTransport(handler)
    return SupabaseRestUserDirectory(BASE_URL, SERVICE_KEY, transport=transport)


def test_roster_calls_batch_roster_rpc_and_parses_bookings():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/rest/v1/rpc/batch_roster"
        assert request.headers["apikey"] == SERVICE_KEY
        assert request.headers["Authorization"] == f"Bearer {SERVICE_KEY}"
        return httpx.Response(
            200,
            json=[
                {
                    "user_id": "u-1",
                    "email": "alice@example.test",
                    "sealed": "sealed-ciphertext",
                    "key_id": "v1",
                    "bookings": [{"group_code": "MUS021", "alternatives": ["MUS036"]}],
                    "credentials_rejected": True,
                }
            ],
        )

    with make_directory(handler) as directory:
        roster = directory.roster()

    assert len(roster) == 1
    user = roster[0]
    assert user.user_id == "u-1"
    assert user.email == "alice@example.test"
    assert user.sealed_credentials == "sealed-ciphertext"
    assert user.key_id == "v1"
    assert len(user.bookings) == 1
    assert [slot.group_code for slot in user.bookings[0].options] == ["MUS021", "MUS036"]
    assert user.credentials_rejected is True


def test_roster_without_the_credentials_rejected_column_defaults_to_false():
    # A `batch_roster()` predating migration 0010 has no such column: roster
    # rows then simply read as not rejected.
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {
                    "user_id": "u-1",
                    "email": "alice@example.test",
                    "sealed": "sealed-ciphertext",
                    "key_id": "v1",
                    "bookings": [{"group_code": "MUS021"}],
                }
            ],
        )

    with make_directory(handler) as directory:
        roster = directory.roster()

    assert roster[0].credentials_rejected is False


def test_mark_credentials_rejected_posts_to_the_rpc_and_returns_its_boolean():
    for returned in (True, False):

        def handler(request: httpx.Request) -> httpx.Response:
            assert request.method == "POST"
            assert request.url.path == "/rest/v1/rpc/mark_credentials_rejected"
            assert request.headers["apikey"] == SERVICE_KEY
            assert request.headers["Authorization"] == f"Bearer {SERVICE_KEY}"
            body = json.loads(request.content)
            assert body == {"p_user_id": "u-1", "p_sealed": "sealed-ciphertext"}
            return httpx.Response(200, json=returned)

        with make_directory(handler) as directory:
            assert directory.mark_credentials_rejected("u-1", "sealed-ciphertext") is returned


def test_current_bookings_asks_for_the_effective_hours_not_the_raw_queue():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/rest/v1/rpc/current_bookings"
        assert json.loads(request.content) == {"p_user_id": "u-1"}
        # An entry without `alternatives` comes out as the web saved it.
        return httpx.Response(
            200, json=[{"group_code": "MUS021", "alternatives": ["MUS036"]}, {"group_code": "MUS040"}]
        )

    with make_directory(handler) as directory:
        bookings = directory.current_bookings("u-1")

    assert [[slot.group_code for slot in b.options] for b in bookings] == [["MUS021", "MUS036"], ["MUS040"]]


def test_current_bookings_is_empty_with_nothing_to_book_and_raises_on_errors_or_bad_data():
    with make_directory(lambda request: httpx.Response(200, json=[])) as directory:
        assert directory.current_bookings("u-1") == []
    with make_directory(lambda request: httpx.Response(500)) as directory:
        with pytest.raises(httpx.HTTPStatusError):
            directory.current_bookings("u-1")
    with make_directory(lambda request: httpx.Response(200, json=[{"nope": 1}])) as directory:
        with pytest.raises(Exception):
            directory.current_bookings("u-1")


def test_record_result_posts_a_batch_results_row():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/rest/v1/batch_results"
        assert request.headers["Prefer"] == "return=minimal"
        body = json.loads(request.content)
        assert body == {"user_id": "u-1", "run_id": "run-42", "status": "booked", "summary": "Booked MUS021"}
        return httpx.Response(201)

    with make_directory(handler) as directory:
        directory.record_result("u-1", "run-42", "booked", "Booked MUS021")


def test_claim_request_joins_refresh_request_with_credentials():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/rest/v1/refresh_requests":
            assert request.method == "GET"
            assert request.url.params["id"] == "eq.req-1"
            assert request.url.params["status"] == "eq.pending"
            return httpx.Response(200, json=[{"id": "req-1", "user_id": "u-1"}])
        assert request.url.path == "/rest/v1/upv_credentials"
        assert request.url.params["user_id"] == "eq.u-1"
        return httpx.Response(200, json=[{"sealed": "sealed-ciphertext", "key_id": "v1"}])

    with make_directory(handler) as directory:
        job = directory.claim_request("req-1")

    assert job is not None
    assert job.request_id == "req-1"
    assert job.user_id == "u-1"
    assert job.sealed_credentials == "sealed-ciphertext"
    assert job.key_id == "v1"


def test_claim_request_returns_none_when_the_request_is_not_pending():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[])  # no pending row with this id

    with make_directory(handler) as directory:
        job = directory.claim_request("req-missing")

    assert job is None


def test_save_schedule_upserts_raw_groups_without_booking_path():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/rest/v1/schedules"
        assert request.headers["Prefer"] == "resolution=merge-duplicates,return=minimal"
        body = json.loads(request.content)
        assert body["user_id"] == "u-1"
        assert body["groups"] == {
            "MUS021": {"code": "MUS021", "state": "BOOKABLE", "free_places": 5, "day": "Lunes", "time": "10:00"}
        }
        assert "fetched_at" in body
        return httpx.Response(201)

    groups = {
        "MUS021": GroupAvailability(
            code="MUS021",
            state=GroupState.BOOKABLE,
            free_places=5,
            booking_path="book/MUS021",  # must NOT be serialized (design.md: no booking_path in cache)
            day="Lunes",
            time="10:00",
        )
    }

    with make_directory(handler) as directory:
        directory.save_schedule("u-1", groups)


def test_finish_request_patches_status_and_error_code():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "PATCH"
        assert request.url.path == "/rest/v1/refresh_requests"
        assert request.url.params["id"] == "eq.req-1"
        body = json.loads(request.content)
        assert body["status"] == "failed"
        assert body["error_code"] == "upv_unavailable"
        assert "finished_at" in body
        return httpx.Response(204)

    with make_directory(handler) as directory:
        directory.finish_request("req-1", False, "upv_unavailable")


def test_upsert_settings_posts_the_global_row():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/rest/v1/app_settings"
        assert request.headers["Prefer"] == "resolution=merge-duplicates,return=minimal"
        body = json.loads(request.content)
        assert body == {"id": 1, "settings": {"timezone": "Europe/Madrid"}}
        return httpx.Response(201)

    with make_directory(handler) as directory:
        directory.upsert_settings({"timezone": "Europe/Madrid"})


def test_load_upv_session_reads_the_sealed_session_row():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/rest/v1/upv_sessions"
        assert request.url.params["user_id"] == "eq.u-1"
        assert request.url.params["select"] == "sealed_session,key_id"
        return httpx.Response(200, json=[{"sealed_session": "sealed-session", "key_id": "v1"}])

    with make_directory(handler) as directory:
        loaded = directory.load_upv_session("u-1")

    assert loaded == StoredUpvSession(sealed_session="sealed-session", key_id="v1")


def test_load_upv_session_is_none_without_a_row():
    with make_directory(lambda request: httpx.Response(200, json=[])) as directory:
        assert directory.load_upv_session("u-1") is None


def test_save_upv_session_posts_to_the_rpc_and_returns_its_boolean():
    for returned in (True, False):

        def handler(request: httpx.Request) -> httpx.Response:
            assert request.method == "POST"
            assert request.url.path == "/rest/v1/rpc/save_upv_session"
            assert request.headers["apikey"] == SERVICE_KEY
            assert request.headers["Authorization"] == f"Bearer {SERVICE_KEY}"
            body = json.loads(request.content)
            assert body == {
                "p_user_id": "u-1",
                "p_credentials_sealed": "sealed-ciphertext",
                "p_sealed_session": "sealed-session",
                "p_key_id": "v1",
            }
            return httpx.Response(200, json=returned)

        with make_directory(handler) as directory:
            assert directory.save_upv_session("u-1", "sealed-ciphertext", "sealed-session", "v1") is returned


def test_delete_upv_session_deletes_the_users_row():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "DELETE"
        assert request.url.path == "/rest/v1/upv_sessions"
        assert request.url.params["user_id"] == "eq.u-1"
        assert request.headers["Prefer"] == "return=minimal"
        return httpx.Response(204)

    with make_directory(handler) as directory:
        directory.delete_upv_session("u-1")


def test_upv_session_calls_raise_on_an_http_error_response():
    # e.g. the `upv_sessions` table does not exist yet (migration 0011 not
    # applied): the refresh catches this and falls back to the password.
    with make_directory(lambda request: httpx.Response(404)) as directory:
        with pytest.raises(httpx.HTTPStatusError):
            directory.load_upv_session("u-1")
        with pytest.raises(httpx.HTTPStatusError):
            directory.save_upv_session("u-1", "sealed-ciphertext", "sealed-session", "v1")
        with pytest.raises(httpx.HTTPStatusError):
            directory.delete_upv_session("u-1")


def test_raises_on_an_http_error_response():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="internal error")

    with make_directory(handler) as directory:
        with pytest.raises(httpx.HTTPStatusError):
            directory.roster()
