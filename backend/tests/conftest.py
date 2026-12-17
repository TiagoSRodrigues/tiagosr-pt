from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from helpers import SECRET
from moto import mock_aws

ENV = {
    "STAGE": "local",
    "LOCAL_JWT_SECRET": SECRET,
    "USERS_TABLE": "users",
    "SETTINGS_TABLE": "settings",
    "FILES_TABLE": "files",
    "FILES_BUCKET": "test-files",
    "THINGS_TABLE": "things",
    "MOVIES_TABLE": "movies",
    "RESTAURANTS_TABLE": "restaurants",
    "NOTES_TABLE": "notes",
    "AWS_REGION": "eu-south-2",
    "AWS_DEFAULT_REGION": "eu-south-2",
    "AWS_ACCESS_KEY_ID": "testing",
    "AWS_SECRET_ACCESS_KEY": "testing",
}


def _clear_caches() -> None:
    from portal.apps.files import router as files
    from portal.core import cognito, config, db

    files.s3.cache_clear()
    from portal.core import secrets

    secrets.secret.cache_clear()
    config.get_config.cache_clear()
    db.dynamodb.cache_clear()
    cognito.client.cache_clear()


def create_tables() -> None:
    from portal.local_seed import create_tables as create

    create()


@pytest.fixture
def aws(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("DYNAMODB_ENDPOINT", raising=False)
    monkeypatch.delenv("USER_POOL_ID", raising=False)
    _clear_caches()
    with mock_aws():
        create_tables()
        import boto3

        boto3.client("s3", region_name="eu-south-2").create_bucket(
            Bucket=ENV["FILES_BUCKET"],
            CreateBucketConfiguration={"LocationConstraint": "eu-south-2"},
        )
        yield
    _clear_caches()


def seed_users() -> None:
    from portal.local_seed import seed_users as seed

    seed()


@pytest.fixture
def client(aws: None) -> TestClient:
    seed_users()
    import importlib

    import portal.local

    importlib.reload(portal.local)
    return TestClient(portal.local.app)
