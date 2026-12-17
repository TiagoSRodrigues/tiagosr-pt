import { describe, expect, it } from 'vitest';

import { cityOf } from '../src/apps/restaurants/restaurants.tsx';

describe('cityOf', () => {
  it('takes the city from a Google address, without the post code', () => {
    expect(cityOf('Rua das Flores 103, 1200-194 Lisboa, Portugal')).toBe('Lisboa');
    expect(cityOf('Carrer de Mallorca 1, 08008 Barcelona, Spain')).toBe('Barcelona');
  });
  it('gives nothing for a short or missing address', () => {
    expect(cityOf('Portugal')).toBe('');
    expect(cityOf(undefined)).toBe('');
  });
});
