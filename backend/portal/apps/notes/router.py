"""/v1/notes: markdown notes in notebooks, shared like any other list.

A notebook is a list from the lists core and each note is an entry, so sharing, roles,
suggestions ("send a copy of this note"), paging and retries all come from ``lists_router``.
Markdown is stored as written; the dashboard renders it without raw HTML.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from ...core.config import app_setting
from ...core.lists import ListStore
from ...core.lists_api import lists_router

# DynamoDB items stop at 400 KB and a page of entries at 1 MB: 20,000 characters keeps a
# page of notes well inside both, and is a long note.
MAX_BODY = 20_000
MAX_TAGS = 10


def _tags(tags: list[str]) -> list[str]:
    seen: list[str] = []
    for tag in tags:
        clean = tag.strip().lower()
        if clean and clean not in seen:
            seen.append(clean)
    return seen


Tag = Annotated[str, Field(min_length=1, max_length=30, pattern=r"^[\w ./+-]+$")]


class Note(BaseModel):
    """One markdown note in a notebook."""

    title: str = Field(min_length=1, max_length=200)
    body: str = Field("", max_length=MAX_BODY)
    tags: Annotated[list[Tag], Field(max_length=MAX_TAGS), AfterValidator(_tags)] = []
    pinned: bool = False

    model_config = {"populate_by_name": True, "extra": "forbid"}


def store() -> ListStore:
    return ListStore(app_setting("NOTES_TABLE"))


router = lists_router("/v1/notes", store=store, entry_model=Note, tags=["notes"])
