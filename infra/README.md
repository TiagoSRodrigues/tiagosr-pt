# infra

AWS CDK app in Python.

```
app.py                     entry point: builds every stack, adds cdk-nag
tiagosr_infra/
  base.py                  TiagosrStack: _name() and _apply_tags()
  naming.py                the naming rule
  config.py                settings from CDK context and environment
  constructs/              reusable pieces (StandardFunction: Lambda + role + 14-day logs)
  stacks/                  one stack per component
functions/kill_switch/     Lambda that turns the API off at 10 EUR
tests/                     naming, tags, cdk-nag, ops stack and kill switch tests
```

The Python package is `tiagosr_infra` rather than top-level `stacks/` and `constructs/`
folders, because a local `constructs` package would shadow the `constructs` library CDK
depends on.

## Stacks and deploy order

| Stack | Region | Component tag | Holds | Phase |
| --- | --- | --- | --- | --- |
| `Ops` | us-east-1 | backend | budgets, kill switch, anomaly detection, alarms, GitHub OIDC roles | 0 |
| `Cert` | us-east-1 | frontend | certificate for tiagosr.pt and *.tiagosr.pt | 0 |
| `Web` | eu-south-2 | frontend | site bucket, CloudFront for tiagosr.pt (app.tiagosr.pt in Phase 2c) | 1 |
| `Data` | eu-south-2 | database | users and settings tables, files bucket | 2 |
| `Auth` | eu-south-2 | auth | Cognito user pool, groups, triggers, Managed Login on auth.tiagosr.pt | 2 |
| `Api` | eu-south-2 | api | HTTP API on api.tiagosr.pt, its certificate, one Lambda per app | 2 |

Order: `Ops`, `Cert`, `Web`, `Data`, `Auth`, `Api`. `Web` and `Auth` read the us-east-1
certificate ARN through a native cross-region reference (`Fn::GetStackOutput`); `Auth` waits for
`Web` because Cognito needs `tiagosr.pt` to resolve before it accepts `auth.tiagosr.pt`.

Backend functions share one asset: `backend/portal` plus its dependencies, installed by uv as
arm64 wheels during synth (no Docker). Tests skip bundling.

## Context values

| Key | Default | Notes |
| --- | --- | --- |
| `account` | from credentials | 12 digits; CI synth uses a fake one |
| `env` | `prod` | `dev`, `qa`, `prod` |
| `version` | `v1.0.0` | also `TIAGOSR_VERSION`; CI sets it from the latest `vX.Y.Z` tag |
| `monitoring`, `autoShutdown`, `patch`, `app` | `basic`, `false`, `scheduled`, `tiagosr` | tag values |
| `githubOidcProviderArn` | none | reuse an existing GitHub OIDC provider |
| `anomalyMonitorArn` | none | reuse an existing cost anomaly monitor |
| `googleIdp` | `false` | show Google on the sign-in page; set after `scripts/google-idp.sh` |

The alert e-mail address is not a context value: it is read at deploy time from the SSM
parameter `<hashes>_tiagosr_param_alert-email` in us-east-1, so it never appears in a
template or a public `cdk diff`.
