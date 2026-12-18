"""Claims as API Gateway's JWT authorizer passes them in AWS."""

from __future__ import annotations

import pytest
from portal.core.auth import Role, Unauthorized, principal_from_claims, role_from_groups
from portal.core.errors import Forbidden


@pytest.mark.parametrize(
    ("groups", "role"),
    [
        (["guest"], Role.GUEST),
        (["user", "guest"], Role.USER),
        (["admin", "user"], Role.ADMIN),
        ("[admin user]", Role.ADMIN),  # API Gateway's string form
        ("[guest]", Role.GUEST),
        ([], None),
        (None, None),
        (["staff"], None),
    ],
)
def test_role_from_groups(groups: list[str] | str | None, role: Role | None) -> None:
    assert role_from_groups(groups) == role


def test_principal_needs_a_subject_and_a_role() -> None:
    with pytest.raises(Unauthorized):
        principal_from_claims({"cognito:groups": ["user"]})
    with pytest.raises(Forbidden):
        principal_from_claims({"sub": "abc"})
    p = principal_from_claims({"sub": "abc", "cognito:groups": "[guest]", "username": "Google_1"})
    assert (p.user_id, p.role, p.can_write) == ("abc", Role.GUEST, False)


def test_aws_stage_reads_claims_from_the_lambda_event(monkeypatch: pytest.MonkeyPatch) -> None:
    from portal.core import config
    from portal.core.auth import current_principal
    from starlette.requests import Request

    monkeypatch.setenv("STAGE", "aws")
    monkeypatch.setenv("USERS_TABLE", "u")
    monkeypatch.setenv("SETTINGS_TABLE", "s")
    monkeypatch.delenv("LOCAL_JWT_SECRET", raising=False)
    config.get_config.cache_clear()
    event = {
        "requestContext": {
            "authorizer": {"jwt": {"claims": {"sub": "x", "cognito:groups": "[user]"}}}
        }
    }
    request = Request({"type": "http", "headers": [], "aws.event": event})
    assert current_principal(request).role is Role.USER
    with pytest.raises(Unauthorized):
        current_principal(Request({"type": "http", "headers": [], "aws.event": {}}))
    config.get_config.cache_clear()


def test_local_secret_is_refused_in_aws(monkeypatch: pytest.MonkeyPatch) -> None:
    from portal.core import config

    monkeypatch.setenv("STAGE", "aws")
    monkeypatch.setenv("USERS_TABLE", "u")
    monkeypatch.setenv("SETTINGS_TABLE", "s")
    monkeypatch.setenv("LOCAL_JWT_SECRET", "x")
    config.get_config.cache_clear()
    with pytest.raises(ValueError, match="LOCAL_JWT_SECRET"):
        config.get_config()
    config.get_config.cache_clear()
