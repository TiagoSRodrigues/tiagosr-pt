import { describe, expect, it, vi } from 'vitest';

import { ApiError, createClient } from '../src/client.ts';

function fakeFetch(status: number, body?: unknown, contentType = 'application/json') {
  return vi.fn(
    async () =>
      new Response(body === undefined ? null : JSON.stringify(body), {
        status,
        headers: { 'content-type': contentType },
      }),
  );
}

describe('createClient', () => {
  it('sends the token, JSON body and idempotency key', async () => {
    const fetch = fakeFetch(200, { userId: 'u1' });
    const client = createClient({
      baseUrl: 'https://api.example.test/',
      getToken: () => 't0k',
      fetch,
    });
    await client.request('POST', '/v1/x', { body: { a: 1 }, idempotencyKey: 'a'.repeat(16) });
    const [url, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('https://api.example.test/v1/x');
    expect(init.headers).toMatchObject({
      authorization: 'Bearer t0k',
      'content-type': 'application/json',
      'idempotency-key': 'a'.repeat(16),
    });
    expect(init.body).toBe('{"a":1}');
  });

  it('leaves out the token when signed out and skips undefined query values', async () => {
    const fetch = fakeFetch(200, { items: [] });
    const client = createClient({ baseUrl: '/api', getToken: () => null, fetch });
    await client.me.directory();
    const [url, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('/api/v1/me/users');
    expect(init.headers).not.toHaveProperty('authorization');
  });

  it('turns problem+json into ApiError and reports 401', async () => {
    const onUnauthorized = vi.fn();
    const fetch = fakeFetch(401, { title: 'Unauthorized', status: 401, detail: 'Sign in first.' });
    const client = createClient({ baseUrl: '', getToken: () => 'x', fetch, onUnauthorized });
    const error = await client.me.get().catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(401);
    expect((error as ApiError).message).toBe('Sign in first.');
    expect(onUnauthorized).toHaveBeenCalledOnce();
  });

  it('explains a throttled request that has no JSON body', async () => {
    const fetch = vi.fn(async () => new Response('Too Many Requests', { status: 429 }));
    const client = createClient({ baseUrl: '', getToken: () => 'x', fetch });
    await expect(client.me.get()).rejects.toMatchObject({ status: 429 });
  });

  it('reports network failures as status 0', async () => {
    const fetch = vi.fn(async () => {
      throw new TypeError('Failed to fetch');
    });
    const client = createClient({ baseUrl: '', getToken: () => 'x', fetch });
    await expect(client.me.get()).rejects.toMatchObject({ status: 0 });
  });

  it('returns nothing for 204', async () => {
    const fetch = vi.fn(async () => new Response(null, { status: 204 }));
    const client = createClient({ baseUrl: '', getToken: () => 'x', fetch });
    await expect(client.request('DELETE', '/v1/x')).resolves.toBeUndefined();
  });
});

describe('lists', () => {
  it('builds list app routes with encoded ids', async () => {
    const fetch = fakeFetch(200, {});
    const client = createClient({ baseUrl: '', getToken: () => 'x', fetch });
    await client.movies.share('l/1', 'u 2', 'editor');
    await client.movies.addEntry('l1', { title: 'Dune' }, 'a'.repeat(16));
    const calls = fetch.mock.calls as unknown as [string, RequestInit][];
    expect(calls[0]?.[0]).toBe('/v1/movies/lists/l%2F1/members/u%202');
    expect(calls[1]?.[1].headers).toMatchObject({ 'idempotency-key': 'a'.repeat(16) });
    expect(calls[1]?.[1].body).toBe('{"data":{"title":"Dune"}}');
  });

  it('searches restaurants with a language', async () => {
    const fetch = fakeFetch(200, { items: [] });
    const client = createClient({ baseUrl: '', getToken: () => 'x', fetch });
    await client.restaurants.search('sushi lisboa', 'pt');
    const calls = fetch.mock.calls as unknown as [string, RequestInit][];
    expect(calls[0]?.[0]).toBe('/v1/restaurants/search?q=sushi+lisboa&lang=pt');
  });
});
