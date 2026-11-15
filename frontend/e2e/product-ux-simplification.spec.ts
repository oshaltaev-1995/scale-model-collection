import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis, selectSingleCollectionScope } from './api-fixtures';
import { mkdir } from 'node:fs/promises';
import path from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const ownerId = '10000000-0000-4000-8000-000000000001';
const collectionId = '20000000-0000-4000-8000-000000000001';
const extraCollectionId = '20000000-0000-4000-8000-000000000002';
const itemId = '30000000-0000-4000-8000-000000000001';
const noPhotoItemId = '30000000-0000-4000-8000-000000000002';
const soldItemId = '30000000-0000-4000-8000-000000000003';
const shortTitleItemId = '30000000-0000-4000-8000-000000000004';
const cabinetCapture = process.env['SMC_CAPTURE_COLLECTOR_CABINET'] === '1';
const cabinetCorrectionCapture = process.env['SMC_CAPTURE_COLLECTOR_CABINET_CORRECTION'] === '1';
const cabinetFinalCleanupCapture =
  process.env['SMC_CAPTURE_COLLECTOR_CABINET_FINAL_CLEANUP'] === '1';
const cabinetUiFreezeCapture = process.env['SMC_CAPTURE_COLLECTOR_CABINET_UI_FREEZE'] === '1';
const screenshotDirectory = path.resolve(
  process.cwd(),
  cabinetUiFreezeCapture
    ? '../artifacts/ui-review/collector-cabinet-ui-freeze'
    : cabinetFinalCleanupCapture
      ? '../artifacts/ui-review/collector-cabinet-final-cleanup'
      : cabinetCorrectionCapture
        ? '../artifacts/ui-review/collector-cabinet-correction'
        : cabinetCapture
          ? '../artifacts/ui-review/collector-cabinet'
          : '../artifacts/ui-review/product-ux-simplification',
);

const historicalDate = (displayText: string) => ({
  start: '1986-01-01',
  end: '1986-12-31',
  precision: 'year',
  display_text: displayText,
});

function syntheticItem(
  id: string,
  options: { photos?: boolean; russian?: boolean; shortTitle?: boolean; sold?: boolean } = {},
) {
  return {
    id,
    collection_id: collectionId,
    name: options.sold
      ? options.russian
        ? 'Бывшая коллекционная модель специальной серии'
        : 'Former synthetic estate model'
      : options.shortTitle
        ? options.russian
          ? 'ГАЗ-24 «Волга»'
          : 'GAZ-24 Volga'
        : options.russian
          ? 'ГАЗ-24 «Волга»: коллекционная модель специальной серии'
          : 'Synthetic collector model A14',
    lifecycle_status: options.sold ? 'sold' : 'owned',
    holding_role: 'collection',
    vehicle_type: options.shortTitle ? null : 'Passenger car',
    prototype_brand: options.shortTitle ? null : 'Example Works',
    prototype_model: options.shortTitle ? null : 'Model 14',
    model_manufacturer: 'Synthetic Miniatures',
    model_number: options.sold ? 'F-07' : 'A14',
    article_number: options.sold ? null : 'ART-014',
    series: options.shortTitle ? null : 'Museum line',
    scale: '1:43',
    colour: options.sold ? 'Ivory with specialist trim' : 'Green',
    colour_hex: null,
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
  const dimensions = [
    { width: 1200, height: 800 },
    { width: 800, height: 1200 },
    { width: 900, height: 900 },
  ];
  return [1, 2, 3].map((index) => ({
    id: `50000000-0000-4000-8000-00000000000${index}`,
    collection_item_id: itemId,
    original_filename: `synthetic-${index}.png`,
    declared_media_type: 'image/png',
    detected_media_type: 'image/png',
    byte_size: 1024,
    width: dimensions[index - 1].width,
    height: dimensions[index - 1].height,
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
      width: dimensions[index - 1].width,
      height: dimensions[index - 1].height,
      url: photoUrl(index, localeOrigin),
      url_expires_at: '2099-01-01T00:00:00Z',
    })),
  }));
}

function analyticsReport() {
  const emptyDistribution = { values: [], unknown_count: 0, other_count: 0 };
  return {
    scope: { kind: 'all', collection_id: null, collection_name: null },
    filters: { period: 'year', valuation_scope: 'curated' },
    overview: {
      state: {
        curated: 12,
        duplicates: 2,
        sold: 3,
        exchanged: 1,
        gifted: 1,
        lost: 0,
        disposed: 0,
        archived: 2,
      },
      wishlist: { scope: 'user', active: 4, high_priority: 1, fulfilled: 2, dismissed: 1 },
    },
    acquisitions: {
      recorded_count: 15,
      by_type: [
        { key: 'purchase', count: 10 },
        { key: 'gift', count: 5 },
      ],
      by_period: [
        { period: '2025', count: 4 },
        { period: '2026', count: 8 },
      ],
      insufficient_date_count: 3,
      purchase_spending: [
        { currency: 'EUR', amount: '310.00' },
        { currency: 'RUB', amount: '2400.00' },
      ],
      purchase_spending_by_period: [],
      undated_purchase_spending: [],
      purchases_without_recorded_price: 2,
      sellers: emptyDistribution,
      sources: emptyDistribution,
    },
    dispositions: {
      recorded_count: 5,
      by_type: [{ key: 'sale', count: 3 }],
      by_period: [],
      insufficient_date_count: 1,
      sale_proceeds: [{ currency: 'EUR', amount: '90.00' }],
      sale_proceeds_by_period: [],
      undated_sale_proceeds: [],
      sales_without_recorded_proceeds: 1,
    },
    composition: {
      manufacturers: {
        values: [{ key: 'Synthetic Miniatures', count: 7 }],
        unknown_count: 2,
        other_count: 0,
      },
      scales: { values: [{ key: '1:43', count: 8 }], unknown_count: 1, other_count: 0 },
      vehicle_types: emptyDistribution,
      conditions: emptyDistribution,
      holding_roles: emptyDistribution,
      lifecycles: emptyDistribution,
      collections: [{ key: 'My Collection', count: 17 }],
      categories: [
        {
          collection_id: collectionId,
          collection_name: 'My Collection',
          category_id: 'category-a',
          category_name: 'Reference series',
          count: 4,
        },
      ],
    },
    valuations: {
      scope: 'curated',
      current: {
        totals: [
          { currency: 'EUR', amount: '850.00' },
          { currency: 'RUB', amount: '9200.00' },
        ],
        valued_item_count: 9,
        valued_items_by_currency: [],
        insufficient_date_current: [],
        insufficient_date_item_count: 1,
      },
      trend: [{ period: '2026', currency: 'EUR', amount: '850.00' }],
      trend_item_counts: [{ period: '2026', currency: 'EUR', count: 9 }],
    },
    history: { custom_events_by_type: [] },
  };
}

async function mockAuthenticatedWorkspace(page: Page, localeOrigin = englishOrigin): Promise<void> {
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({
      status: 501,
      contentType: 'application/json',
      body: '{"detail":"unmocked product UX fixture request"}',
    }),
  );
  await mockSharedAuthenticatedApis(page);
  const isRussian = localeOrigin === russianOrigin;
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'product-ux-csrf', url: localeOrigin }]);
  await page.route('**/synthetic-photo-*.svg', async (route) => {
    const index = Number(new URL(route.request().url()).pathname.match(/(\d+)\.svg$/)?.[1] ?? 1);
    const colours = ['#315b4a', '#7f392f', '#b69a63'];
    const dimensions = [
      { width: 1200, height: 800 },
      { width: 800, height: 1200 },
      { width: 900, height: 900 },
    ][index - 1];
    await route.fulfill({
      status: 200,
      contentType: 'image/svg+xml',
      body: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${dimensions.width} ${dimensions.height}"><rect width="${dimensions.width}" height="${dimensions.height}" fill="#e8e4d9"/><g transform="translate(${(dimensions.width - 720) / 2} ${(dimensions.height - 480) / 2}) scale(.6)"><rect x="120" y="520" width="960" height="24" rx="12" fill="#b8ae9d"/><path d="M220 500h760l-75-180-190-90H470L330 350z" fill="${colours[index - 1]}"/><circle cx="390" cy="510" r="74" fill="#222"/><circle cx="810" cy="510" r="74" fill="#222"/><circle cx="390" cy="510" r="34" fill="#c9c2b7"/><circle cx="810" cy="510" r="34" fill="#c9c2b7"/><path d="M465 265h230l150 72H390z" fill="#b6c9c9" opacity=".8"/></g></svg>`,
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
  await page.route('**/api/v1/search/items**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: [
          {
            id: itemId,
            collection_id: collectionId,
            collection_name: isRussian ? 'Моя коллекция' : 'My Collection',
            name: 'Synthetic collector model A14',
            model_manufacturer: 'Synthetic Miniatures',
            model_number: 'A14',
            article_number: 'ART-014',
            scale: '1:43',
            holding_role: 'collection',
            lifecycle_status: 'owned',
            archived_at: null,
            primary_thumbnail_url: photoUrl(1, localeOrigin),
            primary_thumbnail_expires_at: '2099-01-01T00:00:00Z',
          },
        ],
        page: 1,
        page_size: 12,
        total: 1,
      }),
    }),
  );
  await page.route('**/api/v1/wishlist**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: [
          {
            id: 'c0000000-0000-4000-8000-000000000001',
            name: 'Wanted synthetic touring model',
            manufacturer: 'Synthetic Miniatures',
            model_number: 'T-21',
            article_number: null,
            scale: '1:43',
            desired_variant: 'Deep green',
            desired_condition: 'excellent',
            maximum_price: '150.00',
            currency: 'EUR',
            priority: 'high',
            notes: 'Look for an intact presentation box.',
            target_collection_id: collectionId,
            state: 'active',
            fulfilled_at: null,
            fulfilled_collection_item_id: null,
            dismissed_at: null,
            created_at: '2026-01-01T00:00:00Z',
            updated_at: '2026-01-01T00:00:00Z',
          },
        ],
        page: 1,
        page_size: 24,
        total: 1,
      }),
    }),
  );
  await page.route('**/api/v1/analytics/summary**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(analyticsReport()),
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
            ? [syntheticItem(soldItemId, { russian: isRussian, sold: true })]
            : [
                syntheticItem(itemId, { photos: true, russian: isRussian }),
                syntheticItem(noPhotoItemId, { russian: isRussian }),
              ];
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
          slug: isRussian ? 'моя-коллекция' : 'my-collection',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: 2,
          duplicate_count: 0,
        },
        {
          id: extraCollectionId,
          name: isRussian ? 'Пустая тематическая коллекция' : 'Empty theme collection',
          description: null,
          is_default: false,
          slug: isRussian ? 'пустая-тематическая-коллекция' : 'empty-theme-collection',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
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
    if (nested === 'catalogue-suggestions') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ state: 'unlinked', suggestions: [] }),
      });
      return;
    }
    if (nested === 'characteristics') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          id === shortTitleItemId
            ? []
            : [
                {
                  definition_id: '60000000-0000-4000-8000-000000000001',
                  value: 'Raised base mark',
                },
              ],
        ),
      });
      return;
    }
    if (nested === 'valuations') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          id === shortTitleItemId
            ? []
            : [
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
              ],
        ),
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
        body: JSON.stringify(
          id === shortTitleItemId
            ? []
            : [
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
              ],
        ),
      });
      return;
    }
    if (nested === 'timeline') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          id === shortTitleItemId
            ? []
            : [
                {
                  kind: 'custom_event',
                  source_id: '90000000-0000-4000-8000-000000000001',
                  event_type: 'provenance',
                  date: historicalDate('circa 1995'),
                  status: 'active',
                  title: 'Provenance recorded',
                  notes: 'Synthetic ownership note for layout review.',
                  amount: null,
                  currency: null,
                  created_at: '2026-01-01T00:00:00Z',
                },
                {
                  kind: 'valuation',
                  source_id: '70000000-0000-4000-8000-000000000001',
                  event_type: 'valuation',
                  date: historicalDate('2026'),
                  status: 'active',
                  title: 'Synthetic appraisal',
                  notes: null,
                  amount: '125.00',
                  currency: 'EUR',
                  created_at: '2026-01-02T00:00:00Z',
                },
              ],
        ),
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
        body: JSON.stringify([
          {
            id: 'b0000000-0000-4000-8000-000000000001',
            collection_item_id: id,
            presence: 'present',
            kind: 'original',
            condition: 'normal',
            description: 'Original box with insert and dated stamp',
            acquired_date: null,
            seller_name: null,
            source: null,
            acquisition_price: null,
            currency: null,
            notes: null,
            voided_at: null,
            void_reason: null,
            created_at: '2026-01-01T00:00:00Z',
            updated_at: '2026-01-01T00:00:00Z',
            is_current: true,
          },
        ]),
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
        ? syntheticItem(soldItemId, { russian: isRussian, sold: true })
        : id === shortTitleItemId
          ? syntheticItem(shortTitleItemId, { russian: isRussian, shortTitle: true })
          : id === noPhotoItemId
            ? syntheticItem(noPhotoItemId, { russian: isRussian })
            : syntheticItem(itemId, { photos: true, russian: isRussian });
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(item),
    });
  });
  await page.route('**/api/v1/imports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/exports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
}

async function capture(page: Page, filename: string, fullPage = true): Promise<void> {
  if (
    process.env['SMC_CAPTURE_PRODUCT_UX'] !== '1' &&
    !cabinetCapture &&
    !cabinetCorrectionCapture &&
    !cabinetFinalCleanupCapture &&
    !cabinetUiFreezeCapture
  )
    return;
  await mkdir(screenshotDirectory, { recursive: true });
  await page.evaluate(() => {
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
    document.documentElement.scrollTop = 0;
    document.body.scrollTop = 0;
  });
  await page.screenshot({ path: path.join(screenshotDirectory, filename), fullPage });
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
  await page.locator('details.collector-facts > summary').click();
  await expect(page.getByText('Raised base mark')).toBeVisible();
  await expect(page.getByRole('tab')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Manage photos' })).toBeVisible();
  await page.getByRole('button', { name: 'More item actions' }).click();
  await expect(page.getByRole('button', { name: 'Add event' })).toBeVisible();
  await page.getByRole('button', { name: 'More item actions' }).click();
  await expectNoHorizontalOverflow(page);
  await capture(page, 'item-with-photos-1440.png');

  await page.setViewportSize({ width: 1920, height: 1080 });
  await capture(page, 'item-with-photos-1920.png');

  await page.setViewportSize({ width: 900, height: 900 });
  await expectNoHorizontalOverflow(page);
});

test('photo management contains horizontal, portrait and square media above stable controls', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mockAuthenticatedWorkspace(page);
  await page.goto(`${englishOrigin}/items/${itemId}`);
  await page.getByRole('button', { name: 'Add or manage photos' }).click();

  const previews = page.locator('.manage-preview');
  await expect(previews).toHaveCount(3);
  for (let index = 0; index < 3; index += 1) {
    await expect(previews.nth(index).locator('img')).toHaveCSS('object-fit', 'contain');
    const layout = await page
      .locator('.manage-card')
      .nth(index)
      .evaluate((card) => {
        const previewNode = card.querySelector('.manage-preview') as HTMLElement;
        const imageNode = card.querySelector('img') as HTMLImageElement;
        const selectNode = card.querySelector('select') as HTMLSelectElement;
        return {
          previewRatio:
            previewNode.getBoundingClientRect().width / previewNode.getBoundingClientRect().height,
          imageBottom: imageNode.getBoundingClientRect().bottom,
          selectTop: selectNode.getBoundingClientRect().top,
        };
      });
    expect(layout.previewRatio).toBeCloseTo(4 / 3, 1);
    expect(layout.selectTop).toBeGreaterThan(layout.imageBottom);
  }
  await capture(page, 'manage-photos-ratios-1440.png', false);

  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoHorizontalOverflow(page);
  await expect(page.locator('.manage-card').first()).toHaveCSS('width', /.+/u);
  await capture(page, 'manage-photos-ratios-mobile.png', false);
});

test('empty-gallery and sold records remain clear', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mockAuthenticatedWorkspace(page);

  await page.goto(`${englishOrigin}/items/${noPhotoItemId}`);
  await expect(page.getByRole('group', { name: 'No personal or Catalogue image' })).toBeVisible();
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
  await expect(page.getByLabel(/^More actions for /)).toHaveCount(2);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'collections-gallery-1440.png');

  await page.setViewportSize({ width: 1920, height: 1080 });
  await capture(page, 'collections-gallery-1920.png');
  await page.setViewportSize({ width: 1440, height: 1000 });

  await selectSingleCollectionScope(page, extraCollectionId);
  await page.getByText('Manage collections', { exact: true }).click();
  await page.getByRole('button', { name: 'Settings' }).click();
  await expect(page.getByText('Advanced', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Delete collection' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Custom characteristics' })).toBeHidden();
  await capture(page, 'collection-settings-1440.png');
});

test('collection and account exports are distinct choices', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mockAuthenticatedWorkspace(page);
  await page.goto(`${englishOrigin}/transfers`);
  await page.getByRole('button', { name: 'Export data' }).click();

  await expect(page.getByText('Human-readable XLSX', { exact: true })).toBeVisible();
  await expect(page.getByText('Full backup / portable backup ZIP', { exact: true })).toBeVisible();
  await expect(page.getByText('Account data ZIP', { exact: true })).toBeVisible();
  await expect(page.getByRole('radio', { name: /Human-readable XLSX/ })).toBeChecked();
  await capture(page, 'export-1440.png');
});

test('Russian registration asks only for credentials and explicit legal choices', async ({
  page,
}) => {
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
  await expect(page.locator('form input[type="email"], form input[type="password"]')).toHaveCount(
    2,
  );
  await expect(page.locator('form input[type="checkbox"]')).toHaveCount(2);
  await expect(page.getByLabel('Электронная почта')).toBeVisible();
  await expect(page.getByLabel('Пароль')).toBeVisible();
  const registrationForm = page.locator('form');
  await expect(
    registrationForm.getByRole('link', { name: 'Пользовательское соглашение' }),
  ).toBeVisible();
  await expect(
    registrationForm.getByRole('link', { name: 'Политикой обработки персональных данных' }),
  ).toBeVisible();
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

  await selectSingleCollectionScope(page, extraCollectionId);
  await page.getByText('Manage collections', { exact: true }).click();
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

test('Collector Cabinet auth shell keeps the complete anonymous flow at desktop and mobile', async ({
  page,
}) => {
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

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${englishOrigin}/login`);
  await expect(page.locator('.auth-hero img')).toBeVisible();
  await expect(page.getByLabel('Email')).toBeVisible();
  await expect(page.getByLabel('Password')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Create an account' })).toBeVisible();
  await expectNoHorizontalOverflow(page);
  await capture(page, 'login-en-1440.png');

  await page.setViewportSize({ width: 1920, height: 1080 });
  await capture(page, 'login-en-1920.png');

  await page.setViewportSize({ width: 412, height: 915 });
  await expectNoHorizontalOverflow(page);
  await capture(page, 'login-en-mobile.png');
});

test('Collector Cabinet major routes remain coherent across desktop and mobile', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mockAuthenticatedWorkspace(page);

  await page.goto(`${englishOrigin}/home`);
  await expect(page.getByRole('heading', { name: 'Home' })).toBeVisible();
  await capture(page, 'home-1440.png');

  await page.goto(`${englishOrigin}/collections`);
  await page.getByRole('button', { name: 'Table' }).click();
  await expect(page.locator('table')).toBeVisible();
  await capture(page, 'collections-table-1440.png');

  await page.goto(`${englishOrigin}/wishlist`);
  await expect(page.getByRole('heading', { name: 'Wanted synthetic touring model' })).toBeVisible();
  await capture(page, 'wishlist-1440.png');

  await page.goto(`${englishOrigin}/analytics`);
  await expect(page.getByRole('heading', { name: 'Analytics' })).toBeVisible();
  await capture(page, 'analytics-1440.png');
  await page.setViewportSize({ width: 1920, height: 1080 });
  await capture(page, 'analytics-1920.png');

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${englishOrigin}/account`);
  await expect(page.getByRole('heading', { name: 'Account', exact: true })).toBeVisible();
  await capture(page, 'account-1440.png');

  await page.goto(`${englishOrigin}/transfers`);
  await expect(page.getByRole('heading', { name: 'Import & export' })).toBeVisible();
  await capture(page, 'import-export-1440.png');

  await page.setViewportSize({ width: 412, height: 915 });
  for (const [route, filename] of [
    ['home', 'home-mobile.png'],
    ['collections', 'collections-gallery-mobile.png'],
    ['wishlist', 'wishlist-mobile.png'],
    ['analytics', 'analytics-mobile.png'],
    ['account', 'account-mobile.png'],
  ] as const) {
    await page.goto(`${englishOrigin}/${route}`);
    await expectNoHorizontalOverflow(page);
    await capture(page, filename);
  }

  await page.goto(`${englishOrigin}/home`);
  await page.getByRole('button', { name: 'Menu' }).click();
  await expect(page.getByRole('dialog', { name: 'Workspace navigation' })).toBeVisible();
  await capture(page, 'mobile-navigation-open.png');
});

test('Collector Cabinet correction keeps Russian display type balanced across key routes', async ({
  page,
}) => {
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

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${englishOrigin}/login`);
  await page.getByLabel('Email').fill('visual-review@example.test');
  await page.getByLabel('Password').fill('safe-synthetic-password');
  await expect(page.locator('form button[type="submit"]')).toBeEnabled();
  await capture(page, 'login-en-1440.png');

  await page.goto(`${russianOrigin}/login`);
  await page.getByLabel('Электронная почта').fill('visual-review@example.test');
  await page.getByLabel('Пароль').fill('safe-synthetic-password');
  await expect(page.locator('form button[type="submit"]')).toBeEnabled();
  expect(
    await page
      .getByRole('heading', { level: 1 })
      .evaluate((element) => getComputedStyle(element).fontFamily),
  ).not.toContain('Literata Variable');
  expect(
    await page
      .locator('form button[type="submit"]')
      .evaluate((element) => getComputedStyle(element).fontFamily),
  ).not.toContain('Literata Variable');
  await expectNoHorizontalOverflow(page);
  await capture(page, 'login-ru-1440.png');

  await page.setViewportSize({ width: 1920, height: 1080 });
  await capture(page, 'login-ru-1920.png');

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${russianOrigin}/register`);
  await page.getByLabel('Электронная почта').fill('visual-review@example.test');
  await page.getByLabel('Пароль').fill('safe-synthetic-password');
  await expect(page.locator('form button[type="submit"]')).toBeDisabled();
  await page.locator('#accept-terms').check();
  await page.locator('#acknowledge-privacy').check();
  await expect(page.locator('form button[type="submit"]')).toBeEnabled();
  await capture(page, 'register-ru-1440.png');

  await page.unroute('**/api/v1/auth/me');
  await mockAuthenticatedWorkspace(page, russianOrigin);

  await page.goto(`${russianOrigin}/collections`);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'collections-gallery-ru-1440.png');
  await page.setViewportSize({ width: 1920, height: 1080 });
  await capture(page, 'collections-gallery-ru-1920.png');

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${russianOrigin}/items/${itemId}`);
  await expect(
    page.getByRole('heading', {
      name: 'ГАЗ-24 «Волга»: коллекционная модель специальной серии',
    }),
  ).toBeVisible();
  await expectNoHorizontalOverflow(page);
  await capture(page, 'item-with-photos-ru-1440.png');
  await page.setViewportSize({ width: 1920, height: 1080 });
  await capture(page, 'item-with-photos-ru-1920.png');

  await page.setViewportSize({ width: 1440, height: 1000 });
  for (const [route, filename] of [
    ['analytics', 'analytics-ru-1440.png'],
    ['wishlist', 'wishlist-ru-1440.png'],
    ['account', 'account-ru-1440.png'],
  ] as const) {
    await page.goto(`${russianOrigin}/${route}`);
    await expectNoHorizontalOverflow(page);
    await capture(page, filename);
  }
  expect(
    await page
      .getByRole('heading', { level: 1 })
      .evaluate((element) => getComputedStyle(element).fontFamily),
  ).not.toContain('Literata Variable');

  await page.setViewportSize({ width: 412, height: 915 });
  await page.unroute('**/api/v1/auth/me');
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: '{"detail":{"code":"AUTH_SESSION_EXPIRED"}}',
    }),
  );
  for (const [route, filename] of [
    ['login', 'login-ru-mobile.png'],
    ['register', 'register-ru-mobile.png'],
  ] as const) {
    await page.goto(`${russianOrigin}/${route}`);
    await page.getByLabel('Электронная почта').fill('visual-review@example.test');
    await page.getByLabel('Пароль').fill('safe-synthetic-password');
    if (route === 'register') {
      await expect(page.locator('form button[type="submit"]')).toBeDisabled();
      await page.locator('#accept-terms').check();
      await page.locator('#acknowledge-privacy').check();
    }
    await expect(page.locator('form button[type="submit"]')).toBeEnabled();
    await expectNoHorizontalOverflow(page);
    await capture(page, filename);
  }

  await page.unroute('**/api/v1/auth/me');
  await mockAuthenticatedWorkspace(page, russianOrigin);
  for (const [route, filename] of [
    ['collections', 'collections-gallery-ru-mobile.png'],
    [`items/${itemId}`, 'item-with-photos-ru-mobile.png'],
    ['analytics', 'analytics-ru-mobile.png'],
  ] as const) {
    await page.goto(`${russianOrigin}/${route}`);
    await expectNoHorizontalOverflow(page);
    await capture(page, filename);
  }

  await page.goto(`${russianOrigin}/home`);
  await page.locator('.mobile-menu-button').click();
  await expect(page.locator('.mobile-drawer')).toBeVisible();
  await expectNoHorizontalOverflow(page);
  await capture(page, 'mobile-navigation-open-ru.png');
});

test('Collector Cabinet UI-freeze hotfix preserves the scene and consolidates secondary records', async ({
  page,
}) => {
  test.setTimeout(cabinetUiFreezeCapture ? 90_000 : 30_000);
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

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${russianOrigin}/login`);
  await page.getByLabel('Электронная почта').fill('visual-review@example.test');
  await page.getByLabel('Пароль').fill('safe-synthetic-password');
  expect(
    await page.locator('.auth-hero img').evaluate((element) => getComputedStyle(element).objectFit),
  ).toBe('contain');
  expect(
    await page
      .locator('.auth-hero img')
      .evaluate((element) => getComputedStyle(element).objectPosition),
  ).toBe('50% 50%');
  await expectNoHorizontalOverflow(page);
  await capture(page, 'login-ru-1440.png');

  await page.goto(`${englishOrigin}/login`);
  await page.getByLabel('Email').fill('visual-review@example.test');
  await page.getByLabel('Password').fill('safe-synthetic-password');
  await capture(page, 'login-en-1440.png');

  await page.goto(`${russianOrigin}/register`);
  await page.getByLabel('Электронная почта').fill('visual-review@example.test');
  await page.getByLabel('Пароль').fill('safe-synthetic-password');
  await capture(page, 'register-ru-1440.png');

  await page.unroute('**/api/v1/auth/me');
  await mockAuthenticatedWorkspace(page, russianOrigin);

  await page.goto(`${russianOrigin}/collections`);
  const firstCardTitle = page.locator('.item-card .card-title').first();
  expect(
    await firstCardTitle.evaluate((element) => getComputedStyle(element).fontFamily),
  ).not.toContain('Literata Variable');
  expect(
    await firstCardTitle.evaluate((element) => getComputedStyle(element).webkitLineClamp),
  ).toBe('2');
  const galleryTitleBox = await firstCardTitle.evaluate((element) => {
    const title = element.getBoundingClientRect();
    const card = element.closest('.item-card')!.getBoundingClientRect();
    return {
      titleBottom: title.bottom,
      titleWidth: title.width,
      cardBottom: card.bottom,
      cardWidth: card.width,
    };
  });
  expect(galleryTitleBox.titleBottom).toBeLessThanOrEqual(galleryTitleBox.cardBottom);
  expect(galleryTitleBox.titleWidth).toBeLessThanOrEqual(galleryTitleBox.cardWidth);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'collections-gallery-ru-1440.png');

  await page.goto(`${russianOrigin}/items/${shortTitleItemId}`);
  await expect(page.getByRole('heading', { level: 1, name: 'ГАЗ-24 «Волга»' })).toBeVisible();
  await capture(page, 'item-short-title-ru-1440.png');

  await page.goto(`${russianOrigin}/items/${itemId}`);
  const itemTitle = page.getByRole('heading', {
    level: 1,
    name: 'ГАЗ-24 «Волга»: коллекционная модель специальной серии',
  });
  expect(await itemTitle.evaluate((element) => getComputedStyle(element).fontFamily)).not.toContain(
    'Literata Variable',
  );
  await expect(page.getByText('Личный физический экземпляр')).toHaveCount(0);
  await expect(page.getByText('Карточка коллекции')).toHaveCount(0);
  await expect(page.getByText('Сведения об этой модели')).toHaveCount(0);
  const additional = page.locator('details.item-additional');
  await expect(additional).toHaveCount(1);
  await expect(additional).not.toHaveAttribute('open', '');
  await expect(additional.locator('summary')).toHaveText('Дополнительно');
  await expect(page.locator('.supporting-records')).toHaveCount(0);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'item-long-title-ru-1440.png');
  await capture(page, 'item-with-photos-ru-1440.png');
  await additional.locator('summary').click();
  await expect(additional.getByText('Provenance recorded')).toBeVisible();
  await expect(additional.getByText('125 EUR')).toBeVisible();
  await capture(page, 'item-with-secondary-info-ru-1440.png');

  await page.goto(`${russianOrigin}/items/${shortTitleItemId}`);
  await expect(page.locator('details.item-additional')).toHaveCount(0);
  await expectNoHorizontalOverflow(page);
  await capture(page, 'item-without-secondary-info-ru-1440.png');

  await page.goto(`${russianOrigin}/items/${noPhotoItemId}`);
  await capture(page, 'item-no-photos-ru-1440.png');

  await page.goto(`${russianOrigin}/analytics`);
  await capture(page, 'analytics-ru-1440.png');

  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.unroute('**/api/v1/auth/me');
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: '{"detail":{"code":"AUTH_SESSION_EXPIRED"}}',
    }),
  );
  await page.goto(`${russianOrigin}/login`);
  await capture(page, 'login-ru-1920.png');

  await page.unroute('**/api/v1/auth/me');
  await mockAuthenticatedWorkspace(page, russianOrigin);
  await page.goto(`${russianOrigin}/collections`);
  await capture(page, 'collections-gallery-ru-1920.png');
  await page.goto(`${russianOrigin}/items/${itemId}`);
  await capture(page, 'item-with-photos-ru-1920.png');

  await page.setViewportSize({ width: 820, height: 900 });
  await page.unroute('**/api/v1/auth/me');
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: '{"detail":{"code":"AUTH_SESSION_EXPIRED"}}',
    }),
  );
  await page.goto(`${russianOrigin}/login`);
  await expect(page.locator('.auth-shell')).toHaveCSS('display', 'block');
  await expectNoHorizontalOverflow(page);
  await capture(page, 'login-ru-tablet.png', false);

  await page.setViewportSize({ width: 412, height: 915 });
  await page.unroute('**/api/v1/auth/me');
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: '{"detail":{"code":"AUTH_SESSION_EXPIRED"}}',
    }),
  );
  for (const [route, filename] of [
    ['login', 'login-ru-mobile.png'],
    ['register', 'register-ru-mobile.png'],
  ] as const) {
    await page.goto(`${russianOrigin}/${route}`);
    await expect(page.locator('.auth-hero-caption')).toBeHidden();
    await expect(page.locator('.site-brand-short')).toHaveText('OMA VERSTAS');
    await expect(page.locator('.site-brand-full')).toBeHidden();
    const headerBottom = await page
      .locator('.site-header')
      .evaluate((element) => element.getBoundingClientRect().bottom);
    const authTop = await page
      .locator('.auth-shell')
      .evaluate((element) => element.getBoundingClientRect().top);
    expect(authTop - headerBottom).toBeLessThanOrEqual(24);
    const heroHeight = await page.locator('.auth-hero').evaluate((element) => element.clientHeight);
    expect(heroHeight).toBeLessThanOrEqual(152);
    await expectNoHorizontalOverflow(page);
    await capture(page, filename, false);
  }

  await page.unroute('**/api/v1/auth/me');
  await mockAuthenticatedWorkspace(page, russianOrigin);
  for (const [route, filename] of [
    ['collections', 'collections-gallery-ru-mobile.png'],
    [`items/${itemId}`, 'item-long-title-ru-mobile.png'],
    [`items/${itemId}`, 'item-with-photos-ru-mobile.png'],
    [`items/${noPhotoItemId}`, 'item-no-photos-ru-mobile.png'],
  ] as const) {
    await page.goto(`${russianOrigin}/${route}`);
    await expectNoHorizontalOverflow(page);
    await capture(page, filename);
  }

  await page.goto(`${russianOrigin}/items/${itemId}`);
  await page.locator('details.item-additional > summary').click();
  await expect(
    page.locator('details.item-additional').getByText('Provenance recorded'),
  ).toBeVisible();
  await capture(page, 'item-with-secondary-info-ru-mobile.png');

  await page.goto(`${russianOrigin}/collections`);
  await expect(page.locator('.mobile-header .app-brand')).toContainText('OMA VERSTAS');
  const mobileCardTitle = page.locator('.item-card .card-title').first();
  const mobileTitleBox = await mobileCardTitle.evaluate((element) => {
    const title = element.getBoundingClientRect();
    const card = element.closest('.item-card')!.getBoundingClientRect();
    return {
      titleBottom: title.bottom,
      titleWidth: title.width,
      cardBottom: card.bottom,
      cardWidth: card.width,
    };
  });
  expect(mobileTitleBox.titleBottom).toBeLessThanOrEqual(mobileTitleBox.cardBottom);
  expect(mobileTitleBox.titleWidth).toBeLessThanOrEqual(mobileTitleBox.cardWidth);

  await page.goto(`${russianOrigin}/home`);
  await page.locator('.mobile-menu-button').click();
  await expect(page.locator('.mobile-drawer')).toBeVisible();
  await expectNoHorizontalOverflow(page);
  await capture(page, 'mobile-navigation-open-ru.png');
});
