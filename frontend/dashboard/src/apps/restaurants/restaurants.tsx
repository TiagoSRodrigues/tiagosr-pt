import { useQuery } from '@tanstack/react-query';
import { ApiError, type PlaceSearchResult, type Restaurant } from '@tiagosr/api-client';
import { ExternalLink, MapPin, Search, Star, UtensilsCrossed } from 'lucide-react';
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

type Status = NonNullable<Restaurant['status']>;

const STATUS: Record<Status, { label: string; className: string }> = {
  'to-visit': { label: 'To visit', className: 'bg-status-to-visit text-on-status-to-visit' },
  visited: { label: 'Been there', className: 'bg-status-visited text-on-status-visited' },
};

const PRICE = ['', '€', '€€', '€€€', '€€€€'];

export function RestaurantSummary({ data }: { data: Restaurant }) {
  const status = STATUS[data.status ?? 'to-visit'];
  const place = [data.cuisine, data.city].filter(Boolean).join(', ');
  return (
    <div className="flex gap-4">
      <div
        aria-hidden
        className="grid size-12 shrink-0 place-items-center rounded-md bg-secondary-container text-on-secondary-container"
      >
        <UtensilsCrossed className="size-5" />
      </div>
      <div className="flex min-w-0 flex-col gap-1">
        <p className="text-title-md">{data.name}</p>
        <p className="flex flex-wrap items-center gap-2 text-body-sm text-on-surface-variant">
          {place && <span>{place}</span>}
          {data.price ? (
            <span aria-label={`Price ${data.price} of 4`}>{PRICE[data.price]}</span>
          ) : null}
          <Chip className={status.className}>{status.label}</Chip>
          {data.rating != null && (
            <span className="inline-flex items-center gap-1">
              <Star aria-hidden className="size-4 fill-current text-accent-vivid" />
              <span>{data.rating} of 5</span>
            </span>
          )}
          {data.visitedOn && <span>on {data.visitedOn}</span>}
        </p>
        {data.address && <p className="text-body-sm text-on-surface-variant">{data.address}</p>}
        {data.mapsUrl && (
          <a
            href={data.mapsUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex w-fit items-center gap-1 text-label-lg text-primary underline-offset-4 hover:underline"
          >
            <MapPin aria-hidden className="size-4" />
            Open in Google Maps
            <ExternalLink aria-hidden className="size-3" />
            <span className="sr-only">(opens in a new tab)</span>
          </a>
        )}
        {data.notes && <p className="text-body-md">{data.notes}</p>}
      </div>
    </div>
  );
}

function PlacesSearch({ onPick }: { onPick: (result: PlaceSearchResult) => void }) {
  const api = useApi();
  const [input, setInput] = useState('');
  const [query, setQuery] = useState('');
  const results = useQuery({
    queryKey: ['restaurants', 'search', query],
    queryFn: () => api.restaurants.search(query),
    enabled: query.length >= 2,
    // Each search costs money: keep results for the session, never refetch on focus.
    staleTime: Infinity,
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
            label="Search Google Maps"
            hint="Name and city work best, like “Ramiro Lisboa”."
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
              <li key={r.placeId}>
                <button
                  type="button"
                  onClick={() => onPick(r)}
                  className="flex w-full flex-col rounded-md p-2 text-left hover:bg-on-surface/8"
                >
                  <span className="text-title-sm">{r.name}</span>
                  <span className="text-body-sm text-on-surface-variant">
                    {[r.cuisine, r.address].filter(Boolean).join(' · ')}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        ))}
      <p className="text-body-sm text-on-surface-variant">Search results from Google Maps.</p>
    </div>
  );
}

/** The city from a Google formatted address: the part before the country, without the
 * post code ("Rua A 1, 1200-001 Lisboa, Portugal" gives "Lisboa"). */
export function cityOf(address: string | null | undefined): string {
  const parts = (address ?? '').split(',').map((p) => p.trim());
  if (parts.length < 2) return '';
  return (parts[parts.length - 2] ?? '').replace(/^[\d-]+\s+/, '').slice(0, 100);
}

export function RestaurantEditor({
  initial,
  submitLabel,
  busy,
  error,
  onSubmit,
  onCancel,
}: Parameters<ListApp<Restaurant>['Editor']>[0]) {
  const [draft, setDraft] = useState<Restaurant>(initial ?? { name: '', status: 'to-visit' });
  const visited = draft.status === 'visited';
  const set = (changes: Partial<Restaurant>) => setDraft((d) => ({ ...d, ...changes }));

  function submit(event: FormEvent) {
    event.preventDefault();
    const data: Restaurant = { ...draft, name: draft.name.trim() };
    if (!visited) {
      data.rating = null;
      data.visitedOn = null;
    }
    onSubmit(data);
  }

  return (
    <div className="flex flex-col gap-6">
      {!initial && (
        <PlacesSearch
          onPick={(r) =>
            set({
              name: r.name,
              placeId: r.placeId,
              address: r.address ?? '',
              city: cityOf(r.address),
              latitude: r.latitude ?? null,
              longitude: r.longitude ?? null,
              mapsUrl: r.mapsUrl ?? null,
              cuisine: (r.cuisine ?? '').replace(/ restaurant$/i, ''),
            })
          }
        />
      )}
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <TextField
            label="Name"
            value={draft.name}
            onChange={(e) => set({ name: e.target.value })}
            required
            maxLength={200}
          />
        </div>
        <TextField
          label="City"
          value={draft.city ?? ''}
          onChange={(e) => set({ city: e.target.value })}
          maxLength={100}
        />
        <TextField
          label="Cuisine"
          value={draft.cuisine ?? ''}
          onChange={(e) => set({ cuisine: e.target.value })}
          maxLength={80}
        />
        <SelectField
          label="Price"
          value={draft.price == null ? '' : String(draft.price)}
          onChange={(e) => set({ price: e.target.value ? Number(e.target.value) : null })}
          options={[
            { value: '', label: 'Not set' },
            { value: '1', label: '€ (cheap)' },
            { value: '2', label: '€€' },
            { value: '3', label: '€€€' },
            { value: '4', label: '€€€€ (special occasion)' },
          ]}
        />
        <SelectField
          label="Status"
          value={draft.status ?? 'to-visit'}
          onChange={(e) => set({ status: e.target.value as Status })}
          options={[
            { value: 'to-visit', label: 'To visit' },
            { value: 'visited', label: 'Been there' },
          ]}
        />
        {visited && (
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
              label="Visited on"
              type="date"
              value={draft.visitedOn ?? ''}
              onChange={(e) => set({ visitedOn: e.target.value || null })}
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
          <Button type="submit" busy={busy} disabled={!draft.name.trim()}>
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

export const restaurantsApp: ListApp<Restaurant> = {
  key: 'restaurants',
  title: 'Restaurants',
  lead: 'Places to try, what you thought of them, and lists you share with friends.',
  noun: 'restaurant',
  api: (client) => client.restaurants,
  Summary: RestaurantSummary,
  Editor: RestaurantEditor,
};
