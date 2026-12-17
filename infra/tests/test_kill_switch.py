"""Unit tests for the kill switch Lambda, with a fake API Gateway client."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

import pytest
from kill_switch import handler as ks

if TYPE_CHECKING:
    from mypy_boto3_apigatewayv2 import ApiGatewayV2Client


class FakeApiGateway:
    def __init__(self, apis: list[dict[str, Any]], stages: dict[str, list[dict[str, Any]]]):
        self.apis = apis
        self.stages = stages
        self.updates: list[dict[str, Any]] = []

    def get_apis(self, NextToken: str | None = None) -> dict[str, Any]:  # noqa: N803
        # Two pages, to exercise pagination.
        if NextToken is None:
            return {"Items": self.apis[:1], "NextToken": "page2"}
        return {"Items": self.apis[1:]}

    def get_stages(self, ApiId: str) -> dict[str, Any]:  # noqa: N803
        return {"Items": self.stages.get(ApiId, [])}

    def update_stage(self, **kwargs: Any) -> dict[str, Any]:
        self.updates.append(kwargs)
        return {}


API = "acct_reg_tiagosr_api_http"


def gw(fake: FakeApiGateway) -> ApiGatewayV2Client:
    return cast("ApiGatewayV2Client", fake)


@pytest.fixture
def client() -> FakeApiGateway:
    return FakeApiGateway(
        apis=[{"ApiId": "other", "Name": "someone-else"}, {"ApiId": "a1", "Name": API}],
        stages={
            "a1": [
                {
                    "StageName": "$default",
                    "DefaultRouteSettings": {
                        "DetailedMetricsEnabled": False,
                        "ThrottlingRateLimit": 20.0,
                        "ThrottlingBurstLimit": 40,
                    },
                    "RouteSettings": {"GET /v1/movies/{proxy+}": {"ThrottlingRateLimit": 5.0}},
                }
            ],
            "other": [{"StageName": "$default"}],
        },
    )


def test_sns_event_always_disables() -> None:
    assert ks.parse_action({"Records": [{"Sns": {"Message": "{}"}}]}) == "disable"
    assert ks.parse_action({"Records": [{}], "action": "enable"}) == "disable"


@pytest.mark.parametrize("event", [{}, {"action": "delete"}])
def test_unknown_action_is_rejected(event: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="action"):
        ks.parse_action(event)


def test_disable_throttles_default_and_route_settings(client: FakeApiGateway) -> None:
    results = ks.apply(gw(client), API, "disable", 20, 40)
    assert results == [{"apiId": "a1", "stage": "$default", "rate": 0.0, "burst": 0}]
    (update,) = client.updates
    assert update["ApiId"] == "a1"
    assert update["DefaultRouteSettings"] == {
        "DetailedMetricsEnabled": False,
        "ThrottlingRateLimit": 0.0,
        "ThrottlingBurstLimit": 0,
    }
    assert update["RouteSettings"] == {
        "GET /v1/movies/{proxy+}": {"ThrottlingRateLimit": 0.0, "ThrottlingBurstLimit": 0}
    }


def test_enable_restores_normal_limits(client: FakeApiGateway) -> None:
    ks.apply(gw(client), API, "enable", 20, 40)
    (update,) = client.updates
    assert update["DefaultRouteSettings"]["ThrottlingRateLimit"] == 20
    assert update["DefaultRouteSettings"]["ThrottlingBurstLimit"] == 40


def test_status_changes_nothing(client: FakeApiGateway) -> None:
    results = ks.apply(gw(client), API, "status", 20, 40)
    assert client.updates == []
    assert results == [{"apiId": "a1", "stage": "$default", "rate": 20.0, "burst": 40}]


def test_missing_api_is_reported_not_an_error(client: FakeApiGateway) -> None:
    results = ks.apply(gw(client), "no-such-api", "disable", 20, 40)
    assert results == []
    assert "nothing changed" in ks.summary("disable", "no-such-api", results)
