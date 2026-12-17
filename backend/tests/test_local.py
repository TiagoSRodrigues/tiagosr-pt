from __future__ import annotations

import pytest


def test_seed_is_safe_to_run_again(aws: None) -> None:
    from portal.core import users
    from portal.local_seed import SEED_USERS, create_tables, seed_users

    for _ in range(2):
        create_tables()
        seed_users()
    page, _ = users.list_users(10, None)
    assert {u.user_id for u in page} == {user_id for user_id, _ in SEED_USERS.values()}


def test_seed_refuses_to_run_outside_local(aws: None, monkeypatch: pytest.MonkeyPatch) -> None:
    from portal.core import config
    from portal.local_seed import main

    monkeypatch.setenv("STAGE", "aws")
    monkeypatch.delenv("LOCAL_JWT_SECRET")
    config.get_config.cache_clear()
    with pytest.raises(SystemExit, match="local only"):
        main()


def test_guests_see_the_seeded_demo_lists(aws: None) -> None:
    from portal.core.auth import Principal, Role
    from portal.core.lists import ListStore
    from portal.local_seed import create_tables, seed_demo_lists, seed_users

    create_tables()
    seed_users()
    seed_demo_lists()
    seed_demo_lists()  # once only
    guest = Principal(user_id="g", role=Role.GUEST, username="g")
    lists = ListStore("movies").lists_for(guest, 10, None).items
    assert [x.name for x in lists] == ["Tiago's picks"]
    assert lists[0].entry_count == 3
    restaurants = ListStore("restaurants").lists_for(guest, 10, None).items
    assert [x.name for x in restaurants] == ["Tiago's tables"]
    notes = ListStore("notes").lists_for(guest, 10, None).items
    assert [x.name for x in notes] == ["Tiago's notebook"]
