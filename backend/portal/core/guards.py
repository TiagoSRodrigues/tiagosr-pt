"""Write guards shared by the apps: per-person daily limits and idempotent creates.

Both keep small items in the app's own table (``pk``/``sk`` keys) that expire through the
table's TTL attribute ``expiresAt``.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .db import from_item, to_item
from .errors import Conflict, Problem

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

DAY = 86_400
IDEMPOTENCY_TTL = DAY


class TooManyRequests(Problem):
    def __init__(self, detail: str) -> None:
        super().__init__(429, detail)


def daily_limit(table: Table, user_id: str, action: str, per_day: int) -> None:
    """Count one ``action`` for ``user_id`` today, or refuse once ``per_day`` is reached."""
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    try:
        table.update_item(
            Key={"pk": f"RATE#{user_id}#{action}", "sk": today},
            UpdateExpression="ADD #c :one SET expiresAt = if_not_exists(expiresAt, :exp)",
            ConditionExpression="attribute_not_exists(#c) OR #c < :max",
            ExpressionAttributeNames={"#c": "count"},
            ExpressionAttributeValues={
                ":one": 1,
                ":max": per_day,
                ":exp": int(time.time()) + 2 * DAY,
            },
        )
    except table.meta.client.exceptions.ConditionalCheckFailedException as error:
        raise TooManyRequests(f"Daily limit reached ({per_day}). Try again tomorrow.") from error


def idempotent(
    table: Table, user_id: str, key: str | None, create: Callable[[], dict[str, Any]]
) -> dict[str, Any]:
    """Run ``create`` once per ``Idempotency-Key``; a retry gets the first result back.

    Without a key, ``create`` simply runs. Keys are scoped to the person and kept a day.
    """
    if key is None:
        return create()
    if not 8 <= len(key) <= 64 or not key.replace("-", "").isalnum():
        raise Problem(400, "Idempotency-Key must be 8 to 64 letters, digits or hyphens.")
    item_key = {"pk": f"IDEM#{user_id}#{key}", "sk": "IDEM"}
    try:
        table.put_item(
            Item={**item_key, "state": "running", "expiresAt": int(time.time()) + IDEMPOTENCY_TTL},
            ConditionExpression="attribute_not_exists(pk)",
        )
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        previous = table.get_item(Key=item_key).get("Item", {})
        if previous.get("state") == "done":
            result: dict[str, Any] = from_item(previous["result"])
            return result
        raise Conflict("The same request is still being processed.") from None
    try:
        result = create()
    except Exception:
        table.delete_item(Key=item_key)
        raise
    table.update_item(
        Key=item_key,
        UpdateExpression="SET #s = :done, #r = :result",
        ExpressionAttributeNames={"#s": "state", "#r": "result"},
        ExpressionAttributeValues={":done": "done", ":result": to_item(result)},
    )
    return result
