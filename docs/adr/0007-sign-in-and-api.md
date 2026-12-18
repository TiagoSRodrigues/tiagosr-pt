# 0007. Sign-in, roles and the API

Status: accepted (Phase 2a)

## Context

The dashboard needs sign-in with e-mail and password, passkeys and Google; three roles
(admin, user, guest); and an API on `api.tiagosr.pt` that costs nothing when idle. The plan
picked Cognito, API Gateway HTTP APIs, Lambda and DynamoDB, with the backend in Python
FastAPI.

## Decision

- **Cognito Essentials** user pool with Managed Login (v2) on `auth.tiagosr.pt`. Passkeys use
  `auth.tiagosr.pt` as relying party. MFA is optional and the Plus plan (threat protection) is
  left out on cost.
- **Roles are Cognito groups** `admin`, `user`, `guest`, read from `cognito:groups` in the
  access token. They are checked twice: API Gateway's JWT authorizer lets only signed-in
  people through, and each app checks the role (`portal.core.auth.require`). Guests are
  read-only everywhere.
- **Nobody becomes admin from the web.** The admin page can switch people between `user` and
  `guest` only; `scripts/make-admin.sh` is the one way to make an admin.
- **New people** get the default role from the settings table (starts as `guest`) in the
  post-confirmation trigger. The pre-sign-up trigger can pause sign-ups, and links a Google
  sign-in to an existing account only when both e-mails are verified.
- **Google's client secret stays out of CloudFormation** (Cognito cannot read SSM secure
  parameters and Secrets Manager costs money): `scripts/google-idp.sh` sets the provider from
  SSM, and the `googleIdp` context value shows it on the client.
- **One Lambda per app** (`me`, `admin`, and one per app from Phase 3), each with its own role
  that can reach only its tables. All are FastAPI apps behind Mangum, sharing
  `backend/portal/core` (errors as RFC 9457 problem+json, JSON logs with request ids).
- **Local development** runs the same apps under uvicorn with `STAGE=local`: DynamoDB Local
  in Docker and mock sign-in (`POST /local/login`, HS256 tokens). That code is left out of the
  Lambda package.

## Consequences

- No route is public, not even a health check; the kill switch and `make api-status` read the
  stage settings instead.
- Role changes reach a person's token at the next sign-in or token refresh (at most an hour).
- Google needs one manual step per new client secret, documented in the first-deploy runbook.
