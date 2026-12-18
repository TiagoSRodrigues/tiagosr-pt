import type { Client, ListsApi } from '@tiagosr/api-client';
import type { ReactNode } from 'react';

/** What a list app (movies, restaurants, ...) gives the shared list screens. */
export interface ListApp<D> {
  /** URL segment and query key: /movies, ['movies', ...]. */
  key: string;
  title: string;
  lead: string;
  /** "title", "restaurant": used in labels like "Add a title". */
  noun: string;
  api: (client: Client) => ListsApi<D>;
  /** Entries shown before the rest, such as pinned notes. */
  first?: (data: D) => boolean;
  /** One entry in a list, an inbox or a picker. */
  Summary: (props: { data: D }) => ReactNode;
  /** Add or change an entry. */
  Editor: (props: {
    initial?: D | undefined;
    submitLabel: string;
    busy: boolean;
    error?: string | undefined;
    onSubmit: (data: D) => void;
    onCancel?: (() => void) | undefined;
  }) => ReactNode;
}
