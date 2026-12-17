import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { describe, expect, it } from 'vitest';

import { buildCss, buildJson, buildTokens } from '../src/build.ts';
import { storedTheme, themeCookie } from '../src/theme.ts';

const root = join(import.meta.dirname, '..');

describe('generated files', () => {
  it('are up to date with source.ts (run `pnpm tokens`)', () => {
    const tokens = buildTokens();
    expect(readFileSync(join(root, 'generated/tokens.json'), 'utf8')).toBe(buildJson(tokens));
    expect(readFileSync(join(root, 'generated/tokens.css'), 'utf8')).toBe(buildCss(tokens));
  });

  it('only components-facing tiers reach Tailwind', () => {
    const css = buildCss(buildTokens());
    const theme = css.slice(css.indexOf('@theme inline'));
    expect(theme).not.toContain('--md-ref-palette');
  });
});

describe('theme cookie', () => {
  it('is shared across tiagosr.pt subdomains', () => {
    expect(themeCookie('dark', 'app.tiagosr.pt', true)).toBe(
      'theme=dark; Max-Age=31536000; Path=/; SameSite=Lax; Secure; Domain=.tiagosr.pt',
    );
  });

  it('is host-only on localhost and cleared for system', () => {
    expect(themeCookie('system', 'localhost', false)).toBe(
      'theme=; Max-Age=0; Path=/; SameSite=Lax',
    );
  });

  it('is read back', () => {
    expect(storedTheme('a=1; theme=light')).toBe('light');
    expect(storedTheme('theme=blue')).toBe('system');
  });
});
