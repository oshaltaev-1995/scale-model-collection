import { expect, Page, test } from '@playwright/test';
import { englishOrigin, russianOrigin } from './environment';

const origin = englishOrigin;
const collectionId = '22222222-2222-4222-8222-222222222222';

async function mockSession(page: Page, siteOrigin = origin): Promise<void> {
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
      ]),
    }),
  );
}

function report(scope: 'all' | 'collection') {
  const emptyDistribution = { values: [], unknown_count: 0, other_count: 0 };
  return {
    scope: {
      kind: scope,
      collection_id: scope === 'collection' ? collectionId : null,
      collection_name: scope === 'collection' ? 'My Collection' : null,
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
        values: [{ key: 'Example maker', count: 7 }],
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
        report(url.searchParams.get('scope') === 'collection' ? 'collection' : 'all'),
      ),
    });
  });

  await page.goto(`${origin}/analytics`);
  await expect(page.getByRole('heading', { name: 'Analytics' })).toBeVisible();
  await expect(page.getByText('310 EUR')).toBeVisible();
  await expect(page.getByText('2,400 RUB')).toBeVisible();
  await expect(page.getByText('My Collection · Buses')).toBeVisible();
  await expect(page.locator('[data-testid="analytics-state-grid"] article')).toHaveCount(8);
  const acquisitions = page.locator('details').filter({ hasText: 'Acquisitions' }).first();
  const disclosure = acquisitions.locator('summary');
  expect((await disclosure.boundingBox())!.height).toBeGreaterThanOrEqual(44);
  await disclosure.click();
  await expect(acquisitions).not.toHaveAttribute('open', '');
  await expect(page.getByRole('heading', { name: 'Collection state' })).toBeVisible();
  await disclosure.click();
  await expect(acquisitions).toHaveAttribute('open', '');
  await page.getByLabel('Scope').selectOption('collection');
  await expect(page.getByText(/Showing:\s*My Collection/)).toBeVisible();
  expect(requests.at(-1)?.searchParams.get('collection_id')).toBe(collectionId);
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
  await expect(page.getByText(/Денежные итоги всегда разделены по валютам/)).toBeVisible();
  await expect(page.getByText('310 EUR')).toBeVisible();
  await expect(page.getByText(/2.400 RUB/)).toBeVisible();
});
