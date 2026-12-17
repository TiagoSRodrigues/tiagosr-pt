"""Suggestions: "you should watch this" from one person to another.

A suggestion waits in the recipient's inbox until they accept it into one of their lists
(as an entry) or decline it. The sender keeps a copy to follow its status. Items live in
the app's table next to its lists:

==================  ==============  ==============================================
pk                  sk              item
==================  ==============  ==============================================
``USER#<to>``       ``SUGG#<id>``   the recipient's inbox copy
``USER#<from>``     ``SENT#<id>``   the sender's copy
==================  ==============  ==============================================
"""

from __future__ import annotations

from typing import Any, Literal

from boto3.dynamodb.conditions import Key
from pydantic import BaseModel, Field

from . import paging, users
from .auth import Principal
from .db import from_item, to_item
from .errors import Conflict, NotFound, Problem
from .guards import daily_limit
from .ids import is_id, new_id
from .lists import ListRole, ListStore, Page
from .users import now

MAX_PER_DAY = 50
Status = Literal["pending", "accepted", "declined"]


class Suggestion(BaseModel):
    suggestion_id: str = Field(alias="suggestionId")
    from_id: str = Field(alias="fromId")
    from_name: str = Field(alias="fromName")
    to_id: str = Field(alias="toId")
    to_name: str = Field(alias="toName")
    data: dict[str, Any]
    note: str = ""
    status: Status = "pending"
    created_at: str = Field(alias="createdAt")
    decided_at: str | None = Field(None, alias="decidedAt")
    # Where an accepted suggestion went.
    list_id: str | None = Field(None, alias="listId")
    entry_id: str | None = Field(None, alias="entryId")

    model_config = {"populate_by_name": True}


class SuggestionStore:
    def __init__(self, lists: ListStore) -> None:
        self.lists = lists

    @property
    def table(self) -> Any:
        return self.lists.table

    def send(self, principal: Principal, to_id: str, data: dict[str, Any], note: str) -> Suggestion:
        if to_id == principal.user_id:
            raise Problem(400, "Add it to one of your own lists instead.")
        recipient = users.find_user(to_id)
        if recipient is None or recipient.status != "active" or recipient.role == "guest":
            raise NotFound("Suggestions go only to registered people.")
        daily_limit(self.table, principal.user_id, "suggest", MAX_PER_DAY)
        sender = users.get_user(principal.user_id)
        suggestion = Suggestion(
            suggestion_id=new_id(),
            from_id=principal.user_id,
            from_name=sender.display_name,
            to_id=to_id,
            to_name=recipient.display_name,
            data=data,
            note=note,
            created_at=now(),
        )
        body = suggestion.model_dump(by_alias=True, exclude_none=True)
        self.lists.transact(
            [
                {
                    "Put": {
                        "Item": to_item(
                            {
                                "pk": f"USER#{to_id}",
                                "sk": f"SUGG#{suggestion.suggestion_id}",
                                **body,
                            }
                        )
                    }
                },
                {
                    "Put": {
                        "Item": to_item(
                            {
                                "pk": f"USER#{principal.user_id}",
                                "sk": f"SENT#{suggestion.suggestion_id}",
                                **body,
                            }
                        )
                    }
                },
            ],
            "Could not send the suggestion. Try again.",
        )
        return suggestion

    def _page(self, pk: str, prefix: str, limit: int, cursor: str | None) -> Page[Suggestion]:
        query: dict[str, Any] = {
            "KeyConditionExpression": Key("pk").eq(pk) & Key("sk").begins_with(prefix),
            "ScanIndexForward": False,
            "Limit": min(limit, paging.MAX_LIMIT),
        }
        start = paging.decode(cursor, pk=pk)
        if start:
            if not str(start["sk"]).startswith(prefix):
                raise paging.BadCursor()
            query["ExclusiveStartKey"] = start
        page = self.table.query(**query)
        items = [Suggestion.model_validate(from_item(i)) for i in page.get("Items", [])]
        return Page(items, paging.encode(page.get("LastEvaluatedKey")))

    def inbox(self, principal: Principal, limit: int, cursor: str | None) -> Page[Suggestion]:
        return self._page(f"USER#{principal.user_id}", "SUGG#", limit, cursor)

    def sent(self, principal: Principal, limit: int, cursor: str | None) -> Page[Suggestion]:
        return self._page(f"USER#{principal.user_id}", "SENT#", limit, cursor)

    def _pending(self, principal: Principal, suggestion_id: str) -> Suggestion:
        if not is_id(suggestion_id):
            raise NotFound("No such suggestion.")
        item = self.table.get_item(
            Key={"pk": f"USER#{principal.user_id}", "sk": f"SUGG#{suggestion_id}"}
        ).get("Item")
        if not item:
            raise NotFound("No such suggestion.")
        suggestion = Suggestion.model_validate(from_item(item))
        if suggestion.status != "pending":
            raise Conflict(f"This suggestion was already {suggestion.status}.")
        return suggestion

    def _decide(self, suggestion: Suggestion, status: Status, **extra: str) -> Suggestion:
        stamp = now()
        changes = {"status": status, "decidedAt": stamp, **extra}
        sets = ", ".join(f"#{k} = :{k}" for k in changes)
        names = {f"#{k}": k for k in changes}
        values = {f":{k}": v for k, v in changes.items()} | {":pending": "pending"}
        steps = [
            {
                "Update": {
                    "Key": {"pk": f"USER#{pk_user}", "sk": f"{prefix}#{suggestion.suggestion_id}"},
                    "UpdateExpression": f"SET {sets}",
                    "ConditionExpression": "#status = :pending",
                    "ExpressionAttributeNames": names,
                    "ExpressionAttributeValues": values,
                }
            }
            for pk_user, prefix in ((suggestion.to_id, "SUGG"), (suggestion.from_id, "SENT"))
        ]
        self.lists.transact(steps, "This suggestion was already answered.")
        return suggestion.model_copy(
            update={
                "status": status,
                "decided_at": stamp,
                "list_id": extra.get("listId"),
                "entry_id": extra.get("entryId"),
            }
        )

    def accept(self, principal: Principal, suggestion_id: str, list_id: str) -> Suggestion:
        """Add the suggestion to one of the recipient's lists, then mark it accepted.

        If marking fails after the entry was added (a rare race with a second accept), the
        entry stays; the person can delete it.
        """
        suggestion = self._pending(principal, suggestion_id)
        self.lists.open(principal, list_id, ListRole.EDITOR)
        entry = self.lists.insert_entry(list_id, suggestion.data, created_by=principal.user_id)
        return self._decide(suggestion, "accepted", listId=list_id, entryId=entry.entry_id)

    def decline(self, principal: Principal, suggestion_id: str) -> Suggestion:
        return self._decide(self._pending(principal, suggestion_id), "declined")
