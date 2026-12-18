"""TMDB search, through the API so the key stays on the server.

Only search is used: titles, years, posters and overviews, to fill in an entry. Results are
small and nothing is stored but what the person adds to a list.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any, Literal

from pydantic import BaseModel, Field

from ...core.errors import Problem

API = "https://api.themoviedb.org/3"
TIMEOUT_SECONDS = 4
MediaType = Literal["movie", "tv"]
# Every URL this module calls, fixed: no part of a request URL comes from the caller but the
# url-encoded query string.
SEARCH_URLS: dict[MediaType | None, str] = {
    "movie": f"{API}/search/movie",
    "tv": f"{API}/search/tv",
    None: f"{API}/search/multi",
}


class TitleSearchResult(BaseModel):
    tmdb_id: int = Field(alias="tmdbId")
    media_type: MediaType = Field(alias="mediaType")
    title: str
    year: int | None = None
    poster_path: str | None = Field(None, alias="posterPath")
    overview: str = ""

    model_config = {"populate_by_name": True}


class Unavailable(Problem):
    def __init__(self, detail: str = "Movie search is not available right now.") -> None:
        super().__init__(503, detail)


def _get(url: str, params: dict[str, str], api_key: str) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(  # noqa: S310 - fixed https host
        f"{url}?{query}",
        headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            data: dict[str, Any] = json.load(response)
            return data
    except (OSError, ValueError) as error:
        raise Unavailable() from error


def _year(date: str | None) -> int | None:
    return int(date[:4]) if date and date[:4].isdigit() else None


def search(query: str, media_type: MediaType | None, api_key: str) -> list[TitleSearchResult]:
    data = _get(SEARCH_URLS[media_type], {"query": query, "include_adult": "false"}, api_key)
    results: list[TitleSearchResult] = []
    for item in data.get("results", [])[:20]:
        kind = media_type or item.get("media_type")
        if kind not in ("movie", "tv"):
            continue  # people, in a multi search
        results.append(
            TitleSearchResult(
                tmdb_id=int(item["id"]),
                media_type=kind,
                title=str(item.get("title") or item.get("name") or "Untitled")[:200],
                year=_year(item.get("release_date") or item.get("first_air_date")),
                poster_path=item.get("poster_path") or None,
                overview=str(item.get("overview") or "")[:1000],
            )
        )
    return results
