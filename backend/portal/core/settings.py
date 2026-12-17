"""Global settings, stored in the settings table under scope "global"."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field

from .config import get_config
from .db import table

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

GLOBAL_SCOPE = "global"
GLOBAL_KEY = "settings"


class GlobalSettings(BaseModel):
    # Admin can never be a default: that role is granted by hand only.
    default_role: Literal["user", "guest"] = Field("guest", alias="defaultRole")
    signups_open: bool = Field(True, alias="signupsOpen")
    tmdb_daily_cap: int = Field(1000, ge=0, le=100_000, alias="tmdbDailyCap")
    places_daily_cap: int = Field(100, ge=0, le=10_000, alias="placesDailyCap")

    model_config = {"populate_by_name": True}


def _table() -> Table:
    return table(get_config().settings_table)


def load_settings() -> GlobalSettings:
    item = _table().get_item(Key={"scope": GLOBAL_SCOPE, "key": GLOBAL_KEY}).get("Item")
    if not item:
        return GlobalSettings()
    return GlobalSettings.model_validate(item.get("value", {}))


def save_settings(settings: GlobalSettings) -> GlobalSettings:
    _table().put_item(
        Item={
            "scope": GLOBAL_SCOPE,
            "key": GLOBAL_KEY,
            "value": settings.model_dump(by_alias=True),
        }
    )
    return settings
