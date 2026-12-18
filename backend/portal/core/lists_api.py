"""Routes for a list app, built from the lists and suggestions core.

An app (movies, restaurants, notes) calls ``lists_router`` with its prefix, its table and the
pydantic model of one entry, and gets:

* ``/lists``: my lists (guests: the demo lists), create, read, update, delete
* ``/lists/{id}/members``: who is in a list; share, change role, remove, leave
* ``/lists/{id}/entries``: entries, newest first; add, change, delete
* ``/suggestions``: my inbox and sent suggestions; send, accept into a list, decline

Every write needs a non-guest; creates accept an ``Idempotency-Key`` header so a retried
request never creates twice; creates have per-person daily limits.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any, TypeVar

from fastapi import APIRouter, Header, Query, Response
from pydantic import BaseModel, Field, create_model

from .auth import CurrentPrincipal, Writer
from .guards import daily_limit, idempotent
from .lists import Entry, ListMeta, ListRole, ListStore, Member
from .suggestions import Suggestion, SuggestionStore

F = TypeVar("F", bound=Callable[..., Any])

LISTS_PER_DAY = 50
ENTRIES_PER_DAY = 500

Limit = Annotated[int, Query(ge=1, le=100)]
Cursor = Annotated[str | None, Query(max_length=512)]
IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key")]


class Strict(BaseModel):
    model_config = {"populate_by_name": True, "extra": "forbid"}


class ListCreate(Strict):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field("", max_length=500)


class ListUpdate(Strict):
    version: int = Field(ge=1)
    name: str | None = Field(None, min_length=1, max_length=80)
    description: str | None = Field(None, max_length=500)
    demo: bool | None = None


class Share(Strict):
    role: ListRole


class Accept(Strict):
    list_id: str = Field(alias="listId")


class ListPage(BaseModel):
    items: list[ListMeta]
    next_cursor: str | None = Field(None, alias="nextCursor")

    model_config = {"populate_by_name": True}


class EntryPage(BaseModel):
    items: list[Entry]
    next_cursor: str | None = Field(None, alias="nextCursor")

    model_config = {"populate_by_name": True}


class SuggestionPage(BaseModel):
    items: list[Suggestion]
    next_cursor: str | None = Field(None, alias="nextCursor")

    model_config = {"populate_by_name": True}


def lists_router(
    prefix: str,
    *,
    store: Callable[[], ListStore],
    entry_model: type[BaseModel],
    tags: list[str] | None = None,
) -> APIRouter:
    """``store`` is called per request, so tests and Lambda read the table name late."""
    router = APIRouter(prefix=prefix, tags=list(tags or [prefix.strip("/").split("/")[-1]]))
    name = entry_model.__name__
    EntryBody: Any = create_model(f"{name}Create", __base__=Strict, data=(entry_model, ...))  # noqa: N806
    EntryChange: Any = create_model(  # noqa: N806
        f"{name}Update", __base__=Strict, version=(int, Field(ge=1)), data=(entry_model, ...)
    )
    SuggestionBody: Any = create_model(  # noqa: N806
        f"{name}Suggestion",
        __base__=Strict,
        to_id=(str, Field(alias="toId", min_length=1, max_length=64)),
        data=(entry_model, ...),
        note=(str, Field("", max_length=500)),
    )

    def body_of(model: type[BaseModel]) -> Callable[[F], F]:
        """Give a handler's ``body`` its per-app model. FastAPI reads the real class from
        ``__annotations__``; a string would be looked up in this module and not found."""

        def wrap(handler: F) -> F:
            handler.__annotations__["body"] = model
            return handler

        return wrap

    def dump(model: BaseModel) -> dict[str, Any]:
        return model.model_dump(by_alias=True, mode="json")

    def suggestions() -> SuggestionStore:
        return SuggestionStore(store())

    # Lists

    @router.get("/lists", response_model=ListPage, response_model_by_alias=True)
    def my_lists(principal: CurrentPrincipal, limit: Limit = 50, cursor: Cursor = None) -> Any:
        page = store().lists_for(principal, limit, cursor)
        return ListPage(items=page.items, next_cursor=page.next_cursor)

    @router.post("/lists", status_code=201, response_model=ListMeta, response_model_by_alias=True)
    def create_list(body: ListCreate, principal: Writer, key: IdempotencyKey = None) -> Any:
        s = store()

        def create() -> dict[str, Any]:
            daily_limit(s.table, principal.user_id, "lists", LISTS_PER_DAY)
            return dump(s.create(principal, body.name, body.description))

        return idempotent(s.table, principal.user_id, key, create)

    @router.get("/lists/{list_id}", response_model=ListMeta, response_model_by_alias=True)
    def get_list(list_id: str, principal: CurrentPrincipal) -> Any:
        return store().open(principal, list_id)

    @router.patch("/lists/{list_id}", response_model=ListMeta, response_model_by_alias=True)
    def update_list(list_id: str, body: ListUpdate, principal: Writer) -> Any:
        changes = body.model_dump(exclude_none=True, exclude={"version"})
        return store().update(principal, list_id, body.version, changes)

    @router.delete("/lists/{list_id}", status_code=204)
    def delete_list(list_id: str, principal: Writer) -> Response:
        store().delete(principal, list_id)
        return Response(status_code=204)

    # Members

    @router.get(
        "/lists/{list_id}/members", response_model=list[Member], response_model_by_alias=True
    )
    def members(list_id: str, principal: CurrentPrincipal) -> Any:
        return store().members(principal, list_id)

    @router.put(
        "/lists/{list_id}/members/{user_id}",
        response_model=Member,
        response_model_by_alias=True,
    )
    def share(list_id: str, user_id: str, body: Share, principal: Writer) -> Any:
        return store().share(principal, list_id, user_id, body.role)

    @router.delete("/lists/{list_id}/members/{user_id}", status_code=204)
    def unshare(list_id: str, user_id: str, principal: Writer) -> Response:
        store().unshare(principal, list_id, user_id)
        return Response(status_code=204)

    # Entries

    @router.get("/lists/{list_id}/entries", response_model=EntryPage, response_model_by_alias=True)
    def entries(
        list_id: str, principal: CurrentPrincipal, limit: Limit = 50, cursor: Cursor = None
    ) -> Any:
        page = store().entries(principal, list_id, limit, cursor)
        return EntryPage(items=page.items, next_cursor=page.next_cursor)

    @router.post(
        "/lists/{list_id}/entries",
        status_code=201,
        response_model=Entry,
        response_model_by_alias=True,
    )
    @body_of(EntryBody)
    def add_entry(list_id: str, body: Any, principal: Writer, key: IdempotencyKey = None) -> Any:
        s = store()

        def create() -> dict[str, Any]:
            s.open(principal, list_id, ListRole.EDITOR)
            daily_limit(s.table, principal.user_id, "entries", ENTRIES_PER_DAY)
            return dump(s.add_entry(principal, list_id, dump(body.data)))

        return idempotent(s.table, principal.user_id, key, create)

    @router.put(
        "/lists/{list_id}/entries/{entry_id}",
        response_model=Entry,
        response_model_by_alias=True,
    )
    @body_of(EntryChange)
    def update_entry(list_id: str, entry_id: str, body: Any, principal: Writer) -> Any:
        return store().update_entry(principal, list_id, entry_id, body.version, dump(body.data))

    @router.delete("/lists/{list_id}/entries/{entry_id}", status_code=204)
    def delete_entry(list_id: str, entry_id: str, principal: Writer) -> Response:
        store().delete_entry(principal, list_id, entry_id)
        return Response(status_code=204)

    # Suggestions

    @router.get("/suggestions", response_model=SuggestionPage, response_model_by_alias=True)
    def inbox(principal: Writer, limit: Limit = 50, cursor: Cursor = None) -> Any:
        page = suggestions().inbox(principal, limit, cursor)
        return SuggestionPage(items=page.items, next_cursor=page.next_cursor)

    @router.get("/suggestions/sent", response_model=SuggestionPage, response_model_by_alias=True)
    def sent(principal: Writer, limit: Limit = 50, cursor: Cursor = None) -> Any:
        page = suggestions().sent(principal, limit, cursor)
        return SuggestionPage(items=page.items, next_cursor=page.next_cursor)

    @router.post(
        "/suggestions", status_code=201, response_model=Suggestion, response_model_by_alias=True
    )
    @body_of(SuggestionBody)
    def suggest(body: Any, principal: Writer, key: IdempotencyKey = None) -> Any:
        s = suggestions()
        return idempotent(
            s.table,
            principal.user_id,
            key,
            lambda: dump(s.send(principal, body.to_id, dump(body.data), body.note)),
        )

    @router.post(
        "/suggestions/{suggestion_id}/accept",
        response_model=Suggestion,
        response_model_by_alias=True,
    )
    def accept(suggestion_id: str, body: Accept, principal: Writer) -> Any:
        return suggestions().accept(principal, suggestion_id, body.list_id)

    @router.post(
        "/suggestions/{suggestion_id}/decline",
        response_model=Suggestion,
        response_model_by_alias=True,
    )
    def decline(suggestion_id: str, principal: Writer) -> Any:
        return suggestions().decline(principal, suggestion_id)

    return router
