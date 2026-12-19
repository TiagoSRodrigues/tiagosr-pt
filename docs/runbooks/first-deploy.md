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

## 5. Data, sign-in and API

Needs the landing page live first: Cognito only accepts `auth.tiagosr.pt` once
`tiagosr.pt` itself resolves.

```bash
scripts/deploy.sh Data   # users and settings tables, files bucket
scripts/deploy.sh Auth   # user pool, groups, triggers, auth.tiagosr.pt (up to 1 hour)
scripts/deploy.sh Api    # api.tiagosr.pt certificate, HTTP API, functions
```

Cloudflare records, all **DNS only** (grey cloud):

| Type  | Name                          | Target                                                                  |
| ----- | ----------------------------- | ----------------------------------------------------------------------- |
| CNAME | `auth`                        | the `SignInDomainTarget` output of the Auth stack (a CloudFront domain) |
| CNAME | the `_…api` validation record | shown in ACM (eu-south-2) while the Api deploy waits                    |
| CNAME | `api`                         | the `ApiDomainTarget` output of the Api stack                           |

The Api deploy waits for its certificate, like step 3: add the validation record while it
waits.

### If the Auth deploy fails

`CREATE_FAILED AWS::Cognito::UserPoolDomain ... Invalid request provided` almost always
means `tiagosr.pt` did not resolve yet (step 4 records missing or not propagated).
`scripts/deploy.sh` now checks this before a first Auth deploy. To recover:

1. Make sure `https://tiagosr.pt` opens (add the step 4 records if needed).
2. `scripts/clean-failed-auth.sh`: deletes the stack left in `ROLLBACK_COMPLETE` (turning
   termination protection off first) and the empty user pool the rollback kept (it has
   `RETAIN`). It asks before each delete and never touches a pool with users.
3. `scripts/deploy.sh Auth`, then carry on with Api.

Then sign up on the dashboard (or, until Phase 2c, on the Managed Login page:
`https://auth.tiagosr.pt/signup?client_id=<DashboardClientId>&response_type=code&redirect_uri=https://app.tiagosr.pt/auth/callback`)
and make yourself admin:

```bash
make make-admin EMAIL=<your e-mail>
```

New people start as `guest` (read-only) until you change the default on the admin page.

### Google sign-in (optional)

1. Google Cloud console, APIs and services, Credentials: create an **OAuth client ID** of
   type _Web application_. Authorised JavaScript origin `https://auth.tiagosr.pt`;
   authorised redirect URI `https://auth.tiagosr.pt/oauth2/idpresponse`.
2. Store it in SSM (eu-south-2); the secret never goes into git or a template:

   ```bash
   aws ssm put-parameter --region eu-south-2 --type String \
     --name "$(scripts/name.sh param google-client-id)" --value '<client id>'
   aws ssm put-parameter --region eu-south-2 --type SecureString \
     --name "$(scripts/name.sh param google-client-secret)" --value '<client secret>'
   ```

3. `scripts/google-idp.sh`, then `scripts/deploy.sh Auth` (it detects Google and shows the
   button).
4. For CI deploys, add `-c googleIdp=true` to the repository variable `CDK_EXTRA_CONTEXT`,
   or the next CI deploy hides the Google button again.

### Movie search (optional)

The movies app works without it; people then add titles by hand.

1. Create a free account at themoviedb.org, then Settings, API: copy the **API Read
   Access Token** (the long one, used as a Bearer token).
2. Store it in SSM (eu-south-2); only the movies function can read it:

   ```bash
   aws ssm put-parameter --region eu-south-2 --type SecureString \
     --name "$(scripts/name.sh param tmdb-api-key)" --value '<read access token>'
   ```

3. No redeploy is needed: the function reads it on its next cold start. The portal-wide
   daily search cap is `tmdbDailyCap` on the admin page.
4. Locally: `export TMDB_API_KEY=<token>` before `make api`.

### Restaurant search (optional)

The restaurants app works without it; people then add places by hand. Google bills each
search, so the portal caps it (`placesDailyCap` on the admin page, 100 a day by default,
and 30 a day per person).

1. Google Cloud console: enable **Places API (New)** and create an **API key**. Restrict it
   to that one API. It is only called from AWS, so it carries no website restriction.
2. Set a quota there too (APIs and services, Places API (New), Quotas), such as 100 Text
   Search requests a day, as a second guard behind the portal cap.
3. Store it in SSM (eu-south-2); only the restaurants function can read it:

   ```bash
   aws ssm put-parameter --region eu-south-2 --type SecureString \
     --name "$(scripts/name.sh param places-api-key)" --value '<api key>'
   ```

4. Locally: `export PLACES_API_KEY=<key>` before `make api`.

## 6. Hand over to CI

Set the repository variable `DEPLOY_ENABLED` = `true`. From now on every merge to `main`
deploys all stacks after your approval of the `prod` environment.

## Check

- `make api-status` shows the API with rate 20 and burst 40.
- `curl -i https://api.tiagosr.pt/v1/me` answers 401: nothing is reachable without signing in.
- AWS Budgets shows two budgets, `..._ops_budget` (3.15 USD) and
  `..._ops_budget-killswitch` (10.50 USD).
