"""The permission matrix: every route, called as every role, answers as expected.

Add a row for every new route. A route missing from the matrix fails test_every_route_is_covered.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from helpers import auth

OTHER_USER = "00000000-0000-4000-8000-000000000002"  # the seeded "user"
GUEST = "00000000-0000-4000-8000-000000000003"

# (method, path, body) -> expected status for anonymous, guest, user, admin.
MATRIX: list[tuple[str, str, dict[str, Any] | None, tuple[int, int, int, int]]] = [
    ("GET", "/v1/me", None, (401, 200, 200, 200)),
    ("PATCH", "/v1/me", {"theme": "dark"}, (401, 200, 200, 200)),
    ("PATCH", "/v1/me", {"displayName": "New name"}, (401, 403, 200, 200)),
    ("GET", "/v1/me/users", None, (401, 403, 200, 200)),
    ("GET", "/v1/admin/settings", None, (401, 403, 403, 200)),
    (
        "PUT",
        "/v1/admin/settings",
        {"defaultRole": "guest", "signupsOpen": True},
        (401, 403, 403, 200),
    ),
    ("GET", "/v1/admin/users", None, (401, 403, 403, 200)),
    ("PUT", f"/v1/admin/users/{GUEST}/role", {"role": "user"}, (401, 403, 403, 200)),
]
ROLES = (None, "guest", "user", "admin")


@pytest.mark.parametrize(
    ("method", "path", "body", "role", "expected"),
    [
        pytest.param(method, path, body, role, expected[i], id=f"{method} {path} as {role}")
        for method, path, body, expected in MATRIX
        for i, role in enumerate(ROLES)
    ],
)
def test_matrix(
    client: TestClient,
    method: str,
    path: str,
    body: dict[str, Any] | None,
    role: str | None,
    expected: int,
) -> None:
    response = client.request(method, path, json=body, headers=auth(role))
    assert response.status_code == expected, response.text
    if expected >= 400:
        assert response.headers["content-type"] == "application/problem+json"


def test_every_route_is_covered(client: TestClient) -> None:
    covered = {(method, path.replace(GUEST, "{user_id}")) for method, path, _, _ in MATRIX}
    for route in client.app.routes:  # type: ignore[attr-defined]
        if not isinstance(route, APIRoute) or route.path.startswith("/local"):
            continue
        for method in route.methods or set():
            assert (method, route.path) in covered, f"add {method} {route.path} to MATRIX"
