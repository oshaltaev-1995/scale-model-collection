import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const origin = englishOrigin;
const userId = '11111111-1111-4111-8111-111111111111';
const defaultCollectionId = '22222222-2222-4222-8222-222222222222';
const secondCollectionId = '33333333-3333-4333-8333-333333333333';
const wishlistId = '44444444-4444-4444-8444-444444444444';
const itemId = '55555555-5555-4555-8555-555555555555';

async function mockSession(page: Page, locale: 'en' | 'ru' = 'en'): Promise<void> {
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
        preferred_locale: locale,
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

const releaseCatalogueId = '66666666-6666-4666-8666-666666666666';

function releaseModel(name: string, manufacturer: string) {
  return {
    id: releaseCatalogueId,
    manufacturer: {
      id: '77777777-7777-4777-8777-777777777777',
      name: manufacturer,
      created_at: '2026-08-23T10:00:00Z',
      updated_at: '2026-08-23T10:00:00Z',
    },
    brand: { id: '88888888-8888-4888-8888-888888888888', name: 'VAZ' },
    series: null,
    scale: null,
    name,
    article_number: 'A9',
    issue_number: null,
    prototype_model: 'VAZ-2101',
    colour_name: null,
    release_date: null,
    created_at: '2026-08-23T10:00:00Z',
    updated_at: '2026-08-23T10:00:00Z',
    aliases: [],
    primary_image: null,
  };
}

const releaseLocales = [
  {
    locale: 'en',
    origin: englishOrigin,
    model: 'VAZ-2101',
    manufacturer: 'Saratov',
    add: 'Add to Favourites',
    added: 'Remove from Favourites',
    addError: 'Could not update this Favourites item.',
    openNavigation: 'Open navigation',
    navigationDialog: 'Navigate',
    navigation: 'Favourites',
    heading: 'My Favourites',
    removal: 'Remove this Favourites item?',
    cancel: 'Cancel',
    remove: 'Remove',
    empty: 'No Favourites items in this view',
  },
  {
    locale: 'ru',
    origin: russianOrigin,
    model: 'ВАЗ-2101',
    manufacturer: 'Саратов',
    add: 'Добавить в избранное',
    added: 'Убрать из избранного',
    addError: 'Не удалось обновить эту запись избранного.',
    openNavigation: 'Открыть навигацию',
    navigationDialog: 'Навигация',
    navigation: 'Избранное',
    heading: 'Моё избранное',
    removal: 'Удалить эту модель из избранного?',
    cancel: 'Отмена',
    remove: 'Удалить',
    empty: 'В этом разделе избранного пока пусто',
  },
] as const;

async function openMobileFavourites(
  page: Page,
  copy: (typeof releaseLocales)[number],
): Promise<void> {
  await page.getByRole('button', { name: copy.openNavigation, exact: true }).click();
  await page
    .getByRole('dialog', { name: copy.navigationDialog, exact: true })
    .getByRole('link', { name: copy.navigation, exact: true })
    .click();
}

for (const copy of releaseLocales) {
  test(
    `Favourites keeps canonical identity through retry and removal (${copy.locale})`,
    {
      tag: '@web-release',
    },
    async ({ page }) => {
      await mockSession(page, copy.locale);
      const detailPath = '/catalogue/items/' + releaseCatalogueId;
      await page.route('**/api/v1' + detailPath, (route) =>
        route.fulfill({ json: releaseModel(copy.model, copy.manufacturer) }),
      );
      const saved = {
        id: wishlistId,
        name: 'Original saved name',
        manufacturer: 'Original saved manufacturer',
        catalogue_item_id: releaseCatalogueId,
        catalogue_display_name: copy.model,
        catalogue_manufacturer: copy.manufacturer,
        article_number: 'A9',
        state: 'active',
      };
      let active = false;
      const writes: { method: string; path: string }[] = [];
      const savedPath = '/api/v1/wishlist/catalogue/' + releaseCatalogueId;
      const dismissPath = '/api/v1/wishlist/' + wishlistId + '/dismiss';
      await page.route(
        (url) =>
          url.pathname === '/api/v1/wishlist' || url.pathname.startsWith('/api/v1/wishlist/'),
        async (route) => {
          const request = route.request();
          const url = new URL(request.url());
          const method = request.method();
          if (method !== 'GET') writes.push({ method, path: url.pathname });
          if (method === 'PUT' && url.pathname === savedPath) {
            if (writes.length === 1) {
              await route.fulfill({ status: 503, json: { detail: { code: 'TEST_RETRY' } } });
            } else {
              active = true;
              await route.fulfill({ json: saved });
            }
          } else if (method === 'GET' && url.pathname === '/api/v1/wishlist') {
            expect(url.searchParams.get('state')).toBe('active');
            expect(url.searchParams.get('catalogue_only')).toBe('true');
            const rows = active ? [saved] : [];
            await route.fulfill({
              json: { items: rows, page: 1, page_size: 12, total: rows.length },
            });
          } else if (method === 'POST' && url.pathname === dismissPath) {
            active = false;
            await route.fulfill({ json: { ...saved, state: 'dismissed' } });
          } else {
            await route.fulfill({
              status: 400,
              json: { detail: { code: 'UNEXPECTED_FAVOURITES_ROUTE' } },
            });
          }
        },
      );

      await page.goto(copy.origin + detailPath);
      const add = page.getByRole('button', { name: copy.add, exact: true });
      await add.click();
      await expect(page.getByRole('alert')).toContainText(copy.addError);
      await expect(add).toHaveAttribute('aria-pressed', 'false');
      await add.click();
      await expect(page.getByRole('button', { name: copy.added, exact: true })).toHaveAttribute(
        'aria-pressed',
        'true',
      );
      await openMobileFavourites(page, copy);
      await expect(page.getByRole('heading', { level: 1, name: copy.heading })).toBeVisible();
      const card = page.locator('.wishlist-card');
      await expect(card).toHaveCount(1);
      await expect(card.getByRole('link', { name: copy.model })).toHaveAttribute(
        'href',
        new URL(copy.origin).pathname + detailPath,
      );
      await expect(card).toContainText(copy.manufacturer);
      await expect(card).not.toContainText('Original saved name');

      const remove = card.getByRole('button', { pressed: true });
      const dialog = page.getByRole('dialog', { name: copy.removal });
      await remove.click();
      await dialog.getByRole('button', { name: copy.cancel, exact: true }).click();
      await expect(remove).toBeFocused();
      expect(writes).toEqual([
        { method: 'PUT', path: savedPath },
        { method: 'PUT', path: savedPath },
      ]);

      await remove.click();
      await dialog.getByRole('button', { name: copy.remove, exact: true }).click();
      await expect(page.getByText(copy.empty, { exact: true })).toBeVisible();
      await expect(card).toHaveCount(0);
      expect(writes).toEqual([
        { method: 'PUT', path: savedPath },
        { method: 'PUT', path: savedPath },
        { method: 'POST', path: dismissPath },
      ]);
    },
  );
}

test(
  'guest Favourites asks for sign-in and preserves the public model destination',
  {
    tag: '@web-release',
  },
  async ({ page }) => {
    await mockSession(page);
    await page.route('**/api/v1/auth/me', (route) =>
      route.fulfill({ status: 401, json: { detail: { code: 'AUTH_SESSION_EXPIRED' } } }),
    );
    const detailPath = '/catalogue/items/' + releaseCatalogueId;
    await page.route('**/api/v1' + detailPath, (route) =>
      route.fulfill({ json: releaseModel('VAZ-2101', 'Saratov') }),
    );
    const wishlistRequests: string[] = [];
    await page.route(
      (url) => url.pathname === '/api/v1/wishlist' || url.pathname.startsWith('/api/v1/wishlist/'),
      async (route) => {
        wishlistRequests.push(route.request().method());
        await route.fulfill({ status: 401, json: { detail: { code: 'AUTH_REQUIRED' } } });
      },
    );

    await page.goto(
      englishOrigin + detailPath + '?addToCollection=legacy&ownership=owned&from=catalogue',
    );
    const heart = page.getByRole('button', { name: 'Add to Favourites', exact: true });
    await heart.click();
    const invitation = page.getByRole('dialog', { name: 'Sign in to use Favourites' });
    const signIn = invitation.getByRole('link', { name: 'Sign in', exact: true });
    await expect(signIn).toHaveAttribute(
      'href',
      '/en/login?returnUrl=' + encodeURIComponent(detailPath + '?from=catalogue'),
    );
    await page.keyboard.press('Escape');
    await expect(invitation).toHaveCount(0);
    await expect(heart).toBeFocused();
    await openMobileFavourites(page, releaseLocales[0]);
    await expect(page).toHaveURL(englishOrigin + '/login?returnUrl=%2Fwishlist');
    await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible();
    expect(wishlistRequests).toEqual([]);
  },
);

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
  await page.getByRole('button', { name: /^Add to collection: / }).click();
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
