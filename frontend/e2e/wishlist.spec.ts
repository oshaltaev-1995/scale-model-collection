import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const origin = englishOrigin;
const userId = '11111111-1111-4111-8111-111111111111';
const defaultCollectionId = '22222222-2222-4222-8222-222222222222';
const secondCollectionId = '33333333-3333-4333-8333-333333333333';
const wishlistId = '44444444-4444-4444-8444-444444444444';
const itemId = '55555555-5555-4555-8555-555555555555';

async function mockSession(page: Page): Promise<void> {
  await mockSharedAuthenticatedApis(page);
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'phase5-csrf', url: origin }]);
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: userId,
        email: 'phase5@example.com',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: defaultCollectionId,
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
          id: defaultCollectionId,
          name: 'My Collection',
          description: null,
          is_default: true,
          slug: 'my-collection',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: 4,
          duplicate_count: 1,
        },
        {
          id: secondCollectionId,
          name: 'Railway models',
          description: null,
          is_default: false,
          slug: 'railway-models',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: 2,
          duplicate_count: 0,
        },
      ]),
    }),
  );
  await page.route('**/api/v1/catalogue/progress**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[]}',
    }),
  );
  await page.route('**/api/v1/catalogue/items?**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[],"page":1,"page_size":24,"total":0}',
    }),
  );
  await page.route('**/api/v1/catalogue/manufacturer-groups', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[],"total":0}',
    }),
  );
  for (const resource of ['manufacturers', 'series', 'scales']) {
    await page.route(`**/api/v1/catalogue/${resource}?**`, (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: '{"items":[],"page":1,"page_size":100,"total":0}',
      }),
    );
  }
  await page.route('**/api/v1/feed**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[],"next_cursor":null}',
    }),
  );
  await page.route('**/api/v1/search/items**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[],"page":1,"page_size":50,"total":0}',
    }),
  );
}

test('Catalogue Wishlist selection keeps one exact canonical relationship across retries', async ({
  page,
}) => {
  await mockSession(page);
  const catalogueItemId = '66666666-6666-4666-8666-666666666666';
  const catalogueItem = {
    id: catalogueItemId,
    manufacturer: {
      id: '77777777-7777-4777-8777-777777777777',
      name: 'Saratov',
      created_at: '2026-08-23T10:00:00Z',
      updated_at: '2026-08-23T10:00:00Z',
    },
    brand: { id: '88888888-8888-4888-8888-888888888888', name: 'VAZ' },
    series: {
      id: '99999999-9999-4999-8999-999999999999',
      manufacturer_id: '77777777-7777-4777-8777-777777777777',
      name: 'Saratov historical lineage',
      created_at: '2026-08-23T10:00:00Z',
      updated_at: '2026-08-23T10:00:00Z',
    },
    scale: null,
    name: 'VAZ-2101',
    article_number: 'A9',
    issue_number: null,
    prototype_model: 'VAZ-2101',
    colour_name: 'red',
    release_date: null,
    created_at: '2026-08-23T10:00:00Z',
    updated_at: '2026-08-23T10:00:00Z',
    aliases: [],
    primary_image: null,
  };
  let cataloguePutCount = 0;
  let activeItems: Record<string, unknown>[] = [];
  await page.route('**/api/v1/catalogue/items?**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: [catalogueItem], page: 1, page_size: 24, total: 1 }),
    }),
  );
  await page.route('**/api/v1/wishlist**', async (route) => {
    if (
      route.request().method() === 'PUT' &&
      new URL(route.request().url()).pathname.endsWith(`/wishlist/catalogue/${catalogueItemId}`)
    ) {
      cataloguePutCount += 1;
      const row = {
        id: wishlistId,
        name: catalogueItem.name,
        manufacturer: catalogueItem.manufacturer.name,
        model_number: null,
        article_number: catalogueItem.article_number,
        series: catalogueItem.series.name,
        scale: null,
        desired_variant: null,
        desired_condition: null,
        maximum_price: null,
        currency: null,
        priority: 'normal',
        notes: null,
        target_collection_id: null,
        catalogue_item_id: catalogueItemId,
        state: 'active',
        fulfilled_at: null,
        fulfilled_collection_item_id: null,
        dismissed_at: null,
        created_at: '2026-08-23T10:00:00Z',
        updated_at: '2026-08-23T10:00:00Z',
      };
      activeItems = [row];
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(row),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: activeItems,
        page: 1,
        page_size: 24,
        total: activeItems.length,
      }),
    });
  });

  await page.goto(`${origin}/wishlist`);
  await page.getByRole('button', { name: 'Add wanted model' }).first().click();
  let dialog = page.getByRole('dialog');
  await dialog.getByLabel('Search Catalogue').fill('VAZ-2101');
  await dialog.getByRole('button', { name: 'Search', exact: true }).click();
  await expect(dialog.locator('app-catalogue-media-placeholder')).toBeVisible();
  await dialog.getByRole('button', { name: /VAZ-2101/ }).click();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('heading', { name: 'VAZ-2101' })).toHaveCount(1);

  await page.getByRole('button', { name: 'Add wanted model' }).first().click();
  dialog = page.getByRole('dialog');
  await dialog.getByLabel('Search Catalogue').fill('VAZ-2101');
  await dialog.getByRole('button', { name: 'Search', exact: true }).click();
  await dialog.getByRole('button', { name: /VAZ-2101/ }).click();
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('heading', { name: 'VAZ-2101' })).toHaveCount(1);
  expect(cataloguePutCount).toBe(2);
});

test('phone Wishlist add, priority, target, and transactional acquired conversion', async ({
  page,
}) => {
  await mockSession(page);
  let activeItems: Record<string, unknown>[] = [];
  let conversionPayload: Record<string, unknown> | null = null;
  const convertedItem = {
    id: itemId,
    collection_id: secondCollectionId,
    catalogue_item_id: null,
    name: 'Wanted electric bus',
    lifecycle_status: 'owned',
    holding_role: 'duplicate',
    vehicle_type: null,
    prototype_brand: null,
    prototype_model: null,
    model_manufacturer: 'Model Maker',
    model_number: null,
    article_number: null,
    series: null,
    scale: '1:43',
    colour: null,
    colour_hex: null,
    production_date: null,
    condition: 'good',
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
  await page.route('**/api/v1/wishlist**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.pathname.endsWith('/convert')) {
      conversionPayload = request.postDataJSON() as Record<string, unknown>;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          wishlist: { ...activeItems[0], state: 'fulfilled', fulfilled_collection_item_id: itemId },
          collection_item: convertedItem,
          already_fulfilled: false,
        }),
      });
      return;
    }
    if (request.method() === 'POST' && url.pathname.endsWith('/wishlist')) {
      const input = request.postDataJSON() as Record<string, unknown>;
      activeItems = [
        {
          id: wishlistId,
          ...input,
          state: 'active',
          fulfilled_at: null,
          fulfilled_collection_item_id: null,
          dismissed_at: null,
          created_at: '2026-08-23T10:00:00Z',
          updated_at: '2026-08-23T10:00:00Z',
        },
      ];
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify(activeItems[0]),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: activeItems,
        page: 1,
        page_size: 24,
        total: activeItems.length,
      }),
    });
  });
  await page.route(`**/api/v1/items/${itemId}**`, (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === `/api/v1/items/${itemId}`) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(convertedItem),
      });
    }
    if (path.endsWith('/acquisition') || path.endsWith('/packaging/current')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: 'null' });
    }
    if (path.endsWith('/catalogue-suggestions')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ state: 'unlinked', suggestions: [] }),
      });
    }
    if (path.endsWith('/exchange-offer')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ offered: false, effectively_public: false, reason: 'no_offer' }),
      });
    }
    return route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
  });
  await page.route(`**/api/v1/collections/${secondCollectionId}/*`, (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );

  await page.goto(`${origin}/wishlist`);
  await expect(page.getByRole('heading', { name: 'Wishlist', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Add wanted model' }).first().click();
  await page.getByRole('button', { name: 'Manual entry' }).click();
  await page.getByLabel('Item name').fill('Wanted electric bus');
  await page.getByLabel('Manufacturer').fill('Model Maker');
  await page.getByLabel('Scale').fill('1:43');
  await page.getByLabel('Priority').last().selectOption('high');
  await page.getByLabel('Maximum price').fill('140');
  await page.getByLabel('Currency').fill('EUR');
  await page.getByLabel('Target collection (optional)').selectOption(secondCollectionId);
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('heading', { name: 'Wanted electric bus' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Edit' })).toBeHidden();
  const secondaryActions = page.getByLabel('More Wishlist actions');
  await secondaryActions.click();
  await expect(page.getByRole('button', { name: 'Edit' })).toBeVisible();
  await secondaryActions.click();
  await page.getByRole('button', { name: /Convert Wishlist item .* to an owned item/ }).click();
  await expect(
    page.getByRole('dialog', { name: 'Convert to owned item: Wanted electric bus' }),
  ).toBeVisible();
  await page.getByLabel('Holding role').selectOption('duplicate');
  await page.getByLabel('Actual condition (optional)').selectOption('good');
  await page.getByLabel('Record actual acquisition details').check();
  await page.getByLabel('Type').selectOption('gift');
  await page.getByLabel('Actual price').fill('75');
  await page.getByLabel('Currency').last().fill('USD');
  await page.locator('footer').getByRole('button', { name: 'Create owned item' }).click();
  await expect(page).toHaveURL(new RegExp(`/items/${itemId}$`));
  expect(conversionPayload).toMatchObject({
    target_collection_id: secondCollectionId,
    holding_role: 'duplicate',
    condition: 'good',
    acquisition: { acquisition_type: 'gift', price: 75, currency: 'USD' },
  });
});

test('phone daily home personal search keeps collection context', async ({ page }) => {
  await mockSession(page);
  await page.route('**/api/v1/catalogue/progress**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: [
          {
            scope_kind: 'series',
            scope_key: '99999999-9999-4999-8999-999999999999',
            label: 'Saratov historical lineage',
            route: '/catalogue/series/99999999-9999-4999-8999-999999999999',
            revision_id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
            revision_number: 2,
            revision_published_at: '2026-10-21T10:00:00Z',
            catalogue_completeness: 'incomplete',
            release_state: 'completed',
            total_positions: 52,
            owned_positions: 1,
            missing_positions: 51,
            missing_catalogue_item_ids: [],
          },
        ],
      }),
    }),
  );
  await page.route('**/api/v1/catalogue/items?**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: [
          {
            id: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            name: 'New Catalogue publication',
            manufacturer: { name: 'Saratov' },
            series: null,
          },
        ],
        page: 1,
        page_size: 6,
        total: 1,
      }),
    }),
  );
  await page.route('**/api/v1/feed**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: [
          {
            activity_id: 'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
            activity_type: 'item_published',
            created_at: '2026-10-21T11:00:00Z',
            like_count: 0,
            viewer_liked: false,
            save_target: null,
            actor: { handle: 'collector', display_name: 'Collector One' },
            subject: {
              kind: 'item',
              title: 'Community model',
              route: '/u/collector/items/community-model',
              context: null,
              catalogue: null,
            },
          },
        ],
        next_cursor: null,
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
            collection_id: secondCollectionId,
            collection_name: 'Railway models',
            name: 'Searchable locomotive',
            model_manufacturer: 'Rail Maker',
            model_number: null,
            article_number: null,
            scale: 'H0',
            holding_role: 'collection',
            lifecycle_status: 'owned',
            archived_at: null,
            primary_thumbnail_url: null,
            primary_thumbnail_expires_at: null,
          },
        ],
        page: 1,
        page_size: 12,
        total: 1,
      }),
    }),
  );
  await page.goto(`${origin}/home`);
  await expect(page.getByRole('heading', { name: 'Home' })).toBeVisible();
  await expect(page.getByText('Saratov historical lineage')).toBeVisible();
  await expect(page.getByText('New Catalogue publication')).toBeVisible();
  await expect(page.getByText('Community model')).toBeVisible();
  await page
    .getByRole('textbox', { name: 'Search all your collections', exact: true })
    .fill('locomotive');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  const result = page.locator('a.result', { hasText: 'Searchable locomotive' });
  await expect(result).toContainText('Railway models');
  await expect(result).toHaveAttribute('href', new RegExp(`/en/items/${itemId}$`));
});

test('phone Wishlist keeps active filters visible while the filter form is collapsed', async ({
  page,
}) => {
  await mockSession(page);
  const requestedUrls: URL[] = [];
  await page.route('**/api/v1/wishlist**', (route) => {
    requestedUrls.push(new URL(route.request().url()));
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: [
          {
            id: wishlistId,
            name: 'Compact mobile wish',
            manufacturer: 'Synthetic Maker',
            model_number: null,
            article_number: null,
            scale: '1:43',
            desired_variant: null,
            desired_condition: null,
            maximum_price: null,
            currency: null,
            priority: 'normal',
            notes: null,
            target_collection_id: defaultCollectionId,
            state: 'active',
            fulfilled_at: null,
            fulfilled_collection_item_id: null,
            dismissed_at: null,
            created_at: '2026-08-25T10:00:00Z',
            updated_at: '2026-08-25T10:00:00Z',
          },
        ],
        page: 1,
        page_size: 24,
        total: 1,
      }),
    });
  });

  await page.goto(`${origin}/wishlist`);
  const filters = page.getByRole('button', { name: 'Filters' });
  await expect(filters).toHaveAttribute('aria-expanded', 'false');
  await expect(page.getByRole('heading', { name: 'Compact mobile wish' })).toBeVisible();
  await filters.click();
  await page.getByLabel('Search Wishlist').fill('compact');
  await page.getByRole('button', { name: 'Apply' }).click();
  await expect(page.getByRole('button', { name: /Filters/ })).toContainText('1');
  await expect(page.getByLabel('Search Wishlist')).toBeHidden();
  await page.getByRole('button', { name: 'Fulfilled' }).click();
  expect(requestedUrls.at(-1)?.searchParams.get('q')).toBe('compact');
});

test('Russian phone Wishlist renders localized system states', async ({ page }) => {
  const ruOrigin = russianOrigin;
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'phase5-csrf', url: ruOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: userId,
        email: 'phase5@example.com',
        preferred_locale: 'ru',
        preferred_currency: 'RUB',
        status: 'active',
        default_collection_id: defaultCollectionId,
        default_collection_name: 'Моя коллекция',
      }),
    }),
  );
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: defaultCollectionId,
          name: 'Моя коллекция',
          description: null,
          is_default: true,
          slug: 'моя-коллекция',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: 0,
          duplicate_count: 0,
        },
      ]),
    }),
  );
  await page.route('**/api/v1/wishlist**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[],"page":1,"page_size":24,"total":0}',
    }),
  );
  await page.goto(`${ruOrigin}/wishlist`);
  await expect(page.getByRole('heading', { name: 'Вишлист', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Активные' })).toBeVisible();
  await expect(
    page.getByRole('button', { name: 'Добавить желаемую модель' }).first(),
  ).toBeVisible();
});
