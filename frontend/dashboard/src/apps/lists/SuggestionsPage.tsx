import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { Suggestion } from '@tiagosr/api-client';
import { ArrowLeft } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router';

import {
  Alert,
  Button,
  Card,
  Chip,
  PageTitle,
  SelectField,
  Spinner,
} from '../../components/ui.tsx';
import { useApi } from '../../lib/api.tsx';
import type { ListApp } from './types.ts';

const STATUS = {
  pending: { label: 'Waiting', className: 'bg-secondary-container text-on-secondary-container' },
  accepted: { label: 'Accepted', className: 'bg-success-container text-on-success-container' },
  declined: { label: 'Declined', className: 'bg-surface-container-highest text-on-surface' },
} as const;

export function SuggestionsPage<D>({ app }: { app: ListApp<D> }) {
  const api = app.api(useApi());
  const inbox = useQuery({ queryKey: [app.key, 'inbox'], queryFn: () => api.inbox() });
  const sent = useQuery({ queryKey: [app.key, 'sent'], queryFn: () => api.sent() });

  return (
    <>
      <Link
        to={`/${app.key}`}
        className="mb-4 inline-flex min-h-11 items-center gap-2 text-label-lg text-primary"
      >
        <ArrowLeft aria-hidden className="size-5" />
        All lists
      </Link>
      <PageTitle lead="What friends think you should try, and what you suggested to them.">
        Suggestions
      </PageTitle>
      <div className="flex flex-col gap-8">
        <Card title="For you">
          {inbox.isPending ? (
            <Spinner />
          ) : inbox.isError ? (
            <Alert tone="error">{inbox.error.message}</Alert>
          ) : inbox.data.items.length === 0 ? (
            <p className="text-body-md text-on-surface-variant">No suggestions yet.</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {inbox.data.items.map((s) => (
                <li key={s.suggestionId}>
                  <Incoming app={app} suggestion={s} />
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="You suggested">
          {sent.isPending ? (
            <Spinner />
          ) : sent.isError ? (
            <Alert tone="error">{sent.error.message}</Alert>
          ) : sent.data.items.length === 0 ? (
            <p className="text-body-md text-on-surface-variant">
              Suggest something from one of your lists with “Suggest to someone”.
            </p>
          ) : (
            <ul className="flex flex-col gap-3">
              {sent.data.items.map((s) => (
                <li key={s.suggestionId} className="rounded-xl border border-outline-variant p-4">
                  <app.Summary data={s.data as D} />
                  <p className="mt-2 flex flex-wrap items-center gap-2 text-body-md text-on-surface-variant">
                    To {s.toName}
                    <Chip className={STATUS[s.status ?? 'pending'].className}>
                      {STATUS[s.status ?? 'pending'].label}
                    </Chip>
                  </p>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}

function Incoming<D>({ app, suggestion }: { app: ListApp<D>; suggestion: Suggestion }) {
  const api = app.api(useApi());
  const queryClient = useQueryClient();
  const lists = useQuery({ queryKey: [app.key, 'lists'], queryFn: () => api.mine() });
  const editable = (lists.data?.items ?? []).filter(
    (l) => l.myRole === 'owner' || l.myRole === 'editor',
  );
  const [target, setTarget] = useState('');
  const done = () => {
    void queryClient.invalidateQueries({ queryKey: [app.key] });
  };
  const accept = useMutation({
    mutationFn: () => api.accept(suggestion.suggestionId, target),
    onSuccess: done,
  });
  const decline = useMutation({
    mutationFn: () => api.decline(suggestion.suggestionId),
    onSuccess: done,
  });
  const status = suggestion.status ?? 'pending';
  const error = accept.error ?? decline.error;

  return (
    <div className="rounded-xl border border-outline-variant p-4">
      <app.Summary data={suggestion.data as D} />
      <p className="mt-2 text-body-md text-on-surface-variant">
        From {suggestion.fromName}
        {suggestion.note ? `: “${suggestion.note}”` : ''}
      </p>
      {status !== 'pending' ? (
        <Chip className={`mt-2 ${STATUS[status].className}`}>{STATUS[status].label}</Chip>
      ) : editable.length === 0 ? (
        <p className="mt-2 text-body-md">Create a list first to accept it.</p>
      ) : (
        <form
          className="mt-3 grid gap-3 sm:grid-cols-[1fr_auto_auto] sm:items-end"
          onSubmit={(e) => {
            e.preventDefault();
            if (target) accept.mutate();
          }}
        >
          <SelectField
            label="Add to"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
            options={[
              { value: '', label: 'Choose a list' },
              ...editable.map((l) => ({ value: l.listId, label: l.name })),
            ]}
          />
          <Button type="submit" busy={accept.isPending} disabled={!target}>
            Accept
          </Button>
          <Button variant="outlined" busy={decline.isPending} onClick={() => decline.mutate()}>
            Decline
          </Button>
        </form>
      )}
      {error && <Alert tone="error">{error.message}</Alert>}
    </div>
  );
}
