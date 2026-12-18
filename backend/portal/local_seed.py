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


DEMO_MOVIES: list[dict[str, Any]] = [
    {"title": "Arrival", "mediaType": "movie", "year": 2016, "status": "watched", "rating": 4.5},
    {"title": "Severance", "mediaType": "tv", "year": 2022, "status": "watched", "rating": 5},
    {"title": "Perfect Days", "mediaType": "movie", "year": 2023, "status": "to-watch"},
]


DEMO_RESTAURANTS: list[dict[str, Any]] = [
    {
        "name": "Cervejaria do Bairro",
        "city": "Lisboa",
        "cuisine": "Seafood",
        "price": 2,
        "status": "visited",
        "rating": 4.5,
    },
    {"name": "Tasca da Esquina", "city": "Lisboa", "cuisine": "Portuguese", "status": "to-visit"},
]
DEMO_NOTES: list[dict[str, Any]] = [
    {
        "title": "How this portal is built",
        "body": "A **serverless** portal on AWS:\n\n- FastAPI on Lambda\n- DynamoDB\n"
        "- React dashboard on CloudFront\n\nSee [tiagosr.pt](https://tiagosr.pt).",
        "tags": ["portal", "aws"],
        "pinned": True,
    },
    {"title": "Reading list", "body": "- [ ] The Pragmatic Programmer\n- [x] Clean Architecture"},
]
DEMO_LISTS: list[tuple[str, str, str, list[dict[str, Any]]]] = [
    ("MOVIES_TABLE", "Tiago's picks", "A few favourites, to show how lists work.", DEMO_MOVIES),
    ("RESTAURANTS_TABLE", "Tiago's tables", "Places worth the trip.", DEMO_RESTAURANTS),
    ("NOTES_TABLE", "Tiago's notebook", "Notes in markdown.", DEMO_NOTES),
]


def seed_demo_lists() -> None:
    """A demo list per app for guests, owned by the admin, once."""
    from .core.auth import Principal, Role
    from .core.lists import ListStore

    admin = Principal(user_id=SEED_USERS["admin"][0], role=Role.ADMIN, username="admin")
    for variable, name, description, entries in DEMO_LISTS:
        table_name = os.environ.get(variable)
        if not table_name:
            continue
        store = ListStore(table_name)
        if store.lists_for(admin, 1, None).items:
            continue
        demo = store.create(admin, name, description)
        for entry in entries:
            store.insert_entry(demo.list_id, entry, created_by=admin.user_id)
        store.update(admin, demo.list_id, demo.version, {"demo": True})


def main() -> None:
    if not get_config().is_local:
        raise SystemExit("portal.local_seed is for STAGE=local only")
    create_tables()
    seed_users()
    seed_demo_lists()
    print("Local tables ready; sign in as admin, user or guest at POST /local/login")


if __name__ == "__main__":
    main()
