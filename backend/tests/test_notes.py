from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from helpers import auth

N = "/v1/notes"
ADMIN = "00000000-0000-4000-8000-000000000001"


def new_notebook(client: TestClient) -> str:
    r = client.post(f"{N}/lists", json={"name": "Ideas"}, headers=auth("user"))
    assert r.status_code == 201
    list_id: str = r.json()["listId"]
    return list_id


def add(client: TestClient, list_id: str, data: dict[str, Any]) -> Any:
    return client.post(f"{N}/lists/{list_id}/entries", json={"data": data}, headers=auth("user"))


def test_notes_keep_markdown_and_tidy_tags(client: TestClient) -> None:
    list_id = new_notebook(client)
    body = "# Trip\n\n- [ ] book flights\n- [x] **passport**\n\n<script>alert(1)</script>"
    r = add(
        client, list_id, {"title": "Porto", "body": body, "tags": ["Travel", "travel ", "2027"]}
    )
    assert r.status_code == 201, r.text
    data = r.json()["data"]
    # Stored as written: the dashboard renders markdown without raw HTML.
    assert data["body"] == body
    assert data["tags"] == ["travel", "2027"]
    assert data["pinned"] is False


def test_notes_are_validated(client: TestClient) -> None:
    list_id = new_notebook(client)
    for bad in (
        {"title": ""},
        {"title": "x", "body": "a" * 20_001},
        {"title": "x", "tags": [f"t{i}" for i in range(11)]},
        {"title": "x", "tags": ["<b>"]},
        {"title": "x", "colour": "red"},
    ):
        assert add(client, list_id, bad).status_code == 422, bad


def test_a_shared_notebook_is_editable_by_editors_only(client: TestClient) -> None:
    list_id = new_notebook(client)
    note = add(client, list_id, {"title": "Shared"}).json()
    share = client.put(
        f"{N}/lists/{list_id}/members/{ADMIN}",
        json={"role": "viewer"},
        headers=auth("user"),
    )
    assert share.status_code == 200, share.text
    edit = {"version": note["version"], "data": {"title": "Changed"}}
    url = f"{N}/lists/{list_id}/entries/{note['entryId']}"
    # Admins see everything but a viewer role still cannot write.
    assert client.put(url, json=edit, headers=auth("admin")).status_code == 403
    assert client.put(url, json=edit, headers=auth("user")).status_code == 200
