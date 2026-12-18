"""Runtime configuration from environment variables (set by CDK, or by `make api` locally)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Literal

Stage = Literal["local", "aws"]


@dataclass(frozen=True)
class Config:
    stage: Stage
    region: str
    users_table: str
    settings_table: str
    user_pool_id: str | None = None
    # Local only: DynamoDB Local endpoint and the secret that signs mock sign-in tokens.
    dynamodb_endpoint: str | None = None
    local_jwt_secret: str | None = None
    cors_origins: tuple[str, ...] = field(default=("http://localhost:5173",))

    @property
    def is_local(self) -> bool:
        return self.stage == "local"


@lru_cache(maxsize=1)
def get_config() -> Config:
    stage = os.environ.get("STAGE", "aws")
    if stage not in ("local", "aws"):
        raise ValueError("STAGE must be local or aws")
    config = Config(
        stage=stage,  # type: ignore[arg-type]
        region=os.environ.get("AWS_REGION", "eu-south-2"),
        users_table=os.environ["USERS_TABLE"],
        settings_table=os.environ["SETTINGS_TABLE"],
        user_pool_id=os.environ.get("USER_POOL_ID"),
        dynamodb_endpoint=os.environ.get("DYNAMODB_ENDPOINT"),
        local_jwt_secret=os.environ.get("LOCAL_JWT_SECRET"),
    )
    if config.is_local and not config.local_jwt_secret:
        raise ValueError("LOCAL_JWT_SECRET is required when STAGE=local")
    if not config.is_local and config.local_jwt_secret:
        raise ValueError("LOCAL_JWT_SECRET must not be set outside local development")
    return config


def app_setting(name: str) -> str:
    """An app's own environment variable (its table, its bucket), set by the Api stack."""
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"{name} is not set")
    return value
