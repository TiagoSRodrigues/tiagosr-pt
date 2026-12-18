import { describe, expect, it } from 'vitest';

import { sessionFromToken } from '../src/auth/token.ts';
import { navFor } from '../src/components/Shell.tsx';
import { parseConfig } from '../src/config.ts';

function token(claims: object): string {
  const encode = (value: object) => btoa(JSON.stringify(value)).replace(/=+$/, '');
  return `${encode({ alg: 'RS256' })}.${encode(claims)}.signature`;
}

const future = Math.floor(Date.now() / 1000) + 600;

describe('sessionFromToken', () => {
  it('takes the strongest group as the role', () => {
    const session = sessionFromToken(
      token({ sub: 'u1', exp: future, 'cognito:groups': ['guest', 'admin'] }),
    );
    expect(session).toMatchObject({ userId: 'u1', role: 'admin', expiresAt: future * 1000 });
  });

  it('refuses expired tokens, tokens without a role and garbage', () => {
    expect(sessionFromToken(token({ sub: 'u1', exp: 1, 'cognito:groups': ['user'] }))).toBeNull();
    expect(
      sessionFromToken(token({ sub: 'u1', exp: future, 'cognito:groups': ['other'] })),
    ).toBeNull();
    expect(sessionFromToken('not-a-token')).toBeNull();
    expect(sessionFromToken('a.%%%.c')).toBeNull();
  });
});

describe('navFor', () => {
  it('shows Admin to the admin only', () => {
    expect(navFor('admin').map((i) => i.label)).toContain('Admin');
    expect(navFor('user').map((i) => i.label)).not.toContain('Admin');
    expect(navFor('guest').map((i) => i.label)).not.toContain('Admin');
  });
});

describe('parseConfig', () => {
  it('accepts local and complete Cognito settings', () => {
    expect(parseConfig({ apiUrl: '/api', auth: { mode: 'local' } }).auth.mode).toBe('local');
    const cognito = {
      mode: 'cognito',
      authority: 'https://cognito-idp.eu-south-2.amazonaws.com/eu-south-2_x',
      clientId: 'abc',
      signInDomain: 'auth.tiagosr.pt',
    };
    expect(parseConfig({ apiUrl: 'https://api.tiagosr.pt', auth: cognito }).auth).toEqual(cognito);
  });

  it('rejects incomplete settings', () => {
    expect(() => parseConfig({ auth: { mode: 'local' } })).toThrow();
    expect(() =>
      parseConfig({ apiUrl: '/api', auth: { mode: 'cognito', clientId: 'x' } }),
    ).toThrow();
    expect(() => parseConfig({ apiUrl: '/api', auth: { mode: 'magic' } })).toThrow();
  });
});
