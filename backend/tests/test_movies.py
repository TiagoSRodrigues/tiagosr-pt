from __future__ import annotations

import io
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from helpers import auth

M = "/v1/movies"


def new_list(client: TestClient) -> str:
    r = client.post(f"{M}/lists", json={"name": "Weekend"}, headers=auth("user"))
    assert r.status_code == 201
    list_id: str = r.json()["listId"]
    return list_id


def add(client: TestClient, list_id: str, data: dict[str, Any]) -> Any:
    return client.post(f"{M}/lists/{list_id}/entries", json={"data": data}, headers=auth("user"))


def test_titles_are_validated(client: TestClient) -> None:
    list_id = new_list(client)
    ok = add(
        client,
        list_id,
        {
            "title": "Arrival",
            "mediaType": "movie",
            "year": 2016,
            "tmdbId": 329865,
            "posterPath": "/x2FJsf1ElAgr63Y3PNPtJrcmpoe.jpg",
            "status": "watched",
            "rating": 4.5,
            "watchedOn": "2026-12-01",
        },
    )
    assert ok.status_code == 201, ok.text
    assert ok.json()["data"]["rating"] == 4.5
    for bad in (
        {"title": "x", "rating": 4},  # a rating needs "watched"
        {"title": "x", "status": "watched", "rating": 4.2},  # half stars only
        {"title": "x", "posterPath": "https://evil.example/x.jpg"},  # a TMDB path, not a URL
        {"title": "x", "mediaType": "book"},
    ):
        assert add(client, list_id, bad).status_code == 422, bad


def test_search_needs_the_tmdb_key(client: TestClient) -> None:
    r = client.get(f"{M}/search", params={"q": "dune"}, headers=auth("user"))
    assert r.status_code == 503
    assert "by hand" in r.json()["detail"]


@pytest.fixture
def tmdb(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Fake TMDB: records the URLs asked for and answers a fixed multi search."""
    monkeypatch.setenv("TMDB_API_KEY", "test-key")
    seen: list[str] = []
    payload = {
        "results": [
            {
                "id": 1,
                "media_type": "movie",
                "title": "Dune",
                "release_date": "2021-09-15",
                "poster_path": "/d.jpg",
                "overview": "Spice.",
            },
            {"id": 2, "media_type": "tv", "name": "Dune: Prophecy", "first_air_date": "2024-11-17"},
            {"id": 3, "media_type": "person", "name": "Someone"},
        ]
    }

    def fake_urlopen(request: Any, timeout: float) -> io.BytesIO:
        seen.append(request.full_url)
        assert request.headers["Authorization"] == "Bearer test-key"
        return io.BytesIO(json.dumps(payload).encode())

    import urllib.request

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return seen


def test_search_maps_results_and_skips_people(client: TestClient, tmdb: list[str]) -> None:
    r = client.get(f"{M}/search", params={"q": "dune"}, headers=auth("user"))
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert [(i["title"], i["mediaType"], i["year"]) for i in items] == [
        ("Dune", "movie", 2021),
        ("Dune: Prophecy", "tv", 2024),
    ]
    assert tmdb[0].startswith("https://api.themoviedb.org/3/search/multi?query=dune")


def test_search_has_a_portal_wide_cap(client: TestClient, tmdb: list[str]) -> None:
    from portal.core.settings import GlobalSettings, save_settings

    save_settings(GlobalSettings(tmdb_daily_cap=1))
    assert client.get(f"{M}/search", params={"q": "dune"}, headers=auth("user")).status_code == 200
    again = client.get(f"{M}/search", params={"q": "dune"}, headers=auth("admin"))
    assert again.status_code == 429
    assert len(tmdb) == 1


def test_search_is_for_signed_in_writers(client: TestClient, tmdb: list[str]) -> None:
    assert client.get(f"{M}/search", params={"q": "dune"}, headers=auth("guest")).status_code == 403
    assert client.get(f"{M}/search", params={"q": "d"}, headers=auth("user")).status_code == 422
