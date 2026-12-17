#!/usr/bin/env python3
"""CDK entry point. Stacks and their deploy order: docs/runbooks/first-deploy.md."""

from __future__ import annotations

import aws_cdk as cdk
from cdk_nag import AwsSolutionsChecks
from tiagosr_infra.config import Settings
from tiagosr_infra.stacks import CertStack, OpsStack, WebStack


def build(app: cdk.App) -> list[cdk.Stack]:
    settings = Settings.from_context(app.node)
    ops = OpsStack(app, "Ops", settings=settings)
    cert = CertStack(app, "Cert", settings=settings)
    web = WebStack(app, "Web", settings=settings, certificate=cert.site_certificate)
    return [ops, cert, web]


def main() -> None:
    app = cdk.App()
    build(app)
    cdk.Validations.of(app).add_plugins(AwsSolutionsChecks(app))
    app.synth()


if __name__ == "__main__":
    main()
