import { createClient, type Client } from '@tiagosr/api-client';
import { createContext, use, useMemo, type ReactNode } from 'react';

import { useAuth } from '../auth/AuthProvider.tsx';

const ApiContext = createContext<Client | null>(null);

export function ApiProvider({ baseUrl, children }: { baseUrl: string; children: ReactNode }) {
  const { session, signOut } = useAuth();
  const client = useMemo(
    () =>
      createClient({
        baseUrl,
        getToken: () => session?.token ?? null,
        onUnauthorized: () => void signOut(),
      }),
    [baseUrl, session, signOut],
  );
  return <ApiContext value={client}>{children}</ApiContext>;
}

export function useApi(): Client {
  const client = use(ApiContext);
  if (!client) throw new Error('useApi outside ApiProvider');
  return client;
}
