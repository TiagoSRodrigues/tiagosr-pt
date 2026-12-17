import { describe, expect, it } from 'vitest';

import { buildTokens, type Theme } from '../src/build.ts';
import { contrastPairs } from '../src/source.ts';

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as [number, number, number];
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

const tokens = buildTokens();

describe.each(['light', 'dark'] as Theme[])('%s theme', (theme) => {
  const color = tokens.color[theme];

  it.each(contrastPairs.map(([fg, bg, min]) => ({ fg, bg, min })))(
    '$fg on $bg reaches $min:1',
    ({ fg, bg, min }) => {
      expect(color[fg], `unknown role ${fg}`).toBeDefined();
      expect(color[bg], `unknown role ${bg}`).toBeDefined();
      expect(contrast(color[fg]!, color[bg]!)).toBeGreaterThanOrEqual(min);
    },
  );

  it('every status chip is readable', () => {
    for (const { container, onContainer } of Object.values(tokens.status)) {
      expect(contrast(color[onContainer]!, color[container]!)).toBeGreaterThanOrEqual(4.5);
    }
  });

  it('chart series stand out from the surface (3:1, non-text)', () => {
    for (const hex of tokens.chart[theme]) {
      expect(contrast(hex, color.surface!)).toBeGreaterThanOrEqual(3);
    }
  });
});

describe('design intent', () => {
  it('blue leads: primary is a blue hue', () => {
    const hex = tokens.color.light.primary!;
    const [r, , b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as [
      number,
      number,
      number,
    ];
    expect(b).toBeGreaterThan(r);
  });

  it('surfaces are warm, not cool blue-grey', () => {
    const hex = tokens.color.light.surface!;
    const [r, , b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as [
      number,
      number,
      number,
    ];
    expect(r).toBeGreaterThanOrEqual(b);
  });
});
