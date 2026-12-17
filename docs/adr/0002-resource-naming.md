# 0002: Resource naming

Status: accepted, 17 December 2026

## Decision

Every resource is named `<md5(account)[:5]>_<md5(region)[:5]>_tiagosr_<component>_<name>`,
for example `8d6f4_d0a10_tiagosr_db_movies` (account 8d6f4, eu-south-2 = d0a10,
us-east-1 = c800b).

Components: `db`, `storage`, `fn`, `api`, `auth`, `cdn`, `cert`, `iam`, `param`, `ops`,
`stack`, `vpc` (reserved). The name part is lowercase letters and digits joined by hyphens.

Two exceptions, both handled by `TiagosrStack._name()`:

- S3 buckets do not allow underscores: the same parts joined by hyphens,
  `8d6f4-d0a10-tiagosr-storage-files`.
- CloudFormation stack names do not allow underscores and must start with a letter. The
  account hash can start with a digit (the production one does), so stacks lead with the
  project: `tiagosr-8d6f4-d0a10-stack-data`. This was found while building Phase 0; the plan
  had `8d6f4-d0a10-tiagosr-stack-data`, which CloudFormation rejects.

Resources AWS does not let us name (ACM certificates, CloudFront distributions) carry the
name in a `Name` tag.

## Consequences

- Names are fixed, so a change that makes AWS replace a resource fails instead of silently
  swapping it; such changes become deliberate migrations.
- `infra/tests/test_naming.py` fails the build if a named resource breaks the pattern or if a
  new resource type appears without a naming rule.
