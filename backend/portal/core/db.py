"""DynamoDB access. One client per process, reused across Lambda invocations."""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

import boto3

from .config import get_config

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import DynamoDBServiceResource, Table


@lru_cache(maxsize=1)
def dynamodb() -> DynamoDBServiceResource:
    config = get_config()
    return boto3.resource(
        "dynamodb", region_name=config.region, endpoint_url=config.dynamodb_endpoint
    )


def table(name: str) -> Table:
    return dynamodb().Table(name)
