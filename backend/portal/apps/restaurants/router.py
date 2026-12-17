"""/v1/restaurants: lists of restaurants (to try, been there), shared and suggested.

Lists, sharing and suggestions come from the lists core (``lists_router``); this module adds
the entry model and Google Places search.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any, Literal

from fastapi import Query
from pydantic import BaseModel, Field, model_validator

from ...core.auth import Writer
from ...core.config import app_setting
from ...core.db import table
from ...core.guards import daily_limit
from ...core.lists import ListStore
from ...core.lists_api import lists_router
from ...core.secrets import NotConfigured, secret
from ...core.settings import load_settings
from . import places

SEARCHES_PER_PERSON_PER_DAY = 30
MAPS_URL_RE = r"^https://(maps\.google\.com|www\.google\.com/maps)/"


class Restaurant(BaseModel):
    """One restaurant in a list."""

    name: str = Field(min_length=1, max_length=200)
    place_id: str | None = Field(None, alias="placeId", max_length=300, pattern=r"^[\w-]+$")
    address: str = Field("", max_length=300)
    city: str = Field("", max_length=100)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    maps_url: str | None = Field(None, alias="mapsUrl", max_length=500, pattern=MAPS_URL_RE)
    cuisine: str = Field("", max_length=80)
    price: int | None = Field(None, ge=1, le=4)
    status: Literal["to-visit", "visited"] = "to-visit"
    rating: float | None = Field(None, ge=0.5, le=5, multiple_of=0.5)
    visited_on: dt.date | None = Field(None, alias="visitedOn")
    notes: str = Field("", max_length=2000)

    model_config = {"populate_by_name": True, "extra": "forbid"}

    @model_validator(mode="after")
    def _visited_fields(self) -> Restaurant:
        if self.status == "to-visit" and (self.rating is not None or self.visited_on):
            raise ValueError("Rating and date visited are for places you have been to.")
        return self


def store() -> ListStore:
    return ListStore(app_setting("RESTAURANTS_TABLE"))


router = lists_router("/v1/restaurants", store=store, entry_model=Restaurant, tags=["restaurants"])


class PlaceSearchResults(BaseModel):
    items: list[places.PlaceSearchResult]


@router.get("/search", response_model=PlaceSearchResults, response_model_by_alias=True)
def search(
    principal: Writer,
    q: Annotated[str, Query(min_length=2, max_length=100)],
    lang: Annotated[Literal["en", "pt"], Query()] = "en",
) -> Any:
    """Search Google Places. Each search costs money, so it counts toward a small daily cap
    per person and the portal-wide cap set by the admin (``placesDailyCap``)."""
    try:
        key = secret("PLACES_API_KEY")
    except NotConfigured as error:
        raise places.Unavailable(
            "Restaurant search is not set up yet. Add the place by hand."
        ) from error
    restaurants = table(app_setting("RESTAURANTS_TABLE"))
    daily_limit(restaurants, principal.user_id, "places", SEARCHES_PER_PERSON_PER_DAY)
    daily_limit(restaurants, "portal", "places", load_settings().places_daily_cap)
    return PlaceSearchResults(items=places.search(q.strip(), key, lang))
