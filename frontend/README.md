# frontend

A pnpm workspace (root `pnpm-workspace.yaml`).

```
landing/                 tiagosr.pt: Astro, static, no client JavaScript but the theme toggle
packages/design-tokens/  colours, type, shape, motion: one source, generated CSS for Tailwind 4
dashboard/               app.tiagosr.pt: React + Vite (Phase 2)
packages/ui/             shared shadcn/ui components (Phase 2)
packages/api-client/     TypeScript client generated from the FastAPI OpenAPI (Phase 2)
```

## Everyday commands

```bash
make dev          # landing page on http://localhost:4321 with hot reload
make tokens       # regenerate tokens after editing packages/design-tokens/src/source.ts
make build        # static build into landing/dist
make e2e          # Playwright against the build: CSP, axe (both themes), theme toggle, 404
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
