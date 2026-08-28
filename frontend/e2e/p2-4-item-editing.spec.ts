import { expect, Page, test } from '@playwright/test';

import { englishOrigin } from './environment';

const collectionId = 'collection-p2-4';
const itemId = 'item-p2-4-authoritative';

const collection = {
  id: collectionId,
  name: 'My Collection',
  description: null,
  is_default: true,
  slug: 'my-collection',
  created_at: '2026-08-28T10:00:00Z',
  updated_at: '2026-08-28T10:00:00Z',
  archived_at: null,
  item_count: 0,
  duplicate_count: 0,
};

const item = {
  id: itemId,
  collection_id: collectionId,
  name: 'Quick captured model',
  lifecycle_status: 'owned',
  holding_role: 'collection',
  vehicle_type: null,
  prototype_brand: null,
  prototype_model: null,
  model_manufacturer: null,
  model_number: null,
  article_number: null,
  series: null,
  scale: null,
  colour: null,
  production_date: null,
  condition: null,
  category_id: null,
  description: null,
  private_notes: null,
  archived_at: null,
  deleted_at: null,
  purge_after: null,
  primary_media_id: null,
  primary_thumbnail_url: null,
  primary_thumbnail_expires_at: null,
};

async function mockWorkspace(page: Page, failFirstCreate = false): Promise<() => number> {
  let createAttempts = 0;
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'browser-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: 'owner-p2-4',
        email: 'collector@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'My Collection',
      }),
    }),
  );
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([collection]),
    }),
  );
  await page.route(`**/api/v1/collections/${collectionId}/items**`, async (route) => {
    if (route.request().method() === 'POST') {
      createAttempts += 1;
      if (failFirstCreate && createAttempts === 1) {
        await route.fulfill({
          status: 503,
          contentType: 'application/json',
          body: '{"detail":{"code":"SYNTHETIC_RETRY"}}',
        });
      } else {
        await route.fulfill({
          status: 201,
          contentType: 'application/json',
          body: JSON.stringify(item),
        });
      }
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[],"page":1,"page_size":24,"total":0}',
    });
  });
  for (const path of [
    `**/api/v1/collections/${collectionId}/categories`,
    `**/api/v1/collections/${collectionId}/characteristics`,
    `**/api/v1/items/${itemId}/characteristics`,
    `**/api/v1/items/${itemId}/packaging`,
    `**/api/v1/items/${itemId}/valuations`,
    `**/api/v1/items/${itemId}/dispositions`,
    `**/api/v1/items/${itemId}/custom-events`,
    `**/api/v1/items/${itemId}/timeline`,
    `**/api/v1/items/${itemId}/media`,
  ]) {
    await page.route(path, (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
    );
  }
  await page.route(`**/api/v1/items/${itemId}/acquisition`, (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: 'null' }),
  );
  await page.route(`**/api/v1/items/${itemId}`, (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(item) }),
  );
  return () => createAttempts;
}

async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const dimensions = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }));
  expect(dimensions.scrollWidth).toBeLessThanOrEqual(dimensions.clientWidth + 1);
}

test('P2.4 Quick Add shows a local error, retains its draft, and retries to the returned item id', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  const attempts = await mockWorkspace(page, true);
  await page.goto(`${englishOrigin}/collections`);

  const trigger = page.getByRole('button', { name: 'Quick Add' });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Add an item' });
  const name = dialog.getByLabel('Item name');
  await expect(name).toBeFocused();
  await name.fill('Quick captured model');
  await dialog.getByRole('button', { name: 'Save and add details' }).click();

  await expect(dialog.getByRole('alert')).toHaveText('Could not save the item.');
  await expect(name).toHaveValue('Quick captured model');
  await dialog.getByRole('button', { name: 'Save and add details' }).click();

  await expect(page).toHaveURL(`${englishOrigin}/items/${itemId}`);
  await expect(page.getByRole('heading', { name: 'Quick captured model' })).toBeVisible();
  expect(attempts()).toBe(2);
  await expectNoHorizontalOverflow(page);
});

test('P2.4 Quick Add keeps phone focus contained and returns it after Escape', async ({ page }) => {
  await mockWorkspace(page);
  await page.goto(`${englishOrigin}/collections`);

  const trigger = page.getByRole('button', { name: 'Quick Add' });
  await trigger.focus();
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Add an item' });
  await expect(dialog.getByLabel('Item name')).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(dialog.getByLabel('Target collection')).toBeFocused();
  await expectNoHorizontalOverflow(page);

  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(trigger).toBeFocused();
});
