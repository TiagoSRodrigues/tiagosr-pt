import type { components } from './schema.ts';

export type Schemas = components['schemas'];
export type UserProfile = Schemas['UserProfile'];
export type ProfileUpdate = Schemas['ProfileUpdate'];
export type PublicUser = Schemas['PublicUser'];
export type Directory = Schemas['Directory'];
export type GlobalSettings = Schemas['GlobalSettings'];
export type Role = 'admin' | 'user' | 'guest';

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
    local: {
      /** Local development only: a mock token for a seeded person. */
      login: (as: Role) =>
        request<{ accessToken: string }>('POST', '/local/login', { body: { as } }),
    },
  };
}

export type Client = ReturnType<typeof createClient>;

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
