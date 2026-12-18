import type { Role } from '@tiagosr/api-client';
import { UserManager, WebStorageStateStore } from 'oidc-client-ts';
import {
  createContext,
  use,
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

import type { AuthConfig } from '../config.ts';
import { sessionFromToken, type Session } from './token.ts';

const LOCAL_KEY = 'tiagosr.local-session';

interface AuthState {
  status: 'loading' | 'signed-out' | 'signed-in';
  session: Session | null;
  mode: AuthConfig['mode'];
  /** Cognito: go to Managed Login. Local: sign in as a seeded person with a mock token. */
  signIn: (options?: { as?: Role; token?: string; returnTo?: string }) => Promise<void>;
  signOut: () => Promise<void>;
  /** Cognito: finish the redirect back from Managed Login. Returns where to go next. */
  completeSignIn: () => Promise<string>;
}

const AuthContext = createContext<AuthState | null>(null);

export function useAuth(): AuthState {
  const value = use(AuthContext);
  if (!value) throw new Error('useAuth outside AuthProvider');
  return value;
}

function userManager(config: Extract<AuthConfig, { mode: 'cognito' }>): UserManager {
  const origin = window.location.origin;
  return new UserManager({
    authority: config.authority,
    client_id: config.clientId,
    redirect_uri: `${origin}/auth/callback`,
    post_logout_redirect_uri: `${origin}/`,
    response_type: 'code',
    scope: 'openid email profile',
    // Tokens live for this tab only; nothing in localStorage.
    userStore: new WebStorageStateStore({ store: window.sessionStorage }),
    automaticSilentRenew: false,
    loadUserInfo: false,
  });
}

export function AuthProvider({ config, children }: { config: AuthConfig; children: ReactNode }) {
  const manager = useMemo(() => (config.mode === 'cognito' ? userManager(config) : null), [config]);
  // Local mode reads its session synchronously; Cognito's comes from its store, in an effect.
  const [session, setSession] = useState<Session | null>(() =>
    config.mode === 'local' ? sessionFromToken(sessionStorage.getItem(LOCAL_KEY) ?? '') : null,
  );
  const [status, setStatus] = useState<AuthState['status']>(() =>
    config.mode === 'local' ? (session ? 'signed-in' : 'signed-out') : 'loading',
  );

  const accept = useCallback((token: string | null | undefined) => {
    const next = token ? sessionFromToken(token) : null;
    setSession(next);
    setStatus(next ? 'signed-in' : 'signed-out');
    return next;
  }, []);

  useEffect(() => {
    manager
      ?.getUser()
      .then((user) => accept(user && !user.expired ? user.access_token : null))
      .catch(() => accept(null));
  }, [manager, accept]);

  const value = useMemo<AuthState>(
    () => ({
      status,
      session,
      mode: config.mode,
      signIn: async (options = {}) => {
        if (manager) {
          await manager.signinRedirect({ state: { returnTo: options.returnTo ?? '/' } });
          return;
        }
        if (!options.token) throw new Error('Local sign-in needs a token');
        sessionStorage.setItem(LOCAL_KEY, options.token);
        accept(options.token);
      },
      signOut: async () => {
        setSession(null);
        setStatus('signed-out');
        if (manager && config.mode === 'cognito') {
          await manager.removeUser();
          const url = new URL(`https://${config.signInDomain}/logout`);
          url.searchParams.set('client_id', config.clientId);
          url.searchParams.set('logout_uri', `${window.location.origin}/`);
          window.location.assign(url.toString());
        } else {
          sessionStorage.removeItem(LOCAL_KEY);
        }
      },
      completeSignIn: async () => {
        if (!manager) return '/';
        const user = await manager.signinRedirectCallback();
        accept(user.access_token);
        const state = user.state as { returnTo?: string } | undefined;
        const returnTo = state?.returnTo ?? '/';
        return returnTo.startsWith('/') && !returnTo.startsWith('//') ? returnTo : '/';
      },
    }),
    [status, session, config, manager, accept],
  );

  return <AuthContext value={value}>{children}</AuthContext>;
}
