# First deploy (one time)

CI cannot deploy until the GitHub role exists, so the first deploy runs from Tiago's
machine with his own AWS credentials. About 20 minutes, most of it waiting for DNS.

You need: AWS CLI v2 signed in to the production account with admin rights, uv, Node 22,
pnpm, and access to the Cloudflare dashboard for tiagosr.pt.

## 1. Bootstrap and the ops stack

```bash
make install
make bootstrap   # scripts/bootstrap.sh
```

The script asks you to confirm the account, bootstraps CDK in eu-south-2 and us-east-1,
asks for the alert e-mail address (stored in SSM, never in the repository), checks whether
a GitHub OIDC provider or a cost anomaly monitor already exists (one of each is allowed per
account; existing ones are reused), and deploys the ops stack.

Then:

- Open the "AWS Notification - Subscription Confirmation" e-mail and confirm it.
- Note the stack outputs `GitHubDeployRoleArn` and `GitHubDiffRoleArn`.

## 2. GitHub settings

In the repository settings:

1. **Environments**: create `prod`. Add yourself as required reviewer and limit deployment
   branches to `main`.
2. **Secrets** (Actions): `AWS_DEPLOY_ROLE_ARN` and `AWS_DIFF_ROLE_ARN` from the outputs.
3. **Variables** (Actions): `CDK_DIFF_ENABLED` = `true`. If the bootstrap printed a
   `CDK_EXTRA_CONTEXT` line, add that variable too. Leave `DEPLOY_ENABLED` for step 4.
4. **Branch protection** for `main` (or a ruleset): require a pull request, and require the
   checks `Python lint, types and tests`, `Frontend lint, types, unit tests and build`,
   `End to end, accessibility and Lighthouse`, `CDK synth`, `Dependency audit`, `Secret scan`
   and the `Analyze` jobs.
5. Install the [Renovate GitHub app](https://github.com/apps/renovate) on this repository.

## 3. Certificate

```bash
scripts/deploy.sh Cert
```

The deploy waits while ACM validates the certificate. In the CloudFormation console
(us-east-1, stack `tiagosr-<hashes>-stack-cert`, Events) or ACM console, copy the CNAME
validation records and add them in Cloudflare as **DNS only** (grey cloud). Validation
usually completes within minutes. Keep the records: ACM uses them to renew.

## 4. Landing page

```bash
scripts/deploy.sh Web   # site bucket and CloudFront (about 5 minutes)
make publish            # build and upload the landing page
```

In Cloudflare add two **DNS only** records pointing at the `LandingDistributionDomain`
output (something like `d111111abcdef8.cloudfront.net`):

| Type  | Name                                        | Target                |
| ----- | ------------------------------------------- | --------------------- |
| CNAME | `tiagosr.pt` (apex, Cloudflare flattens it) | the CloudFront domain |
| CNAME | `www`                                       | the CloudFront domain |

`https://tiagosr.pt` then serves the page; `www` redirects to the apex.

## 5. Hand over to CI

Set the repository variable `DEPLOY_ENABLED` = `true`. From now on every merge to `main`
deploys all stacks after your approval of the `prod` environment.

## Check

- `make api-status` answers that no API exists yet (until Phase 2).
- AWS Budgets shows two budgets, `..._ops_budget` (3.15 USD) and
  `..._ops_budget-killswitch` (10.50 USD).
