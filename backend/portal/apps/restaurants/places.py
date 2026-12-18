"""Google Places search (Text Search, New API), through the API so the key stays on the server.

Only Pro-tier fields are asked for (no ratings, prices or opening hours), which keeps each
search in the cheaper billing tier. Nothing is stored but what the person adds to a list.
"""

from __future__ import annotations

import json
import urllib.request
from typing import Any

from pydantic import BaseModel, Field

from ...core.errors import Problem

API = "https://places.googleapis.com/v1/places:searchText"
TIMEOUT_SECONDS = 4
MAX_RESULTS = 10
FIELD_MASK = ",".join(
    f"places.{field}"
    for field in (
        "id",
        "displayName",
        "formattedAddress",
        "location",
        "googleMapsUri",
        "primaryTypeDisplayName",
    )
)


class PlaceSearchResult(BaseModel):
    place_id: str = Field(alias="placeId")
    name: str
    address: str = ""
    latitude: float | None = None
    longitude: float | None = None
    maps_url: str | None = Field(None, alias="mapsUrl")
    cuisine: str = ""

    model_config = {"populate_by_name": True}


class Unavailable(Problem):
    def __init__(self, detail: str = "Restaurant search is not available right now.") -> None:
        super().__init__(503, detail)


def _post(body: dict[str, Any], api_key: str) -> dict[str, Any]:
    request = urllib.request.Request(
        API,
        data=json.dumps(body).encode(),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": FIELD_MASK,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            data: dict[str, Any] = json.load(response)
            return data
    except (OSError, ValueError) as error:
        raise Unavailable() from error


def _maps_url(value: Any) -> str | None:
    url = str(value or "")
    return (
        url
        if url.startswith("https://maps.google.com/")
        or url.startswith("https://www.google.com/maps/")
        else None
    )


def search(query: str, api_key: str, language: str = "en") -> list[PlaceSearchResult]:
    data = _post(
        {
            "textQuery": query,
            "includedType": "restaurant",
            "languageCode": language,
            "pageSize": MAX_RESULTS,
        },
        api_key,
    )
    results: list[PlaceSearchResult] = []
    for place in data.get("places", [])[:MAX_RESULTS]:
        location = place.get("location") or {}
        results.append(
            PlaceSearchResult(
                place_id=str(place["id"])[:300],
                name=str((place.get("displayName") or {}).get("text") or "Unnamed")[:200],
                address=str(place.get("formattedAddress") or "")[:300],
                latitude=location.get("latitude"),
                longitude=location.get("longitude"),
                maps_url=_maps_url(place.get("googleMapsUri")),
                cuisine=str((place.get("primaryTypeDisplayName") or {}).get("text") or "")[:80],
            )
        )
    return results
