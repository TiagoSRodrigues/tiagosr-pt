"""The shared lists core, through a small "things" app built with lists_router."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from helpers import auth
from pydantic import BaseModel, Field

ADMIN = "00000000-0000-4000-8000-000000000001"
USER = "00000000-0000-4000-8000-000000000002"
GUEST = "00000000-0000-4000-8000-000000000003"
FRIEND = "00000000-0000-4000-8000-000000000004"
P = "/v1/things"


class Thing(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    rating: float | None = Field(None, ge=0, le=5)

    model_config = {"extra": "forbid"}


@pytest.fixture
def things(client: TestClient) -> TestClient:
    from portal.core import users
    from portal.core.app import create_app
    from portal.core.config import app_setting
    from portal.core.lists import ListStore
    from portal.core.lists_api import lists_router

    users.create_user(
        users.UserProfile(
            user_id=FRIEND,
            email="friend@example.com",
            display_name="Friend",
            role="user",
            created_at=users.now(),
        )
    )
    app = create_app(
        [lists_router(P, store=lambda: ListStore(app_setting("THINGS_TABLE")), entry_model=Thing)]
    )
    return TestClient(app)


def token(user_id: str) -> dict[str, str]:
    """A user-role token for the extra seeded friend."""
    import time

    import jwt
    from helpers import SECRET

    claims = {"sub": user_id, "cognito:groups": ["user"], "exp": int(time.time()) + 600}
    return {"Authorization": f"Bearer {jwt.encode(claims, SECRET, algorithm='HS256')}"}


def make_list(c: TestClient, role: str = "user", name: str = "Watch") -> dict[str, object]:
    r = c.post(f"{P}/lists", json={"name": name}, headers=auth(role))
    assert r.status_code == 201, r.text
    body: dict[str, object] = r.json()
    return body


def test_owner_creates_and_reads_a_list(things: TestClient) -> None:
    created = make_list(things)
    assert created["myRole"] == "owner"
    assert created["ownerId"] == USER
    mine = things.get(f"{P}/lists", headers=auth("user")).json()
    assert [x["listId"] for x in mine["items"]] == [created["listId"]]
    assert things.get(f"{P}/lists", headers=auth("admin")).json()["items"] == []


def test_lists_are_private_until_shared(things: TestClient) -> None:
    list_id = make_list(things)["listId"]
    friend = token(FRIEND)
    assert things.get(f"{P}/lists/{list_id}", headers=friend).status_code == 404
    assert things.get(f"{P}/lists/{list_id}", headers=auth("guest")).status_code == 404
    # The admin can read everything but not change it.
    assert things.get(f"{P}/lists/{list_id}", headers=auth("admin")).json()["myRole"] == "viewer"
    r = things.post(
        f"{P}/lists/{list_id}/entries", json={"data": {"title": "x"}}, headers=auth("admin")
    )
    assert r.status_code == 403


def test_sharing_roles(things: TestClient) -> None:
    list_id = make_list(things)["listId"]
    friend = token(FRIEND)
    r = things.put(
        f"{P}/lists/{list_id}/members/{FRIEND}", json={"role": "viewer"}, headers=auth("user")
    )
    assert r.status_code == 200, r.text
    assert things.get(f"{P}/lists", headers=friend).json()["items"][0]["myRole"] == "viewer"
    entry = {"data": {"title": "Dune", "rating": 4.5}}
    assert (
        things.post(f"{P}/lists/{list_id}/entries", json=entry, headers=friend).status_code == 403
    )
    things.put(
        f"{P}/lists/{list_id}/members/{FRIEND}", json={"role": "editor"}, headers=auth("user")
    )
    r = things.post(f"{P}/lists/{list_id}/entries", json=entry, headers=friend)
    assert r.status_code == 201
    assert r.json()["data"] == {"title": "Dune", "rating": 4.5}
    members = things.get(f"{P}/lists/{list_id}/members", headers=friend).json()
    assert {(m["displayName"], m["role"]) for m in members} == {
        ("Ana (user)", "owner"),
        ("Friend", "editor"),
    }
    # Editors cannot share or rename; only the owner can.
    assert (
        things.put(
            f"{P}/lists/{list_id}/members/{ADMIN}", json={"role": "viewer"}, headers=friend
        ).status_code
        == 403
    )
    assert (
        things.patch(
            f"{P}/lists/{list_id}", json={"version": 1, "name": "x"}, headers=friend
        ).status_code
        == 403
    )
    # A member can leave.
    assert things.delete(f"{P}/lists/{list_id}/members/{FRIEND}", headers=friend).status_code == 204
    assert things.get(f"{P}/lists/{list_id}", headers=friend).status_code == 404
    assert things.get(f"{P}/lists/{list_id}", headers=auth("user")).json()["memberCount"] == 1


def test_cannot_share_with_guests_or_strangers(things: TestClient) -> None:
    list_id = make_list(things)["listId"]
    for target in (GUEST, "00000000-0000-4000-8000-00000000ffff"):
        r = things.put(
            f"{P}/lists/{list_id}/members/{target}", json={"role": "viewer"}, headers=auth("user")
        )
        assert r.status_code == 404
    r = things.put(
        f"{P}/lists/{list_id}/members/{FRIEND}", json={"role": "owner"}, headers=auth("user")
    )
    assert r.status_code == 400


def test_versioned_updates(things: TestClient) -> None:
    created = make_list(things)
    url = f"{P}/lists/{created['listId']}"
    r = things.patch(url, json={"version": 1, "name": "Renamed"}, headers=auth("user"))
    assert r.json()["version"] == 2
    stale = things.patch(url, json={"version": 1, "name": "Again"}, headers=auth("user"))
    assert stale.status_code == 409
    e = things.post(f"{url}/entries", json={"data": {"title": "A"}}, headers=auth("user")).json()
    entry_url = f"{url}/entries/{e['entryId']}"
    ok = things.put(entry_url, json={"version": 1, "data": {"title": "B"}}, headers=auth("user"))
    assert ok.json()["version"] == 2
    assert (
        things.put(
            entry_url, json={"version": 1, "data": {"title": "C"}}, headers=auth("user")
        ).status_code
        == 409
    )
    assert things.delete(entry_url, headers=auth("user")).status_code == 204
    assert things.delete(entry_url, headers=auth("user")).status_code == 404


def test_demo_lists_are_what_guests_see(things: TestClient) -> None:
    created = make_list(things, role="admin", name="Demo")
    url = f"{P}/lists/{created['listId']}"
    things.post(f"{url}/entries", json={"data": {"title": "Example"}}, headers=auth("admin"))
    assert things.get(f"{P}/lists", headers=auth("guest")).json()["items"] == []
    # Only the admin may mark a demo list.
    user_list = make_list(things)
    r = things.patch(
        f"{P}/lists/{user_list['listId']}", json={"version": 1, "demo": True}, headers=auth("user")
    )
    assert r.status_code == 403
    assert (
        things.patch(url, json={"version": 1, "demo": True}, headers=auth("admin")).status_code
        == 200
    )
    seen = things.get(f"{P}/lists", headers=auth("guest")).json()["items"]
    assert [x["name"] for x in seen] == ["Demo"]
    assert seen[0]["myRole"] == "viewer"
    entries = things.get(f"{url}/entries", headers=auth("guest")).json()["items"]
    assert [e["data"]["title"] for e in entries] == ["Example"]
    assert (
        things.post(
            f"{url}/entries", json={"data": {"title": "x"}}, headers=auth("guest")
        ).status_code
        == 403
    )


def test_paging_newest_first_and_cursor_bound_to_list(things: TestClient) -> None:
    a = make_list(things)["listId"]
    b = make_list(things, name="Other")["listId"]
    for i in range(5):
        things.post(
            f"{P}/lists/{a}/entries", json={"data": {"title": f"t{i}"}}, headers=auth("user")
        )
    first = things.get(f"{P}/lists/{a}/entries?limit=2", headers=auth("user")).json()
    assert [e["data"]["title"] for e in first["items"]] == ["t4", "t3"]
    second = things.get(
        f"{P}/lists/{a}/entries?limit=2&cursor={first['nextCursor']}", headers=auth("user")
    ).json()
    assert [e["data"]["title"] for e in second["items"]] == ["t2", "t1"]
    stolen = things.get(f"{P}/lists/{b}/entries?cursor={first['nextCursor']}", headers=auth("user"))
    assert stolen.status_code == 400
    assert (
        things.get(f"{P}/lists/{a}/entries?cursor=nonsense!", headers=auth("user")).status_code
        == 400
    )


def test_idempotency_key_creates_once(things: TestClient) -> None:
    headers = {**auth("user"), "Idempotency-Key": "abc12345-retry"}
    one = things.post(f"{P}/lists", json={"name": "Once"}, headers=headers).json()
    two = things.post(f"{P}/lists", json={"name": "Once"}, headers=headers).json()
    assert one == two
    assert len(things.get(f"{P}/lists", headers=auth("user")).json()["items"]) == 1
    bad = {**auth("user"), "Idempotency-Key": "no"}
    assert things.post(f"{P}/lists", json={"name": "x"}, headers=bad).status_code == 400


def test_daily_limit(things: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from portal.core import lists_api

    monkeypatch.setattr(lists_api, "LISTS_PER_DAY", 2)
    make_list(things)
    make_list(things)
    r = things.post(f"{P}/lists", json={"name": "Third"}, headers=auth("user"))
    assert r.status_code == 429


def test_entry_data_is_validated(things: TestClient) -> None:
    list_id = make_list(things)["listId"]
    url = f"{P}/lists/{list_id}/entries"
    assert things.post(url, json={"data": {"title": ""}}, headers=auth("user")).status_code == 422
    assert (
        things.post(url, json={"data": {"title": "x", "evil": 1}}, headers=auth("user")).status_code
        == 422
    )


def test_delete_list_removes_everything(things: TestClient) -> None:
    list_id = make_list(things)["listId"]
    things.put(
        f"{P}/lists/{list_id}/members/{FRIEND}", json={"role": "editor"}, headers=auth("user")
    )
    things.post(f"{P}/lists/{list_id}/entries", json={"data": {"title": "x"}}, headers=auth("user"))
    assert things.delete(f"{P}/lists/{list_id}", headers=token(FRIEND)).status_code == 403
    assert things.delete(f"{P}/lists/{list_id}", headers=auth("user")).status_code == 204
    import boto3

    left = boto3.resource("dynamodb", region_name="eu-south-2").Table("things").scan()["Items"]
    assert [i for i in left if not str(i["pk"]).startswith(("RATE#", "IDEM#"))] == []


def test_suggestions_flow(things: TestClient) -> None:
    friend = token(FRIEND)
    target = make_list(things)["listId"]
    r = things.post(
        f"{P}/suggestions",
        json={"toId": USER, "data": {"title": "Arrival"}, "note": "You'll love it"},
        headers=friend,
    )
    assert r.status_code == 201, r.text
    suggestion = r.json()
    assert (suggestion["fromName"], suggestion["toName"]) == ("Friend", "Ana (user)")
    inbox = things.get(f"{P}/suggestions", headers=auth("user")).json()["items"]
    assert [s["suggestionId"] for s in inbox] == [suggestion["suggestionId"]]
    url = f"{P}/suggestions/{suggestion['suggestionId']}"
    # Only the recipient can answer, into a list they can edit.
    assert things.post(f"{url}/decline", headers=friend).status_code == 404
    accepted = things.post(f"{url}/accept", json={"listId": target}, headers=auth("user")).json()
    assert accepted["status"] == "accepted"
    entries = things.get(f"{P}/lists/{target}/entries", headers=auth("user")).json()["items"]
    assert [e["data"]["title"] for e in entries] == ["Arrival"]
    assert things.post(f"{url}/decline", headers=auth("user")).status_code == 409
    sent = things.get(f"{P}/suggestions/sent", headers=friend).json()["items"]
    assert sent[0]["status"] == "accepted"


def test_suggestions_only_to_registered_people(things: TestClient) -> None:
    for to in (GUEST, USER):
        headers = auth("user")
        r = things.post(
            f"{P}/suggestions", json={"toId": to, "data": {"title": "x"}}, headers=headers
        )
        assert r.status_code in (400, 404)
    r = things.post(
        f"{P}/suggestions", json={"toId": FRIEND, "data": {"title": "x"}}, headers=auth("guest")
    )
    assert r.status_code == 403
