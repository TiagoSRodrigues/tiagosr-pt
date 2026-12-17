# tiagosr.pt

Personal portal of Tiago Rodrigues: a public landing page and portfolio on
[tiagosr.pt](https://tiagosr.pt), and a private dashboard of small apps (movies and series,
restaurants, notes) on app.tiagosr.pt for Tiago and close friends.

Fully serverless on AWS (eu-south-2), pay per use, aiming at under 3 EUR a month, with an
automatic API kill switch at 10 EUR.

## Stack

| Layer          | Choice                                                                     |
| -------------- | -------------------------------------------------------------------------- |
| Landing        | Astro, static                                                              |
| Dashboard      | React, Vite, React Router, TanStack Query, Tailwind, react-markdown        |
| API            | FastAPI on AWS Lambda (Python 3.13, arm64) behind API Gateway HTTP API     |
| Data           | DynamoDB on demand, private S3 bucket for files                            |
| Auth           | Cognito (Google, e-mail and password, passkeys); roles from Cognito groups |
| Infrastructure | AWS CDK in Python, deployed by GitHub Actions over OIDC (no stored keys)   |
| Dependencies   | Renovate                                                                   |

## Layout

```
frontend/   landing (Astro), dashboard (React), design tokens, typed API client
backend/    FastAPI core and one router per app, Cognito triggers
infra/      CDK app: tiagosr_infra/ (base stack, stacks, constructs), functions/, tests/
local/      local stand-ins for AWS (DynamoDB Local)
scripts/    bootstrap, deploy, API kill switch, cost report
docs/       adr/ (decisions), runbooks/ (operations)
```

## Getting started

Needs [uv](https://docs.astral.sh/uv/), Node 22 and pnpm.

```bash
make install   # Python and Node dependencies from the lockfiles
make check     # lint, types, unit tests, CDK synth with cdk-nag
make dev       # the landing page on http://localhost:4321
make db api    # the API on http://localhost:8000/docs, with DynamoDB Local (Docker)
make e2e       # Playwright: CSP, accessibility, theme
make help      # everything else
```

No AWS account is needed for any of that: synth uses a fake account id.

## Rules every resource follows

- **Names**: `<md5(account)[:5]>_<md5(region)[:5]>_tiagosr_<component>_<name>`, for example
  `8d6f4_d0a10_tiagosr_db_movies`. S3 buckets use hyphens. CloudFormation stacks use hyphens
  and lead with the project (`tiagosr-8d6f4-d0a10-stack-data`), because stack names must start
  with a letter. Built by `TiagosrStack._name()`; see [ADR 0002](docs/adr/0002-resource-naming.md).
- **Tags**: `env`, `project`, `app`, `version`, `component`, `managedBy`, `Monitoring`,
  `AutoShutdown`, `Patch` on every resource, added by `TiagosrStack._apply_tags()`; see
  [ADR 0003](docs/adr/0003-mandatory-tags.md).
- Tests fail the build if a resource breaks either rule, or if cdk-nag finds an
  unacknowledged problem.

## Deploying

The first deploy is done once by hand: [first-deploy runbook](docs/runbooks/first-deploy.md).
After that, every merge to `main` deploys through GitHub Actions. Releases are git tags:
[release runbook](docs/runbooks/release.md), [changelog](CHANGELOG.md).

## Operations

- [Emergency shutdown and the 10 EUR kill switch](docs/runbooks/emergency-shutdown.md)
- `make cost`: month-to-date cost per service
- `make api-status`: whether the API is on
