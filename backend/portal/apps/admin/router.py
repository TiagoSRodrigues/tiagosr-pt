"""/v1/admin: settings and roles. Admin only (Tiago)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from ...core import cognito, users
from ...core.auth import Principal, Role, require
from ...core.config import get_config
from ...core.errors import Conflict, NotFound
from ...core.settings import GlobalSettings, load_settings, save_settings

router = APIRouter(prefix="/v1/admin", tags=["admin"])
Admin = require(Role.ADMIN)


class UserPage(BaseModel):
    items: list[users.UserProfile]
    next_cursor: str | None = Field(None, alias="nextCursor")

    model_config = {"populate_by_name": True}


class RoleChange(BaseModel):
    role: Literal["user", "guest"]

    model_config = {"extra": "forbid"}


@router.get("/settings", response_model=GlobalSettings, response_model_by_alias=True)
def get_settings(_: Principal = Admin) -> GlobalSettings:
    return load_settings()


@router.put("/settings", response_model=GlobalSettings, response_model_by_alias=True)
def put_settings(settings: GlobalSettings, _: Principal = Admin) -> GlobalSettings:
    return save_settings(settings)


@router.get("/users", response_model=UserPage, response_model_by_alias=True)
def list_all_users(
    _: Principal = Admin,
    limit: int = Query(50, ge=1, le=100),
    cursor: str | None = None,
) -> UserPage:
    items, next_cursor = users.list_users(limit, cursor)
    return UserPage(items=items, nextCursor=next_cursor)


@router.put("/users/{user_id}/role", response_model=users.UserProfile, response_model_by_alias=True)
def change_role(user_id: str, change: RoleChange, admin: Principal = Admin) -> users.UserProfile:
    if user_id == admin.user_id:
        raise Conflict("You cannot change your own role.")
    target = users.get_user(user_id)
    if target.role == "admin":
        raise Conflict("Admins are managed in the AWS console, not here.")
    pool = get_config().user_pool_id
    if pool:  # Locally there is no Cognito; the table is the only record.
        try:
            username = cognito.username_for(pool, user_id)
        except LookupError as error:
            raise NotFound("That user no longer exists in Cognito.") from error
        cognito.set_role(pool, username, Role(change.role))
    return users.update_user(user_id, {"role": change.role})
