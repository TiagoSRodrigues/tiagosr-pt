import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ProfileUpdate, UserProfile } from '@tiagosr/api-client';
import { setTheme } from '@tiagosr/design-tokens/theme';
import { useState, type FormEvent } from 'react';

import { useAuth } from '../auth/AuthProvider.tsx';
import {
  Alert,
  Button,
  Card,
  PageTitle,
  SelectField,
  Spinner,
  TextField,
} from '../components/ui.tsx';
import { useApi } from '../lib/api.tsx';

export function Profile() {
  const api = useApi();
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.me.get() });
  if (me.isPending) return <Spinner />;
  if (me.isError) return <Alert tone="error">{me.error.message}</Alert>;
  return (
    <>
      <PageTitle lead="How you appear to the people you share lists with, and how the dashboard looks.">
        Profile
      </PageTitle>
      <ProfileForm profile={me.data} />
    </>
  );
}

function ProfileForm({ profile }: { profile: UserProfile }) {
  const api = useApi();
  const queryClient = useQueryClient();
  const { session } = useAuth();
  const guest = session?.role === 'guest';
  const [displayName, setDisplayName] = useState(profile.displayName);
  const [locale, setLocale] = useState(profile.locale ?? 'en');
  const [theme, setThemeChoice] = useState(profile.theme ?? 'system');

  const save = useMutation({
    mutationFn: (changes: ProfileUpdate) => api.me.update(changes),
    onSuccess: (updated) => {
      queryClient.setQueryData(['me'], updated);
      setTheme(updated.theme ?? 'system');
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    const changes: ProfileUpdate = { locale, theme };
    if (!guest) changes.displayName = displayName.trim();
    save.mutate(changes);
  }

  return (
    <Card className="max-w-xl">
      <form onSubmit={submit} className="flex flex-col gap-5" noValidate>
        <TextField
          label="Display name"
          value={displayName}
          onChange={(e) => setDisplayName(e.target.value)}
          required
          maxLength={80}
          disabled={guest}
          hint={guest ? 'Guests cannot change their name.' : 'Shown when you share or suggest.'}
          error={!guest && !displayName.trim() ? 'Enter a name.' : undefined}
        />
        <TextField
          label="E-mail"
          value={profile.email}
          readOnly
          disabled
          hint="From your sign-in."
        />
        <SelectField
          label="Language"
          value={locale}
          onChange={(e) => setLocale(e.target.value as 'en' | 'pt')}
          options={[
            { value: 'en', label: 'English' },
            { value: 'pt', label: 'Português' },
          ]}
        />
        <SelectField
          label="Theme"
          value={theme}
          onChange={(e) => setThemeChoice(e.target.value as 'light' | 'dark' | 'system')}
          options={[
            { value: 'system', label: 'Same as this device' },
            { value: 'light', label: 'Light' },
            { value: 'dark', label: 'Dark' },
          ]}
        />
        {save.isError && <Alert tone="error">{save.error.message}</Alert>}
        {save.isSuccess && <Alert tone="success">Saved.</Alert>}
        <div>
          <Button type="submit" busy={save.isPending} disabled={!guest && !displayName.trim()}>
            Save
          </Button>
        </div>
      </form>
    </Card>
  );
}
