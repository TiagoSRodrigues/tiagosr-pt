"""API kill switch.

Triggered two ways:

* An SNS message from the kill switch budget (spend reached the hard limit): throttle every
  stage of the HTTP API to zero, so API Gateway answers 429 and no Lambda runs. Sites and
  data are untouched.
* A direct invoke from ``scripts/api-switch.sh`` with ``{"action": "disable" | "enable" |
  "status"}``. ``enable`` restores the normal limits.

The API is found by name, so this function works before the API exists (it reports that
there is nothing to stop) and keeps working if the API is ever recreated.
"""

from __future__ import annotations

import json
import logging
import os
from typing import TYPE_CHECKING, Any, Literal, cast

import boto3

if TYPE_CHECKING:
    from mypy_boto3_apigatewayv2 import ApiGatewayV2Client
    from mypy_boto3_apigatewayv2.type_defs import RouteSettingsTypeDef
    from mypy_boto3_sns import SNSClient

Action = Literal["disable", "enable", "status"]
ACTIONS: tuple[str, ...] = ("disable", "enable", "status")

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def parse_action(event: dict[str, Any]) -> Action:
    """SNS (the budget) always means disable; a direct invoke names its action."""
    if event.get("Records"):
        return "disable"
    action = event.get("action")
    if action not in ACTIONS:
        raise ValueError(f"action must be one of {', '.join(ACTIONS)}, got {action!r}")
    return cast(Action, action)


def find_api_ids(client: ApiGatewayV2Client, api_name: str) -> list[str]:
    ids: list[str] = []
    token: str | None = None
    while True:
        page = client.get_apis(NextToken=token) if token else client.get_apis()
        ids += [api["ApiId"] for api in page.get("Items", []) if api.get("Name") == api_name]
        token = page.get("NextToken")
        if not token:
            return ids


def _throttle(
    settings: RouteSettingsTypeDef | None, rate: float, burst: int
) -> RouteSettingsTypeDef:
    result: RouteSettingsTypeDef = {"ThrottlingRateLimit": rate, "ThrottlingBurstLimit": burst}
    if settings and "DetailedMetricsEnabled" in settings:
        result["DetailedMetricsEnabled"] = settings["DetailedMetricsEnabled"]
    return result


def apply(
    client: ApiGatewayV2Client,
    api_name: str,
    action: Action,
    normal_rate: float,
    normal_burst: int,
) -> list[dict[str, Any]]:
    """Apply ``action`` to every stage of every API called ``api_name``."""
    results: list[dict[str, Any]] = []
    rate, burst = (0.0, 0) if action == "disable" else (normal_rate, normal_burst)
    for api_id in find_api_ids(client, api_name):
        for stage in client.get_stages(ApiId=api_id).get("Items", []):
            name = stage["StageName"]
            if action != "status":
                client.update_stage(
                    ApiId=api_id,
                    StageName=name,
                    DefaultRouteSettings=_throttle(stage.get("DefaultRouteSettings"), rate, burst),
                    RouteSettings={
                        key: _throttle(value, rate, burst)
                        for key, value in stage.get("RouteSettings", {}).items()
                    },
                )
                current: dict[str, float | int | None] = {"rate": rate, "burst": burst}
            else:
                d: RouteSettingsTypeDef = stage.get("DefaultRouteSettings", {})
                current = {
                    "rate": d.get("ThrottlingRateLimit"),
                    "burst": d.get("ThrottlingBurstLimit"),
                }
            results.append({"apiId": api_id, "stage": name, **current})
    return results


def summary(action: Action, api_name: str, results: list[dict[str, Any]]) -> str:
    if not results:
        return f"Kill switch {action}: no HTTP API named {api_name} was found; nothing changed."
    stages = ", ".join(
        f"{r['apiId']}/{r['stage']} (rate {r['rate']}, burst {r['burst']})" for r in results
    )
    verb = {
        "disable": "API turned OFF (throttled to zero)",
        "enable": "API turned back ON",
        "status": "Current throttling",
    }[action]
    return f"{verb} for {api_name}: {stages}"


def handler(event: dict[str, Any], context: object) -> dict[str, Any]:
    action = parse_action(event)
    api_name = os.environ["API_NAME"]
    apigw: ApiGatewayV2Client = boto3.client("apigatewayv2", region_name=os.environ["API_REGION"])
    results = apply(
        apigw,
        api_name,
        action,
        float(os.environ["NORMAL_RATE_LIMIT"]),
        int(os.environ["NORMAL_BURST_LIMIT"]),
    )
    message = summary(action, api_name, results)
    logger.info(json.dumps({"action": action, "results": results}))
    if action != "status":
        sns: SNSClient = boto3.client("sns")
        sns.publish(
            TopicArn=os.environ["ALERTS_TOPIC_ARN"],
            Subject=f"tiagosr.pt API kill switch: {action}",
            Message=message
            + "\n\nRunbook: docs/runbooks/emergency-shutdown.md in TiagoSRodrigues/tiagosr-pt.",
        )
    return {"action": action, "message": message, "results": results}
