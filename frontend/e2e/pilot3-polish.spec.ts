import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const origin = englishOrigin;
const collectionId = '22222222-2222-4222-8222-222222222222';
const itemId = '55555555-5555-4555-8555-555555555555';

async function mockCollectionWorkspace(page: Page, siteOrigin = origin): Promise<void> {
  await mockSharedAuthenticatedApis(page);
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'pilot3-csrf', url: siteOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: '11111111-1111-4111-8111-111111111111',
        email: 'pilot3@example.test',
        preferred_locale: siteOrigin === origin ? 'en' : 'ru',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: siteOrigin === origin ? 'My Collection' : 'Моя коллекция',
      }),
    }),
  );
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: collectionId,
          name: siteOrigin === origin ? 'My Collection' : 'Моя коллекция',
          description: null,
          is_default: true,
          slug: siteOrigin === origin ? 'my-collection' : 'моя-коллекция',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: 1,
          duplicate_count: 0,
        },
      ]),
    }),
  );
  await page.route('**/api/v1/collections/*/categories', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/collections/*/characteristics', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/collections/*/items**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: [
          {
            id: itemId,
            collection_id: collectionId,
            name: 'Photo pending model',
            lifecycle_status: 'owned',
            holding_role: 'collection',
            vehicle_type: null,
            prototype_brand: null,
            prototype_model: null,
            model_manufacturer: 'Synthetic Maker',
            model_number: 'P3-01',
            article_number: null,
            series: null,
            scale: '1:43',
            colour: null,
            colour_hex: null,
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
          },
        ],
        page: 1,
        page_size: 24,
        total: 1,
      }),
    }),
  );
}

test('mobile collection states expose intentional overflow and an accessible no-photo placeholder', async ({
  page,
}) => {
  await mockCollectionWorkspace(page);
  await page.goto(`${origin}/collections`);
  await page.getByRole('button', { name: 'Gallery' }).click();

  const stateTabs = page.getByTestId('collection-state-navigation');
  await expect(stateTabs).toBeVisible();
  const tabGeometry = await stateTabs.evaluate((element) => ({
    clientWidth: element.clientWidth,
    scrollWidth: element.scrollWidth,
  }));
  expect(tabGeometry.scrollWidth).toBeGreaterThanOrEqual(tabGeometry.clientWidth);
  if (tabGeometry.scrollWidth > tabGeometry.clientWidth) {
    await stateTabs.evaluate((element) => element.scrollTo({ left: element.scrollWidth }));
    expect(await stateTabs.evaluate((element) => element.scrollLeft)).toBeGreaterThan(0);
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth + 1),
  );
  expect(
    await stateTabs.evaluate(
      (element) => getComputedStyle(element.parentElement!, '::after').content,
    ),
  ).not.toBe('none');

  const collectionTab = page.getByRole('tab', { name: /Collection/ });
  await collectionTab.focus();
  await collectionTab.press('ArrowRight');
  await expect(page.getByRole('tab', { name: /Duplicates/ })).toHaveAttribute(
    'aria-selected',
    'true',
  );

  await collectionTab.click();
  await expect(page.getByRole('img', { name: 'No photo' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth),
  );
});

test('mobile drawer preserves page context and restores keyboard focus', async ({ page }) => {
  await mockCollectionWorkspace(page);
  await page.goto(`${origin}/collections`);
  const menu = page.getByRole('button', { name: 'Menu' });
  await menu.click();
  const drawer = page.getByRole('dialog', { name: 'Workspace navigation' });
  const box = await drawer.boundingBox();
  expect(box).not.toBeNull();
  expect(box!.width).toBeLessThan(page.viewportSize()!.width * 0.88);
  await expect(page.locator('.mobile-scrim')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(drawer).toBeHidden();
  await expect(menu).toBeFocused();
});

test('tablet shell uses the grouped drawer instead of compressing the desktop sidebar', async ({
  page,
}) => {
  await page.setViewportSize({ width: 768, height: 1024 });
  await mockCollectionWorkspace(page);
  await page.goto(`${origin}/collections`);

  await expect(page.locator('.app-sidebar')).toBeHidden();
  const menu = page.getByRole('button', { name: 'Menu' });
  await expect(menu).toBeVisible();
  await menu.click();

  const drawer = page.getByRole('dialog', { name: 'Workspace navigation' });
  await expect(drawer).toBeVisible();
  await expect(drawer.locator('.nav-group-label')).toHaveText([
    'Collection',
    'Catalogue',
    'Community',
    'Manage',
  ]);
  await expect(drawer.getByRole('link', { name: 'Account' })).toContainText('pilot3@example.test');
  await expect(drawer.getByRole('link', { name: 'Collections' })).toHaveAttribute(
    'aria-current',
    'page',
  );
});

test('Russian collection-state and no-photo strings fit the mobile workspace', async ({ page }) => {
  const ruOrigin = russianOrigin;
  await mockCollectionWorkspace(page, ruOrigin);
  await page.goto(`${ruOrigin}/collections`);
  await page.getByRole('button', { name: 'Галерея' }).click();
  await expect(page.getByRole('tab', { name: /Бывшие предметы/ })).toBeAttached();
  await expect(page.getByRole('img', { name: 'Нет фото' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth),
  );
});
