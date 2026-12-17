import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { newIdempotencyKey, type ListMeta } from '@tiagosr/api-client';
import { Inbox, Plus } from 'lucide-react';
import { useRef, useState, type FormEvent } from 'react';
import { Link } from 'react-router';

import { useAuth } from '../../auth/AuthProvider.tsx';
import { Alert, Button, Card, Chip, PageTitle, Spinner, TextField } from '../../components/ui.tsx';
import { useApi } from '../../lib/api.tsx';
import type { ListApp } from './types.ts';

export const ROLE_LABEL = { owner: 'Owner', editor: 'Can edit', viewer: 'Can view' } as const;

export function ListsPage<D>({ app }: { app: ListApp<D> }) {
  const api = app.api(useApi());
  const { session } = useAuth();
  const guest = session?.role === 'guest';
  const lists = useQuery({ queryKey: [app.key, 'lists'], queryFn: () => api.mine() });
  const inbox = useQuery({
    queryKey: [app.key, 'inbox'],
    queryFn: () => api.inbox(),
    enabled: !guest,
  });
  const pending = inbox.data?.items.filter((s) => s.status === 'pending').length ?? 0;

  return (
    <>
      <PageTitle
        lead={guest ? 'A demo of what friends keep here. You can look, not change.' : app.lead}
      >
        {app.title}
      </PageTitle>
      {!guest && (
        <div className="mb-8 flex flex-wrap items-start gap-4">
          <NewList app={app} />
          <Link
            to={`/${app.key}/suggestions`}
            className="inline-flex min-h-11 items-center gap-2 rounded-full border border-outline px-5 text-label-lg text-primary hover:bg-primary/8"
          >
            <Inbox aria-hidden className="size-5" />
            Suggestions
            {pending > 0 && (
              <Chip className="bg-accent-vivid text-on-accent-vivid">{pending} new</Chip>
            )}
          </Link>
        </div>
      )}
      {lists.isPending ? (
        <Spinner />
      ) : lists.isError ? (
        <Alert tone="error">{lists.error.message}</Alert>
      ) : lists.data.items.length === 0 ? (
        <Card>
          <p className="text-body-lg text-on-surface-variant">
            {guest ? 'No demo lists yet.' : 'No lists yet. Create your first one above.'}
          </p>
        </Card>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2">
          {lists.data.items.map((list) => (
            <li key={list.listId}>
              <ListCard app={app} list={list} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function ListCard<D>({ app, list }: { app: ListApp<D>; list: ListMeta }) {
  return (
    <Link
      to={`/${app.key}/lists/${list.listId}`}
      className="flex h-full flex-col gap-2 rounded-xl border border-outline-variant bg-surface-container-low p-6 hover:shadow-2"
    >
      <span className="text-title-lg">{list.name}</span>
      {list.description && (
        <span className="text-body-md text-on-surface-variant">{list.description}</span>
      )}
      <span className="mt-auto flex flex-wrap gap-2 pt-2 text-body-sm text-on-surface-variant">
        <span>
          {list.entryCount} {list.entryCount === 1 ? app.noun : `${app.noun}s`}
        </span>
        <span aria-hidden>·</span>
        <span>{list.memberCount === 1 ? 'Only you' : `${list.memberCount} people`}</span>
        {list.myRole && list.myRole !== 'owner' && (
          <Chip className="bg-secondary-container text-on-secondary-container">
            {ROLE_LABEL[list.myRole]}
          </Chip>
        )}
      </span>
    </Link>
  );
}

function NewList<D>({ app }: { app: ListApp<D> }) {
  const api = app.api(useApi());
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState('');
  // One key per attempt: a retried click never creates two lists.
  const key = useRef(newIdempotencyKey());
  const create = useMutation({
    mutationFn: () => api.create({ name: name.trim() }, key.current),
    onSuccess: () => {
      key.current = newIdempotencyKey();
      setName('');
      setOpen(false);
      void queryClient.invalidateQueries({ queryKey: [app.key, 'lists'] });
    },
  });

  if (!open) {
    return (
      <Button icon={<Plus aria-hidden className="size-5" />} onClick={() => setOpen(true)}>
        New list
      </Button>
    );
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (name.trim()) create.mutate();
  }

  return (
    <form onSubmit={submit} className="flex w-full max-w-md flex-col gap-3">
      <TextField
        label="List name"
        value={name}
        onChange={(e) => setName(e.target.value)}
        maxLength={80}
        autoFocus
        required
      />
      {create.isError && <Alert tone="error">{create.error.message}</Alert>}
      <div className="flex gap-2">
        <Button type="submit" busy={create.isPending} disabled={!name.trim()}>
          Create
        </Button>
        <Button variant="text" onClick={() => setOpen(false)}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
