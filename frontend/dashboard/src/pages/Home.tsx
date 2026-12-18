import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router';

import { useAuth } from '../auth/AuthProvider.tsx';
import { navFor } from '../components/Shell.tsx';
import { Alert, Card, PageTitle, Spinner } from '../components/ui.tsx';
import { useApi } from '../lib/api.tsx';

export function Home() {
  const api = useApi();
  const { session } = useAuth();
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.me.get() });
  const apps = session ? navFor(session.role).filter((item) => item.to !== '/') : [];

  if (me.isPending) return <Spinner />;
  if (me.isError) return <Alert tone="error">{me.error.message}</Alert>;

  return (
    <>
      <PageTitle
        lead={
          session?.role === 'guest'
            ? 'You are a guest: you can look around the demo, but not change anything.'
            : 'Your apps live here. Movies, restaurants and notes arrive next.'
        }
      >
        Hello, {me.data.displayName}
      </PageTitle>
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {apps.map(({ to, label, icon: Icon }) => (
          <li key={to}>
            <Link
              to={to}
              className="flex min-h-24 items-center gap-4 rounded-xl border border-outline-variant bg-surface-container-low p-6 text-title-md hover:shadow-2"
            >
              <Icon aria-hidden className="size-6 text-primary" />
              {label}
            </Link>
          </li>
        ))}
      </ul>
      {session?.role !== 'guest' && (
        <Card title="Coming soon" className="mt-8">
          <p className="text-body-md text-on-surface-variant">
            Movies and series, restaurants, and notes, each with lists you can share.
          </p>
        </Card>
      )}
    </>
  );
}
