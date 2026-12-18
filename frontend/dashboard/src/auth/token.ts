import type { Role } from '@tiagosr/api-client';

export interface Session {
  token: string;
  userId: string;
  role: Role;
  expiresAt: number;
}

const ORDER: Role[] = ['admin', 'user', 'guest'];

/** Read (not verify: the API does that) the claims the interface needs from a JWT. */
export function sessionFromToken(token: string): Session | null {
  const part = token.split('.')[1];
  if (!part) return null;
  try {
    const json = atob(part.replace(/-/g, '+').replace(/_/g, '/'));
    const claims = JSON.parse(json) as {
      sub?: string;
      exp?: number;
      'cognito:groups'?: string[];
    };
    const groups = claims['cognito:groups'] ?? [];
    const role = ORDER.find((r) => groups.includes(r));
    if (!claims.sub || !claims.exp || !role) return null;
    if (claims.exp * 1000 <= Date.now()) return null;
    return { token, userId: claims.sub, role, expiresAt: claims.exp * 1000 };
  } catch {
    return null;
  }
}
