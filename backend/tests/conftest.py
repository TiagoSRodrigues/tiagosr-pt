from __future__ import annotations

from collections.abc import Iterator

import boto3
import pytest
from fastapi.testclient import TestClient
from helpers import SECRET
from moto import mock_aws

ENV = {
    "STAGE": "local",
    "LOCAL_JWT_SECRET": SECRET,
    "USERS_TABLE": "users",
    "SETTINGS_TABLE": "settings",
    "AWS_REGION": "eu-south-2",
    "AWS_DEFAULT_REGION": "eu-south-2",
    "AWS_ACCESS_KEY_ID": "testing",
    "AWS_SECRET_ACCESS_KEY": "testing",
}


def _clear_caches() -> None:
    from portal.core import cognito, config, db

    config.get_config.cache_clear()
    db.dynamodb.cache_clear()
    cognito.client.cache_clear()


def create_tables() -> None:
    ddb = boto3.client("dynamodb", region_name="eu-south-2")
    ddb.create_table(
        TableName="users",
        KeySchema=[{"AttributeName": "userId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "userId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    ddb.create_table(
        TableName="settings",
        KeySchema=[
            {"AttributeName": "scope", "KeyType": "HASH"},
            {"AttributeName": "key", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "scope", "AttributeType": "S"},
            {"AttributeName": "key", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )


@pytest.fixture
def aws(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("DYNAMODB_ENDPOINT", raising=False)
    monkeypatch.delenv("USER_POOL_ID", raising=False)
    _clear_caches()
    with mock_aws():
        create_tables()
        yield
    _clear_caches()


def seed_users() -> None:
    from portal.core import users
    from portal.local import SEED_USERS

    for role, (user_id, name) in SEED_USERS.items():
        users.create_user(
            users.UserProfile(
                user_id=user_id,
                email=f"{role}@example.com",
                display_name=name,
                role=role,
                created_at=users.now(),
            )
        )


@pytest.fixture
def client(aws: None) -> TestClient:
    seed_users()
    import importlib

    import portal.local

    importlib.reload(portal.local)
    return TestClient(portal.local.app)
