import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';
import { capturePhase4, expectPhase4Accessible } from './phase4-review';

const origin = englishOrigin;
const collectionId = '22222222-2222-4222-8222-222222222222';
const archivedCollectionId = '33333333-3333-4333-8333-333333333333';

async function mockSession(page: Page, siteOrigin = origin): Promise<void> {
  await mockSharedAuthenticatedApis(page);
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'phase7-csrf', url: siteOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: '11111111-1111-4111-8111-111111111111',
        email: 'phase7@example.test',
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
      body: JSON.stringify([
        {
          id: collectionId,
          name: 'My Collection',
          description: null,
          is_default: true,
          slug: 'my-collection',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: 12,
          duplicate_count: 2,
        },
        {
          id: archivedCollectionId,
          name: 'Archived railway shelf',
          description: null,
          is_default: false,
          slug: 'archived-railway-shelf',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: '2026-08-29T10:00:00Z',
          item_count: 3,
          duplicate_count: 0,
        },
      ]),
    }),
  );
}

function report(scope: 'all' | 'collection', selectedCollectionId = collectionId) {
  const emptyDistribution = { values: [], unknown_count: 0, other_count: 0 };
  const selectedCollectionName =
    selectedCollectionId === archivedCollectionId ? 'Archived railway shelf' : 'My Collection';
  return {
    scope: {
      kind: scope,
      collection_id: scope === 'collection' ? selectedCollectionId : null,
      collection_name: scope === 'collection' ? selectedCollectionName : null,
    },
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
      wishlist: {
        scope: scope === 'collection' ? 'target_collection' : 'user',
        active: 4,
        high_priority: 1,
        fulfilled: 2,
        dismissed: 1,
      },
    },
    recent_additions: [
      {
        id: '44444444-4444-4444-8444-444444444444',
        collection_id: collectionId,
        collection_name: 'My Collection',
        name: 'Recently added articulated collector model',
        holding_role: 'collection',
        created_at: '2026-08-29T12:00:00Z',
      },
    ],
    missing_metadata: {
      population_count: 14,
      missing_manufacturer: 2,
      missing_scale: 3,
      no_acquisition: 4,
      no_usable_photo: 5,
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
        values: Array.from({ length: 10 }, (_, index) => ({
          key: `Example maker ${index + 1}`,
          count: index === 0 ? 7 : 1,
        })),
        unknown_count: 2,
        other_count: 2,
      },
      prototype_brands: {
        values: [{ key: 'Очень длинная пользовательская марка прототипа', count: 6 }],
        unknown_count: 1,
        other_count: 0,
      },
      series: {
        values: [{ key: 'Серия специальных коллекционных выпусков', count: 5 }],
        unknown_count: 1,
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
          category_name: 'Buses',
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

test('phone analytics keeps currencies separate and switches to one collection', async ({
  page,
}) => {
  await mockSession(page);
  const requests: URL[] = [];
  await page.route('**/api/v1/analytics/summary**', (route) => {
    const url = new URL(route.request().url());
    requests.push(url);
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(
        report(
          url.searchParams.get('scope') === 'collection' ? 'collection' : 'all',
          url.searchParams.get('collection_id') ?? collectionId,
        ),
      ),
    });
  });

  await page.goto(`${origin}/analytics`);
  await expect(page.getByRole('heading', { name: 'Analytics' })).toBeVisible();
  await expect(page.getByText('310 EUR')).toBeVisible();
  await expect(page.getByText('2,400 RUB')).toBeVisible();
  await expect(page.getByText('My Collection · Buses')).toBeVisible();
  await expect(page.getByText('Recently added articulated collector model')).toBeVisible();
  await expect(page.getByText('No usable photo')).toBeVisible();
  await expect(page.getByText('Очень длинная пользовательская марка прототипа')).toBeVisible();
  await expect(page.getByText('items across other recorded values').locator('..')).toContainText(
    '4 items across other recorded values',
  );
  await expect(page.getByTestId('analytics-state-grid').locator('[data-state]')).toHaveCount(6);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await expectPhase4Accessible(page);
  await capturePhase4(page, 'analytics-desktop-final.png');
  const analyticsInfo = page.getByRole('button', { name: 'About Analytics' });
  await analyticsInfo.click();
  await expect(page.getByRole('note')).toContainText('Monetary totals are always separated');
  await expectPhase4Accessible(page);
  await capturePhase4(page, 'analytics-info-popover-desktop.png', {
    preserveInteraction: true,
    viewportOnly: true,
  });
  await page.keyboard.press('Escape');
  await expect(page.getByRole('note')).toHaveCount(0);
  await expect(analyticsInfo).toBeFocused();
  const sections = page.locator('.analytics-sections > details');
  const summaries = sections.locator('summary');
  const sectionCount = await sections.count();
  expect(sectionCount).toBeGreaterThan(1);
  expect((await summaries.first().boundingBox())!.height).toBeGreaterThanOrEqual(44);
  const fullWidth = (await page.locator('.analytics-sections').boundingBox())!.width;
  const assertFullWidth = async (openCount: number) => {
    await expect(page.locator('.analytics-sections > details[open]')).toHaveCount(openCount);
    for (const section of await sections.all()) {
      expect((await section.boundingBox())!.width).toBeCloseTo(fullWidth, 0);
    }
  };
  await assertFullWidth(sectionCount);
  for (const summary of await summaries.all()) await summary.click();
  await assertFullWidth(0);
  for (const summary of await summaries.all()) {
    await summary.click();
    await assertFullWidth(1);
    await summary.click();
  }
  await summaries.first().click();
  await summaries.last().click();
  await assertFullWidth(2);
  for (const summary of (await summaries.all()).slice(1, -1)) await summary.click();
  await assertFullWidth(sectionCount);
  await expect(page.getByRole('heading', { name: 'Collection state' })).toBeVisible();
  await capturePhase4(page, 'analytics-expanded-desktop.png');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Analytics' })).toBeVisible();
  await capturePhase4(page, 'analytics-mobile-final.png');
  const mobileAnalyticsInfo = page.getByRole('button', { name: 'About Analytics' });
  await mobileAnalyticsInfo.click();
  const mobileInfoPanel = page.getByRole('note');
  await expect(mobileInfoPanel).toBeVisible();
  const mobileInfoBox = await mobileInfoPanel.boundingBox();
  expect(mobileInfoBox?.x).toBeGreaterThanOrEqual(0);
  expect((mobileInfoBox?.x ?? 0) + (mobileInfoBox?.width ?? 0)).toBeLessThanOrEqual(391);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
  await capturePhase4(page, 'analytics-info-popover-mobile.png', {
    preserveInteraction: true,
    viewportOnly: true,
  });
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: 'Choose Collections' }).first().click();
  await page.locator('input[name="analyticsScopeDraft"][value="collection"]').check();
  await page.getByLabel('Collection', { exact: true }).selectOption(collectionId);
  await page.locator('#analytics-scope-chooser').getByRole('button', { name: 'Apply' }).click();
  await expect(page.getByText(/Showing:\s*My Collection/)).toBeVisible();
  expect(requests.at(-1)?.searchParams.get('collection_id')).toBe(collectionId);
  await page.getByRole('button', { name: 'Choose Collections' }).first().click();
  await page.getByLabel('Collection', { exact: true }).selectOption(archivedCollectionId);
  await page.locator('#analytics-scope-chooser').getByRole('button', { name: 'Apply' }).click();
  await expect(page.getByText(/Showing:\s*Archived railway shelf/)).toBeVisible();
  await expect(page.getByText('Archived railway shelf', { exact: true }).first()).toBeVisible();
  await expect(page.locator('.analytics-filters')).toHaveCSS('grid-template-columns', /.+/);
});

test('Russian phone analytics explains private currency-separated totals', async ({ page }) => {
  const ruOrigin = russianOrigin;
  await mockSession(page, ruOrigin);
  await page.route('**/api/v1/analytics/summary**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(report('all')),
    }),
  );

  await page.goto(`${ruOrigin}/analytics`);
  await expect(page.getByRole('heading', { name: 'Аналитика' })).toBeVisible();
  await page.getByRole('button', { name: 'Об аналитике' }).click();
  await expect(page.getByText(/Денежные итоги всегда разделены по валютам/)).toBeVisible();
  await expect(page.getByText('310 EUR')).toBeVisible();
  await expect(page.getByText(/2.400 RUB/)).toBeVisible();
});

test('analytics report failure retries without stale content', async ({ page }) => {
  await mockSession(page);
  let shouldFail = true;
  await page.route('**/api/v1/analytics/summary**', (route) => {
    if (shouldFail) {
      return route.fulfill({ status: 503, contentType: 'application/json', body: '{}' });
    }
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(report('all')),
    });
  });

  await page.goto(`${origin}/analytics`);
  await expect(page.getByRole('alert')).toContainText('Could not load analytics');
  await expect(page.getByText('Recently added articulated collector model')).toHaveCount(0);
  await page.setViewportSize({ width: 1440, height: 900 });
  await capturePhase4(page, 'analytics-warning-state.png');
  shouldFail = false;
  await page.getByRole('alert').getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByText('Recently added articulated collector model')).toBeVisible();
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('long Russian analytics values do not overflow phone, tablet, or desktop', async ({
  page,
}) => {
  const ruOrigin = russianOrigin;
  await mockSession(page, ruOrigin);
  await page.route('**/api/v1/analytics/summary**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(report('all')),
    }),
  );

  for (const width of [360, 820, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(`${ruOrigin}/analytics`);
    await expect(page.getByRole('heading', { name: 'Аналитика' })).toBeVisible();
    await expect(page.getByText('Серия специальных коллекционных выпусков')).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);
  }
});
