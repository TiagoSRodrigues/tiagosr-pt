# Changelog

Releases are git tags (`vX.Y.Z`). The tag sets the `version` tag on every AWS resource and
the version shown in the dashboard footer. See [the release runbook](docs/runbooks/release.md).

## v1.0.0

First release.

### Public

- Landing page on tiagosr.pt (Astro, static), with a
  strict CSP, light and dark themes and an accessibility check on every build.

### Dashboard (app.tiagosr.pt)

- Sign-in with Cognito Managed Login on auth.tiagosr.pt: e-mail and password, passkeys,
  and Google when configured. Roles: admin, user, guest (read-only demo).
- **Movies and series**: lists of titles to watch and watched, with ratings, optional TMDB
  search.
- **Restaurants**: lists of places to visit and visited, with price and rating, optional
  Google Places search and Google Maps links.
- **Notes**: markdown notebooks with preview, tags and pinning. Raw HTML and images are
  never rendered.
- Every list can be shared (viewer or editor) with registered people, and any entry can be
  suggested to a friend, who accepts it into one of their lists or declines it.
- Profile (name, language, theme) and an admin page (default role for new people,
  sign-ups, search caps, roles).

### Platform

- FastAPI on Lambda behind API Gateway on api.tiagosr.pt, every route behind sign-in.
- DynamoDB on demand with point-in-time recovery; private S3 bucket for uploads.
- Cost guards: budget alerts, anomaly detection, and an automatic API kill switch at 10 EUR.
- Deploys from GitHub Actions over OIDC, no stored keys.
