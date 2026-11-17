import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const collectionId = '41000000-0000-4000-8000-000000000043';
const itemId = '42000000-0000-4000-8000-000000000043';
const timestamp = '2026-09-18T10:00:00Z';

const owner = { handle: 'collector-43', display_name: 'Collector 43' };
const catalogueImage = {
  media_id: '43000000-0000-4000-8000-000000000043',
  url: 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="640" height="400"%3E%3Crect width="100%25" height="100%25" fill="%23ded8ca"/%3E%3C/svg%3E',
  url_expires_at: timestamp,
  media_type: 'image/webp',
  width: 640,
  height: 400,
  view_type: 'general',
  content_kind: 'prototype_illustration',
  prototype_granularity: 'exact_modification',
  alt_text: 'ВАЗ-2101 prototype illustration',
  attribution_required: false,
  public_attribution: null,
};
const publicItem = {
  public_id: itemId,
  name: 'ВАЗ-2101',
  description: 'Public model description',
  vehicle_type: 'Passenger car',
  prototype_brand: 'ВАЗ',
  prototype_model: '2101',
  model_manufacturer: 'Тантал',
  model_number: 'A9',
  article_number: null,
  series: 'Numbered',
  scale: '1:43',
  colour: 'Red',
  colour_hex: '#AA0000',
  production_date: null,
  condition: 'excellent',
  catalogue: {
    name: 'ВАЗ-2101',
    manufacturer: 'Тантал',
    brand: 'ВАЗ',
    series: null,
    scale: '1:43',
    primary_image: catalogueImage,
  },
};

test('owner changes Collection visibility and opens the effective public preview', async ({
  page,
}) => {
  await mockSharedAuthenticatedApis(page);
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p4-3-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '40000000-0000-4000-8000-000000000043',
        email: 'private-owner@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'Display cabinet',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/public-profile', (route) =>
    route.fulfill(
      json({
        ...owner,
        bio: null,
        location: null,
        interests: [],
        links: [],
        joined_at: timestamp,
        status: 'active',
        updated_at: timestamp,
      }),
    ),
  );
  const collection = {
    id: collectionId,
    name: 'Display cabinet',
    description: 'Selected public models',
    is_default: true,
    slug: 'display-cabinet',
    created_at: timestamp,
    updated_at: timestamp,
    archived_at: null,
    visibility: 'private',
    item_count: 1,
    duplicate_count: 0,
  };
  await page.route('**/api/v1/collections', (route) => route.fulfill(json([collection])));
  await page.route('**/api/v1/collections/*/items**', (route) =>
    route.fulfill(json({ items: [], page: 1, page_size: 24, total: 0 })),
  );
  await page.route('**/api/v1/collections/*/categories', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/collections/*/characteristics', (route) => route.fulfill(json([])));
  let visibility = 'private';
  await page.route(`**/api/v1/privacy/collections/${collectionId}/showcase`, (route) =>
    route.fulfill(
      json({
        visibility,
        effectively_public: visibility === 'public',
        reason: visibility === 'public' ? 'public_eligible' : 'resource_private',
        updated_at: visibility === 'public' ? '2026-09-18T10:01:00Z' : timestamp,
        image_mode: 'catalogue_only',
        slug: collection.slug,
        profile_handle: owner.handle,
        public_item_count: 1,
        private_item_count: 0,
        selected_photo_item_count: 0,
        active_share_link_count: 0,
      }),
    ),
  );
  await page.route(`**/api/v1/privacy/collections/${collectionId}`, async (route) => {
    if (route.request().method() === 'PUT') visibility = 'public';
    await route.fulfill(
      json({
        visibility,
        effectively_public: visibility === 'public',
        reason: visibility === 'public' ? 'public_eligible' : 'resource_private',
        updated_at: visibility === 'public' ? '2026-09-18T10:01:00Z' : timestamp,
      }),
    );
  });
  await page.route(
    '**/api/v1/public-profiles/collector-43/collections/display-cabinet**',
    (route) =>
      route.fulfill(
        json({
          slug: 'display-cabinet',
          name: 'Display cabinet',
          description: 'Selected public models',
          owner,
          items: [publicItem],
          page: 1,
          page_size: 24,
          total: 1,
        }),
      ),
  );

  await page.goto(`${englishOrigin}/collections`);
  await page.getByText('Manage collections', { exact: true }).click();
  await page.getByRole('button', { name: 'Settings' }).click();
  await page.getByLabel('Visibility', { exact: true }).selectOption('public');
  await page.getByRole('button', { name: 'Save showcase settings' }).click();
  const preview = page.getByRole('link', { name: 'View as a visitor' });
  await expect(preview).toBeVisible();
  await preview.click();
  await expect(page.getByRole('heading', { name: 'Display cabinet' })).toBeVisible();
  await expect(page.locator('#main-content').getByText('private-owner@example.test')).toHaveCount(
    0,
  );
});

test('anonymous RU public views stay allowlisted, responsive, accessible, and hide private parents/media', async ({
  page,
}) => {
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: error('AUTH_SESSION_EXPIRED'),
    }),
  );
  let available = true;
  let privateMediaRequests = 0;
  await page.route('**/api/v1/items/*/media**', async (route) => {
    privateMediaRequests += 1;
    await route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: error('AUTH_REQUIRED'),
    });
  });
  await page.route(
    '**/api/v1/public-profiles/collector-43/collections/display-cabinet**',
    (route) =>
      route.fulfill(
        available
          ? json({
              slug: 'display-cabinet',
              name: 'Display cabinet',
              description: 'Selected public models',
              owner,
              items: [publicItem],
              page: 1,
              page_size: 24,
              total: 1,
            })
          : {
              status: 404,
              contentType: 'application/json',
              body: error('PUBLIC_RESOURCE_NOT_FOUND'),
            },
      ),
  );
  await page.route(`**/api/v1/public-profiles/collector-43/items/${itemId}`, (route) =>
    route.fulfill(json({ ...publicItem, owner, collection: null })),
  );

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/u/collector-43/collections/display-cabinet`);
  await expect(page.getByText('Публичная коллекция')).toBeVisible();
  await expect(page.getByRole('img', { name: catalogueImage.alt_text })).toBeVisible();
  await expect(page.getByText('PRIVATE NOTE')).toHaveCount(0);
  await expectNoOverflow(page);
  await expectNoSeriousAxeViolations(page);
  for (const viewport of [
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('link', { name: /ВАЗ-2101/u }).click();
  await expect(page.getByRole('heading', { name: 'ВАЗ-2101' })).toBeVisible();
  await expect(page.getByText('Private shelf')).toHaveCount(0);
  await expect(page.getByText('цена', { exact: false })).toHaveCount(0);
  expect(privateMediaRequests).toBe(0);
  await expectNoOverflow(page);

  available = false;
  await page.goto(`${russianOrigin}/u/collector-43/collections/display-cabinet`);
  await expect(
    page.getByRole('heading', { name: 'Эта публичная коллекция недоступна' }),
  ).toBeVisible();
});

function json(body: unknown, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}

function error(code: string): string {
  return JSON.stringify({ detail: { code } });
}

async function expectNoOverflow(page: Page): Promise<void> {
  const widths = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(widths.scroll).toBeLessThanOrEqual(widths.client + 1);
}

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    result.violations
      .filter((violation) => violation.impact === 'serious' || violation.impact === 'critical')
      .map((violation) => violation.id),
  ).toEqual([]);
}
