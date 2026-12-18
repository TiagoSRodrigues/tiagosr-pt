"""DynamoDB access. One client per process, reused across Lambda invocations."""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache
from typing import TYPE_CHECKING, Any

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


def to_item(value: Any) -> Any:
    """Make JSON-like data storable: DynamoDB takes Decimal, never float."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: to_item(v) for k, v in value.items()}
    if isinstance(value, list):
        return [to_item(v) for v in value]
    return value


def from_item(value: Any) -> Any:
    """The reverse of ``to_item``: Decimal back to int or float."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: from_item(v) for k, v in value.items()}
    if isinstance(value, list):
        return [from_item(v) for v in value]
    return value
