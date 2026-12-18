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
# Ids that exist nowhere: the matrix checks who gets past authentication and roles.
LIST = "0" * 12 + "a" * 14
ENTRY = "0" * 12 + "b" * 14
SUGGESTION = "0" * 12 + "c" * 14
M = "/v1/movies"
R = "/v1/restaurants"
N = "/v1/notes"
PLACEHOLDERS = {
    GUEST: "{user_id}",
    LIST: "{list_id}",
    ENTRY: "{entry_id}",
    SUGGESTION: "{suggestion_id}",
}


def _template(path: str) -> str:
    path = path.split("?")[0]
    for value, name in PLACEHOLDERS.items():
        path = path.replace(value, name)
    return path


def _list_app(
    p: str, entry: dict[str, Any]
) -> list[tuple[str, str, dict[str, Any] | None, tuple[int, int, int, int]]]:
    """The rows every list app gets from lists_router. Unknown lists answer 404, never 403,
    so their existence does not leak; guests are refused every write first."""
    hidden = (401, 404, 404, 404)
    write = (401, 403, 404, 404)
    return [
        ("GET", f"{p}/lists", None, (401, 200, 200, 200)),
        ("POST", f"{p}/lists", {"name": "x"}, (401, 403, 201, 201)),
        ("GET", f"{p}/lists/{LIST}", None, hidden),
        ("PATCH", f"{p}/lists/{LIST}", {"version": 1, "name": "y"}, write),
        ("DELETE", f"{p}/lists/{LIST}", None, write),
        ("GET", f"{p}/lists/{LIST}/members", None, hidden),
        ("PUT", f"{p}/lists/{LIST}/members/{GUEST}", {"role": "viewer"}, write),
        ("DELETE", f"{p}/lists/{LIST}/members/{GUEST}", None, write),
        ("GET", f"{p}/lists/{LIST}/entries", None, hidden),
        ("POST", f"{p}/lists/{LIST}/entries", {"data": entry}, write),
        ("PUT", f"{p}/lists/{LIST}/entries/{ENTRY}", {"version": 1, "data": entry}, write),
        ("DELETE", f"{p}/lists/{LIST}/entries/{ENTRY}", None, write),
        ("GET", f"{p}/suggestions", None, (401, 403, 200, 200)),
        ("GET", f"{p}/suggestions/sent", None, (401, 403, 200, 200)),
        # The seeded user cannot suggest to themself (400); the admin can (201).
        ("POST", f"{p}/suggestions", {"toId": OTHER_USER, "data": entry}, (401, 403, 400, 201)),
        ("POST", f"{p}/suggestions/{SUGGESTION}/accept", {"listId": LIST}, write),
        ("POST", f"{p}/suggestions/{SUGGESTION}/decline", None, write),
    ]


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
    *_list_app(M, {"title": "x"}),
    # TMDB is not configured in tests: signed-in writers reach it and get 503.
    ("GET", f"{M}/search?q=dune", None, (401, 403, 503, 503)),
    *_list_app(R, {"name": "x"}),
    # Google Places is not configured in tests either.
    ("GET", f"{R}/search?q=sushi", None, (401, 403, 503, 503)),
    *_list_app(N, {"title": "x"}),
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
    covered = {(method, _template(path)) for method, path, _, _ in MATRIX}
    paths = client.app.openapi()["paths"]  # type: ignore[attr-defined]
    seen = {
        (method.upper(), path)
        for path, operations in paths.items()
        if not path.startswith("/local")
        for method in operations
    }
    assert len(seen) >= 8
    missing = sorted(seen - covered)
    assert not missing, f"add these routes to MATRIX: {missing}"
