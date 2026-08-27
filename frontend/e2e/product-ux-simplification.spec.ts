import { expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import path from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const ownerId = '10000000-0000-4000-8000-000000000001';
const collectionId = '20000000-0000-4000-8000-000000000001';
const extraCollectionId = '20000000-0000-4000-8000-000000000002';
const itemId = '30000000-0000-4000-8000-000000000001';
const noPhotoItemId = '30000000-0000-4000-8000-000000000002';
const soldItemId = '30000000-0000-4000-8000-000000000003';
const screenshotDirectory = path.resolve(
  process.cwd(),
  '../artifacts/ui-review/product-ux-simplification',
);

const historicalDate = (displayText: string) => ({
  start: '1986-01-01',
  end: '1986-12-31',
  precision: 'year',
  display_text: displayText,
});

function syntheticItem(id: string, options: { photos?: boolean; sold?: boolean } = {}) {
  return {
    id,
    collection_id: collectionId,
    name: options.sold ? 'Former synthetic estate model' : 'Synthetic collector model A14',
    lifecycle_status: options.sold ? 'sold' : 'owned',
    holding_role: 'collection',
    vehicle_type: 'Passenger car',
    prototype_brand: 'Example Works',
    prototype_model: 'Model 14',
    model_manufacturer: 'Synthetic Miniatures',
    model_number: options.sold ? 'F-07' : 'A14',
    article_number: options.sold ? null : 'ART-014',
    series: 'Museum line',
    scale: '1:43',
    colour: options.sold ? 'Ivory with specialist trim' : 'Green',
    production_date: historicalDate(options.sold ? 'late 1984' : '1986'),
    condition: 'excellent',
    category_id: '40000000-0000-4000-8000-000000000001',
    description:
      'A safe synthetic record used to review the collector-facing hierarchy without private source data.',
    private_notes:
      'Private synthetic note: inspect the casting variation and preserve its provenance card.',
    archived_at: null,
    deleted_at: null,
    purge_after: null,
    primary_media_id: options.photos ? '50000000-0000-4000-8000-000000000001' : null,
    primary_thumbnail_url: options.photos ? photoUrl(1) : null,
    primary_thumbnail_expires_at: options.photos ? '2099-01-01T00:00:00Z' : null,
  };
}

function gatewayOrigin(localeOrigin = englishOrigin): string {
  return new URL(localeOrigin).origin;
}

function photoUrl(index: number, localeOrigin = englishOrigin): string {
  return `${gatewayOrigin(localeOrigin)}/synthetic-photo-${index}.svg`;
}

function media(localeOrigin = englishOrigin) {
  return [1, 2, 3].map((index) => ({
    id: `50000000-0000-4000-8000-00000000000${index}`,
    collection_item_id: itemId,
    original_filename: `synthetic-${index}.png`,
    declared_media_type: 'image/png',
    detected_media_type: 'image/png',
    byte_size: 1024,
    width: 1200,
    height: 800,
    processing_status: 'ready',
    error_code: null,
    photo_type: index === 1 ? 'general' : index === 2 ? 'side' : 'packaging',
    sort_order: index - 1,
    is_primary: index === 1,
    upload_expires_at: '2099-01-01T00:00:00Z',
    derivatives: ['thumbnail', 'gallery', 'detail'].map((kind) => ({
      kind,
      media_type: 'image/svg+xml',
      byte_size: 1024,
      width: 1200,
      height: 800,
      url: photoUrl(index, localeOrigin),
      url_expires_at: '2099-01-01T00:00:00Z',
    })),
  }));
}

async function mockAuthenticatedWorkspace(page: Page, localeOrigin = englishOrigin): Promise<void> {
  const isRussian = localeOrigin === russianOrigin;
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'product-ux-csrf', url: localeOrigin }]);
  await page.route('**/synthetic-photo-*.svg', async (route) => {
    const index = Number(new URL(route.request().url()).pathname.match(/(\d+)\.svg$/)?.[1] ?? 1);
    const colours = ['#315b4a', '#7f392f', '#b69a63'];
    await route.fulfill({
      status: 200,
      contentType: 'image/svg+xml',
      body: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 800"><rect width="1200" height="800" fill="#e8e4d9"/><rect x="120" y="520" width="960" height="24" rx="12" fill="#b8ae9d"/><path d="M220 500h760l-75-180-190-90H470L330 350z" fill="${colours[index - 1]}"/><circle cx="390" cy="510" r="74" fill="#222"/><circle cx="810" cy="510" r="74" fill="#222"/><circle cx="390" cy="510" r="34" fill="#c9c2b7"/><circle cx="810" cy="510" r="34" fill="#c9c2b7"/><path d="M465 265h230l150 72H390z" fill="#b6c9c9" opacity=".8"/></svg>`,
    });
  });
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: ownerId,
        email: 'synthetic-collector@example.test',
        preferred_locale: isRussian ? 'ru' : 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: isRussian ? 'Моя коллекция' : 'My Collection',
      }),
    }),
  );
  await page.route('**/api/v1/collections**', async (route) => {
    const url = new URL(route.request().url());
    if (/\/collections\/[^/]+\/items$/.test(url.pathname)) {
      const targetCollectionId = url.pathname.split('/')[4];
      const items =
        targetCollectionId === extraCollectionId
          ? []
          : url.searchParams.get('view') === 'former'
            ? [syntheticItem(soldItemId, { sold: true })]
            : [syntheticItem(itemId, { photos: true }), syntheticItem(noPhotoItemId)];
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items, page: 1, page_size: 24, total: items.length }),
      });
      return;
    }
    if (/\/collections\/[^/]+\/categories$/.test(url.pathname)) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: '40000000-0000-4000-8000-000000000001',
            collection_id: collectionId,
            name: 'Reference series',
            sort_order: 0,
            is_active: true,
          },
        ]),
      });
      return;
    }
    if (/\/collections\/[^/]+\/characteristics$/.test(url.pathname)) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: '60000000-0000-4000-8000-000000000001',
            collection_id: collectionId,
            name: 'Factory marking',
            value_type: 'text',
            options: null,
            sort_order: 0,
            is_active: true,
          },
        ]),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: collectionId,
          name: isRussian ? 'Моя коллекция' : 'My Collection',
          description: 'Synthetic visual-review collection',
          is_default: true,
          item_count: 2,
          duplicate_count: 0,
        },
        {
          id: extraCollectionId,
          name: isRussian ? 'Пустая тематическая коллекция' : 'Empty theme collection',
          description: null,
          is_default: false,
          item_count: 0,
          duplicate_count: 0,
        },
      ]),
    });
  });
  await page.route('**/api/v1/items/**', async (route) => {
    const url = new URL(route.request().url());
    const id = url.pathname.split('/')[4];
    const nested = url.pathname.split('/')[5];
    if (nested === 'characteristics') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          { definition_id: '60000000-0000-4000-8000-000000000001', value: 'Raised base mark' },
        ]),
      });
      return;
    }
    if (nested === 'valuations') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: '70000000-0000-4000-8000-000000000001',
            collection_item_id: id,
            date: historicalDate('2026'),
            amount: '125.00',
            currency: 'EUR',
            source: 'Synthetic appraisal',
            notes: null,
            supersedes_valuation_id: null,
            voided_at: null,
            void_reason: null,
            created_at: '2026-01-02T00:00:00Z',
            is_current: true,
          },
        ]),
      });
      return;
    }
    if (nested === 'dispositions') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          id === soldItemId
            ? [
                {
                  id: '80000000-0000-4000-8000-000000000001',
                  collection_item_id: id,
                  kind: 'sale',
                  date: historicalDate('2024'),
                  amount: null,
                  currency: null,
                  counterparty: 'Synthetic collector fair',
                  channel: null,
                  notes: null,
                  prior_holding_role: 'collection',
                  correction_of_id: null,
                  voided_at: null,
                  void_reason: null,
                  created_at: '2024-01-02T00:00:00Z',
                },
              ]
            : [],
        ),
      });
      return;
    }
    if (nested === 'custom-events') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: '90000000-0000-4000-8000-000000000001',
            collection_item_id: id,
            event_type: 'provenance',
            date: historicalDate('circa 1995'),
            title: 'Provenance recorded',
            notes: 'Synthetic ownership note for layout review.',
            created_at: '2026-01-01T00:00:00Z',
            updated_at: '2026-01-01T00:00:00Z',
          },
        ]),
      });
      return;
    }
    if (nested === 'acquisition') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 'a0000000-0000-4000-8000-000000000001',
          collection_item_id: id,
          acquisition_type: 'purchase',
          date: historicalDate('March 2011'),
          seller_name: 'Synthetic specialist shop',
          source: 'Collector fair',
          price: '42.00',
          currency: 'EUR',
          notes: null,
        }),
      });
      return;
    }
    if (nested === 'packaging') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 'b0000000-0000-4000-8000-000000000001',
          collection_item_id: id,
          status: 'present',
          description: 'Original box with insert and dated stamp',
          acquired_date: null,
          seller_name: null,
          source: null,
          acquisition_price: null,
          currency: null,
          notes: null,
        }),
      });
      return;
    }
    if (nested === 'media') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(id === itemId ? media(localeOrigin) : []),
      });
      return;
    }
    const item =
      id === soldItemId
        ? syntheticItem(soldItemId, { sold: true })
        : id === noPhotoItemId
          ? syntheticItem(noPhotoItemId)
          : syntheticItem(itemId, { photos: true });
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(item),
    });
  });
  await page.route('**/api/v1/imports', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/exports', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
}

async function capture(page: Page, filename: string): Promise<void> {
  if (process.env['SMC_CAPTURE_PRODUCT_UX'] !== '1') return;
  await mkdir(screenshotDirectory, { recursive: true });
  await page.screenshot({ path: path.join(screenshotDirectory, filename), fullPage: true });
}

async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const dimensions = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }));
  expect(dimensions.scrollWidth).toBeLessThanOrEqual(dimensions.clientWidth + 1);
}

test('unified record exposes collector facts without permanent technical tabs', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mockAuthenticatedWorkspace(page);
  await page.goto(`${englishOrigin}/items/${itemId}`);

  await expect(page.getByRole('heading', { name: 'Synthetic collector model A14' })).toBeVisible();
  await expect(page.getByText('Synthetic specialist shop')).toBeVisible();
  await expect(page.getByText('Original box with insert and dated stamp')).toBeVisible();
  await expect(page.getByText('Raised base mark')).toBeVisible();
  await expect(page.getByRole('tab')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Manage photos' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Add event' })).toHaveCount(1);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'item-with-photos-1440.png');

  await page.setViewportSize({ width: 1920, height: 1080 });
  await capture(page, 'item-with-photos-1920.png');

  await page.setViewportSize({ width: 900, height: 900 });
  await expectNoHorizontalOverflow(page);
});

test('empty-gallery and sold records remain clear', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mockAuthenticatedWorkspace(page);

  await page.goto(`${englishOrigin}/items/${noPhotoItemId}`);
  await expect(page.getByRole('img', { name: 'No photo' })).toBeVisible();
  await capture(page, 'item-no-photos-1440.png');

  await page.goto(`${englishOrigin}/items/${soldItemId}`);
  await expect(page.getByText('Sold', { exact: true })).toBeVisible();
  await expect(page.getByText('Synthetic collector fair')).toBeVisible();
  await capture(page, 'item-sold-1440.png');
});

test('collection gallery prioritises identity and settings progressively disclose schema tools', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mockAuthenticatedWorkspace(page);
  await page.goto(`${englishOrigin}/collections`);

  await expect(page.locator('.item-card')).toHaveCount(2);
  await expect(page.getByText('Green', { exact: true }).first()).toBeVisible();
  await expect(page.getByText('1986', { exact: true }).first()).toBeVisible();
  await expect(page.getByLabel('More item actions')).toHaveCount(2);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'collections-gallery-1440.png');

  await page.getByLabel('Collection').selectOption(extraCollectionId);
  await page.getByRole('button', { name: 'Settings' }).click();
  await expect(page.getByText('Advanced', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Delete collection' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Custom characteristics' })).toBeHidden();
  await capture(page, 'collection-settings-1440.png');
});

test('human export and portable backup are distinct choices', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mockAuthenticatedWorkspace(page);
  await page.goto(`${englishOrigin}/transfers`);
  await page.getByRole('button', { name: 'Export data' }).click();

  await expect(page.getByText('Human-readable XLSX', { exact: true })).toBeVisible();
  await expect(page.getByText('Full backup / portable backup ZIP', { exact: true })).toBeVisible();
  await expect(page.getByRole('radio', { name: /Human-readable XLSX/ })).toBeChecked();
  await capture(page, 'export-1440.png');
});

test('Russian registration only asks for email and password', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: '{"detail":{"code":"AUTH_SESSION_EXPIRED"}}',
    }),
  );
  await page.goto(`${russianOrigin}/register`);
  await expect(page.locator('form input')).toHaveCount(2);
  await expect(page.getByLabel('Электронная почта')).toBeVisible();
  await expect(page.getByLabel('Пароль')).toBeVisible();
  await capture(page, 'register-ru-1440.png');
});

test('unified collector flows remain compact on Pixel 7', async ({ page }) => {
  await mockAuthenticatedWorkspace(page);

  await page.goto(`${englishOrigin}/items/${itemId}`);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'item-with-photos-mobile.png');

  await page.goto(`${englishOrigin}/items/${noPhotoItemId}`);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'item-no-photos-mobile.png');

  await page.goto(`${englishOrigin}/collections`);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'collections-gallery-mobile.png');

  await page.getByLabel('Collection').selectOption(extraCollectionId);
  await page.getByRole('button', { name: 'Settings' }).click();
  await expectNoHorizontalOverflow(page);
  await capture(page, 'collection-settings-mobile.png');

  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: '{"detail":{"code":"AUTH_SESSION_EXPIRED"}}',
    }),
  );
  await page.goto(`${russianOrigin}/register`);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'register-ru-mobile.png');
});
