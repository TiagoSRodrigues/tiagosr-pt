"""The users table: one item per person, keyed by their Cognito sub."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Literal

from boto3.dynamodb.conditions import Attr
from pydantic import BaseModel, Field

from .config import get_config
from .db import table
from .errors import NotFound

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class UserProfile(BaseModel):
    user_id: str = Field(alias="userId")
    email: str
    display_name: str = Field(alias="displayName", min_length=1, max_length=80)
    role: Literal["admin", "user", "guest"]
    status: Literal["active", "disabled"] = "active"
    locale: Literal["en", "pt"] = "en"
    theme: Literal["light", "dark", "system"] = "system"
    avatar_file_key: str | None = Field(None, alias="avatarFileKey")
    providers: list[str] = Field(default_factory=list)
    created_at: str = Field(alias="createdAt")
    last_login_at: str | None = Field(None, alias="lastLoginAt")

    model_config = {"populate_by_name": True}


class PublicUser(BaseModel):
    """What other users may see: enough to pick someone to share with."""

    user_id: str = Field(alias="userId")
    display_name: str = Field(alias="displayName")

    model_config = {"populate_by_name": True}


def _table() -> Table:
    return table(get_config().users_table)


def find_user(user_id: str) -> UserProfile | None:
    item = _table().get_item(Key={"userId": user_id}).get("Item")
    return UserProfile.model_validate(item) if item else None


def get_user(user_id: str) -> UserProfile:
    user = find_user(user_id)
    if user is None:
        raise NotFound("No such user.")
    return user


def get_users(user_ids: Iterable[str]) -> list[UserProfile]:
    """Several profiles at once; unknown ids are skipped."""
    keys = [{"userId": i} for i in dict.fromkeys(user_ids)]
    found: list[UserProfile] = []
    name = get_config().users_table
    for start in range(0, len(keys), 100):
        request: dict[str, Any] = {name: {"Keys": keys[start : start + 100]}}
        while request:
            result = _table().meta.client.batch_get_item(RequestItems=request)
            found += [UserProfile.model_validate(i) for i in result["Responses"][name]]
            request = result.get("UnprocessedKeys") or {}
    return found


def create_user(profile: UserProfile) -> bool:
    """Create the profile once; returns False if it already exists."""
    try:
        _table().put_item(
            Item=profile.model_dump(by_alias=True, exclude_none=True),
            ConditionExpression=Attr("userId").not_exists(),
        )
    except _table().meta.client.exceptions.ConditionalCheckFailedException:
        return False
    return True


def update_user(user_id: str, changes: dict[str, Any]) -> UserProfile:
    if not changes:
        return get_user(user_id)
    names = {f"#k{i}": key for i, key in enumerate(changes)}
    values = {f":v{i}": value for i, value in enumerate(changes.values())}
    expression = "SET " + ", ".join(f"#k{i} = :v{i}" for i in range(len(changes)))
    try:
        result = _table().update_item(
            Key={"userId": user_id},
            UpdateExpression=expression,
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=values,
            ConditionExpression=Attr("userId").exists(),
            ReturnValues="ALL_NEW",
        )
    except _table().meta.client.exceptions.ConditionalCheckFailedException as error:
        raise NotFound("No such user.") from error
    return UserProfile.model_validate(result["Attributes"])


def list_users(limit: int = 50, cursor: str | None = None) -> tuple[list[UserProfile], str | None]:
    """A page of users. The table holds a handful of people, so a scan is fine."""
    kwargs: dict[str, Any] = {"Limit": limit}
    if cursor:
        kwargs["ExclusiveStartKey"] = {"userId": cursor}
    page = _table().scan(**kwargs)
    users = [UserProfile.model_validate(item) for item in page.get("Items", [])]
    last = page.get("LastEvaluatedKey")
    return users, (str(last["userId"]) if last else None)
