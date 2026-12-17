"""cdk-nag (AWS Solutions) reports no unacknowledged errors, and no paid add-ons sneak in."""

from __future__ import annotations

import json
from pathlib import Path

import aws_cdk as cdk
from app import build
from aws_cdk.assertions import Template
from cdk_nag import AwsSolutionsChecks

from tests.conftest import CONTEXT

# Services left out of the plan on cost grounds (see plan: cost estimate).
FORBIDDEN_TYPES = {
    "AWS::WAFv2::WebACL": "WAF costs from about 6 USD/month",
    "AWS::KMS::Key": "customer-managed keys cost 1 USD/month each",
    "AWS::SecretsManager::Secret": "use SSM SecureString (free) instead",
    "AWS::EC2::NatGateway": "NAT gateways cost about 35 USD/month",
    "AWS::CloudTrail::Trail": "the free 90-day event history is enough",
    "AWS::EC2::VPC": "the plan uses no VPC",
}


def test_cdk_nag_passes(tmp_path: Path) -> None:
    app = cdk.App(context=CONTEXT, outdir=str(tmp_path))
    build(app)
    cdk.Validations.of(app).add_plugins(AwsSolutionsChecks(app))
    try:
        app.synth()
    except Exception as error:  # synth raises when a validation plugin fails
        raise AssertionError(f"cdk-nag failed: {error}") from error
    report = json.loads((tmp_path / "validation-report.json").read_text())
    failures = [
        violation
        for plugin in report.get("pluginReports", [])
        for violation in plugin.get("violations", [])
    ]
    assert not failures, json.dumps(failures, indent=2)[:4000]


def test_no_paid_add_ons(templates: dict[str, Template]) -> None:
    for stack_id, template in templates.items():
        for logical_id, resource in template.to_json()["Resources"].items():
            reason = FORBIDDEN_TYPES.get(resource["Type"])
            assert reason is None, f"{stack_id}/{logical_id}: {reason}"
