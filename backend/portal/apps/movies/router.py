"""/v1/movies: lists of movies and series (to watch, watched), shared and suggested.

Lists, sharing and suggestions come from the lists core (``lists_router``); this module adds
the entry model and TMDB search.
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
from . import tmdb

SEARCHES_PER_PERSON_PER_DAY = 200
POSTER_RE = r"^/[A-Za-z0-9_-]{1,64}\.(jpg|png)$"


class Title(BaseModel):
    """One movie or series in a list."""

    title: str = Field(min_length=1, max_length=200)
    media_type: Literal["movie", "tv"] = Field("movie", alias="mediaType")
    year: int | None = Field(None, ge=1870, le=2100)
    tmdb_id: int | None = Field(None, alias="tmdbId", ge=1)
    poster_path: str | None = Field(None, alias="posterPath", pattern=POSTER_RE)
    overview: str = Field("", max_length=1000)
    status: Literal["to-watch", "watched"] = "to-watch"
    rating: float | None = Field(None, ge=0.5, le=5, multiple_of=0.5)
    watched_on: dt.date | None = Field(None, alias="watchedOn")
    notes: str = Field("", max_length=2000)

    model_config = {"populate_by_name": True, "extra": "forbid"}

    @model_validator(mode="after")
    def _watched_fields(self) -> Title:
        if self.status == "to-watch" and (self.rating is not None or self.watched_on):
            raise ValueError("Rating and date watched are for titles you have watched.")
        return self


def store() -> ListStore:
    return ListStore(app_setting("MOVIES_TABLE"))


router = lists_router("/v1/movies", store=store, entry_model=Title, tags=["movies"])


class TitleSearchResults(BaseModel):
    items: list[tmdb.TitleSearchResult]


@router.get("/search", response_model=TitleSearchResults, response_model_by_alias=True)
def search(
    principal: Writer,
    q: Annotated[str, Query(min_length=2, max_length=100)],
    type: Annotated[Literal["movie", "tv"] | None, Query()] = None,
) -> Any:
    """Search TMDB. Counts toward a daily cap per person and the portal-wide cap set by the
    admin, so a runaway client cannot run up the free quota."""
    try:
        key = secret("TMDB_API_KEY")
    except NotConfigured as error:
        raise tmdb.Unavailable("Movie search is not set up yet. Add the entry by hand.") from error
    movies = table(app_setting("MOVIES_TABLE"))
    daily_limit(movies, principal.user_id, "tmdb", SEARCHES_PER_PERSON_PER_DAY)
    daily_limit(movies, "portal", "tmdb", load_settings().tmdb_daily_cap)
    return TitleSearchResults(items=tmdb.search(q.strip(), type, key))
