/**
 * The design decisions, in one place. Change a value here, run `pnpm tokens`, and both
 * sites restyle. Everything in `generated/` comes from this file.
 *
 * Colours follow Material Design 3: each palette is a hue and a chroma (HCT colour space),
 * and each role picks a tone (0 = black, 100 = white) from a palette, per theme.
 */

/** Hue (0-360) and chroma of each tonal palette. */
export const palettes = {
  /** Deep blue: leads (buttons, links, active tab). */
  primary: { seed: '#1d5fae' },
  /** Muted blue for secondary actions. */
  secondary: { hue: 258, chroma: 16 },
  /** Orange: occasional accent. Dark amber tones for text, vivid tones only for fills. */
  tertiary: { seed: '#f08a24' },
  /** Warm, low-chroma neutrals for surfaces: the cosy part. */
  neutral: { hue: 70, chroma: 4 },
  neutralVariant: { hue: 70, chroma: 8 },
  error: { hue: 25, chroma: 84 },
  success: { hue: 145, chroma: 40 },
  warning: { hue: 75, chroma: 52 },
} as const;

export type PaletteName = keyof typeof palettes;

/** Tones written to CSS as reference tokens (--md-ref-palette-<name><tone>). */
export const referenceTones = [
  0, 4, 6, 10, 12, 17, 20, 22, 24, 30, 40, 50, 60, 70, 80, 87, 90, 92, 94, 95, 96, 98, 99, 100,
] as const;

type Tone = number;
/** A role is [palette, light tone, dark tone]. */
export type Role = readonly [PaletteName, Tone, Tone];

/** M3 colour roles plus the project's extra roles. */
export const roles: Record<string, Role> = {
  primary: ['primary', 40, 80],
  'on-primary': ['primary', 100, 20],
  'primary-container': ['primary', 90, 30],
  'on-primary-container': ['primary', 10, 90],
  'inverse-primary': ['primary', 80, 40],

  secondary: ['secondary', 40, 80],
  'on-secondary': ['secondary', 100, 20],
  'secondary-container': ['secondary', 90, 30],
  'on-secondary-container': ['secondary', 10, 90],

  tertiary: ['tertiary', 40, 80],
  'on-tertiary': ['tertiary', 100, 20],
  'tertiary-container': ['tertiary', 90, 30],
  'on-tertiary-container': ['tertiary', 10, 90],
  /** Vivid orange for badges, chips, charts and illustrations. Never for text. */
  'accent-vivid': ['tertiary', 70, 70],
  'on-accent-vivid': ['tertiary', 10, 10],

  error: ['error', 40, 80],
  'on-error': ['error', 100, 20],
  'error-container': ['error', 90, 30],
  'on-error-container': ['error', 10, 90],

  success: ['success', 40, 80],
  'on-success': ['success', 100, 20],
  'success-container': ['success', 90, 30],
  'on-success-container': ['success', 10, 90],

  warning: ['warning', 40, 80],
  'on-warning': ['warning', 100, 20],
  'warning-container': ['warning', 90, 30],
  'on-warning-container': ['warning', 10, 90],

  surface: ['neutral', 98, 6],
  'surface-dim': ['neutral', 87, 6],
  'surface-bright': ['neutral', 98, 24],
  'surface-container-lowest': ['neutral', 100, 4],
  'surface-container-low': ['neutral', 96, 10],
  'surface-container': ['neutral', 94, 12],
  'surface-container-high': ['neutral', 92, 17],
  'surface-container-highest': ['neutral', 90, 22],
  'on-surface': ['neutral', 10, 90],
  'on-surface-variant': ['neutralVariant', 30, 80],
  outline: ['neutralVariant', 50, 60],
  'outline-variant': ['neutralVariant', 80, 30],
  'inverse-surface': ['neutral', 20, 90],
  'inverse-on-surface': ['neutral', 95, 20],
  scrim: ['neutral', 0, 0],
  shadow: ['neutral', 0, 0],
};

/** Item status chips: [container role, on-container role]. */
export const statuses = {
  watched: ['success-container', 'on-success-container'],
  'to-watch': ['tertiary-container', 'on-tertiary-container'],
  visited: ['success-container', 'on-success-container'],
  'to-visit': ['tertiary-container', 'on-tertiary-container'],
} as const;

/**
 * Chart series, colour-blind safe (Okabe-Ito hues and chroma). Each theme sets one tone
 * for all series so every series keeps 3:1 against the surface: darker in light theme,
 * lighter in dark theme.
 */
// Sky blue is left out: at one tone it is indistinguishable from blue. Grey is the sixth.
export const chart = ['#0072b2', '#e69f00', '#009e73', '#d55e00', '#cc79a7', '#7f7f7f'] as const;
export const chartTone = { light: 45, dark: 70 } as const;

/**
 * Text and surface pairs that must reach WCAG contrast in both themes. Checked by
 * test/contrast.test.ts. [foreground, background, minimum ratio]
 */
export const contrastPairs: ReadonlyArray<readonly [string, string, number]> = [
  ...(['primary', 'secondary', 'tertiary', 'error', 'success', 'warning'] as const).flatMap(
    (r) =>
      [
        [`on-${r}`, r, 4.5],
        [`on-${r}-container`, `${r}-container`, 4.5],
      ] as const,
  ),
  ['on-accent-vivid', 'accent-vivid', 4.5],
  ['inverse-on-surface', 'inverse-surface', 4.5],
  ...[
    'surface',
    'surface-dim',
    'surface-bright',
    'surface-container-lowest',
    'surface-container-low',
    'surface-container',
    'surface-container-high',
    'surface-container-highest',
  ].flatMap(
    (s) =>
      [
        ['on-surface', s, 4.5],
        ['on-surface-variant', s, 4.5],
        // Links and coloured text on any surface.
        ['primary', s, 4.5],
        ['tertiary', s, 4.5],
        ['error', s, 4.5],
        // Borders of inputs and the focus ring (non-text, WCAG 1.4.11 and 2.4.13).
        ['outline', s, 3],
      ] as const,
  ),
];

/** M3 type scale: [size px, line height px, weight, tracking px]. */
export const typeScale = {
  'display-lg': [57, 64, 400, -0.25],
  'display-md': [45, 52, 400, 0],
  'display-sm': [36, 44, 400, 0],
  'headline-lg': [32, 40, 400, 0],
  'headline-md': [28, 36, 400, 0],
  'headline-sm': [24, 32, 400, 0],
  'title-lg': [22, 28, 500, 0],
  'title-md': [16, 24, 500, 0.15],
  'title-sm': [14, 20, 500, 0.1],
  'body-lg': [16, 24, 400, 0.5],
  'body-md': [14, 20, 400, 0.25],
  'body-sm': [12, 16, 400, 0.4],
  'label-lg': [14, 20, 500, 0.1],
  'label-md': [12, 16, 500, 0.5],
  'label-sm': [11, 16, 500, 0.5],
} as const;

export const fonts = {
  sans: '"Inter Variable", "Inter Fallback", ui-sans-serif, system-ui, sans-serif',
  mono: 'ui-monospace, "SF Mono", "Cascadia Code", "Roboto Mono", monospace',
};

/** M3 shape scale, px. */
export const radius = { none: 0, xs: 4, sm: 8, md: 12, lg: 16, xl: 28, full: 9999 } as const;

/** M3 elevation levels 1 to 5. */
export const elevation = {
  1: '0 1px 2px 0 rgb(0 0 0 / 0.3), 0 1px 3px 1px rgb(0 0 0 / 0.15)',
  2: '0 1px 2px 0 rgb(0 0 0 / 0.3), 0 2px 6px 2px rgb(0 0 0 / 0.15)',
  3: '0 1px 3px 0 rgb(0 0 0 / 0.3), 0 4px 8px 3px rgb(0 0 0 / 0.15)',
  4: '0 2px 3px 0 rgb(0 0 0 / 0.3), 0 6px 10px 4px rgb(0 0 0 / 0.15)',
  5: '0 4px 4px 0 rgb(0 0 0 / 0.3), 0 8px 12px 6px rgb(0 0 0 / 0.15)',
} as const;

/** State layer opacities (hover, focus, pressed, dragged). */
export const stateLayers = { hover: 0.08, focus: 0.1, pressed: 0.1, dragged: 0.16 } as const;

/** Focus ring (WCAG 2.2 focus appearance: 2px+ and 3:1 against the surface). */
export const focusRing = { width: '3px', offset: '2px', color: 'primary' } as const;

/** M3 motion. Durations drop to 0 under prefers-reduced-motion. */
export const motion = {
  duration: { short: 100, medium: 250, long: 400, xlong: 700 },
  easing: {
    standard: 'cubic-bezier(0.2, 0, 0, 1)',
    decelerate: 'cubic-bezier(0.05, 0.7, 0.1, 1)',
    accelerate: 'cubic-bezier(0.3, 0, 0.8, 0.15)',
  },
} as const;

/** M3 window size classes, px: compact below sm. */
export const breakpoints = { sm: 600, md: 840, lg: 1200, xl: 1600 } as const;

export const zIndex = {
  base: 0,
  dropdown: 1000,
  sticky: 1100,
  overlay: 1300,
  modal: 1400,
  toast: 1500,
} as const;

/** shadcn/ui variable names, pointing at M3 roles (the alias tier). */
export const shadcnAliases = {
  background: 'surface',
  foreground: 'on-surface',
  card: 'surface-container-low',
  'card-foreground': 'on-surface',
  popover: 'surface-container',
  'popover-foreground': 'on-surface',
  primary: 'primary',
  'primary-foreground': 'on-primary',
  secondary: 'secondary-container',
  'secondary-foreground': 'on-secondary-container',
  muted: 'surface-container-high',
  'muted-foreground': 'on-surface-variant',
  accent: 'secondary-container',
  'accent-foreground': 'on-secondary-container',
  destructive: 'error',
  'destructive-foreground': 'on-error',
  border: 'outline-variant',
  input: 'outline',
  ring: 'primary',
} as const;
