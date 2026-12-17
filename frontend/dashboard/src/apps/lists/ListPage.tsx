import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { newIdempotencyKey, type Entry, type ListMeta } from '@tiagosr/api-client';
import { ArrowLeft, Pencil, Plus, Send, Trash2 } from 'lucide-react';
import { useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router';

import { useAuth } from '../../auth/AuthProvider.tsx';
import {
  Alert,
  Button,
  Card,
  Chip,
  PageTitle,
  SelectField,
  Spinner,
  TextArea,
} from '../../components/ui.tsx';
import { useApi } from '../../lib/api.tsx';
import { ROLE_LABEL } from './ListsPage.tsx';
import { Members } from './Members.tsx';
import type { ListApp } from './types.ts';

export function ListPage<D>({ app }: { app: ListApp<D> }) {
  const { listId = '' } = useParams();
  const api = app.api(useApi());
  const list = useQuery({ queryKey: [app.key, 'list', listId], queryFn: () => api.get(listId) });

  if (list.isPending) return <Spinner />;
  if (list.isError) {
    return (
      <>
        <PageTitle>Not found</PageTitle>
        <Alert tone="error">{list.error.message}</Alert>
      </>
    );
  }
  return <ListView app={app} list={list.data} />;
}

function rank<D>(app: ListApp<D>, entry: { data: D }): number {
  return app.first?.(entry.data) ? 1 : 0;
}

function ListView<D>({ app, list }: { app: ListApp<D>; list: ListMeta }) {
  const api = app.api(useApi());
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { session } = useAuth();
  const role = list.myRole ?? 'viewer';
  const canEdit = role === 'owner' || role === 'editor';
  const writer = session?.role !== 'guest';
  const [adding, setAdding] = useState(false);
  const addKey = useRef(newIdempotencyKey());

  const entries = useInfiniteQuery({
    queryKey: [app.key, 'entries', list.listId],
    queryFn: ({ pageParam }) => api.entries(list.listId, pageParam),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.nextCursor ?? undefined,
  });
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: [app.key, 'entries', list.listId] });
    void queryClient.invalidateQueries({ queryKey: [app.key, 'list', list.listId] });
    void queryClient.invalidateQueries({ queryKey: [app.key, 'lists'] });
  };
  const add = useMutation({
    mutationFn: (data: D) => api.addEntry(list.listId, data, addKey.current),
    onSuccess: () => {
      addKey.current = newIdempotencyKey();
      setAdding(false);
      refresh();
    },
  });
  const removeList = useMutation({
    mutationFn: () => api.remove(list.listId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: [app.key, 'lists'] });
      void navigate(`/${app.key}`);
    },
  });
  const leave = useMutation({
    mutationFn: () => api.unshare(list.listId, session?.userId ?? ''),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: [app.key, 'lists'] });
      void navigate(`/${app.key}`);
    },
  });

  const loaded = entries.data?.pages.flatMap((page) => page.items) ?? [];
  // A stable sort: entries an app puts first (pinned notes) keep their order among themselves.
  const items = app.first ? [...loaded].sort((a, b) => rank(app, b) - rank(app, a)) : loaded;

  return (
    <>
      <Link
        to={`/${app.key}`}
        className="mb-4 inline-flex min-h-11 items-center gap-2 text-label-lg text-primary"
      >
        <ArrowLeft aria-hidden className="size-5" />
        All lists
      </Link>
      <PageTitle lead={list.description || undefined}>{list.name}</PageTitle>
      <div className="mb-6 flex flex-wrap items-center gap-2">
        <Chip className="bg-secondary-container text-on-secondary-container">
          {ROLE_LABEL[role]}
        </Chip>
        {list.demo && (
          <Chip className="bg-tertiary-container text-on-tertiary-container">Demo</Chip>
        )}
        {canEdit && writer && !adding && (
          <Button icon={<Plus aria-hidden className="size-5" />} onClick={() => setAdding(true)}>
            Add a {app.noun}
          </Button>
        )}
      </div>

      {adding && (
        <Card title={`Add a ${app.noun}`} className="mb-6">
          <app.Editor
            submitLabel="Add"
            busy={add.isPending}
            error={add.error?.message}
            onSubmit={(data) => add.mutate(data)}
            onCancel={() => setAdding(false)}
          />
        </Card>
      )}

      {entries.isPending ? (
        <Spinner />
      ) : entries.isError ? (
        <Alert tone="error">{entries.error.message}</Alert>
      ) : items.length === 0 ? (
        <Card>
          <p className="text-body-lg text-on-surface-variant">Nothing here yet.</p>
        </Card>
      ) : (
        <ul className="flex flex-col gap-3" aria-label={`${list.name}: ${app.noun}s`}>
          {items.map((entry) => (
            <li key={entry.entryId}>
              <EntryRow
                app={app}
                listId={list.listId}
                entry={entry}
                canEdit={canEdit && writer}
                writer={writer}
                onChange={refresh}
              />
            </li>
          ))}
        </ul>
      )}
      {entries.hasNextPage && (
        <div className="mt-4">
          <Button
            variant="outlined"
            busy={entries.isFetchingNextPage}
            onClick={() => void entries.fetchNextPage()}
          >
            Show more
          </Button>
        </div>
      )}

      {writer && (
        <div className="mt-10 flex flex-col gap-6">
          <Members app={app} list={list} />
          {role === 'owner' ? (
            <DangerZone
              label="Delete this list"
              busy={removeList.isPending}
              error={removeList.error?.message}
              onConfirm={() => removeList.mutate()}
            >
              Deletes the list and everything in it for everyone it is shared with.
            </DangerZone>
          ) : (
            list.myRole && (
              <DangerZone
                label="Leave this list"
                busy={leave.isPending}
                error={leave.error?.message}
                onConfirm={() => leave.mutate()}
              >
                You will stop seeing this list. The owner can share it with you again.
              </DangerZone>
            )
          )}
        </div>
      )}
    </>
  );
}

function EntryRow<D>({
  app,
  listId,
  entry,
  canEdit,
  writer,
  onChange,
}: {
  app: ListApp<D>;
  listId: string;
  entry: Entry<D>;
  canEdit: boolean;
  writer: boolean;
  onChange: () => void;
}) {
  const api = app.api(useApi());
  const [mode, setMode] = useState<'view' | 'edit' | 'suggest'>('view');
  const update = useMutation({
    mutationFn: (data: D) => api.updateEntry(listId, entry.entryId, entry.version ?? 1, data),
    onSuccess: () => {
      setMode('view');
      onChange();
    },
  });
  const remove = useMutation({
    mutationFn: () => api.removeEntry(listId, entry.entryId),
    onSuccess: onChange,
  });

  if (mode === 'edit') {
    return (
      <Card>
        <app.Editor
          initial={entry.data}
          submitLabel="Save"
          busy={update.isPending}
          error={update.error?.message}
          onSubmit={(data) => update.mutate(data)}
          onCancel={() => setMode('view')}
        />
      </Card>
    );
  }
  return (
    <div className="rounded-xl border border-outline-variant bg-surface-container-low p-4">
      <app.Summary data={entry.data} />
      {(canEdit || writer) && (
        <div className="mt-3 flex flex-wrap gap-1">
          {canEdit && (
            <Button
              variant="text"
              icon={<Pencil aria-hidden className="size-4" />}
              onClick={() => setMode('edit')}
            >
              Edit
            </Button>
          )}
          {writer && (
            <Button
              variant="text"
              icon={<Send aria-hidden className="size-4" />}
              onClick={() => setMode(mode === 'suggest' ? 'view' : 'suggest')}
            >
              Suggest to someone
            </Button>
          )}
          {canEdit && (
            <Button
              variant="text"
              icon={<Trash2 aria-hidden className="size-4" />}
              busy={remove.isPending}
              onClick={() => remove.mutate()}
            >
              Remove
            </Button>
          )}
        </div>
      )}
      {remove.isError && <Alert tone="error">{remove.error.message}</Alert>}
      {mode === 'suggest' && (
        <SuggestForm app={app} data={entry.data} onDone={() => setMode('view')} />
      )}
    </div>
  );
}

function SuggestForm<D>({ app, data, onDone }: { app: ListApp<D>; data: D; onDone: () => void }) {
  const client = useApi();
  const api = app.api(client);
  const people = useQuery({ queryKey: ['directory'], queryFn: () => client.me.directory() });
  const [to, setTo] = useState('');
  const [note, setNote] = useState('');
  const key = useRef(newIdempotencyKey());
  const send = useMutation({
    mutationFn: () => api.suggest({ toId: to, data, note: note.trim() }, key.current),
  });

  if (send.isSuccess) {
    return (
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Alert tone="success">Suggestion sent.</Alert>
        <Button variant="text" onClick={onDone}>
          Close
        </Button>
      </div>
    );
  }
  if (people.isPending) return <Spinner />;
  if (people.isError) return <Alert tone="error">{people.error.message}</Alert>;
  if (people.data.items.length === 0) {
    return <p className="mt-3 text-body-md text-on-surface-variant">Nobody else has joined yet.</p>;
  }
  return (
    <form
      className="mt-3 flex max-w-md flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (to) send.mutate();
      }}
    >
      <SelectField
        label="Suggest to"
        value={to}
        onChange={(e) => setTo(e.target.value)}
        options={[
          { value: '', label: 'Choose someone' },
          ...people.data.items.map((p) => ({ value: p.userId, label: p.displayName })),
        ]}
      />
      <TextArea
        label="Note (optional)"
        value={note}
        onChange={(e) => setNote(e.target.value)}
        maxLength={500}
      />
      {send.isError && <Alert tone="error">{send.error.message}</Alert>}
      <div className="flex gap-2">
        <Button type="submit" busy={send.isPending} disabled={!to}>
          Send
        </Button>
        <Button variant="text" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function DangerZone({
  label,
  busy,
  error,
  onConfirm,
  children,
}: {
  label: string;
  busy: boolean;
  error?: string | undefined;
  onConfirm: () => void;
  children: string;
}) {
  const [confirming, setConfirming] = useState(false);
  return (
    <Card title={label}>
      <p className="mb-4 text-body-md text-on-surface-variant">{children}</p>
      {error && <Alert tone="error">{error}</Alert>}
      {confirming ? (
        <div className="flex flex-wrap gap-2">
          <Button variant="danger" busy={busy} onClick={onConfirm}>
            Yes, {label.toLowerCase()}
          </Button>
          <Button variant="text" onClick={() => setConfirming(false)}>
            Cancel
          </Button>
        </div>
      ) : (
        <Button variant="outlined" onClick={() => setConfirming(true)}>
          {label}
        </Button>
      )}
    </Card>
  );
}
