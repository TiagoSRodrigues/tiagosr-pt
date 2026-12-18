import { useQuery } from '@tanstack/react-query';
import { ApiError, type Title, type TitleSearchResult } from '@tiagosr/api-client';
import { Film, Search, Star, Tv } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import {
  Alert,
  Button,
  Chip,
  SelectField,
  Spinner,
  TextArea,
  TextField,
} from '../../components/ui.tsx';
import { useApi } from '../../lib/api.tsx';
import type { ListApp } from '../lists/types.ts';

const POSTER = 'https://image.tmdb.org/t/p/w92';

const STATUS = {
  'to-watch': { label: 'To watch', className: 'bg-status-to-watch text-on-status-to-watch' },
  watched: { label: 'Watched', className: 'bg-status-watched text-on-status-watched' },
} as const;

function Poster({ path }: { path?: string | null | undefined }) {
  return path ? (
    <img
      src={`${POSTER}${path}`}
      alt=""
      width={46}
      height={69}
      loading="lazy"
      className="h-[69px] w-[46px] shrink-0 rounded-sm object-cover"
    />
  ) : (
    <div
      aria-hidden
      className="grid h-[69px] w-[46px] shrink-0 place-items-center rounded-sm bg-surface-container-highest"
    >
      <Film className="size-5 text-on-surface-variant" />
    </div>
  );
}

export function TitleSummary({ data }: { data: Title }) {
  const status = STATUS[data.status ?? 'to-watch'];
  const Kind = data.mediaType === 'tv' ? Tv : Film;
  return (
    <div className="flex gap-4">
      <Poster path={data.posterPath} />
      <div className="flex min-w-0 flex-col gap-1">
        <p className="text-title-md">
          {data.title}
          {data.year ? <span className="text-on-surface-variant"> ({data.year})</span> : null}
        </p>
        <p className="flex flex-wrap items-center gap-2 text-body-sm text-on-surface-variant">
          <Kind aria-hidden className="size-4" />
          {data.mediaType === 'tv' ? 'Series' : 'Movie'}
          <Chip className={status.className}>{status.label}</Chip>
          {data.rating != null && (
            <span className="inline-flex items-center gap-1">
              <Star aria-hidden className="size-4 fill-current text-accent-vivid" />
              <span>{data.rating} of 5</span>
            </span>
          )}
          {data.watchedOn && <span>on {data.watchedOn}</span>}
        </p>
        {data.notes && <p className="text-body-md">{data.notes}</p>}
      </div>
    </div>
  );
}

function TmdbSearch({ onPick }: { onPick: (result: TitleSearchResult) => void }) {
  const api = useApi();
  const [input, setInput] = useState('');
  const [query, setQuery] = useState('');
  const results = useQuery({
    queryKey: ['movies', 'search', query],
    queryFn: () => api.movies.search(query),
    enabled: query.length >= 2,
    staleTime: 10 * 60_000,
    retry: false,
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    setQuery(input.trim());
  }

  return (
    <div className="flex flex-col gap-3">
      <form role="search" onSubmit={submit} className="flex items-end gap-2">
        <div className="grow">
          <TextField
            label="Search TMDB"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            minLength={2}
            maxLength={100}
          />
        </div>
        <Button
          type="submit"
          variant="tonal"
          icon={<Search aria-hidden className="size-5" />}
          disabled={input.trim().length < 2}
        >
          Search
        </Button>
      </form>
      {results.isFetching && <Spinner label="Searching" />}
      {results.isError && (
        <Alert
          tone={
            results.error instanceof ApiError && results.error.status === 503 ? 'info' : 'error'
          }
        >
          {results.error.message}
        </Alert>
      )}
      {results.data &&
        (results.data.items.length === 0 ? (
          <p className="text-body-md text-on-surface-variant">
            Nothing found. Fill in the details below instead.
          </p>
        ) : (
          <ul className="flex max-h-80 flex-col gap-1 overflow-y-auto" aria-label="Search results">
            {results.data.items.map((r) => (
              <li key={`${r.mediaType}-${r.tmdbId}`}>
                <button
                  type="button"
                  onClick={() => onPick(r)}
                  className="flex w-full items-center gap-3 rounded-md p-2 text-left hover:bg-on-surface/8"
                >
                  <Poster path={r.posterPath} />
                  <span>
                    <span className="block text-title-sm">{r.title}</span>
                    <span className="text-body-sm text-on-surface-variant">
                      {r.mediaType === 'tv' ? 'Series' : 'Movie'}
                      {r.year ? `, ${r.year}` : ''}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        ))}
      <p className="text-body-sm text-on-surface-variant">
        Titles and posters from TMDB. This product uses the TMDB API but is not endorsed or
        certified by TMDB.
      </p>
    </div>
  );
}

export function TitleEditor({
  initial,
  submitLabel,
  busy,
  error,
  onSubmit,
  onCancel,
}: Parameters<ListApp<Title>['Editor']>[0]) {
  const [draft, setDraft] = useState<Title>(
    initial ?? { title: '', mediaType: 'movie', status: 'to-watch' },
  );
  const watched = draft.status === 'watched';
  const set = (changes: Partial<Title>) => setDraft((d) => ({ ...d, ...changes }));

  function submit(event: FormEvent) {
    event.preventDefault();
    const data: Title = { ...draft, title: draft.title.trim() };
    if (!watched) {
      data.rating = null;
      data.watchedOn = null;
    }
    onSubmit(data);
  }

  return (
    <div className="flex flex-col gap-6">
      {!initial && (
        <TmdbSearch
          onPick={(r) =>
            set({
              title: r.title,
              mediaType: r.mediaType,
              year: r.year ?? null,
              tmdbId: r.tmdbId,
              posterPath: r.posterPath ?? null,
              overview: r.overview ?? '',
            })
          }
        />
      )}
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <TextField
            label="Title"
            value={draft.title}
            onChange={(e) => set({ title: e.target.value })}
            required
            maxLength={200}
          />
        </div>
        <SelectField
          label="Type"
          value={draft.mediaType ?? 'movie'}
          onChange={(e) => set({ mediaType: e.target.value as 'movie' | 'tv' })}
          options={[
            { value: 'movie', label: 'Movie' },
            { value: 'tv', label: 'Series' },
          ]}
        />
        <TextField
          label="Year"
          type="number"
          inputMode="numeric"
          min={1870}
          max={2100}
          value={draft.year ?? ''}
          onChange={(e) => set({ year: e.target.value ? Number(e.target.value) : null })}
        />
        <SelectField
          label="Status"
          value={draft.status ?? 'to-watch'}
          onChange={(e) => set({ status: e.target.value as 'to-watch' | 'watched' })}
          options={[
            { value: 'to-watch', label: 'To watch' },
            { value: 'watched', label: 'Watched' },
          ]}
        />
        {watched && (
          <>
            <SelectField
              label="Rating"
              value={draft.rating == null ? '' : String(draft.rating)}
              onChange={(e) => set({ rating: e.target.value ? Number(e.target.value) : null })}
              options={[
                { value: '', label: 'No rating' },
                ...[5, 4.5, 4, 3.5, 3, 2.5, 2, 1.5, 1, 0.5].map((n) => ({
                  value: String(n),
                  label: `${n} of 5`,
                })),
              ]}
            />
            <TextField
              label="Watched on"
              type="date"
              value={draft.watchedOn ?? ''}
              onChange={(e) => set({ watchedOn: e.target.value || null })}
            />
          </>
        )}
        <div className="sm:col-span-2">
          <TextArea
            label="Notes"
            value={draft.notes ?? ''}
            onChange={(e) => set({ notes: e.target.value })}
            maxLength={2000}
          />
        </div>
        {error && (
          <div className="sm:col-span-2">
            <Alert tone="error">{error}</Alert>
          </div>
        )}
        <div className="flex gap-2 sm:col-span-2">
          <Button type="submit" busy={busy} disabled={!draft.title.trim()}>
            {submitLabel}
          </Button>
          {onCancel && (
            <Button variant="text" onClick={onCancel}>
              Cancel
            </Button>
          )}
        </div>
      </form>
    </div>
  );
}

export const moviesApp: ListApp<Title> = {
  key: 'movies',
  title: 'Movies and series',
  lead: 'What you want to watch, what you thought of it, and lists you share with friends.',
  noun: 'title',
  api: (client) => client.movies,
  Summary: TitleSummary,
  Editor: TitleEditor,
};
