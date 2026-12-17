#!/usr/bin/env python3
"""CDK entry point. Stacks and their deploy order: docs/runbooks/first-deploy.md."""

from __future__ import annotations

import aws_cdk as cdk
from cdk_nag import AwsSolutionsChecks
from tiagosr_infra.config import Settings
from tiagosr_infra.stacks import ApiStack, AuthStack, CertStack, DataStack, OpsStack, WebStack


def build(app: cdk.App) -> list[cdk.Stack]:
    settings = Settings.from_context(app.node)
    ops = OpsStack(app, "Ops", settings=settings)
    cert = CertStack(app, "Cert", settings=settings)
    web = WebStack(app, "Web", settings=settings, certificate=cert.site_certificate)
    data = DataStack(app, "Data", settings=settings)
    auth = AuthStack(
        app,
        "Auth",
        settings=settings,
        data=data,
        certificate=cert.site_certificate,
        google_idp=str(app.node.try_get_context("googleIdp")).lower() == "true",
    )
    # The sign-in domain needs tiagosr.pt to resolve, i.e. the landing page live first.
    auth.add_stack_dependency(web)
    api = ApiStack(app, "Api", settings=settings, data=data, auth=auth)
    return [ops, cert, web, data, auth, api]


def main() -> None:
    app = cdk.App()
    build(app)
    cdk.Validations.of(app).add_plugins(AwsSolutionsChecks(app))
    app.synth()


if __name__ == "__main__":
    main()
