import type { Role } from '@tiagosr/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState, type ReactNode } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router';

import { ListPage } from './apps/lists/ListPage.tsx';
import { ListsPage } from './apps/lists/ListsPage.tsx';
import { SuggestionsPage } from './apps/lists/SuggestionsPage.tsx';
import { moviesApp } from './apps/movies/movies.tsx';
import { notesApp } from './apps/notes/notes.tsx';
import { restaurantsApp } from './apps/restaurants/restaurants.tsx';
import { AuthProvider, useAuth } from './auth/AuthProvider.tsx';
import { Shell } from './components/Shell.tsx';
import { Spinner } from './components/ui.tsx';
import type { AppConfig } from './config.ts';
import { ApiProvider } from './lib/api.tsx';
import { Admin } from './pages/Admin.tsx';
import { Callback } from './pages/Callback.tsx';
import { Home } from './pages/Home.tsx';
import { NotFound } from './pages/NotFound.tsx';
import { Profile } from './pages/Profile.tsx';
import { SignIn } from './pages/SignIn.tsx';
import { Styleguide } from './pages/Styleguide.tsx';

function RequireSession({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { status, session } = useAuth();
  const location = useLocation();
  if (status === 'loading') {
    return (
      <main id="main" className="grid min-h-dvh place-items-center">
        <Spinner />
      </main>
    );
  }
  if (!session) return <Navigate to="/signin" replace state={{ from: location.pathname }} />;
  // Hidden, not forbidden: a page you cannot use looks like one that does not exist.
  if (roles && !roles.includes(session.role)) return <NotFound />;
  return children;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/signin" element={<SignIn />} />
      <Route path="/auth/callback" element={<Callback />} />
      <Route
        element={
          <RequireSession>
            <Shell />
          </RequireSession>
        }
      >
        <Route index element={<Home />} />
        <Route path="profile" element={<Profile />} />
        <Route
          path="admin"
          element={
            <RequireSession roles={['admin']}>
              <Admin />
            </RequireSession>
          }
        />
        <Route path="movies" element={<ListsPage app={moviesApp} />} />
        <Route path="movies/lists/:listId" element={<ListPage app={moviesApp} />} />
        <Route
          path="movies/suggestions"
          element={
            <RequireSession roles={['admin', 'user']}>
              <SuggestionsPage app={moviesApp} />
            </RequireSession>
          }
        />
        <Route path="restaurants" element={<ListsPage app={restaurantsApp} />} />
        <Route path="restaurants/lists/:listId" element={<ListPage app={restaurantsApp} />} />
        <Route
          path="restaurants/suggestions"
          element={
            <RequireSession roles={['admin', 'user']}>
              <SuggestionsPage app={restaurantsApp} />
            </RequireSession>
          }
        />
        <Route path="notes" element={<ListsPage app={notesApp} />} />
        <Route path="notes/lists/:listId" element={<ListPage app={notesApp} />} />
        <Route
          path="notes/suggestions"
          element={
            <RequireSession roles={['admin', 'user']}>
              <SuggestionsPage app={notesApp} />
            </RequireSession>
          }
        />
        <Route path="styleguide" element={<Styleguide />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}

function newQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // Do not retry what the server refused on purpose (4xx).
        retry: (count, error) => count < 2 && ((error as { status?: number }).status ?? 0) < 400,
      },
    },
  });
}

/** One cache per signed-in person: nothing cached for one account shows to the next. */
function PerPersonQueries({ children }: { children: ReactNode }) {
  const { session } = useAuth();
  return <Queries key={session?.userId ?? 'signed-out'}>{children}</Queries>;
}

function Queries({ children }: { children: ReactNode }) {
  const [client] = useState(newQueryClient);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

export function App({ config }: { config: AppConfig }) {
  return (
    <AuthProvider config={config.auth}>
      <ApiProvider baseUrl={config.apiUrl}>
        <PerPersonQueries>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </PerPersonQueries>
      </ApiProvider>
    </AuthProvider>
  );
}
