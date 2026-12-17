# 0006: Design system tokens and the landing page

Status: accepted, 17 December 2026

## Decision

- One token package, `frontend/packages/design-tokens`, based on Material Design 3, in three
  tiers (reference palettes, M3 system roles, shadcn/ui aliases), generated as CSS with a
  Tailwind 4 `@theme` block and committed, so every colour change is a reviewable diff.
- Custom scheme: deep blue primary leads; orange tertiary is an occasional accent (vivid
  orange only as fills, dark amber for text); warm low-chroma neutrals. Light and dark from
  the same tokens.
- Contrast is a unit test, not a review step: every text and surface pair in both themes.
- Landing page in Astro 7, static, with no client JavaScript except the theme toggle; shares
  tokens and Tailwind with the dashboard but uses Astro components only.
- Inter variable font, self-hosted, Latin subset only, with a metric-matched Arial fallback.
- Strict CSP with no inline styles or scripts except the hashed theme script. Headers come
  from one JSON file used by both CloudFront and the local test server.
- Theme choice in a `theme` cookie on `.tiagosr.pt` so both sites agree.

Details that came out of building it:

- The chart palette uses Okabe-Ito hues at one tone per theme so every series reaches 3:1
  against the surface. Sky blue was dropped (indistinguishable from blue at the same tone)
  and grey takes the sixth slot.
- LinkedIn is no longer in Simple Icons or Lucide, so its mark is a small hand-drawn SVG.
- The site bucket is shared: `landing/` now, `app/` for the dashboard in Phase 2.

## Consequences

Lighthouse locally scores 100 in all four categories; CI requires 100 for accessibility,
best practices and SEO and 95+ for performance (shared runners vary).
