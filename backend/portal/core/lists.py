"""Shared lists: the core every list app (movies, restaurants, notes) is built on.

Each app keeps its lists in its own table, with string keys ``pk`` and ``sk``:

==========================  ==================  =============================================
pk                          sk                  item
==========================  ==================  =============================================
``LIST#<listId>``           ``META``            name, owner, demo flag, counters, version
``LIST#<listId>``           ``MEMBER#<userId>`` a member and their role on the list
``LIST#<listId>``           ``ENTRY#<entryId>`` an entry; ``data`` is the app's own model
``USER#<userId>``           ``LIST#<listId>``   membership, to find "my lists" with one query
``USER#demo``               ``LIST#<listId>``   lists the admin marked as the guest demo
==========================  ==================  =============================================

Roles on a list: ``owner`` (one, the creator), ``editor`` (add and change entries) and
``viewer`` (read). On top of that, the portal admin may read any list, and guests may read
only demo lists. Lists are shared only with registered people who are not guests.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from boto3.dynamodb.conditions import Key
from pydantic import BaseModel, Field

from . import paging, users
from .auth import Principal, Role
from .db import from_item, table, to_item
from .errors import Conflict, Forbidden, NotFound, Problem
from .ids import is_id, new_id
from .users import now

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

MAX_MEMBERS = 20
MAX_ENTRIES = 2000
MAX_LISTS_PER_PERSON = 100
DEMO = "demo"


class ListRole(StrEnum):
    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"

    @property
    def can_edit(self) -> bool:
        return self in (ListRole.OWNER, ListRole.EDITOR)


class ListMeta(BaseModel):
    list_id: str = Field(alias="listId")
    name: str
    description: str = ""
    owner_id: str = Field(alias="ownerId")
    demo: bool = False
    member_count: int = Field(1, alias="memberCount")
    entry_count: int = Field(0, alias="entryCount")
    version: int = 1
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")
    # Filled per request: the caller's role on this list.
    my_role: ListRole | None = Field(None, alias="myRole")

    model_config = {"populate_by_name": True}


class Member(BaseModel):
    user_id: str = Field(alias="userId")
    display_name: str = Field(alias="displayName")
    role: ListRole
    added_at: str = Field(alias="addedAt")

    model_config = {"populate_by_name": True}


class Entry(BaseModel):
    entry_id: str = Field(alias="entryId")
    data: dict[str, Any]
    created_by: str = Field(alias="createdBy")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")
    version: int = 1

    model_config = {"populate_by_name": True}


@dataclass(frozen=True)
class Page[T]:
    items: list[T]
    next_cursor: str | None


def _list_pk(list_id: str) -> str:
    if not is_id(list_id):
        raise NotFound("No such list.")
    return f"LIST#{list_id}"


class ListStore:
    """Lists, members and entries in one app table."""

    def __init__(self, table_name: str) -> None:
        self.table_name = table_name

    @property
    def table(self) -> Table:
        return table(self.table_name)

    @property
    def _failed(self) -> type[Exception]:
        return self.table.meta.client.exceptions.ConditionalCheckFailedException

    @property
    def _cancelled(self) -> type[Exception]:
        return self.table.meta.client.exceptions.TransactionCanceledException

    def transact(self, items: list[dict[str, Any]], conflict: str) -> None:
        for item in items:
            for op in item.values():
                op["TableName"] = self.table_name
        try:
            self.table.meta.client.transact_write_items(TransactItems=items)  # type: ignore[arg-type]
        except self._cancelled as error:
            raise Conflict(conflict) from error

    # Reading and access

    def _meta(self, list_id: str) -> ListMeta:
        item = self.table.get_item(Key={"pk": _list_pk(list_id), "sk": "META"}).get("Item")
        if not item:
            raise NotFound("No such list.")
        return ListMeta.model_validate(from_item(item))

    def role_of(self, principal: Principal, meta: ListMeta) -> ListRole | None:
        if principal.role is Role.GUEST:
            return ListRole.VIEWER if meta.demo else None
        item = self.table.get_item(
            Key={"pk": f"LIST#{meta.list_id}", "sk": f"MEMBER#{principal.user_id}"}
        ).get("Item")
        if item:
            return ListRole(str(item["role"]))
        if principal.role is Role.ADMIN:
            return ListRole.VIEWER  # the admin may read everything, not change it
        return None

    def open(
        self, principal: Principal, list_id: str, need: ListRole = ListRole.VIEWER
    ) -> ListMeta:
        """The list, if ``principal`` may at least ``need`` it. Hidden lists look missing."""
        meta = self._meta(list_id)
        role = self.role_of(principal, meta)
        if role is None:
            raise NotFound("No such list.")
        if need is ListRole.OWNER and role is not ListRole.OWNER:
            raise Forbidden("Only the list owner can do that.")
        if need is ListRole.EDITOR and not role.can_edit:
            raise Forbidden("You can read this list but not change it.")
        meta.my_role = role
        return meta

    def lists_for(self, principal: Principal, limit: int, cursor: str | None) -> Page[ListMeta]:
        """The caller's lists, newest first. Guests see the demo lists."""
        owner = DEMO if principal.role is Role.GUEST else principal.user_id
        pk = f"USER#{owner}"
        query: dict[str, Any] = {
            "KeyConditionExpression": Key("pk").eq(pk) & Key("sk").begins_with("LIST#"),
            "ScanIndexForward": False,
            "Limit": min(limit, paging.MAX_LIMIT),
        }
        start = paging.decode(cursor, pk=pk)
        if start:
            query["ExclusiveStartKey"] = start
        page = self.table.query(**query)
        memberships = page.get("Items", [])
        metas = self._batch_meta(str(m["sk"]).removeprefix("LIST#") for m in memberships)
        items = []
        for membership in memberships:
            meta = metas.get(str(membership["sk"]).removeprefix("LIST#"))
            if meta:
                meta.my_role = ListRole(str(membership["role"]))
                items.append(meta)
        return Page(items, paging.encode(page.get("LastEvaluatedKey")))

    def _batch_meta(self, list_ids: Iterable[str]) -> dict[str, ListMeta]:
        keys = [{"pk": f"LIST#{i}", "sk": "META"} for i in list_ids]
        found: dict[str, ListMeta] = {}
        resource = self.table.meta.client
        for start in range(0, len(keys), 100):
            request: dict[str, Any] = {self.table_name: {"Keys": keys[start : start + 100]}}
            while request:
                result = resource.batch_get_item(RequestItems=request)
                for item in result["Responses"].get(self.table_name, []):
                    meta = ListMeta.model_validate(from_item(item))
                    found[meta.list_id] = meta
                request = dict(result.get("UnprocessedKeys") or {})
        return found

    # Lists

    def create(self, principal: Principal, name: str, description: str) -> ListMeta:
        mine = self.table.query(
            KeyConditionExpression=Key("pk").eq(f"USER#{principal.user_id}")
            & Key("sk").begins_with("LIST#"),
            Select="COUNT",
        )["Count"]
        if mine >= MAX_LISTS_PER_PERSON:
            raise Conflict(f"You can be in at most {MAX_LISTS_PER_PERSON} lists.")
        stamp = now()
        meta = ListMeta(
            list_id=new_id(),
            name=name,
            description=description,
            owner_id=principal.user_id,
            created_at=stamp,
            updated_at=stamp,
        )
        item = meta.model_dump(by_alias=True, exclude={"my_role"})
        self.transact(
            [
                {
                    "Put": {
                        "Item": to_item({"pk": f"LIST#{meta.list_id}", "sk": "META", **item}),
                        "ConditionExpression": "attribute_not_exists(pk)",
                    }
                },
                {
                    "Put": {
                        "Item": to_item(
                            self._member_item(
                                meta.list_id, principal.user_id, ListRole.OWNER, stamp
                            )
                        )
                    }
                },
                {
                    "Put": {
                        "Item": to_item(
                            self._membership_item(principal.user_id, meta.list_id, ListRole.OWNER)
                        )
                    }
                },
            ],
            "Could not create the list. Try again.",
        )
        meta.my_role = ListRole.OWNER
        return meta

    def update(
        self, principal: Principal, list_id: str, version: int, changes: dict[str, Any]
    ) -> ListMeta:
        """Rename or describe a list (owner), or mark it as the guest demo (admin owner)."""
        meta = self.open(principal, list_id, ListRole.OWNER)
        if "demo" in changes and principal.role is not Role.ADMIN:
            raise Forbidden("Only the administrator chooses the demo lists.")
        if not changes:
            return meta
        sets = ", ".join(f"#{k} = :{k}" for k in changes)
        try:
            result = self.table.update_item(
                Key={"pk": f"LIST#{list_id}", "sk": "META"},
                UpdateExpression=f"SET {sets}, updatedAt = :now, version = version + :one",
                ConditionExpression="version = :expected",
                ExpressionAttributeNames={f"#{k}": k for k in changes},
                ExpressionAttributeValues={
                    **{f":{k}": to_item(v) for k, v in changes.items()},
                    ":now": now(),
                    ":one": 1,
                    ":expected": version,
                },
                ReturnValues="ALL_NEW",
            )
        except self._failed as error:
            raise Conflict("Someone changed this list meanwhile. Reload and try again.") from error
        updated = ListMeta.model_validate(from_item(result["Attributes"]))
        if "demo" in changes and changes["demo"] != meta.demo:
            key = {"pk": f"USER#{DEMO}", "sk": f"LIST#{list_id}"}
            if updated.demo:
                self.table.put_item(Item={**key, "role": ListRole.VIEWER.value})
            else:
                self.table.delete_item(Key=key)
        updated.my_role = ListRole.OWNER
        return updated

    def delete(self, principal: Principal, list_id: str) -> None:
        """Delete a list with its entries and memberships. The META item goes last, so an
        interrupted delete can simply be run again."""
        self.open(principal, list_id, ListRole.OWNER)
        pk = f"LIST#{list_id}"
        keys: list[dict[str, str]] = [{"pk": f"USER#{DEMO}", "sk": pk}]
        for item in self._partition(pk):
            sk = str(item["sk"])
            if sk == "META":
                continue
            keys.append({"pk": pk, "sk": sk})
            if sk.startswith("MEMBER#"):
                keys.append({"pk": f"USER#{sk.removeprefix('MEMBER#')}", "sk": pk})
        with self.table.batch_writer() as batch:
            for key in keys:
                batch.delete_item(Key=key)
        self.table.delete_item(Key={"pk": pk, "sk": "META"})

    def _partition(self, pk: str, prefix: str | None = None) -> Iterator[dict[str, Any]]:
        condition: Any = Key("pk").eq(pk)
        if prefix:
            condition = condition & Key("sk").begins_with(prefix)
        query: dict[str, Any] = {"KeyConditionExpression": condition}
        while True:
            page = self.table.query(**query)
            yield from page.get("Items", [])
            if "LastEvaluatedKey" not in page:
                return
            query["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    # Members

    @staticmethod
    def _member_item(list_id: str, user_id: str, role: ListRole, stamp: str) -> dict[str, Any]:
        return {
            "pk": f"LIST#{list_id}",
            "sk": f"MEMBER#{user_id}",
            "userId": user_id,
            "role": role.value,
            "addedAt": stamp,
        }

    @staticmethod
    def _membership_item(user_id: str, list_id: str, role: ListRole) -> dict[str, Any]:
        return {"pk": f"USER#{user_id}", "sk": f"LIST#{list_id}", "role": role.value}

    def members(self, principal: Principal, list_id: str) -> list[Member]:
        self.open(principal, list_id)
        items = list(self._partition(f"LIST#{list_id}", "MEMBER#"))
        names = {u.user_id: u.display_name for u in users.get_users(i["userId"] for i in items)}
        return [
            Member(
                user_id=str(i["userId"]),
                display_name=names.get(str(i["userId"]), "Former member"),
                role=ListRole(str(i["role"])),
                added_at=str(i["addedAt"]),
            )
            for i in items
        ]

    def share(self, principal: Principal, list_id: str, user_id: str, role: ListRole) -> Member:
        """Add a member, or change a member's role (owner only)."""
        if role is ListRole.OWNER:
            raise Problem(400, "A list has one owner, its creator.")
        meta = self.open(principal, list_id, ListRole.OWNER)
        if user_id == meta.owner_id:
            raise Problem(400, "You already own this list.")
        person = users.find_user(user_id)
        if person is None or person.status != "active" or person.role == "guest":
            raise NotFound("Lists can be shared only with registered people.")
        stamp = now()
        member = self._member_item(list_id, user_id, role, stamp)
        existing = self.table.get_item(Key={"pk": member["pk"], "sk": member["sk"]}).get("Item")
        if existing:
            self.transact(
                [
                    {
                        "Update": {
                            "Key": {"pk": member["pk"], "sk": member["sk"]},
                            "UpdateExpression": "SET #r = :r",
                            "ConditionExpression": "attribute_exists(pk)",
                            "ExpressionAttributeNames": {"#r": "role"},
                            "ExpressionAttributeValues": {":r": role.value},
                        }
                    },
                    {"Put": {"Item": to_item(self._membership_item(user_id, list_id, role))}},
                ],
                "Could not change the role. Try again.",
            )
            stamp = str(existing["addedAt"])
        else:
            self.transact(
                [
                    {
                        "Put": {
                            "Item": to_item(member),
                            "ConditionExpression": "attribute_not_exists(pk)",
                        }
                    },
                    {"Put": {"Item": to_item(self._membership_item(user_id, list_id, role))}},
                    _bump(list_id, "memberCount", 1, limit=MAX_MEMBERS),
                ],
                f"A list can have at most {MAX_MEMBERS} members.",
            )
        return Member(user_id=user_id, display_name=person.display_name, role=role, added_at=stamp)

    def unshare(self, principal: Principal, list_id: str, user_id: str) -> None:
        """The owner removes a member, or a member leaves."""
        leaving = user_id == principal.user_id
        meta = self.open(principal, list_id, ListRole.VIEWER if leaving else ListRole.OWNER)
        if user_id == meta.owner_id:
            raise Problem(400, "The owner cannot leave; delete the list instead.")
        self.transact(
            [
                {
                    "Delete": {
                        "Key": {"pk": f"LIST#{list_id}", "sk": f"MEMBER#{user_id}"},
                        "ConditionExpression": "attribute_exists(pk)",
                    }
                },
                {"Delete": {"Key": {"pk": f"USER#{user_id}", "sk": f"LIST#{list_id}"}}},
                _bump(list_id, "memberCount", -1),
            ],
            "That person is not a member of this list.",
        )

    # Entries

    def entries(
        self, principal: Principal, list_id: str, limit: int, cursor: str | None
    ) -> Page[Entry]:
        self.open(principal, list_id)
        pk = f"LIST#{list_id}"
        query: dict[str, Any] = {
            "KeyConditionExpression": Key("pk").eq(pk) & Key("sk").begins_with("ENTRY#"),
            "ScanIndexForward": False,
            "Limit": min(limit, paging.MAX_LIMIT),
        }
        start = paging.decode(cursor, pk=pk)
        if start:
            query["ExclusiveStartKey"] = start
        page = self.table.query(**query)
        items = [Entry.model_validate(from_item(i)) for i in page.get("Items", [])]
        return Page(items, paging.encode(page.get("LastEvaluatedKey")))

    def add_entry(self, principal: Principal, list_id: str, data: dict[str, Any]) -> Entry:
        self.open(principal, list_id, ListRole.EDITOR)
        return self.insert_entry(list_id, data, created_by=principal.user_id)

    def insert_entry(self, list_id: str, data: dict[str, Any], *, created_by: str) -> Entry:
        """Add an entry without an access check: callers check first."""
        stamp = now()
        entry = Entry(
            entry_id=new_id(), data=data, created_by=created_by, created_at=stamp, updated_at=stamp
        )
        item = {
            "pk": f"LIST#{list_id}",
            "sk": f"ENTRY#{entry.entry_id}",
            **entry.model_dump(by_alias=True),
        }
        self.transact(
            [
                {"Put": {"Item": to_item(item), "ConditionExpression": "attribute_not_exists(pk)"}},
                _bump(list_id, "entryCount", 1, limit=MAX_ENTRIES),
            ],
            f"A list can hold at most {MAX_ENTRIES} entries.",
        )
        return entry

    def update_entry(
        self, principal: Principal, list_id: str, entry_id: str, version: int, data: dict[str, Any]
    ) -> Entry:
        self.open(principal, list_id, ListRole.EDITOR)
        if not is_id(entry_id):
            raise NotFound("No such entry.")
        try:
            result = self.table.update_item(
                Key={"pk": f"LIST#{list_id}", "sk": f"ENTRY#{entry_id}"},
                UpdateExpression="SET #d = :d, updatedAt = :now, version = version + :one",
                ConditionExpression="attribute_exists(pk) AND version = :expected",
                ExpressionAttributeNames={"#d": "data"},
                ExpressionAttributeValues={
                    ":d": to_item(data),
                    ":now": now(),
                    ":one": 1,
                    ":expected": version,
                },
                ReturnValues="ALL_NEW",
            )
        except self._failed as error:
            current = self.table.get_item(
                Key={"pk": f"LIST#{list_id}", "sk": f"ENTRY#{entry_id}"}
            ).get("Item")
            if not current:
                raise NotFound("No such entry.") from error
            raise Conflict("Someone changed this entry meanwhile. Reload and try again.") from error
        return Entry.model_validate(from_item(result["Attributes"]))

    def delete_entry(self, principal: Principal, list_id: str, entry_id: str) -> None:
        self.open(principal, list_id, ListRole.EDITOR)
        if not is_id(entry_id):
            raise NotFound("No such entry.")
        try:
            self.transact(
                [
                    {
                        "Delete": {
                            "Key": {"pk": f"LIST#{list_id}", "sk": f"ENTRY#{entry_id}"},
                            "ConditionExpression": "attribute_exists(pk)",
                        }
                    },
                    _bump(list_id, "entryCount", -1),
                ],
                "No such entry.",
            )
        except Conflict as error:
            raise NotFound("No such entry.") from error


# Transaction steps. The resource client takes plain Python values, like the Table API.


def _bump(list_id: str, counter: str, by: int, *, limit: int | None = None) -> dict[str, Any]:
    """Transaction step: change a META counter, refusing to pass ``limit``."""
    condition = "attribute_exists(pk)"
    values: dict[str, Any] = {":by": by}
    if limit is not None:
        condition += " AND #c < :limit"
        values[":limit"] = limit
    return {
        "Update": {
            "Key": {"pk": f"LIST#{list_id}", "sk": "META"},
            "UpdateExpression": "ADD #c :by",
            "ConditionExpression": condition,
            "ExpressionAttributeNames": {"#c": counter},
            "ExpressionAttributeValues": values,
        }
    }
