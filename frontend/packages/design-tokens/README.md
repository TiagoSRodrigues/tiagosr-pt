# @tiagosr/design-tokens

The design system's single source: `src/source.ts`. `pnpm tokens` writes:

- `generated/tokens.css`: CSS variables in three tiers, plus a Tailwind 4 `@theme inline` block
  - reference: tonal palettes, `--md-ref-palette-primary40`
  - system: M3 roles per theme, `--md-sys-color-primary`, `--md-sys-typescale-body-lg-size`
  - alias: shadcn/ui names, `--primary`, `--muted-foreground`, `--ring`
- `generated/tokens.json`: the same values for tools (charts, Cognito Managed Login branding)

Components read only the system and alias tiers (Tailwind classes such as `bg-surface`,
`text-on-surface-variant`, `bg-primary`, `text-body-lg`, `rounded-lg`, `shadow-2`).

## Colour

Material Color Utilities builds each tonal palette from a hue and chroma (HCT). The scheme
is custom rather than generated from one seed, because the default generator gives cool
blue-grey surfaces and no orange:

- primary: deep blue, leads (buttons, links, active states)
- tertiary: orange. Text uses the dark amber tones; `accent-vivid` (bright orange) is only
  for badges, chips, charts and illustrations, never text
- neutrals: warm hue at low chroma, for the cosy surfaces
- success, warning, error; item status chips; a colour-blind-safe chart palette

`test/contrast.test.ts` checks every text and surface pair in both themes against WCAG
(4.5:1 text, 3:1 borders, focus ring and chart series). Change a colour and the test tells
you if it breaks contrast.

## Theme

`src/theme-init.js` is inlined in each page head (CSP allows it by hash) and applies the
`theme` cookie, or the system setting, before first paint. `src/theme.ts` changes it. The
cookie is set on `.tiagosr.pt`, so the landing page and the dashboard share the choice.
