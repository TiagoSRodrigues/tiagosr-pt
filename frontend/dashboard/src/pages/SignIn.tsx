import type { Role } from '@tiagosr/api-client';
import { LogIn } from 'lucide-react';
import { useState } from 'react';
import { Navigate, useLocation } from 'react-router';

import { useAuth } from '../auth/AuthProvider.tsx';
import { Alert, Button, Card } from '../components/ui.tsx';
import { ThemeToggle } from '../components/ThemeToggle.tsx';
import { useApi } from '../lib/api.tsx';

const LOCAL_PEOPLE: { as: Role; label: string }[] = [
  { as: 'admin', label: 'Admin (Tiago)' },
  { as: 'user', label: 'User (Ana)' },
  { as: 'guest', label: 'Guest' },
];

export function SignIn() {
  const { status, mode, signIn } = useAuth();
  const api = useApi();
  const location = useLocation();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const returnTo = (location.state as { from?: string } | null)?.from ?? '/';

  if (status === 'signed-in') return <Navigate to={returnTo} replace />;

  async function run(key: string, action: () => Promise<void>) {
    setBusy(key);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not sign in.');
      setBusy(null);
    }
  }

  return (
    <main id="main" className="grid min-h-dvh place-items-center p-4">
      <div className="absolute top-2 right-2">
        <ThemeToggle />
      </div>
      <Card className="w-full max-w-md">
        <h1 className="text-headline-md">Sign in</h1>
        <p className="mt-2 mb-6 text-body-lg text-on-surface-variant">
          The dashboard is for Tiago and friends. Guests can look around a demo.
        </p>
        {error && (
          <div className="mb-4">
            <Alert tone="error">{error}</Alert>
          </div>
        )}
        {mode === 'cognito' ? (
          <Button
            className="w-full"
            icon={<LogIn aria-hidden className="size-5" />}
            busy={busy === 'cognito'}
            onClick={() => void run('cognito', () => signIn({ returnTo }))}
          >
            Continue to sign in
          </Button>
        ) : (
          <div className="flex flex-col gap-3">
            <Alert>Local development: pick a demo person. No password needed.</Alert>
            {LOCAL_PEOPLE.map((person) => (
              <Button
                key={person.as}
                variant="tonal"
                busy={busy === person.as}
                onClick={() =>
                  void run(person.as, async () => {
                    const { accessToken } = await api.local.login(person.as);
                    await signIn({ token: accessToken });
                  })
                }
              >
                Sign in as {person.label}
              </Button>
            ))}
          </div>
        )}
      </Card>
    </main>
  );
}
