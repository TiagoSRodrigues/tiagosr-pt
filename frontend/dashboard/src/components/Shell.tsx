import type { Role } from '@tiagosr/api-client';
import {
  Clapperboard,
  House,
  LogOut,
  NotebookPen,
  Palette,
  ShieldCheck,
  UserRound,
  UtensilsCrossed,
} from 'lucide-react';
import { NavLink, Outlet } from 'react-router';

import { useAuth } from '../auth/AuthProvider.tsx';
import { ThemeToggle } from './ThemeToggle.tsx';

interface NavItem {
  to: string;
  label: string;
  icon: typeof House;
  roles: Role[];
}

/** One entry per app. Phase 3+ apps add theirs here, with the roles that may open them. */
export const NAV: NavItem[] = [
  { to: '/', label: 'Home', icon: House, roles: ['admin', 'user', 'guest'] },
  { to: '/movies', label: 'Movies', icon: Clapperboard, roles: ['admin', 'user', 'guest'] },
  {
    to: '/restaurants',
    label: 'Restaurants',
    icon: UtensilsCrossed,
    roles: ['admin', 'user', 'guest'],
  },
  { to: '/notes', label: 'Notes', icon: NotebookPen, roles: ['admin', 'user', 'guest'] },
  { to: '/profile', label: 'Profile', icon: UserRound, roles: ['admin', 'user', 'guest'] },
  { to: '/admin', label: 'Admin', icon: ShieldCheck, roles: ['admin'] },
  { to: '/styleguide', label: 'Style guide', icon: Palette, roles: ['admin', 'user', 'guest'] },
];

export function navFor(role: Role): NavItem[] {
  return NAV.filter((item) => item.roles.includes(role));
}

export function Shell() {
  const { session, signOut } = useAuth();
  const items = session ? navFor(session.role) : [];
  return (
    <div className="min-h-dvh md:grid md:grid-cols-[14rem_1fr]">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-10 focus:rounded-md focus:bg-primary focus:px-4 focus:py-2 focus:text-on-primary"
      >
        Skip to content
      </a>
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-outline-variant bg-surface-container px-4 py-2 md:flex-col md:items-stretch md:justify-start md:border-r md:border-b-0 md:py-6">
        <a href="https://tiagosr.pt" className="px-3 text-title-lg font-semibold md:mb-6">
          tiagosr<span className="text-accent-vivid">.</span>pt
        </a>
        <nav aria-label="Main" className="order-last w-full md:order-none">
          <ul className="flex gap-1 overflow-x-auto md:flex-col">
            {items.map(({ to, label, icon: Icon }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  end={to === '/'}
                  className={({ isActive }) =>
                    `flex min-h-11 items-center gap-3 rounded-full px-4 text-label-lg whitespace-nowrap ${
                      isActive
                        ? 'bg-secondary-container text-on-secondary-container'
                        : 'text-on-surface-variant hover:bg-on-surface/8'
                    }`
                  }
                >
                  <Icon aria-hidden className="size-5" />
                  {label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="flex items-center gap-1 md:mt-auto">
          <ThemeToggle />
          <button
            type="button"
            onClick={() => void signOut()}
            className="inline-flex min-h-11 items-center gap-2 rounded-full px-4 text-label-lg text-on-surface-variant hover:bg-on-surface/8"
          >
            <LogOut aria-hidden className="size-5" />
            Sign out
          </button>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-5xl px-4 py-8 md:px-10">
        <Outlet />
      </main>
      <footer className="mx-auto w-full max-w-5xl px-4 pb-8 text-body-sm text-on-surface-variant md:px-10">
        tiagosr.pt {__APP_VERSION__}
      </footer>
    </div>
  );
}
