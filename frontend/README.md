# frontend

A pnpm workspace (root `pnpm-workspace.yaml`).

```
landing/                 tiagosr.pt: Astro, static, no client JavaScript but the theme toggle
packages/design-tokens/  colours, type, shape, motion: one source, generated CSS for Tailwind 4
dashboard/               app.tiagosr.pt: React + Vite, signed in; components in src/components/ui.tsx
packages/api-client/     typed client for the API; types generated from the backend's OpenAPI
```

## Everyday commands

```bash
make dev          # landing page on http://localhost:4321 with hot reload
make db api       # the API on http://localhost:8000 (DynamoDB Local in Docker)
make app          # dashboard on http://localhost:5173; sign in as admin, user or guest
make openapi      # after changing backend routes: regenerate the client types
make tokens       # regenerate tokens after editing packages/design-tokens/src/source.ts
make build        # builds landing/dist and dashboard/dist
make e2e          # Playwright against the builds: CSP, axe (both themes), roles, sign-in
make lighthouse   # Lighthouse CI: 100 for accessibility, best practices and SEO, 95+ performance
```

Locally, Playwright and Lighthouse can use an installed Chrome: `CHROME_PATH=$(which google-chrome) make e2e`.
Otherwise run `pnpm --filter @tiagosr/landing exec playwright install chromium` once.

## Editing the landing page

All copy lives in `landing/src/content/site.ts`: name, headline, about, links, projects. The
Sign in button appears when `signIn.show` is true (Phase 2). `public/og.png` is the share
image; regenerate it if the name or headline changes.

## Security headers

`landing/security-headers.json` is the single source for the CSP and other headers. CloudFront
(infra `WebStack`) and the local test server (`landing/scripts/serve.mjs`) both build their
headers from it, each adding the sha256 of the inline theme script. The CSP allows no inline
styles or scripts except that hashed one; Playwright fails on any violation.

## The dashboard

- Settings come from `/config.json` at start-up, so one build serves everywhere: locally it
  points at `make api` with mock sign-in; `scripts/publish-site.sh app` writes the deployed
  values (API, Cognito issuer and client id) from the stack outputs.
- Sign-in uses Cognito Managed Login (authorization code with PKCE, `oidc-client-ts`); tokens
  stay in `sessionStorage` for the tab. The interface reads the role from the token only to
  show or hide pages; the API checks every request.
- Pages: home, profile (name, language, theme), admin (portal settings, people and roles), and
  `/styleguide` (colour roles, type, components). Apps from Phase 3 add an entry to `NAV` in
  `src/components/Shell.tsx` and their routes in `src/App.tsx`.
- Playwright runs the built app against an in-memory API (`e2e/mock-api.ts`), checking the
  CSP, accessibility (axe) in both themes on every page, and what each role can see.
