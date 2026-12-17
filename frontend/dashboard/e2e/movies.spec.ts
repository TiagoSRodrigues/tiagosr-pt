import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

import { mockApi, signInAs } from './mock-api.ts';

test('a person makes a list, adds a title by hand and shares it', async ({ page }) => {
  await mockApi(page);
  await signInAs(page, 'user');
  await page
    .getByRole('navigation', { name: 'Main' })
    .getByRole('link', { name: 'Movies' })
    .click();
  await page.getByRole('button', { name: 'New list' }).click();
  await page.getByLabel('List name').fill('Weekend');
  await page.getByRole('button', { name: 'Create' }).click();
  await page.getByRole('link', { name: /Weekend/ }).click();
  await page.getByRole('button', { name: 'Add a title' }).click();
  // Search is not configured in the mock: people are told to type the details.
  await page.getByLabel('Search TMDB').fill('dune');
  await page.getByRole('button', { name: 'Search' }).click();
  await expect(page.getByText(/Add the entry by hand/)).toBeVisible();
  await page.getByLabel('Title', { exact: true }).fill('Dune');
  await page.getByLabel('Year').fill('2021');
  await page.getByLabel('Status').selectOption('watched');
  await page.getByLabel('Rating').selectOption('4.5');
  await page.getByRole('button', { name: 'Add', exact: true }).click();
  const entries = page.getByRole('list', { name: /Weekend/ });
  await expect(entries.getByText('Dune')).toBeVisible();
  await expect(entries.getByText('4.5 of 5')).toBeVisible();
  await page.getByLabel('Share with').selectOption({ label: 'Tiago' });
  await page.getByRole('button', { name: 'Share', exact: true }).click();
  await expect(page.getByLabel('Role for Tiago')).toHaveValue('viewer');
});

test('a suggestion is accepted into a list', async ({ page }) => {
  await mockApi(page);
  await signInAs(page, 'admin');
  await page.goto('/movies');
  await page.getByRole('link', { name: /Tiago's picks/ }).click();
  await page.getByRole('button', { name: 'Suggest to someone' }).click();
  await page.getByLabel('Suggest to').selectOption({ label: 'Ana' });
  await page.getByLabel('Note (optional)').fill('You will love it');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByText('Suggestion sent.')).toBeVisible();

  // The same in-memory API serves Ana after signing out and in.
  await page.getByRole('button', { name: 'Sign out' }).click();
  await page.getByRole('button', { name: /Sign in as user/i }).click();
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible();
  await page.goto('/movies');
  await expect(page.getByText('1 new')).toBeVisible();
  await page.getByRole('button', { name: 'New list' }).click();
  await page.getByLabel('List name').fill('From friends');
  await page.getByRole('button', { name: 'Create' }).click();
  await page.getByRole('link', { name: /Suggestions/ }).click();
  await expect(page.getByText('From Tiago: “You will love it”')).toBeVisible();
  await page.getByLabel('Add to').selectOption({ label: 'From friends' });
  await page.getByRole('button', { name: 'Accept' }).click();
  await expect(page.getByText('Accepted')).toBeVisible();
  await page.goto('/movies');
  await page.getByRole('link', { name: /From friends/ }).click();
  await expect(page.getByText('Arrival')).toBeVisible();
});

test('guests see the demo list, read-only', async ({ page }) => {
  await mockApi(page);
  await signInAs(page, 'guest');
  await page.goto('/movies');
  await expect(page.getByRole('button', { name: 'New list' })).toHaveCount(0);
  await page.getByRole('link', { name: /Tiago's picks/ }).click();
  await expect(page.getByText('Arrival')).toBeVisible();
  await expect(page.getByRole('button', { name: /Add a title|Edit|Remove|Suggest/ })).toHaveCount(
    0,
  );
  await page.goto('/movies/suggestions');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Not found');
});

for (const theme of ['light', 'dark'] as const) {
  test(`movies screens have no accessibility violations in ${theme} theme`, async ({
    page,
    context,
  }) => {
    await context.addCookies([{ name: 'theme', value: theme, url: 'http://localhost:5173' }]);
    await mockApi(page);
    await signInAs(page, 'admin');
    const axe = async () => {
      await expect(page.getByText(/Loading…/)).toHaveCount(0);
      const results = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'])
        .analyze();
      expect(results.violations.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`)).toEqual([]);
    };
    await page.goto('/movies');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Movies and series');
    await axe();
    await page.getByRole('link', { name: /Tiago's picks/ }).click();
    await page.getByRole('button', { name: 'Add a title' }).click();
    await page.getByLabel('Status').selectOption('watched');
    await axe();
    await page.goto('/movies/suggestions');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Suggestions');
    await axe();
  });
}
