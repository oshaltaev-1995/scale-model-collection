import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis, selectSingleCollectionScope } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const defaultId = '22222222-2222-4222-8222-222222222222';
const secondId = '33333333-3333-4333-8333-333333333333';
const createdId = '44444444-4444-4444-8444-444444444444';
const timestamp = '2026-08-28T10:00:00Z';

type MockCollection = {
  id: string;
  name: string;
  description: string | null;
  is_default: boolean;
  slug: string;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
  item_count: number;
  duplicate_count: number;
};

function collection(
  id: string,
  name: string,
  slug: string,
  options: Partial<MockCollection> = {},
): MockCollection {
  return {
    id,
    name,
    description: null,
    is_default: false,
    slug,
    created_at: timestamp,
    updated_at: timestamp,
    archived_at: null,
    item_count: 0,
    duplicate_count: 0,
    ...options,
  };
}

async function mockCollectionManagement(page: Page, origin: string): Promise<MockCollection[]> {
  await mockSharedAuthenticatedApis(page);
  const russian = origin === russianOrigin;
  const rows = [
    collection(
      defaultId,
      russian ? 'Моя коллекция' : 'My Collection',
      russian ? 'моя-коллекция' : 'my-collection',
      { is_default: true },
    ),
    collection(
      secondId,
      russian ? 'Архивная полка' : 'Archived shelf',
      russian ? 'архивная-полка' : 'archived-shelf',
      { archived_at: '2026-08-28T11:00:00Z' },
    ),
  ];
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p2-2-csrf', url: origin }]);
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: '11111111-1111-4111-8111-111111111111',
        email: 'p2-2@example.test',
        preferred_locale: russian ? 'ru' : 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: defaultId,
        default_collection_name: rows[0].name,
      }),
    }),
  );
  await page.route('**/api/v1/collections**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    if (/\/collections\/[^/]+\/items$/u.test(path)) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: '{"items":[],"page":1,"page_size":24,"total":0}',
      });
      return;
    }
    if (/\/collections\/[^/]+\/(categories|characteristics)$/u.test(path)) {
      await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
      return;
    }
    const id = path.split('/')[4];
    if (request.method() === 'POST' && path.endsWith('/default')) {
      for (const row of rows) row.is_default = row.id === id;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(rows.find((row) => row.id === id)),
      });
      return;
    }
    if (request.method() === 'POST' && path.endsWith('/archive')) {
      const row = rows.find((candidate) => candidate.id === id)!;
      row.archived_at = '2026-08-28T12:00:00Z';
      row.updated_at = row.archived_at;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(row),
      });
      return;
    }
    if (request.method() === 'POST' && path.endsWith('/restore')) {
      const row = rows.find((candidate) => candidate.id === id)!;
      row.archived_at = null;
      row.updated_at = '2026-08-28T13:00:00Z';
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(row),
      });
      return;
    }
    if (request.method() === 'PATCH') {
      const input = request.postDataJSON() as { name: string; description: string | null };
      const row = rows.find((candidate) => candidate.id === id)!;
      row.name = input.name;
      row.description = input.description;
      row.updated_at = '2026-08-28T14:00:00Z';
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(row),
      });
      return;
    }
    if (request.method() === 'DELETE') {
      rows.splice(
        rows.findIndex((candidate) => candidate.id === id),
        1,
      );
      await route.fulfill({ status: 204 });
      return;
    }
    if (request.method() === 'POST' && path.endsWith('/collections')) {
      const input = request.postDataJSON() as { name: string; description: string | null };
      const created = collection(createdId, input.name, 'tram-models', {
        description: input.description,
      });
      rows.push(created);
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify(created),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(rows),
    });
  });
  return rows;
}

async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth),
  );
}

test('desktop Collection management completes create, edit, default, archive, restore, and delete', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  const rows = await mockCollectionManagement(page, englishOrigin);
  page.on('dialog', (dialog) => dialog.accept());
  await page.goto(`${englishOrigin}/collections`);

  const selector = page.locator('#collection');
  const settings = page.getByRole('button', { name: 'Settings', exact: true });
  await expect(selector).toContainText('Default collection');
  await page.getByText('Manage collections', { exact: true }).click();
  const createToggle = page.getByRole('button', { name: 'New collection' });
  await expect(createToggle).toHaveAttribute('aria-expanded', 'false');
  await createToggle.focus();
  await createToggle.press('Enter');
  await expect(createToggle).toHaveAttribute('aria-expanded', 'true');
  await expect(page.getByLabel('Collection name').last()).toBeFocused();
  await page.getByLabel('Collection name').last().fill('Tram models');
  await page.getByLabel('Description').last().fill('Urban transport');
  await page.getByRole('button', { name: 'Create collection' }).click();
  await expect(selector).toContainText('Tram models');

  await settings.click();
  await page.getByLabel('Collection name').fill('Electric tram models');
  await page.getByLabel('Description').fill('');
  await page.getByRole('button', { name: 'Save collection' }).click();
  await expect(page.locator('.workspace > [role="status"]')).toContainText(
    'Collection details saved.',
  );
  expect(rows.find((row) => row.id === createdId)).toMatchObject({
    name: 'Electric tram models',
    description: null,
  });

  await page.getByRole('button', { name: 'Set as default' }).click();
  await expect(selector).toContainText('Electric tram models — Default collection');
  await selectSingleCollectionScope(page, defaultId);
  await expect(settings).toHaveAttribute('aria-expanded', 'false');
  await settings.click();
  await page.getByRole('button', { name: 'Archive collection' }).click();
  await expect(page.getByRole('button', { name: 'Restore collection' })).toBeVisible();
  await page.getByRole('button', { name: 'Restore collection' }).click();
  await page.getByRole('button', { name: 'Set as default' }).click();
  await expect(selector).toContainText('My Collection — Default collection');
  await selectSingleCollectionScope(page, createdId);
  await expect(selector).toContainText('Electric tram models');
  await expect(settings).toHaveAttribute('aria-expanded', 'false');
  await settings.click();
  await page.getByRole('button', { name: 'Delete collection' }).click();
  await expect(selector).toContainText('My Collection');
  await expect(selector).not.toContainText('Electric tram models');
  await expectNoHorizontalOverflow(page);
});

test('Pixel 7 Russian management keeps keyboard focus, localized state, and active-target boundaries', async ({
  page,
}) => {
  await page.setViewportSize({ width: 412, height: 915 });
  await mockCollectionManagement(page, russianOrigin);
  await page.goto(`${russianOrigin}/collections`);

  const selector = page.locator('#collection');
  await expect(selector).toContainText('Коллекция по умолчанию');
  await expect(selector).toContainText('В архиве');
  await page.getByText('Управление коллекциями', { exact: true }).click();
  const createToggle = page.getByRole('button', { name: 'Новая коллекция' });
  await createToggle.focus();
  await createToggle.press('Enter');
  await expect(page.getByLabel('Название коллекции').last()).toBeFocused();
  await page.getByRole('button', { name: 'Отмена' }).click();

  await page.getByRole('button', { name: 'Добавить вручную', exact: true }).click();
  await expect(page.locator('#quick-collection option')).toHaveCount(1);
  await expectNoHorizontalOverflow(page);
});
