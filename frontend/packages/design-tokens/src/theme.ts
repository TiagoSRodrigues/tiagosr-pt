/**
 * Theme choice shared by tiagosr.pt and app.tiagosr.pt through a cookie on .tiagosr.pt.
 * theme-init.js (inlined in each page head, allowed by its CSP hash) applies it before
 * first paint; this module changes it.
 */
export type ThemeChoice = 'light' | 'dark' | 'system';
const COOKIE = 'theme';
const ONE_YEAR = 60 * 60 * 24 * 365;

function cookieDomain(hostname: string): string {
  return hostname === 'tiagosr.pt' || hostname.endsWith('.tiagosr.pt')
    ? '; Domain=.tiagosr.pt'
    : '';
}

export function storedTheme(cookie = document.cookie): ThemeChoice {
  const match = /(?:^|; )theme=(light|dark)(?:;|$)/.exec(cookie);
  return (match?.[1] as 'light' | 'dark' | undefined) ?? 'system';
}

export function resolvedTheme(choice: ThemeChoice = storedTheme()): 'light' | 'dark' {
  if (choice !== 'system') return choice;
  return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

export function themeCookie(choice: ThemeChoice, hostname: string, secure: boolean): string {
  const attrs = `; Path=/; SameSite=Lax${secure ? '; Secure' : ''}${cookieDomain(hostname)}`;
  return choice === 'system'
    ? `${COOKIE}=; Max-Age=0${attrs}`
    : `${COOKIE}=${choice}; Max-Age=${ONE_YEAR}${attrs}`;
}

export function setTheme(choice: ThemeChoice): void {
  document.cookie = themeCookie(choice, location.hostname, location.protocol === 'https:');
  document.documentElement.classList.toggle('dark', resolvedTheme(choice) === 'dark');
}
