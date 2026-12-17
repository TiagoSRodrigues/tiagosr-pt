import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { GlobalSettings, UserProfile } from '@tiagosr/api-client';
import { useState, type FormEvent } from 'react';

import { useAuth } from '../auth/AuthProvider.tsx';
import {
  Alert,
  Button,
  Card,
  PageTitle,
  SelectField,
  Spinner,
  Switch,
  TextField,
} from '../components/ui.tsx';
import { useApi } from '../lib/api.tsx';

export function Admin() {
  return (
    <>
      <PageTitle lead="Settings for everyone, and who can do what. Only you see this page.">
        Admin
      </PageTitle>
      <div className="flex flex-col gap-8">
        <SettingsCard />
        <UsersCard />
      </div>
    </>
  );
}

function SettingsCard() {
  const api = useApi();
  const settings = useQuery({
    queryKey: ['admin', 'settings'],
    queryFn: () => api.admin.settings(),
  });
  return (
    <Card title="Portal settings">
      {settings.isPending ? (
        <Spinner />
      ) : settings.isError ? (
        <Alert tone="error">{settings.error.message}</Alert>
      ) : (
        <SettingsForm initial={settings.data} />
      )}
    </Card>
  );
}

function SettingsForm({ initial }: { initial: GlobalSettings }) {
  const api = useApi();
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState(initial);
  const save = useMutation({
    mutationFn: (next: GlobalSettings) => api.admin.saveSettings(next),
    onSuccess: (saved) => queryClient.setQueryData(['admin', 'settings'], saved),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate(draft);
  }

  return (
    <form onSubmit={submit} className="flex max-w-xl flex-col gap-5">
      <SelectField
        label="Role for new people"
        value={draft.defaultRole ?? 'guest'}
        onChange={(e) => setDraft({ ...draft, defaultRole: e.target.value as 'user' | 'guest' })}
        options={[
          { value: 'guest', label: 'Guest: can look at the demo only' },
          { value: 'user', label: 'User: their own lists, sharing' },
        ]}
      />
      <Switch
        label="Allow new sign-ups"
        checked={draft.signupsOpen ?? true}
        onChange={(signupsOpen) => setDraft({ ...draft, signupsOpen })}
      />
      <TextField
        label="Movie look-ups per day (TMDB)"
        type="number"
        min={0}
        value={draft.tmdbDailyCap ?? 0}
        onChange={(e) => setDraft({ ...draft, tmdbDailyCap: Number(e.target.value) })}
      />
      <TextField
        label="Restaurant look-ups per day (Google Places)"
        type="number"
        min={0}
        value={draft.placesDailyCap ?? 0}
        onChange={(e) => setDraft({ ...draft, placesDailyCap: Number(e.target.value) })}
        hint="Google Places is paid past its free tier; keep this low."
      />
      {save.isError && <Alert tone="error">{save.error.message}</Alert>}
      {save.isSuccess && <Alert tone="success">Settings saved.</Alert>}
      <div>
        <Button type="submit" busy={save.isPending}>
          Save settings
        </Button>
      </div>
    </form>
  );
}

function UsersCard() {
  const api = useApi();
  const users = useQuery({ queryKey: ['admin', 'users'], queryFn: () => api.admin.users() });
  return (
    <Card title="People">
      {users.isPending ? (
        <Spinner />
      ) : users.isError ? (
        <Alert tone="error">{users.error.message}</Alert>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-body-md">
            <thead className="text-label-lg text-on-surface-variant">
              <tr>
                <th scope="col" className="py-2 pr-4">
                  Name
                </th>
                <th scope="col" className="py-2 pr-4">
                  E-mail
                </th>
                <th scope="col" className="py-2">
                  Role
                </th>
              </tr>
            </thead>
            <tbody>
              {users.data.items.map((user) => (
                <UserRow key={user.userId} user={user} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

function UserRow({ user }: { user: UserProfile }) {
  const api = useApi();
  const { session } = useAuth();
  const queryClient = useQueryClient();
  const change = useMutation({
    mutationFn: (role: 'user' | 'guest') => api.admin.setRole(user.userId, role),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['admin', 'users'] }),
  });
  const fixed = user.role === 'admin' || user.userId === session?.userId;
  const label = `Role for ${user.displayName}`;
  return (
    <tr className="border-t border-outline-variant">
      <td className="py-3 pr-4">{user.displayName}</td>
      <td className="py-3 pr-4 break-all">{user.email}</td>
      <td className="py-3">
        {fixed ? (
          <span className="capitalize">{user.role}</span>
        ) : (
          <>
            <select
              aria-label={label}
              value={user.role}
              disabled={change.isPending}
              onChange={(e) => change.mutate(e.target.value as 'user' | 'guest')}
              className="min-h-11 rounded-md border border-outline bg-surface px-3"
            >
              <option value="user">User</option>
              <option value="guest">Guest</option>
            </select>
            {change.isError && (
              <p role="alert" className="mt-1 text-body-sm text-error">
                {change.error.message}
              </p>
            )}
          </>
        )}
      </td>
    </tr>
  );
}
