import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

import { mockApi, signInAs } from './mock-api.ts';

test('a person finds a restaurant on Google Maps and adds it to a list', async ({ page }) => {
  await mockApi(page);
  await signInAs(page, 'user');
  await page
    .getByRole('navigation', { name: 'Main' })
    .getByRole('link', { name: 'Restaurants' })
    .click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Restaurants');
  await page.getByRole('button', { name: 'New list' }).click();
  await page.getByLabel('List name').fill('Lisbon');
  await page.getByRole('button', { name: 'Create' }).click();
  await page.getByRole('link', { name: /Lisbon/ }).click();
  await page.getByRole('button', { name: 'Add a restaurant' }).click();
  await page.getByLabel('Search Google Maps').fill('flores lisboa');
  await page.getByRole('button', { name: 'Search' }).click();
  await page.getByRole('button', { name: /Taberna das Flores/ }).click();
  // Picking a result fills the form; the city comes from the address.
  await expect(page.getByLabel('Name')).toHaveValue('Taberna das Flores');
  await expect(page.getByLabel('City')).toHaveValue('Lisboa');
  await expect(page.getByLabel('Cuisine')).toHaveValue('Portuguese');
  await page.getByLabel('Price').selectOption('2');
  await page.getByLabel('Status').selectOption('visited');
  await page.getByLabel('Rating').selectOption('4');
  await page.getByRole('button', { name: 'Add', exact: true }).click();
  const entries = page.getByRole('list', { name: /Lisbon/ });
  await expect(entries.getByText('Taberna das Flores')).toBeVisible();
  await expect(entries.getByText('Been there')).toBeVisible();
  await expect(entries.getByText('4 of 5')).toBeVisible();
  const maps = entries.getByRole('link', { name: /Open in Google Maps/ });
  await expect(maps).toHaveAttribute('href', 'https://maps.google.com/?cid=1');
  await expect(maps).toHaveAttribute('rel', 'noopener noreferrer');
});

test('guests see the demo restaurants, read-only', async ({ page }) => {
  await mockApi(page);
  await signInAs(page, 'guest');
  await page.goto('/restaurants');
  await expect(page.getByRole('button', { name: 'New list' })).toHaveCount(0);
  await page.getByRole('link', { name: /Tiago's tables/ }).click();
  await expect(page.getByText('Cervejaria do Bairro')).toBeVisible();
  await expect(
    page.getByRole('button', { name: /Add a restaurant|Edit|Remove|Suggest/ }),
  ).toHaveCount(0);
});

for (const theme of ['light', 'dark'] as const) {
  test(`restaurant screens have no accessibility violations in ${theme} theme`, async ({
    page,
    context,
  }) => {
    await context.addCookies([{ name: 'theme', value: theme, url: 'http://localhost:5173' }]);
    await mockApi(page);
    await signInAs(page, 'admin');
    const axe = async () => {
      await expect(page.getByText(/Loading…|Searching/)).toHaveCount(0);
      const results = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'])
        .analyze();
      expect(results.violations.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`)).toEqual([]);
    };
    await page.goto('/restaurants');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Restaurants');
    await axe();
    await page.getByRole('link', { name: /Tiago's tables/ }).click();
    await expect(page.getByText('Cervejaria do Bairro')).toBeVisible();
    await axe();
    await page.getByRole('button', { name: 'Add a restaurant' }).click();
    await page.getByLabel('Search Google Maps').fill('flores');
    await page.getByRole('button', { name: 'Search' }).click();
    await expect(page.getByRole('button', { name: /Taberna das Flores/ })).toBeVisible();
    await page.getByLabel('Status').selectOption('visited');
    await axe();
  });
}
