"""Create the local tables and the three demo people. Local development and tests only.

Run by ``make api`` against DynamoDB Local (``local/docker-compose.yml``). Safe to run again:
existing tables and people are left alone.
"""

from __future__ import annotations

import os
from typing import Any

from .core import users
from .core.config import get_config
from .core.db import dynamodb

SEED_USERS = {
    "admin": ("00000000-0000-4000-8000-000000000001", "Tiago (admin)"),
    "user": ("00000000-0000-4000-8000-000000000002", "Ana (user)"),
    "guest": ("00000000-0000-4000-8000-000000000003", "Guest"),
}


def _key_schema(partition: str, sort: str | None = None) -> dict[str, Any]:
    keys = [(partition, "HASH")] + ([(sort, "RANGE")] if sort else [])
    return {
        "KeySchema": [{"AttributeName": n, "KeyType": t} for n, t in keys],
        "AttributeDefinitions": [{"AttributeName": n, "AttributeType": "S"} for n, _ in keys],
    }


def create_tables() -> None:
    """Same keys as infra/tiagosr_infra/stacks/data.py."""
    config = get_config()
    client = dynamodb().meta.client
    existing = set(client.list_tables()["TableNames"])
    tables = [
        (config.users_table, _key_schema("userId")),
        (config.settings_table, _key_schema("scope", "key")),
    ]
    # App tables (FILES_TABLE, and one per list app) all use pk/sk.
    tables += [
        (value, _key_schema("pk", "sk"))
        for name, value in sorted(os.environ.items())
        if name.endswith("_TABLE") and name not in ("USERS_TABLE", "SETTINGS_TABLE") and value
    ]
    for name, schema in tables:
        if name not in existing:
            client.create_table(TableName=name, BillingMode="PAY_PER_REQUEST", **schema)


def seed_users() -> None:
    for role, (user_id, name) in SEED_USERS.items():
        users.create_user(  # returns False, harmlessly, when they already exist
            users.UserProfile(
                user_id=user_id,
                email=f"{role}@example.com",
                display_name=name,
                role=role,
                created_at=users.now(),
            )
        )


def main() -> None:
    if not get_config().is_local:
        raise SystemExit("portal.local_seed is for STAGE=local only")
    create_tables()
    seed_users()
    print("Local tables ready; sign in as admin, user or guest at POST /local/login")


if __name__ == "__main__":
    main()
