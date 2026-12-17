from __future__ import annotations

from fastapi.testclient import TestClient
from helpers import auth

ADMIN = "00000000-0000-4000-8000-000000000001"
USER = "00000000-0000-4000-8000-000000000002"
GUEST = "00000000-0000-4000-8000-000000000003"


def test_me_returns_own_profile(client: TestClient) -> None:
    body = client.get("/v1/me", headers=auth("user")).json()
    assert body["userId"] == USER
    assert body["role"] == "user"


def test_profile_update_rejects_unknown_fields(client: TestClient) -> None:
    response = client.patch("/v1/me", json={"role": "admin"}, headers=auth("user"))
    assert response.status_code == 422
    assert client.get("/v1/me", headers=auth("user")).json()["role"] == "user"


def test_directory_lists_others_but_not_guests_or_me(client: TestClient) -> None:
    ids = {u["userId"] for u in client.get("/v1/me/users", headers=auth("user")).json()["items"]}
    assert ids == {ADMIN}


def test_settings_round_trip(client: TestClient) -> None:
    assert client.get("/v1/admin/settings", headers=auth("admin")).json()["defaultRole"] == "guest"
    new = {"defaultRole": "user", "signupsOpen": False, "tmdbDailyCap": 500, "placesDailyCap": 50}
    assert client.put("/v1/admin/settings", json=new, headers=auth("admin")).status_code == 200
    assert client.get("/v1/admin/settings", headers=auth("admin")).json() == new


def test_admin_cannot_be_a_default_role(client: TestClient) -> None:
    response = client.put(
        "/v1/admin/settings", json={"defaultRole": "admin"}, headers=auth("admin")
    )
    assert response.status_code == 422


def test_role_changes(client: TestClient) -> None:
    response = client.put(
        f"/v1/admin/users/{GUEST}/role", json={"role": "user"}, headers=auth("admin")
    )
    assert response.json()["role"] == "user"
    # Never to admin, never your own, never another admin.
    assert (
        client.put(
            f"/v1/admin/users/{GUEST}/role", json={"role": "admin"}, headers=auth("admin")
        ).status_code
        == 422
    )
    assert (
        client.put(
            f"/v1/admin/users/{ADMIN}/role", json={"role": "user"}, headers=auth("admin")
        ).status_code
        == 409
    )
    assert (
        client.put(
            "/v1/admin/users/nobody/role", json={"role": "user"}, headers=auth("admin")
        ).status_code
        == 404
    )


def test_errors_are_problem_details(client: TestClient) -> None:
    body = client.get("/v1/me").json()
    assert body["status"] == 401
    assert body["title"] == "Unauthorized"
    assert body["instance"] == "/v1/me"


def test_expired_or_forged_tokens_are_refused(client: TestClient) -> None:
    import jwt

    forged = jwt.encode(
        {"sub": ADMIN, "cognito:groups": ["admin"]},
        "wrong-secret-of-32-bytes-at-least!",
        algorithm="HS256",
    )
    assert client.get("/v1/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    from helpers import SECRET
    from portal.local import local_token

    expired = local_token("admin", secret=SECRET, ttl=-10)
    assert client.get("/v1/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_requests_carry_a_request_id(client: TestClient) -> None:
    assert client.get("/v1/me", headers=auth("user")).headers["x-request-id"]
