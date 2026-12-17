"""Cost guards and GitHub access in the ops stack."""

from __future__ import annotations

import json
from typing import Any

from app import build
from aws_cdk.assertions import Match, Template
from tiagosr_infra.naming import resource_name

from tests.conftest import make_app

ACCOUNT = "123456789012"
EMAIL_REF = "{{resolve:ssm:" + resource_name(ACCOUNT, "us-east-1", "param", "alert-email") + "}}"


def _budget(ops: Template, suffix: str) -> dict[str, Any]:
    name = resource_name(ACCOUNT, "us-east-1", "ops", suffix)
    for resource in ops.find_resources("AWS::Budgets::Budget").values():
        if resource["Properties"]["Budget"]["BudgetName"] == name:
            return dict(resource["Properties"])
    raise AssertionError(f"budget {name} not found")


def test_monthly_budget_alerts(ops: Template) -> None:
    props = _budget(ops, "budget")
    assert props["Budget"]["BudgetLimit"] == {"Amount": 3.15, "Unit": "USD"}  # 3 EUR
    alerts = [
        (
            n["Notification"]["NotificationType"],
            n["Notification"]["ThresholdType"],
            n["Notification"]["Threshold"],
        )
        for n in props["NotificationsWithSubscribers"]
    ]
    assert alerts == [
        ("ACTUAL", "ABSOLUTE_VALUE", 1.05),  # 1 EUR
        ("ACTUAL", "PERCENTAGE", 50),
        ("ACTUAL", "PERCENTAGE", 80),
        ("ACTUAL", "PERCENTAGE", 100),
        ("FORECASTED", "PERCENTAGE", 100),
    ]


def test_kill_switch_budget_publishes_to_kill_switch_topic(ops: Template) -> None:
    props = _budget(ops, "budget-killswitch")
    assert props["Budget"]["BudgetLimit"] == {"Amount": 10.5, "Unit": "USD"}  # 10 EUR
    (notification,) = props["NotificationsWithSubscribers"]
    assert notification["Notification"]["Threshold"] == 100
    assert notification["Notification"]["NotificationType"] == "ACTUAL"
    kinds = {s["SubscriptionType"] for s in notification["Subscribers"]}
    assert kinds == {"EMAIL", "SNS"}

    topics = ops.find_resources(
        "AWS::SNS::Topic",
        {"Properties": {"TopicName": resource_name(ACCOUNT, "us-east-1", "ops", "killswitch")}},
    )
    (topic_id,) = topics
    sns = next(s for s in notification["Subscribers"] if s["SubscriptionType"] == "SNS")
    assert sns["Address"] == {"Ref": topic_id}
    ops.has_resource_properties(
        "AWS::SNS::Subscription", {"Protocol": "lambda", "TopicArn": {"Ref": topic_id}}
    )
    ops.has_resource_properties(
        "AWS::SNS::TopicPolicy",
        {
            "Topics": [{"Ref": topic_id}],
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [Match.object_like({"Principal": {"Service": "budgets.amazonaws.com"}})]
                )
            },
        },
    )


def test_kill_switch_function_targets_the_api(ops: Template) -> None:
    ops.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "FunctionName": resource_name(ACCOUNT, "us-east-1", "fn", "killswitch"),
            "Runtime": "python3.13",
            "Architectures": ["arm64"],
            "Environment": {
                "Variables": Match.object_like(
                    {
                        "API_NAME": resource_name(ACCOUNT, "eu-south-2", "api", "http"),
                        "API_REGION": "eu-south-2",
                        "NORMAL_RATE_LIMIT": "20",
                        "NORMAL_BURST_LIMIT": "40",
                    }
                )
            },
        },
    )
    ops.has_resource_properties(
        "AWS::Logs::LogGroup",
        {"RetentionInDays": 14},
    )


def test_anomaly_detection(ops: Template) -> None:
    ops.resource_count_is("AWS::CE::AnomalyMonitor", 1)
    ops.has_resource_properties(
        "AWS::CE::AnomalySubscription",
        {"Frequency": "DAILY", "Subscribers": [{"Type": "EMAIL", "Address": EMAIL_REF}]},
    )


def test_existing_anomaly_monitor_and_oidc_provider_are_reused() -> None:
    monitor = "arn:aws:ce::123456789012:anomalymonitor/abc"
    provider = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
    stacks = build(make_app(anomalyMonitorArn=monitor, githubOidcProviderArn=provider))
    ops = Template.from_stack(stacks[0])
    ops.resource_count_is("AWS::CE::AnomalyMonitor", 0)
    ops.resource_count_is("AWS::IAM::OIDCProvider", 0)
    ops.has_resource_properties("AWS::CE::AnomalySubscription", {"MonitorArnList": [monitor]})


def _role(ops: Template, suffix: str) -> dict[str, Any]:
    name = resource_name(ACCOUNT, "us-east-1", "iam", suffix)
    (role,) = ops.find_resources("AWS::IAM::Role", {"Properties": {"RoleName": name}}).items()
    return {"id": role[0], **role[1]["Properties"]}


def _trust_condition(role: dict[str, Any]) -> dict[str, Any]:
    (statement,) = role["AssumeRolePolicyDocument"]["Statement"]
    assert statement["Action"] == "sts:AssumeRoleWithWebIdentity"
    return dict(statement["Condition"])


def test_deploy_role_trusts_only_prod_environment(ops: Template) -> None:
    role = _role(ops, "github-deploy")
    assert _trust_condition(role) == {
        "StringEquals": {
            "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
            "token.actions.githubusercontent.com:sub": (
                "repo:TiagoSRodrigues/tiagosr-pt:environment:prod"
            ),
        }
    }


def test_diff_role_trusts_pull_requests_and_reads_only(ops: Template) -> None:
    role = _role(ops, "github-diff")
    assert _trust_condition(role)["StringEquals"]["token.actions.githubusercontent.com:sub"] == (
        "repo:TiagoSRodrigues/tiagosr-pt:pull_request"
    )
    policies = ops.find_resources(
        "AWS::IAM::Policy", {"Properties": {"Roles": [{"Ref": role["id"]}]}}
    )
    (policy,) = policies.values()
    (statement,) = policy["Properties"]["PolicyDocument"]["Statement"]
    assert all("-lookup-role-" in arn for arn in statement["Resource"])


def test_github_roles_can_only_assume_cdk_roles(ops: Template) -> None:
    for suffix in ("github-deploy", "github-diff"):
        role = _role(ops, suffix)
        policies = ops.find_resources(
            "AWS::IAM::Policy", {"Properties": {"Roles": [{"Ref": role["id"]}]}}
        )
        for policy in policies.values():
            for statement in policy["Properties"]["PolicyDocument"]["Statement"]:
                actions = statement["Action"]
                actions = actions if isinstance(actions, list) else [actions]
                assert set(actions) <= {"sts:AssumeRole", "sts:TagSession"}
                for arn in statement["Resource"]:
                    assert arn.startswith(f"arn:aws:iam::{ACCOUNT}:role/cdk-hnb659fds-")


def test_alert_email_is_never_in_the_template(ops: Template) -> None:
    text = json.dumps(ops.to_json())
    assert "@" not in text.replace("@aws", "")
    ops.has_resource_properties(
        "AWS::SNS::Subscription", {"Protocol": "email", "Endpoint": EMAIL_REF}
    )
    for budget in ops.find_resources("AWS::Budgets::Budget").values():
        for notification in budget["Properties"]["NotificationsWithSubscribers"]:
            for subscriber in notification["Subscribers"]:
                if subscriber["SubscriptionType"] == "EMAIL":
                    assert subscriber["Address"] == EMAIL_REF
