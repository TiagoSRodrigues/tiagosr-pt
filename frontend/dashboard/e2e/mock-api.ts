import { expect, type Page, type Route } from '@playwright/test';

export type Role = 'admin' | 'user' | 'guest';

const IDS: Record<Role, string> = {
  admin: '00000000-0000-4000-8000-000000000001',
  user: '00000000-0000-4000-8000-000000000002',
  guest: '00000000-0000-4000-8000-000000000003',
};
const NAMES: Record<Role, string> = { admin: 'Tiago', user: 'Ana', guest: 'Guest' };

function b64url(value: object): string {
  return Buffer.from(JSON.stringify(value)).toString('base64url');
}

/** An unsigned token with the claims the interface reads; the mock API does not check it. */
export function fakeToken(role: Role): string {
  const claims = { sub: IDS[role], 'cognito:groups': [role], exp: EXPIRES };
  return `${b64url({ alg: 'none' })}.${b64url(claims)}.sig`;
}
// Fixed per run, so the same role always gets the same token.
const EXPIRES = Math.floor(Date.now() / 1000) + 3600;

function profile(role: Role) {
  return {
    userId: IDS[role],
    email: `${role}@example.com`,
    displayName: NAMES[role],
    role,
    status: 'active',
    locale: 'en',
    theme: 'system',
    providers: ['Cognito'],
    createdAt: '2026-12-17T00:00:00+00:00',
  };
}

function json(route: Route, body: unknown, status = 200) {
  return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });
}

/** The dashboard against an in-memory API on the same origin, under /api. */
export async function mockApi(page: Page) {
  const calls: { method: string; path: string; body: unknown }[] = [];
  let settings = {
    defaultRole: 'guest',
    signupsOpen: true,
    tmdbDailyCap: 1000,
    placesDailyCap: 100,
  };
  const people = (['admin', 'user', 'guest'] as Role[]).map(profile);

  await page.route('**/config.json', (route) =>
    json(route, { apiUrl: '/api', auth: { mode: 'local' } }),
  );
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.replace(/^\/api/, '');
    const body = request.postData() ? JSON.parse(request.postData() as string) : undefined;
    calls.push({ method: request.method(), path, body });
    const token = request.headers().authorization?.split(' ')[1] ?? '';
    const role = (['admin', 'user', 'guest'] as Role[]).find((r) => token === fakeToken(r));

    if (path === '/local/login')
      return json(route, { accessToken: fakeToken(body.as), tokenType: 'Bearer' });
    if (!role)
      return json(route, { title: 'Unauthorized', status: 401, detail: 'Sign in first.' }, 401);
    if (path === '/v1/me' && request.method() === 'GET') return json(route, profile(role));
    if (path === '/v1/me' && request.method() === 'PATCH')
      return json(route, { ...profile(role), ...body });
    if (path.startsWith('/v1/admin') && role !== 'admin') {
      return json(route, { title: 'Forbidden', status: 403, detail: 'No.' }, 403);
    }
    if (path === '/v1/admin/settings') {
      if (request.method() === 'PUT') settings = body;
      return json(route, settings);
    }
    if (path === '/v1/admin/users') return json(route, { items: people, nextCursor: null });
    const roleChange = /^\/v1\/admin\/users\/([^/]+)\/role$/.exec(path);
    if (roleChange) {
      const person = people.find((p) => p.userId === roleChange[1]);
      if (person) person.role = body.role;
      return json(route, person);
    }
    return json(route, { title: 'Not Found', status: 404, detail: 'Not found.' }, 404);
  });
  return calls;
}

export async function signInAs(page: Page, role: Role) {
  await page.goto('/');
  await page.getByRole('button', { name: new RegExp(`Sign in as ${role}`, 'i') }).click();
  await expect(page.getByRole('heading', { level: 1, name: /^Hello/ })).toBeVisible();
}
