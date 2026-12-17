# 0005: GitHub Actions deploys through OIDC

Status: accepted, 17 December 2026

## Decision

- No IAM users and no long-lived keys. GitHub Actions gets short-lived credentials through
  the GitHub OIDC provider.
- Deploy role `<hashes>_tiagosr_iam_github-deploy`: trusted only for
  `repo:TiagoSRodrigues/tiagosr-pt:environment:prod`, so only jobs in the protected `prod`
  environment can use it. It may only assume the CDK bootstrap roles (deploy, file and image
  publishing, lookup) in eu-south-2 and us-east-1; CloudFormation does the rest.
- Diff role `<hashes>_tiagosr_iam_github-diff`: trusted for pull requests of this repository
  (never forks), may only assume the read-only CDK lookup role, for the `cdk diff` comment.
  The account id is replaced by `<account>` before the comment is posted.
- Both are created by the ops stack. The first ops deploy is therefore done once by hand
  ([first deploy runbook](../runbooks/first-deploy.md)); after that CI owns it.
- Deploys stay off until the repository variable `DEPLOY_ENABLED` is `true`.
