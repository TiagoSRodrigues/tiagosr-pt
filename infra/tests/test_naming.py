"""Every named resource follows <account hash>_<region hash>_tiagosr_<component>_<name>."""

from __future__ import annotations

from typing import Any

import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Template
from tiagosr_infra.naming import NAME_RE, STACK_NAME_RE, resource_name, short_hash

# Property that holds the AWS name, per resource type. A new named type must be added here,
# or test_every_type_is_known fails.
NAME_PROPERTIES: dict[str, str | None] = {
    "AWS::SNS::Topic": "TopicName",
    "AWS::Logs::LogGroup": "LogGroupName",
    "AWS::IAM::Role": "RoleName",
    "AWS::Lambda::Function": "FunctionName",
    "AWS::CloudWatch::Alarm": "AlarmName",
    "AWS::CE::AnomalyMonitor": "MonitorName",
    "AWS::CE::AnomalySubscription": "SubscriptionName",
    "AWS::Budgets::Budget": "Budget.BudgetName",
    "AWS::DynamoDB::Table": "TableName",
    "AWS::DynamoDB::GlobalTable": "TableName",
    "AWS::Cognito::UserPool": "UserPoolName",
    "AWS::Cognito::UserPoolClient": "ClientName",
    "AWS::ApiGatewayV2::Api": "Name",
    "AWS::ApiGatewayV2::Authorizer": "Name",
    "AWS::S3::Bucket": "BucketName",
    "AWS::SSM::Parameter": "Name",
    "AWS::CloudFront::Function": "Name",
    "AWS::CloudFront::ResponseHeadersPolicy": "ResponseHeadersPolicyConfig.Name",
    "AWS::CloudFront::OriginAccessControl": "OriginAccessControlConfig.Name",
    "AWS::CloudFront::Distribution": "DistributionConfig.Comment",  # unnamed; also a Name tag
    "AWS::CertificateManager::Certificate": None,  # unnamed; checked through its Name tag
    # Types AWS does not let us name.
    "AWS::SNS::TopicPolicy": None,
    "AWS::S3::BucketPolicy": None,
    "AWS::SNS::Subscription": None,
    "AWS::IAM::Policy": None,
    "AWS::IAM::OIDCProvider": None,
    "AWS::Lambda::Permission": None,
    "AWS::CDK::Metadata": None,
    "AWS::Cognito::UserPoolGroup": None,  # named admin, user, guest: the role in the token
    "AWS::Cognito::UserPoolDomain": None,  # named by its domain, auth.tiagosr.pt
    "AWS::Cognito::ManagedLoginBranding": None,
    "AWS::ApiGatewayV2::DomainName": None,  # named by its domain, api.tiagosr.pt
    "AWS::ApiGatewayV2::ApiMapping": None,
    "AWS::ApiGatewayV2::Stage": None,  # $default, which the kill switch looks for
    "AWS::ApiGatewayV2::Route": None,
    "AWS::ApiGatewayV2::Integration": None,
}


def _get(props: dict[str, Any], path: str) -> Any:
    value: Any = props
    for part in path.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value


def test_known_hashes() -> None:
    assert short_hash("800962625409") == "8d6f4"
    assert short_hash("eu-south-2") == "d0a10"
    assert short_hash("us-east-1") == "c800b"


@pytest.mark.parametrize(
    ("component", "name", "expected"),
    [
        ("db", "movies", "8d6f4_d0a10_tiagosr_db_movies"),
        ("iam", "fn-movies", "8d6f4_d0a10_tiagosr_iam_fn-movies"),
        ("storage", "files", "8d6f4-d0a10-tiagosr-storage-files"),
        ("stack", "data", "tiagosr-8d6f4-d0a10-stack-data"),
    ],
)
def test_resource_name_examples(component: str, name: str, expected: str) -> None:
    assert resource_name("800962625409", "eu-south-2", component, name) == expected


@pytest.mark.parametrize(
    ("component", "name"),
    [("database", "x"), ("db", "Movies"), ("db", "my_table"), ("db", ""), ("db", "a" * 60)],
)
def test_resource_name_rejects_bad_input(component: str, name: str) -> None:
    with pytest.raises(ValueError, match=r"component|name"):
        resource_name("800962625409", "eu-south-2", component, name)


def test_stack_names(stacks: dict[str, cdk.Stack]) -> None:
    for stack in stacks.values():
        assert STACK_NAME_RE.match(stack.stack_name), stack.stack_name


def test_every_type_is_known(templates: dict[str, Template]) -> None:
    for template in templates.values():
        for logical_id, resource in template.to_json()["Resources"].items():
            assert resource["Type"] in NAME_PROPERTIES, (
                f"{logical_id}: add {resource['Type']} to NAME_PROPERTIES"
            )


def test_named_resources_follow_pattern(
    stacks: dict[str, cdk.Stack], templates: dict[str, Template]
) -> None:
    for stack_id, template in templates.items():
        stack = stacks[stack_id]
        prefix = "_".join((short_hash(stack.account), short_hash(stack.region)))
        for logical_id, resource in template.to_json()["Resources"].items():
            props = resource.get("Properties", {})
            path = NAME_PROPERTIES[resource["Type"]]
            if path is None:
                continue
            name = _get(props, path)
            assert isinstance(name, str), f"{logical_id} has no fixed {path}"
            name = name.removeprefix("/aws/lambda/").removeprefix("/aws/apigateway/")
            assert NAME_RE.match(name), f"{logical_id}: {name!r} breaks the naming pattern"
            assert name.replace("-", "_").startswith(prefix), f"{logical_id}: wrong region hash"


def test_unnamed_resources_carry_a_name_tag(templates: dict[str, Template]) -> None:
    for template in templates.values():
        for type_ in ("AWS::CertificateManager::Certificate", "AWS::CloudFront::Distribution"):
            for resource in template.find_resources(type_).values():
                props = resource["Properties"]
                tags = {t["Key"]: t["Value"] for t in props.get("Tags", [])}
                tags |= {
                    t["Key"]: t["Value"]
                    for t in props.get("DistributionConfig", {}).get("Tags", [])
                }
                assert NAME_RE.match(tags.get("Name", "")), f"{type_} has no Name tag"
