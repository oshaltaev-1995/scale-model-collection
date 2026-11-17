import { Page } from '@playwright/test';

import { englishOrigin } from './environment';

export const p213Origin = englishOrigin;
export const p213CollectionId = '20000000-0000-4000-8000-000000000013';
export const p213ItemId = '30000000-0000-4000-8000-000000000013';

/** Apply one explicit Collection through the current multi-scope chooser. */
export async function selectSingleCollectionScope(page: Page, collectionId: string): Promise<void> {
  await page
    .locator('#collection')
    .getByRole('button', { name: 'Choose Collections', exact: true })
    .click();
  const chooser = page.locator('#collection-scope-chooser');
  await chooser.getByRole('radio', { name: 'Selected collections' }).check();
  const choices = chooser.locator('input[type="checkbox"][data-collection-id]');
  for (let index = 0; index < (await choices.count()); index += 1) {
    const choice = choices.nth(index);
    if (await choice.isChecked()) await choice.uncheck();
  }
  await chooser.locator(`input[data-collection-id="${collectionId}"]`).check();
  await chooser.getByRole('button', { name: 'Apply scope' }).click();
}

const json = (body: unknown) => ({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

/** Current owner-scoped APIs loaded by authenticated shell pages in unrelated mocked scenarios. */
export async function mockSharedAuthenticatedApis(page: Page): Promise<void> {
  await page.route('**/api/v1/runtime-capabilities', (route) =>
    route.fulfill(json({ messaging_exchange_enabled: true, community_network_enabled: false })),
  );
  await page.route('**/api/v1/direct-conversations/unread-count', (route) =>
    route.fulfill(json({ unread_conversation_count: 0 })),
  );
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill(json({ unread_count: 0 })),
  );
  await page.route('**/api/v1/catalogue/progress', (route) => route.fulfill(json({ items: [] })));
  await page.route('**/api/v1/catalogue/items**', (route) =>
    route.fulfill(json({ items: [], page: 1, page_size: 6, total: 0 })),
  );
  await page.route('**/api/v1/feed**', (route) =>
    route.fulfill(json({ items: [], next_cursor: null })),
  );
  await page.route('**/api/v1/moderation/capabilities', (route) =>
    route.fulfill(json({ can_moderate_community: false })),
  );
  await page.route('**/api/v1/legal/acceptance', (route) =>
    route.fulfill(
      json({
        terms_version: '2026-11-17',
        privacy_policy_version: '2026-11-17',
        terms_accepted: true,
        privacy_policy_acknowledged: true,
      }),
    ),
  );
  await page.route('**/api/v1/share-links/**', (route) =>
    route.fulfill(
      json({
        target_type: route.request().url().includes('/items/') ? 'item' : 'collection',
        active: false,
        token_hint: null,
        created_at: null,
        updated_at: null,
      }),
    ),
  );
  await page.route('**/api/v1/public-profile', (route) =>
    route.fulfill(
      json({
        handle: 'fixture-owner',
        display_name: 'Fixture Owner',
        bio: null,
        status: 'active',
        created_at: '2026-09-18T10:00:00Z',
        updated_at: '2026-09-18T10:00:00Z',
      }),
    ),
  );
  await page.route('**/api/v1/privacy/**', (route) =>
    route.fulfill(
      json({
        visibility: 'private',
        effectively_public: false,
        reason: 'resource_private',
        updated_at: '2026-09-18T10:00:00Z',
      }),
    ),
  );
  await page.route('**/api/v1/tags', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/items/*/tags', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/items/*/catalogue-suggestions', (route) =>
    route.fulfill(json({ state: 'unlinked', suggestions: [] })),
  );
  await page.route('**/api/v1/items/*/exchange-offer', (route) =>
    route.fulfill(
      json({ offered: false, effectively_public: false, reason: 'no_offer', offer: null }),
    ),
  );
}

/** Small complete workspace used only by the bounded P2.13 viewport/keyboard/axe smoke. */
export async function mockP213Workspace(page: Page): Promise<void> {
  const item = {
    id: p213ItemId,
    collection_id: p213CollectionId,
    name: 'Accessible collector model',
    lifecycle_status: 'owned',
    holding_role: 'collection',
    vehicle_type: 'Passenger car',
    prototype_brand: 'Example',
    prototype_model: 'Model 13',
    model_manufacturer: 'Example Works',
    model_number: 'P2-13',
    article_number: null,
    series: null,
    scale: '1:43',
    colour: 'Green',
    colour_hex: null,
    production_date: null,
    condition: 'excellent',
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
  const collection = {
    id: p213CollectionId,
    name: 'My Collection',
    description: null,
    is_default: true,
    slug: 'my-collection',
    archived_at: null,
    item_count: 1,
    duplicate_count: 0,
    created_at: '2026-08-29T10:00:00Z',
    updated_at: '2026-08-29T10:00:00Z',
  };
  const emptyDistribution = { values: [], unknown_count: 0, other_count: 0 };

  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 501, contentType: 'application/json', body: '{"detail":"unmocked"}' }),
  );
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p213-csrf', url: p213Origin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/runtime-capabilities', (route) =>
    route.fulfill(json({ messaging_exchange_enabled: true })),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '10000000-0000-4000-8000-000000000013',
        email: 'p213@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: p213CollectionId,
        default_collection_name: collection.name,
      }),
    ),
  );
  await page.route('**/api/v1/tags', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/search/items**', (route) =>
    route.fulfill(json({ items: [], page: 1, page_size: 12, total: 0 })),
  );
  await page.route('**/api/v1/collections', (route) => route.fulfill(json([collection])));
  await page.route('**/api/v1/collections/*/categories', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/collections/*/characteristics', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/collections/*/items**', (route) =>
    route.fulfill(json({ items: [item], page: 1, page_size: 24, total: 1 })),
  );
  await page.route('**/api/v1/wishlist**', (route) =>
    route.fulfill(
      json({
        items: [
          {
            id: 'c0000000-0000-4000-8000-000000000013',
            name: 'Wanted accessible model',
            manufacturer: 'Example Works',
            model_number: null,
            article_number: null,
            scale: '1:43',
            desired_variant: null,
            desired_condition: null,
            maximum_price: null,
            currency: null,
            priority: 'normal',
            notes: null,
            target_collection_id: p213CollectionId,
            state: 'active',
            fulfilled_at: null,
            fulfilled_collection_item_id: null,
            dismissed_at: null,
            created_at: '2026-08-29T10:00:00Z',
            updated_at: '2026-08-29T10:00:00Z',
          },
        ],
        page: 1,
        page_size: 24,
        total: 1,
      }),
    ),
  );
  await page.route('**/api/v1/imports', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/exports', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/analytics/summary**', (route) =>
    route.fulfill(
      json({
        scope: { kind: 'all', collection_id: null, collection_name: null },
        filters: { period: 'year', valuation_scope: 'curated' },
        overview: {
          state: {
            curated: 1,
            duplicates: 0,
            sold: 0,
            exchanged: 0,
            gifted: 0,
            lost: 0,
            disposed: 0,
            archived: 0,
          },
          wishlist: { scope: 'user', active: 1, high_priority: 0, fulfilled: 0, dismissed: 0 },
        },
        acquisitions: {
          recorded_count: 0,
          by_type: [],
          by_period: [],
          insufficient_date_count: 0,
          purchase_spending: [],
          purchase_spending_by_period: [],
          undated_purchase_spending: [],
          purchases_without_recorded_price: 0,
          sellers: emptyDistribution,
          sources: emptyDistribution,
        },
        dispositions: {
          recorded_count: 0,
          by_type: [],
          by_period: [],
          insufficient_date_count: 0,
          sale_proceeds: [],
          sale_proceeds_by_period: [],
          undated_sale_proceeds: [],
          sales_without_recorded_proceeds: 0,
        },
        composition: {
          manufacturers: emptyDistribution,
          scales: emptyDistribution,
          vehicle_types: emptyDistribution,
          conditions: emptyDistribution,
          holding_roles: emptyDistribution,
          lifecycles: emptyDistribution,
          collections: [{ key: collection.name, count: 1 }],
          categories: [],
        },
        valuations: {
          scope: 'curated',
          current: {
            totals: [],
            valued_item_count: 0,
            valued_items_by_currency: [],
            insufficient_date_current: [],
            insufficient_date_item_count: 0,
          },
          trend: [],
          trend_item_counts: [],
        },
        history: { custom_events_by_type: [] },
      }),
    ),
  );

  for (const suffix of [
    'tags',
    'characteristics',
    'valuations',
    'dispositions',
    'custom-events',
    'timeline',
    'media',
    'packaging',
  ]) {
    await page.route(`**/api/v1/items/${p213ItemId}/${suffix}`, (route) => route.fulfill(json([])));
  }
  await page.route(`**/api/v1/items/${p213ItemId}/packaging/current`, (route) =>
    route.fulfill(json(null)),
  );
  await page.route(`**/api/v1/items/${p213ItemId}/acquisition`, (route) =>
    route.fulfill(json(null)),
  );
  await page.route(`**/api/v1/items/${p213ItemId}/catalogue-suggestions`, (route) =>
    route.fulfill(json({ state: 'unlinked', suggestions: [] })),
  );
  await page.route(new RegExp(`/api/v1/items/${p213ItemId}(?:\\?.*)?$`, 'u'), (route) =>
    route.fulfill(json(item)),
  );
}
