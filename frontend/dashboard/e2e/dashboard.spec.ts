import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

import { mockApi, signInAs } from './mock-api.ts';

function watch(page: Page): string[] {
  const problems: string[] = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') problems.push(`console: ${msg.text()}`);
  });
  page.on('pageerror', (err) => problems.push(`page error: ${err.message}`));
  return problems;
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    document.addEventListener('securitypolicyviolation', (e) => {
      console.error(`CSP violation: ${e.violatedDirective} ${e.blockedURI}`);
    });
  });
});

test('signed-out people are sent to sign in, then back', async ({ page }) => {
  const problems = watch(page);
  await mockApi(page);
  await page.goto('/profile');
  await expect(page).toHaveURL(/\/signin$/);
  await page.getByRole('button', { name: /Sign in as admin/i }).click();
  await expect(page).toHaveURL(/\/profile$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Profile' })).toBeVisible();
  expect(problems).toEqual([]);
});

test('the admin sees the admin page and can change a role', async ({ page }) => {
  const problems = watch(page);
  const calls = await mockApi(page);
  await signInAs(page, 'admin');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Hello, Tiago');
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Admin' }).click();
  await page.getByLabel('Role for Guest').selectOption('user');
  await expect
    .poll(() => calls.some((c) => c.method === 'PUT' && c.path.endsWith('/role')))
    .toBe(true);
  // Admins and yourself have no role picker.
  await expect(page.getByLabel('Role for Tiago')).toHaveCount(0);
  await page.getByLabel('Allow new sign-ups').click();
  await page.getByRole('button', { name: 'Save settings' }).click();
  await expect(page.getByText('Settings saved.')).toBeVisible();
  expect(
    calls.find((c) => c.method === 'PUT' && c.path === '/v1/admin/settings')?.body,
  ).toMatchObject({
    signupsOpen: false,
  });
  expect(problems).toEqual([]);
});

test('guests see no admin page and cannot rename themselves', async ({ page }) => {
  await mockApi(page);
  await signInAs(page, 'guest');
  await expect(page.getByText(/You are a guest/)).toBeVisible();
  const nav = page.getByRole('navigation', { name: 'Main' });
  await expect(nav.getByRole('link', { name: 'Admin' })).toHaveCount(0);
  await page.goto('/admin');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Not found');
  await page.goto('/profile');
  await expect(page.getByLabel('Display name')).toBeDisabled();
});

test('profile changes are saved', async ({ page }) => {
  const calls = await mockApi(page);
  await signInAs(page, 'user');
  await page.goto('/profile');
  await page.getByLabel('Display name').fill('Ana Maria');
  await page.getByLabel('Theme', { exact: true }).selectOption('dark');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByText('Saved.')).toBeVisible();
  await expect(page.locator('html')).toHaveClass(/dark/);
  expect(calls.find((c) => c.method === 'PATCH')?.body).toMatchObject({
    displayName: 'Ana Maria',
    theme: 'dark',
  });
});

test('sign out returns to the sign-in page', async ({ page }) => {
  await mockApi(page);
  await signInAs(page, 'user');
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/\/signin$/);
});

test('security headers are served on deep links', async ({ request }) => {
  const response = await request.get('/admin');
  expect(response.status()).toBe(200);
  const csp = response.headers()['content-security-policy'] ?? '';
  expect(csp).toContain("default-src 'none'");
  expect(csp).not.toContain('unsafe-inline');
  expect(csp).toMatch(/script-src 'self' 'sha256-[A-Za-z0-9+/]+=*'/);
  expect(csp).toContain('connect-src');
  expect((await request.get('/assets/missing.js')).status()).toBe(404);
});

for (const theme of ['light', 'dark'] as const) {
  for (const path of ['/signin', '/', '/profile', '/admin', '/styleguide']) {
    test(`no accessibility violations on ${path} in ${theme} theme`, async ({ page, context }) => {
      await context.addCookies([{ name: 'theme', value: theme, url: 'http://localhost:5173' }]);
      await mockApi(page);
      if (path !== '/signin') {
        await signInAs(page, 'admin');
        await page.goto(path);
      } else {
        await page.goto(path);
      }
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      if (path !== '/styleguide') {
        // Wait for data; the style guide shows a spinner on purpose.
        await expect(page.getByText(/Loading…/)).toHaveCount(0);
      }
      const results = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'])
        .analyze();
      expect(results.violations.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`)).toEqual([]);
    });
  }
}
