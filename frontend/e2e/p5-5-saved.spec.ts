import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const itemId = '55000000-0000-4000-8000-000000000055';
const savedId = '56000000-0000-4000-8000-000000000055';
const timestamp = '2026-09-23T10:00:00Z';
const owner = { handle: 'saved-owner', display_name: 'Saved Owner' };

test('a public Item can be privately saved, revisited, and removed', async ({ page }) => {
  await mockSavedFixture(page);
  await page.goto(`${englishOrigin}/u/saved-owner/items/${itemId}`);
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Bookmarked' })).toBeVisible();

  await page.goto(`${englishOrigin}/saved`);
  await expect(page.getByRole('heading', { name: 'Public saved model' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Public saved model' })).toBeVisible();
  await page.getByRole('button', { name: 'Remove from bookmarks', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'No bookmarks here yet' })).toBeVisible();
  await page.goto(`${englishOrigin}/u/saved-owner/items/${itemId}`);
  await expect(page.getByRole('button', { name: 'Save', exact: true })).toBeVisible();
});

test('privacy withdrawal produces a detail-free placeholder and republication restores it', async ({
  page,
}) => {
  const fixture = await mockSavedFixture(page, true);
  await page.goto(`${englishOrigin}/saved`);
  await expect(page.getByRole('heading', { name: 'Public saved model' })).toBeVisible();
  fixture.makePrivate();
  await page.reload();
  await expect(
    page.getByText('This content is currently unavailable.', { exact: true }),
  ).toBeVisible();
  await expect(page.getByText('Public saved model')).toHaveCount(0);
  await expect(page.getByText('Saved Owner')).toHaveCount(0);
  fixture.makePublic();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Public saved model' })).toBeVisible();
});

test('Saved is localized, responsive, and accessible', async ({ page }) => {
  await mockSavedFixture(page, true);
  await page.goto(`${russianOrigin}/saved`);
  await expect(page.getByRole('heading', { name: 'Закладки', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Экземпляры', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Убрать из закладок', exact: true })).toBeVisible();
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoHorizontalOverflow(page);
    await expectNoSeriousAxeViolations(page);
  }
});

test('Public item Save controls remain responsive and accessible', async ({ page }) => {
  await mockSavedFixture(page);
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await page.goto(`${englishOrigin}/u/saved-owner/items/${itemId}`);
    await expect(page.getByRole('button', { name: 'Save', exact: true })).toBeVisible();
    await expectNoHorizontalOverflow(page);
    await expectNoSeriousAxeViolations(page);
  }
});

async function mockSavedFixture(
  page: Page,
  initiallySaved = false,
): Promise<{
  makePrivate: () => void;
  makePublic: () => void;
}> {
  let saved = initiallySaved;
  let available = true;
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace(/^\/(?:en|ru)/u, '');
    const method = route.request().method();
    if (path === '/api/v1/auth/csrf') return route.fulfill(json({ code: 'ready' }));
    if (path === '/api/v1/auth/me') return route.fulfill(json(authUser));
    if (path === `/api/v1/public-profiles/saved-owner/items/${itemId}`) {
      return route.fulfill(
        available ? json(publicItem()) : error('PUBLIC_RESOURCE_NOT_FOUND', 404),
      );
    }
    if (path === `/api/v1/saved/items/saved-owner/${itemId}/state`) {
      return route.fulfill(
        available
          ? json({
              can_save: true,
              viewer_saved: saved,
              saved_id: saved ? savedId : null,
              reason: 'available',
            })
          : error('SAVED_TARGET_UNAVAILABLE', 404),
      );
    }
    if (path === `/api/v1/saved/items/saved-owner/${itemId}` && method === 'PUT') {
      if (!available) return route.fulfill(error('SAVED_TARGET_UNAVAILABLE', 404));
      saved = true;
      return route.fulfill(json({ saved_id: savedId, target_kind: 'item', viewer_saved: true }));
    }
    if (path === `/api/v1/saved/unified/public_content/${savedId}` && method === 'DELETE') {
      saved = false;
      return route.fulfill({ status: 204, body: '' });
    }
    if (path === '/api/v1/saved/unified' && method === 'GET') {
      return route.fulfill(json(savedPage(saved, available)));
    }
    return route.fulfill(error('UNMOCKED', 501));
  });
  return {
    makePrivate: () => {
      available = false;
    },
    makePublic: () => {
      available = true;
    },
  };
}

function publicItem() {
  return {
    public_id: itemId,
    name: 'Public saved model',
    description: 'Public description',
    vehicle_type: null,
    prototype_brand: null,
    prototype_model: null,
    model_manufacturer: 'Maker',
    model_number: null,
    article_number: null,
    series: null,
    scale: '1:43',
    colour: null,
    colour_hex: null,
    production_date: null,
    condition: null,
    catalogue: null,
    owner,
    collection: null,
  };
}

function savedPage(saved: boolean, available: boolean) {
  return {
    items: saved
      ? [
          {
            source: 'public_content',
            saved_id: savedId,
            saved_at: timestamp,
            target_kind: 'physical_item',
            available,
            can_remove: true,
            owner: available ? owner : null,
            collection: null,
            item: available ? publicItem() : null,
            post: null,
          },
        ]
      : [],
    next_cursor: null,
    total: saved ? 1 : 0,
    kind: 'all',
  };
}

const authUser = {
  id: '57000000-0000-4000-8000-000000000055',
  email: 'private-viewer@example.test',
  preferred_locale: 'en',
  preferred_currency: 'EUR',
  status: 'active',
  default_collection_id: '58000000-0000-4000-8000-000000000055',
  default_collection_name: 'Private collection',
  is_catalogue_reviewer: false,
};

const json = (body: unknown, status = 200) => ({
  status,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

const error = (code: string, status: number) =>
  json({ detail: { code, message: code, request_id: 'p5-5-e2e' } }, status);

async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const width = await page.evaluate(() => ({
    body: document.body.scrollWidth,
    view: innerWidth,
  }));
  expect(width.body).toBeLessThanOrEqual(width.view);
}

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  const results = await new AxeBuilder({ page }).analyze();
  expect(
    results.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
}
