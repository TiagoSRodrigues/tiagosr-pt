"""/v1/me: your own profile, and the directory of people you can share with."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from ...core import users
from ...core.auth import CurrentPrincipal, Writer
from ...core.errors import Forbidden

router = APIRouter(prefix="/v1/me", tags=["me"])


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(None, alias="displayName", min_length=1, max_length=80)
    locale: Literal["en", "pt"] | None = None
    theme: Literal["light", "dark", "system"] | None = None

    model_config = {"populate_by_name": True, "extra": "forbid"}


class Directory(BaseModel):
    items: list[users.PublicUser]
    next_cursor: str | None = Field(None, alias="nextCursor")

    model_config = {"populate_by_name": True}


@router.get("", response_model=users.UserProfile, response_model_by_alias=True)
def get_me(principal: CurrentPrincipal) -> users.UserProfile:
    return users.get_user(principal.user_id)


@router.patch("", response_model=users.UserProfile, response_model_by_alias=True)
def update_me(changes: ProfileUpdate, principal: CurrentPrincipal) -> users.UserProfile:
    # Guests may still set their own theme and language; nothing else they write is kept.
    data = changes.model_dump(by_alias=True, exclude_none=True)
    if not principal.can_write and set(data) - {"locale", "theme"}:
        raise Forbidden("Guests can change only their theme and language.")
    return users.update_user(principal.user_id, data)


@router.get("/users", response_model=Directory, response_model_by_alias=True)
def directory(
    principal: Writer,
    limit: int = Query(50, ge=1, le=100),
    cursor: str | None = None,
) -> Directory:
    """Registered, active users, to pick a recipient for a share or suggestion."""
    page, next_cursor = users.list_users(limit, cursor)
    items = [
        users.PublicUser(user_id=u.user_id, display_name=u.display_name)
        for u in page
        if u.status == "active" and u.role != "guest" and u.user_id != principal.user_id
    ]
    return Directory(items=items, nextCursor=next_cursor)
