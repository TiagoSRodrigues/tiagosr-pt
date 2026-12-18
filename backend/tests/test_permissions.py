"""The permission matrix: every route, called as every role, answers as expected.

Add a row for every new route. A route missing from the matrix fails test_every_route_is_covered.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import auth

OTHER_USER = "00000000-0000-4000-8000-000000000002"  # the seeded "user"
GUEST = "00000000-0000-4000-8000-000000000003"
USER_FILE = f"users/{OTHER_USER}/{'0' * 12}{'a' * 14}.png"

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
    (
        "POST",
        "/v1/files/uploads",
        {"fileName": "a.png", "contentType": "image/png", "size": 100},
        (401, 403, 201, 201),
    ),
    ("GET", f"/v1/files/download?key={USER_FILE}", None, (401, 404, 200, 200)),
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
    # From the OpenAPI document: FastAPI nests included routers, so app.routes is not flat.
    covered = {(method, path.replace(GUEST, "{user_id}")) for method, path, _, _ in MATRIX}
    paths = client.app.openapi()["paths"]  # type: ignore[attr-defined]
    seen = {
        (method.upper(), path)
        for path, operations in paths.items()
        if not path.startswith("/local")
        for method in operations
    }
    assert len(seen) >= 8
    missing = sorted(seen - {(m, p.split("?")[0]) for m, p in covered})
    assert not missing, f"add these routes to MATRIX: {missing}"
