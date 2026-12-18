import type { components } from './schema.ts';

export type Schemas = components['schemas'];
export type UserProfile = Schemas['UserProfile'];
export type ProfileUpdate = Schemas['ProfileUpdate'];
export type PublicUser = Schemas['PublicUser'];
export type Directory = Schemas['Directory'];
export type GlobalSettings = Schemas['GlobalSettings'];
export type Role = 'admin' | 'user' | 'guest';
export type ListMeta = Schemas['ListMeta'];
export type ListRole = Schemas['ListRole'];
export type Member = Schemas['Member'];
export type Suggestion = Schemas['Suggestion'];
export type Page<T> = { items: T[]; nextCursor?: string | null };
/** An entry whose data is the app's own model (a movie, a restaurant, a note). */
export type Entry<D> = Omit<Schemas['Entry'], 'data'> & { data: D };
/** A movie or series. Only the title is required when writing; the server fills defaults. */
export type Title = Pick<Schemas['Title'], 'title'> & Partial<Omit<Schemas['Title'], 'title'>>;
export type TitleSearchResult = Schemas['TitleSearchResult'];
export type Restaurant = Pick<Schemas['Restaurant'], 'name'> &
  Partial<Omit<Schemas['Restaurant'], 'name'>>;
export type PlaceSearchResult = Schemas['PlaceSearchResult'];
export type Note = Pick<Schemas['Note'], 'title'> & Partial<Omit<Schemas['Note'], 'title'>>;

/** An RFC 9457 problem, as every API error is shaped. */
export interface Problem {
  type?: string;
  title: string;
  status: number;
  detail: string;
  instance?: string;
  errors?: { loc: (string | number)[]; msg: string; type: string }[];
}

export class ApiError extends Error {
  readonly status: number;
  readonly problem: Problem;

  constructor(problem: Problem) {
    super(problem.detail);
    this.name = 'ApiError';
    this.status = problem.status;
    this.problem = problem;
  }
}

export interface ClientOptions {
  baseUrl: string;
  /** The current access token, or null when signed out. */
  getToken: () => Promise<string | null> | string | null;
  /** Called on 401, for example to send the person to sign in again. */
  onUnauthorized?: () => void;
  fetch?: typeof fetch;
}

interface RequestOptions {
  query?: Record<string, string | number | undefined>;
  body?: unknown;
  /** Sent as Idempotency-Key: a retried create then returns the first result. */
  idempotencyKey?: string;
  signal?: AbortSignal;
}

export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}

export function createClient(options: ClientOptions) {
  const doFetch = options.fetch ?? globalThis.fetch.bind(globalThis);
  const base = options.baseUrl.replace(/\/$/, '');

  async function request<T>(method: string, path: string, init: RequestOptions = {}): Promise<T> {
    const url = new URL(base + path, 'http://placeholder.invalid');
    for (const [key, value] of Object.entries(init.query ?? {})) {
      if (value !== undefined) url.searchParams.set(key, String(value));
    }
    const headers: Record<string, string> = { accept: 'application/json' };
    const token = await options.getToken();
    if (token) headers.authorization = `Bearer ${token}`;
    if (init.body !== undefined) headers['content-type'] = 'application/json';
    if (init.idempotencyKey) headers['idempotency-key'] = init.idempotencyKey;
    const target = base.startsWith('http') ? url.toString() : `${url.pathname}${url.search}`;

    let response: Response;
    try {
      response = await doFetch(target, {
        method,
        headers,
        body: init.body === undefined ? null : JSON.stringify(init.body),
        signal: init.signal ?? null,
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') throw error;
      throw new ApiError({
        title: 'Network error',
        status: 0,
        detail: 'Could not reach the server. Check your connection and try again.',
      });
    }
    if (response.status === 401) options.onUnauthorized?.();
    if (!response.ok) throw new ApiError(await problemOf(response));
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  }

  return {
    request,
    me: {
      get: () => request<UserProfile>('GET', '/v1/me'),
      update: (changes: ProfileUpdate) =>
        request<UserProfile>('PATCH', '/v1/me', { body: changes }),
      directory: (cursor?: string) =>
        request<Directory>('GET', '/v1/me/users', { query: { cursor } }),
    },
    admin: {
      settings: () => request<GlobalSettings>('GET', '/v1/admin/settings'),
      saveSettings: (settings: GlobalSettings) =>
        request<GlobalSettings>('PUT', '/v1/admin/settings', { body: settings }),
      users: (cursor?: string) =>
        request<Schemas['UserPage']>('GET', '/v1/admin/users', { query: { cursor } }),
      setRole: (userId: string, role: 'user' | 'guest') =>
        request<UserProfile>('PUT', `/v1/admin/users/${encodeURIComponent(userId)}/role`, {
          body: { role },
        }),
    },
    /** The routes every list app shares (see backend/portal/core/lists_api.py). */
    lists: <D>(prefix: string) => listsApi<D>(request, prefix),
    movies: {
      ...listsApi<Title>(request, '/v1/movies'),
      search: (q: string, type?: 'movie' | 'tv') =>
        request<{ items: TitleSearchResult[] }>('GET', '/v1/movies/search', {
          query: { q, type },
        }),
    },
    restaurants: {
      ...listsApi<Restaurant>(request, '/v1/restaurants'),
      search: (q: string, lang?: 'en' | 'pt') =>
        request<{ items: PlaceSearchResult[] }>('GET', '/v1/restaurants/search', {
          query: { q, lang },
        }),
    },
    notes: listsApi<Note>(request, '/v1/notes'),
    local: {
      /** Local development only: a mock token for a seeded person. */
      login: (as: Role) =>
        request<{ accessToken: string }>('POST', '/local/login', { body: { as } }),
    },
  };
}

export type Client = ReturnType<typeof createClient>;

type Request = <T>(method: string, path: string, init?: RequestOptions) => Promise<T>;

function listsApi<D>(request: Request, p: string) {
  const id = encodeURIComponent;
  return {
    mine: (cursor?: string) => request<Page<ListMeta>>('GET', `${p}/lists`, { query: { cursor } }),
    create: (body: { name: string; description?: string }, idempotencyKey?: string) =>
      request<ListMeta>('POST', `${p}/lists`, {
        body,
        ...(idempotencyKey ? { idempotencyKey } : {}),
      }),
    get: (listId: string) => request<ListMeta>('GET', `${p}/lists/${id(listId)}`),
    update: (
      listId: string,
      body: { version: number; name?: string; description?: string; demo?: boolean },
    ) => request<ListMeta>('PATCH', `${p}/lists/${id(listId)}`, { body }),
    remove: (listId: string) => request<void>('DELETE', `${p}/lists/${id(listId)}`),
    members: (listId: string) => request<Member[]>('GET', `${p}/lists/${id(listId)}/members`),
    share: (listId: string, userId: string, role: 'editor' | 'viewer') =>
      request<Member>('PUT', `${p}/lists/${id(listId)}/members/${id(userId)}`, { body: { role } }),
    unshare: (listId: string, userId: string) =>
      request<void>('DELETE', `${p}/lists/${id(listId)}/members/${id(userId)}`),
    entries: (listId: string, cursor?: string) =>
      request<Page<Entry<D>>>('GET', `${p}/lists/${id(listId)}/entries`, { query: { cursor } }),
    addEntry: (listId: string, data: D, idempotencyKey?: string) =>
      request<Entry<D>>('POST', `${p}/lists/${id(listId)}/entries`, {
        body: { data },
        ...(idempotencyKey ? { idempotencyKey } : {}),
      }),
    updateEntry: (listId: string, entryId: string, version: number, data: D) =>
      request<Entry<D>>('PUT', `${p}/lists/${id(listId)}/entries/${id(entryId)}`, {
        body: { version, data },
      }),
    removeEntry: (listId: string, entryId: string) =>
      request<void>('DELETE', `${p}/lists/${id(listId)}/entries/${id(entryId)}`),
    inbox: (cursor?: string) =>
      request<Page<Suggestion>>('GET', `${p}/suggestions`, { query: { cursor } }),
    sent: (cursor?: string) =>
      request<Page<Suggestion>>('GET', `${p}/suggestions/sent`, { query: { cursor } }),
    suggest: (body: { toId: string; data: D; note?: string }, idempotencyKey?: string) =>
      request<Suggestion>('POST', `${p}/suggestions`, {
        body,
        ...(idempotencyKey ? { idempotencyKey } : {}),
      }),
    accept: (suggestionId: string, listId: string) =>
      request<Suggestion>('POST', `${p}/suggestions/${id(suggestionId)}/accept`, {
        body: { listId },
      }),
    decline: (suggestionId: string) =>
      request<Suggestion>('POST', `${p}/suggestions/${id(suggestionId)}/decline`),
  };
}

export type ListsApi<D> = ReturnType<typeof listsApi<D>>;

async function problemOf(response: Response): Promise<Problem> {
  const fallback: Problem = {
    title: response.statusText || 'Error',
    status: response.status,
    detail:
      response.status === 429
        ? 'Too many requests. Wait a moment and try again.'
        : 'Something went wrong. Try again.',
  };
  try {
    const body = (await response.json()) as Partial<Problem>;
    if (typeof body.detail === 'string') return { ...fallback, ...body, status: response.status };
  } catch {
    // Not JSON: API Gateway's own 429 or 503, for example.
  }
  return fallback;
}
