from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient
from helpers import auth

USER = "00000000-0000-4000-8000-000000000002"
ADMIN = "00000000-0000-4000-8000-000000000001"


def upload(client: TestClient, **body: object) -> httpx.Response:
    payload = {"fileName": "photo.jpg", "contentType": "image/jpeg", "size": 1000, **body}
    response: httpx.Response = client.post("/v1/files/uploads", json=payload, headers=auth("user"))
    return response


def test_upload_is_a_presigned_post_bound_to_type_size_and_folder(client: TestClient) -> None:
    import base64
    import json

    r = upload(client)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["key"].startswith(f"users/{USER}/")
    assert body["key"].endswith(".jpg")
    assert body["fields"]["Content-Type"] == "image/jpeg"
    policy = json.loads(base64.b64decode(body["fields"]["policy"]))
    conditions = policy["conditions"]
    assert ["content-length-range", 1, 5 * 1024 * 1024] in conditions
    assert {"Content-Type": "image/jpeg"} in conditions
    assert {"key": body["key"]} in conditions
    assert body["expiresAt"] > 0


def test_upload_limits(client: TestClient) -> None:
    assert upload(client, size=6 * 1024 * 1024).status_code == 413
    assert upload(client, contentType="text/html").status_code == 422
    assert upload(client, contentType="image/svg+xml").status_code == 422
    assert upload(client, extra=1).status_code == 422


def test_daily_upload_limit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from portal.apps.files import router

    monkeypatch.setattr(router, "UPLOADS_PER_DAY", 1)
    assert upload(client).status_code == 201
    assert upload(client).status_code == 429


def test_download_only_own_files(client: TestClient) -> None:
    key = upload(client).json()["key"]
    own = client.get("/v1/files/download", params={"key": key}, headers=auth("user"))
    assert own.status_code == 200
    assert "X-Amz-Signature" in own.json()["url"]
    admin_key = key.replace(USER, ADMIN)
    other = client.get("/v1/files/download", params={"key": admin_key}, headers=auth("user"))
    assert other.status_code == 404
    for bad in ("../etc/passwd", f"users/{USER}/../x.jpg", f"users/{USER}/x.exe"):
        r = client.get("/v1/files/download", params={"key": bad}, headers=auth("user"))
        assert r.status_code == 404
