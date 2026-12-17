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
  const movies = new ListsMock(
    people,
    {
      name: "Tiago's picks",
      data: { title: 'Arrival', mediaType: 'movie', year: 2016, status: 'watched', rating: 4.5 },
    },
    () => ({
      status: 503,
      body: {
        title: 'Service Unavailable',
        status: 503,
        detail: 'Movie search is not set up yet. Add the entry by hand.',
      },
    }),
  );
  const restaurants = new ListsMock(
    people,
    {
      name: "Tiago's tables",
      data: { name: 'Cervejaria do Bairro', city: 'Lisboa', cuisine: 'Seafood', status: 'visited' },
    },
    () => ({
      status: 200,
      body: {
        items: [
          {
            placeId: 'ChIJ-flores',
            name: 'Taberna das Flores',
            address: 'Rua das Flores 103, 1200-194 Lisboa, Portugal',
            latitude: 38.71,
            longitude: -9.14,
            mapsUrl: 'https://maps.google.com/?cid=1',
            cuisine: 'Portuguese restaurant',
          },
        ],
      },
    }),
  );

  const notes = new ListsMock(
    people,
    {
      name: "Tiago's notebook",
      data: { title: 'Reading list', body: '- [x] Clean Architecture', tags: ['books'] },
    },
    () => ({ status: 404, body: { title: 'Not Found', status: 404, detail: 'Not found.' } }),
  );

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
    if (path === '/v1/me/users') {
      const others = people.filter((p) => p.role !== 'guest' && p.userId !== IDS[role]);
      return json(route, {
        items: others.map(({ userId, displayName }) => ({ userId, displayName })),
      });
    }
    if (path.startsWith('/v1/movies'))
      return movies.handle(route, request.method(), path.slice(10), body, role);
    if (path.startsWith('/v1/notes'))
      return notes.handle(route, request.method(), path.slice(9), body, role);
    if (path.startsWith('/v1/restaurants'))
      return restaurants.handle(route, request.method(), path.slice(15), body, role);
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

type Person = ReturnType<typeof profile>;
interface MockList {
  listId: string;
  name: string;
  description: string;
  ownerId: string;
  demo: boolean;
  version: number;
  members: Map<string, 'owner' | 'editor' | 'viewer'>;
  entries: { entryId: string; data: unknown; version: number; createdBy: string }[];
}

/** Just enough of the lists core for the screens: lists, entries, members, suggestions. */
class ListsMock {
  private lists: MockList[] = [];
  private suggestions: {
    suggestionId: string;
    fromId: string;
    fromName: string;
    toId: string;
    toName: string;
    data: unknown;
    note: string;
    status: string;
  }[] = [];
  private n = 0;

  constructor(
    private people: Person[],
    demo: { name: string; data: unknown },
    private search: () => { status: number; body: unknown },
  ) {
    this.lists.push({
      listId: this.id(),
      name: demo.name,
      description: 'A demo',
      ownerId: IDS.admin,
      demo: true,
      version: 1,
      members: new Map([[IDS.admin, 'owner']]),
      entries: [
        {
          entryId: this.id(),
          data: demo.data,
          version: 1,
          createdBy: IDS.admin,
        },
      ],
    });
  }

  private id() {
    this.n += 1;
    return this.n.toString(16).padStart(26, '0');
  }

  private meta(list: MockList, userId: string, role: Role) {
    const myRole =
      list.members.get(userId) ??
      (role === 'admin' || (role === 'guest' && list.demo) ? 'viewer' : undefined);
    return {
      listId: list.listId,
      name: list.name,
      description: list.description,
      ownerId: list.ownerId,
      demo: list.demo,
      version: list.version,
      memberCount: list.members.size,
      entryCount: list.entries.length,
      createdAt: '2026-12-17T00:00:00+00:00',
      updatedAt: '2026-12-17T00:00:00+00:00',
      myRole,
    };
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- request bodies of a test double
  handle(route: Route, method: string, path: string, body: any, role: Role) {
    const me = IDS[role];
    const name = (id: string) => this.people.find((p) => p.userId === id)?.displayName ?? '?';
    const writer = role !== 'guest';
    const deny = () =>
      json(
        route,
        {
          title: 'Forbidden',
          status: 403,
          detail: 'Guests can look around but not change anything.',
        },
        403,
      );
    const missing = () =>
      json(route, { title: 'Not Found', status: 404, detail: 'No such list.' }, 404);
    if (path.startsWith('/search')) {
      if (!writer) return deny();
      const result = this.search();
      return json(route, result.body, result.status);
    }
    if (path === '/lists' && method === 'GET') {
      const mine = this.lists.filter((l) => (role === 'guest' ? l.demo : l.members.has(me)));
      return json(route, { items: mine.map((l) => this.meta(l, me, role)) });
    }
    if (path === '/lists' && method === 'POST') {
      if (!writer) return deny();
      const list: MockList = {
        listId: this.id(),
        name: body.name,
        description: '',
        ownerId: me,
        demo: false,
        version: 1,
        members: new Map([[me, 'owner']]),
        entries: [],
      };
      this.lists.unshift(list);
      return json(route, this.meta(list, me, role), 201);
    }
    if (path === '/suggestions' && method === 'GET')
      return json(route, { items: this.suggestions.filter((s) => s.toId === me) });
    if (path === '/suggestions/sent')
      return json(route, { items: this.suggestions.filter((s) => s.fromId === me) });
    if (path === '/suggestions' && method === 'POST') {
      const s = {
        suggestionId: this.id(),
        fromId: me,
        fromName: name(me),
        toId: body.toId,
        toName: name(body.toId),
        data: body.data,
        note: body.note ?? '',
        status: 'pending',
      };
      this.suggestions.unshift(s);
      return json(route, s, 201);
    }
    const answer = /^\/suggestions\/([^/]+)\/(accept|decline)$/.exec(path);
    if (answer) {
      const s = this.suggestions.find((x) => x.suggestionId === answer[1] && x.toId === me);
      if (!s) return missing();
      if (answer[2] === 'accept') {
        const target = this.lists.find((l) => l.listId === body.listId);
        target?.entries.unshift({ entryId: this.id(), data: s.data, version: 1, createdBy: me });
      }
      s.status = answer[2] === 'accept' ? 'accepted' : 'declined';
      return json(route, s);
    }
    const m = /^\/lists\/([^/]+)(?:\/(members|entries)(?:\/([^/]+))?)?$/.exec(path);
    const list = m && this.lists.find((l) => l.listId === m[1]);
    if (!m || !list) return missing();
    const meta = this.meta(list, me, role);
    if (!meta.myRole) return missing();
    const [, , part, child] = m;
    if (!part && method === 'GET') return json(route, meta);
    if (method !== 'GET' && !writer) return deny();
    if (!part && method === 'DELETE') {
      this.lists = this.lists.filter((l) => l !== list);
      return route.fulfill({ status: 204 });
    }
    if (part === 'entries' && method === 'GET') {
      return json(route, {
        items: list.entries.map((e) => ({
          ...e,
          createdAt: '2026-12-17T00:00:00+00:00',
          updatedAt: '2026-12-17T00:00:00+00:00',
        })),
      });
    }
    if (part === 'entries' && method === 'POST') {
      const entry = { entryId: this.id(), data: body.data, version: 1, createdBy: me };
      list.entries.unshift(entry);
      return json(route, { ...entry, createdAt: '', updatedAt: '' }, 201);
    }
    if (part === 'entries' && method === 'DELETE') {
      list.entries = list.entries.filter((e) => e.entryId !== child);
      return route.fulfill({ status: 204 });
    }
    if (part === 'members' && method === 'GET') {
      return json(
        route,
        [...list.members].map(([userId, r]) => ({
          userId,
          displayName: name(userId),
          role: r,
          addedAt: '',
        })),
      );
    }
    if (part === 'members' && method === 'PUT' && child) {
      list.members.set(child, body.role);
      return json(route, { userId: child, displayName: name(child), role: body.role, addedAt: '' });
    }
    if (part === 'members' && method === 'DELETE' && child) {
      list.members.delete(child);
      return route.fulfill({ status: 204 });
    }
    return missing();
  }
}
