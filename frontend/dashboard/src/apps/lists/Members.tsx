import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ListMeta } from '@tiagosr/api-client';
import { useState } from 'react';

import { Alert, Button, Card, SelectField, Spinner } from '../../components/ui.tsx';
import { useApi } from '../../lib/api.tsx';
import { ROLE_LABEL } from './ListsPage.tsx';
import type { ListApp } from './types.ts';

/** Who is in a list. The owner shares it with registered people and changes their roles. */
export function Members<D>({ app, list }: { app: ListApp<D>; list: ListMeta }) {
  const client = useApi();
  const api = app.api(client);
  const queryClient = useQueryClient();
  const owner = list.myRole === 'owner';
  const members = useQuery({
    queryKey: [app.key, 'members', list.listId],
    queryFn: () => api.members(list.listId),
  });
  const people = useQuery({
    queryKey: ['directory'],
    queryFn: () => client.me.directory(),
    enabled: owner,
  });
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: [app.key, 'members', list.listId] });
    void queryClient.invalidateQueries({ queryKey: [app.key, 'list', list.listId] });
  };
  const share = useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: 'editor' | 'viewer' }) =>
      api.share(list.listId, userId, role),
    onSuccess: refresh,
  });
  const unshare = useMutation({
    mutationFn: (userId: string) => api.unshare(list.listId, userId),
    onSuccess: refresh,
  });
  const [newPerson, setNewPerson] = useState('');
  const [newRole, setNewRole] = useState<'editor' | 'viewer'>('viewer');

  if (members.isPending) return <Spinner />;
  if (members.isError) return <Alert tone="error">{members.error.message}</Alert>;
  const inList = new Set(members.data.map((m) => m.userId));
  const candidates = (people.data?.items ?? []).filter((p) => !inList.has(p.userId));
  const error = share.error ?? unshare.error;

  return (
    <Card title="Shared with">
      <ul className="flex flex-col divide-y divide-outline-variant">
        {members.data.map((member) => (
          <li
            key={member.userId}
            className="flex flex-wrap items-center justify-between gap-2 py-2"
          >
            <span className="text-body-lg">{member.displayName}</span>
            {owner && member.role !== 'owner' ? (
              <span className="flex items-center gap-2">
                <select
                  aria-label={`Role for ${member.displayName}`}
                  value={member.role}
                  onChange={(e) =>
                    share.mutate({
                      userId: member.userId,
                      role: e.target.value as 'editor' | 'viewer',
                    })
                  }
                  className="min-h-11 rounded-md border border-outline bg-surface px-3"
                >
                  <option value="viewer">{ROLE_LABEL.viewer}</option>
                  <option value="editor">{ROLE_LABEL.editor}</option>
                </select>
                <Button variant="text" onClick={() => unshare.mutate(member.userId)}>
                  Remove<span className="sr-only"> {member.displayName}</span>
                </Button>
              </span>
            ) : (
              <span className="text-body-md text-on-surface-variant">
                {ROLE_LABEL[member.role]}
              </span>
            )}
          </li>
        ))}
      </ul>
      {error && <Alert tone="error">{error.message}</Alert>}
      {owner && candidates.length > 0 && (
        <form
          className="mt-4 grid gap-3 sm:grid-cols-[1fr_auto_auto] sm:items-end"
          onSubmit={(e) => {
            e.preventDefault();
            if (newPerson) {
              share.mutate({ userId: newPerson, role: newRole });
              setNewPerson('');
            }
          }}
        >
          <SelectField
            label="Share with"
            value={newPerson}
            onChange={(e) => setNewPerson(e.target.value)}
            options={[
              { value: '', label: 'Choose someone' },
              ...candidates.map((p) => ({ value: p.userId, label: p.displayName })),
            ]}
          />
          <SelectField
            label="They can"
            value={newRole}
            onChange={(e) => setNewRole(e.target.value as 'editor' | 'viewer')}
            options={[
              { value: 'viewer', label: 'View' },
              { value: 'editor', label: 'Edit' },
            ]}
          />
          <Button type="submit" busy={share.isPending} disabled={!newPerson}>
            Share
          </Button>
        </form>
      )}
    </Card>
  );
}
