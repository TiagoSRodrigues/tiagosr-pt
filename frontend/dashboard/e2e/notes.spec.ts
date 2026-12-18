import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

import { mockApi, signInAs } from './mock-api.ts';

test('a person writes a markdown note, previews it and pins it', async ({ page }) => {
  await mockApi(page);
  await signInAs(page, 'user');
  await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Notes' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Notes');
  await page.getByRole('button', { name: 'New list' }).click();
  await page.getByLabel('List name').fill('Ideas');
  await page.getByRole('button', { name: 'Create' }).click();
  await page.getByRole('link', { name: /Ideas/ }).click();

  await page.getByRole('button', { name: 'Add a note' }).click();
  await page.getByLabel('Title').fill('First');
  await page.getByRole('button', { name: 'Add', exact: true }).click();

  await page.getByRole('button', { name: 'Add a note' }).click();
  await page.getByLabel('Title').fill('Porto trip');
  await page
    .getByLabel('Body')
    .fill('## Plan\n\n- [ ] book **flights**\n\n<img src=x onerror=alert(1)>');
  await page.getByRole('button', { name: 'Preview' }).click();
  const preview = page.getByRole('region', { name: 'Preview' });
  await expect(preview.getByRole('heading', { name: 'Plan' })).toBeVisible();
  await expect(preview.locator('img')).toHaveCount(0);
  await page.getByRole('button', { name: 'Write' }).click();
  await expect(page.getByLabel('Body')).toHaveValue(/## Plan/);
  await page.getByLabel('Tags').fill('Travel, 2027');
  await page.getByRole('switch', { name: 'Pin to the top' }).click();
  await page.getByRole('button', { name: 'Add', exact: true }).click();

  const notes = page.getByRole('list', { name: /Ideas/ });
  // Pinned notes come first, even though this one was added last.
  await expect(notes.locator(':scope > li').first()).toContainText('Porto trip');
  await expect(notes.getByText('Pinned:')).toBeAttached();
  await expect(notes.getByRole('heading', { name: 'Plan' })).toBeVisible();
  await expect(notes.getByRole('list', { name: 'Tags' }).getByText('travel')).toBeVisible();
});

test('guests read the demo notebook', async ({ page }) => {
  await mockApi(page);
  await signInAs(page, 'guest');
  await page.goto('/notes');
  await expect(page.getByRole('button', { name: 'New list' })).toHaveCount(0);
  await page.getByRole('link', { name: /Tiago's notebook/ }).click();
  await expect(page.getByText('Clean Architecture')).toBeVisible();
  await expect(page.getByRole('checkbox')).toBeChecked();
  await expect(page.getByRole('button', { name: /Add a note|Edit|Remove|Suggest/ })).toHaveCount(0);
});

for (const theme of ['light', 'dark'] as const) {
  test(`notes screens have no accessibility violations in ${theme} theme`, async ({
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
    await page.goto('/notes');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Notes');
    await axe();
    await page.getByRole('link', { name: /Tiago's notebook/ }).click();
    await expect(page.getByText('Clean Architecture')).toBeVisible();
    await axe();
    await page.getByRole('button', { name: 'Add a note' }).click();
    await page
      .getByLabel('Body')
      .fill('# Heading\n\n> quote\n\n`code`\n\n| a | b |\n|---|---|\n| 1 | 2 |');
    await axe();
    await page.getByRole('button', { name: 'Preview' }).click();
    await expect(page.getByRole('region', { name: 'Preview' })).toBeVisible();
    await axe();
  });
}
