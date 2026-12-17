"""Every taggable resource carries the nine mandatory tags with valid values."""

from __future__ import annotations

from typing import Any

import pytest
from app import build
from aws_cdk.assertions import Template
from tiagosr_infra.base import MANDATORY_TAGS
from tiagosr_infra.config import ConfigError

from tests.conftest import make_app

# Resource types CloudFormation cannot tag. Anything else must carry every tag (fail closed).
UNTAGGABLE = {
    "AWS::SNS::TopicPolicy",
    "AWS::S3::BucketPolicy",
    "AWS::CloudFront::ResponseHeadersPolicy",
    "AWS::CloudFront::OriginAccessControl",
    "AWS::SNS::Subscription",
    "AWS::IAM::Policy",
    "AWS::Lambda::Permission",
    "AWS::CDK::Metadata",
    "AWS::Cognito::UserPoolGroup",
    "AWS::Cognito::UserPoolClient",
    "AWS::Cognito::UserPoolDomain",
    "AWS::Cognito::ManagedLoginBranding",
    "AWS::ApiGatewayV2::ApiMapping",
    "AWS::ApiGatewayV2::Route",
    "AWS::ApiGatewayV2::Integration",
    "AWS::ApiGatewayV2::Authorizer",
}

EXPECTED = {
    "env": "prod",
    "project": "tiagosr",
    "app": "tiagosr",
    "version": "v1.0.0",
    "managedBy": "cdk",
    "Monitoring": "basic",
    "AutoShutdown": "false",
    "Patch": "scheduled",
}
STACK_COMPONENT = {
    "Ops": "backend",
    "Cert": "frontend",
    "Web": "frontend",
    "Data": "database",
    "Auth": "auth",
    "Api": "api",
}


def _tags(props: dict[str, Any]) -> dict[str, str]:
    if "Replicas" in props:  # DynamoDB TableV2: tags live on each replica
        props = props["Replicas"][0]
    raw = props.get("Tags", props.get("ResourceTags", props.get("UserPoolTags")))
    if isinstance(raw, dict):
        return dict(raw)
    return {t["Key"]: t["Value"] for t in raw or []}


def test_every_resource_is_tagged(templates: dict[str, Template]) -> None:
    for stack_id, template in templates.items():
        for logical_id, resource in template.to_json()["Resources"].items():
            if resource["Type"] in UNTAGGABLE:
                continue
            tags = _tags(resource.get("Properties", {}))
            missing = [k for k in MANDATORY_TAGS if k not in tags]
            assert not missing, f"{stack_id}/{logical_id} misses tags {missing}"
            for key, value in EXPECTED.items():
                assert tags[key] == value, f"{stack_id}/{logical_id}: {key}={tags[key]}"
            assert tags["component"] == STACK_COMPONENT[stack_id]


def test_context_overrides_tags() -> None:
    stacks = build(make_app(env="dev", version="v1.2.3", monitoring="none"))
    resources = Template.from_stack(stacks[0]).find_resources("AWS::SNS::Topic")
    tags = _tags(next(iter(resources.values()))["Properties"])
    assert (tags["env"], tags["version"], tags["Monitoring"]) == ("dev", "v1.2.3", "none")


@pytest.mark.parametrize(
    "context",
    [
        {"env": "staging"},
        {"version": "1.0.0"},
        {"monitoring": "full"},
        {"autoShutdown": "yes"},
        {"patch": "never"},
        {"account": "12345"},
    ],
)
def test_invalid_settings_fail(context: dict[str, str]) -> None:
    with pytest.raises(ConfigError):
        build(make_app(**context))
