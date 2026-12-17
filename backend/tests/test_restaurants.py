from __future__ import annotations

import io
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import auth

R = "/v1/restaurants"


def new_list(client: TestClient) -> str:
    r = client.post(f"{R}/lists", json={"name": "Lisbon"}, headers=auth("user"))
    assert r.status_code == 201
    list_id: str = r.json()["listId"]
    return list_id


def add(client: TestClient, list_id: str, data: dict[str, Any]) -> Any:
    return client.post(f"{R}/lists/{list_id}/entries", json={"data": data}, headers=auth("user"))


def test_restaurants_are_validated(client: TestClient) -> None:
    list_id = new_list(client)
    ok = add(
        client,
        list_id,
        {
            "name": "Taberna da Rua das Flores",
            "placeId": "ChIJ0abc-123_x",
            "address": "Rua das Flores 103, Lisboa",
            "city": "Lisboa",
            "latitude": 38.71,
            "longitude": -9.14,
            "mapsUrl": "https://maps.google.com/?cid=123",
            "cuisine": "Portuguese",
            "price": 2,
            "status": "visited",
            "rating": 4.5,
            "visitedOn": "2026-11-20",
        },
    )
    assert ok.status_code == 201, ok.text
    assert ok.json()["data"]["cuisine"] == "Portuguese"
    for bad in (
        {"name": "x", "rating": 4},  # a rating needs "visited"
        {"name": "x", "price": 5},
        {"name": "x", "mapsUrl": "https://evil.example/maps"},  # Google Maps links only
        {"name": "x", "placeId": "<script>"},
        {"name": "x", "latitude": 91},
        {"name": "x", "stars": 3},  # unknown fields are refused
    ):
        assert add(client, list_id, bad).status_code == 422, bad


def test_search_needs_the_places_key(client: TestClient) -> None:
    r = client.get(f"{R}/search", params={"q": "sushi"}, headers=auth("user"))
    assert r.status_code == 503
    assert "by hand" in r.json()["detail"]


@pytest.fixture
def google(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Fake Places: records the requests and answers a fixed text search."""
    monkeypatch.setenv("PLACES_API_KEY", "test-key")
    seen: list[dict[str, Any]] = []
    payload = {
        "places": [
            {
                "id": "ChIJ1",
                "displayName": {"text": "Sushi Bar"},
                "formattedAddress": "Rua A 1, Lisboa",
                "location": {"latitude": 38.7, "longitude": -9.1},
                "googleMapsUri": "https://maps.google.com/?cid=1",
                "primaryTypeDisplayName": {"text": "Japanese restaurant"},
            },
            {"id": "ChIJ2", "googleMapsUri": "javascript:alert(1)"},
        ]
    }

    def fake_urlopen(request: Any, timeout: float) -> io.BytesIO:
        seen.append(
            {
                "url": request.full_url,
                "key": request.headers["X-goog-api-key"],
                "mask": request.headers["X-goog-fieldmask"],
                "body": json.loads(request.data),
            }
        )
        return io.BytesIO(json.dumps(payload).encode())

    import urllib.request

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return seen


def test_search_maps_results_and_drops_odd_links(
    client: TestClient, google: list[dict[str, Any]]
) -> None:
    r = client.get(f"{R}/search", params={"q": "sushi lisboa"}, headers=auth("user"))
    assert r.status_code == 200, r.text
    first, second = r.json()["items"]
    assert first["name"] == "Sushi Bar"
    assert first["cuisine"] == "Japanese restaurant"
    assert first["mapsUrl"] == "https://maps.google.com/?cid=1"
    assert second["name"] == "Unnamed"
    assert second["mapsUrl"] is None
    request = google[0]
    assert request["url"] == "https://places.googleapis.com/v1/places:searchText"
    assert request["key"] == "test-key"
    assert request["body"]["textQuery"] == "sushi lisboa"
    # Pro-tier fields only: no rating, price or opening hours.
    assert "rating" not in request["mask"]
    assert "priceLevel" not in request["mask"]


def test_search_has_a_portal_wide_cap(client: TestClient, google: list[dict[str, Any]]) -> None:
    from portal.core.settings import GlobalSettings, save_settings

    save_settings(GlobalSettings(places_daily_cap=1))
    assert client.get(f"{R}/search", params={"q": "sushi"}, headers=auth("user")).status_code == 200
    again = client.get(f"{R}/search", params={"q": "sushi"}, headers=auth("admin"))
    assert again.status_code == 429
    assert len(google) == 1


def test_search_is_for_signed_in_writers(client: TestClient, google: list[dict[str, Any]]) -> None:
    assert (
        client.get(f"{R}/search", params={"q": "sushi"}, headers=auth("guest")).status_code == 403
    )
    assert client.get(f"{R}/search", params={"q": "s"}, headers=auth("user")).status_code == 422
