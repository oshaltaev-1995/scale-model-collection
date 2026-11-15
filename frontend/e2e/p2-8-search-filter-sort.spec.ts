import { expect, Page, Route, test } from '@playwright/test';
import { selectSingleCollectionScope } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const ownerId = '11111111-1111-4111-8111-111111111111';
const defaultCollectionId = '22222222-2222-4222-8222-222222222222';
const secondCollectionId = '33333333-3333-4333-8333-333333333333';

function item(
  id: string,
  name: string,
  collectionId = defaultCollectionId,
  lifecycleStatus = 'owned',
  modelNumber = '1001',
) {
  return {
    id,
    collection_id: collectionId,
    name,
    lifecycle_status: lifecycleStatus,
    holding_role: 'collection',
    vehicle_type: 'car',
    prototype_brand: 'Volvo',
    prototype_model: '240',
    model_manufacturer: 'Minichamps',
    model_number: modelNumber,
    article_number: 'A-1',
    series: 'Heritage',
    scale: '1:43',
    colour: 'Blue',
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
}

function collection(id: string, name: string, isDefault: boolean) {
  return {
    id,
    name,
    description: null,
    is_default: isDefault,
    slug: name.toLowerCase().replaceAll(' ', '-'),
    created_at: '2026-08-28T10:00:00Z',
    updated_at: '2026-08-28T10:00:00Z',
    archived_at: null,
    item_count: 1,
    duplicate_count: 0,
  };
}

async function mockIdentityAndCollections(page: Page, origin: string): Promise<void> {
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p2-8-csrf', url: origin }]);
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: ownerId,
        email: 'p2-8@example.test',
        preferred_locale: origin === englishOrigin ? 'en' : 'ru',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: defaultCollectionId,
        default_collection_name:
          origin === englishOrigin ? 'Main Collection' : 'Основная коллекция',
      }),
    }),
  );
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        collection(
          defaultCollectionId,
          origin === englishOrigin ? 'Main Collection' : 'Основная коллекция',
          true,
        ),
        collection(
          secondCollectionId,
          origin === englishOrigin ? 'Second Collection' : 'Вторая коллекция',
          false,
        ),
      ]),
    }),
  );
  await page.route('**/api/v1/collections/*/categories', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/collections/*/characteristics', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/tags', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: 'tag-favourite',
          name: 'Favourite',
          created_at: '2026-08-29T08:00:00Z',
          updated_at: '2026-08-29T08:00:00Z',
          usage_count: 2,
        },
        {
          id: 'tag-ussr',
          name: 'СССР',
          created_at: '2026-08-29T08:00:00Z',
          updated_at: '2026-08-29T08:00:00Z',
          usage_count: 1,
        },
      ]),
    }),
  );
  await page.route('**/api/v1/catalogue/progress', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"items":[]}' }),
  );
  await page.route('**/api/v1/catalogue/items**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[],"page":1,"page_size":6,"total":0}',
    }),
  );
  await page.route('**/api/v1/feed**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[],"next_cursor":null}',
    }),
  );
}

function fulfillCollectionItems(
  route: Route,
  rows: ReturnType<typeof item>[],
  total = rows.length,
) {
  const url = new URL(route.request().url());
  return route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({
      items: rows,
      page: Number(url.searchParams.get('page') ?? '1'),
      page_size: Number(url.searchParams.get('page_size') ?? '24'),
      total,
    }),
  });
}

test('Collection filters compose, sort direction is explicit, and filtered zero is recoverable', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await mockIdentityAndCollections(page, englishOrigin);
  const requests: URL[] = [];
  await page.route('**/api/v1/collections/*/items**', (route) => {
    const url = new URL(route.request().url());
    requests.push(url);
    const rows = url.searchParams.get('brand') === 'Missing' ? [] : [item('item-1', 'Volvo 240')];
    const hasSemanticFilter = [
      'q',
      'condition',
      'manufacturer',
      'brand',
      'series',
      'scale',
      'vehicle_type',
      'category_id',
      'lifecycle',
    ].some((name) => url.searchParams.has(name));
    return fulfillCollectionItems(route, rows, hasSemanticFilter ? rows.length : 25);
  });

  await page.goto(`${englishOrigin}/collections`);
  await expect(page.getByText('Volvo 240')).toBeVisible();
  await page.getByRole('button', { name: 'Next' }).click();
  await expect.poll(() => requests.at(-1)?.searchParams.get('page')).toBe('2');

  await page.getByLabel('Search items').fill('private note');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await expect.poll(() => requests.at(-1)?.searchParams.get('page')).toBe('1');
  await page.locator('#sort').selectOption('name');
  await expect.poll(() => requests.at(-1)?.searchParams.get('sort_direction')).toBe('asc');
  await page.locator('#sort').selectOption('model_number');
  await expect.poll(() => requests.at(-1)?.searchParams.get('sort_by')).toBe('model_number');
  await expect.poll(() => requests.at(-1)?.searchParams.get('sort_direction')).toBe('asc');
  await page.getByLabel('Direction').selectOption('desc');
  await page.getByText('Filters', { exact: true }).click();
  await page.getByRole('textbox', { name: 'Manufacturer', exact: true }).fill('Minichamps');
  await page.getByLabel('Brand').fill('Volvo');
  await page.getByLabel('Series').fill('Heritage');
  await page.getByRole('button', { name: 'Apply filters' }).click();

  await expect.poll(() => requests.at(-1)?.searchParams.get('brand')).toBe('Volvo');
  const composed = requests.at(-1)!;
  expect(composed.searchParams.get('q')).toBe('private note');
  expect(composed.searchParams.get('manufacturer')).toBe('Minichamps');
  expect(composed.searchParams.get('series')).toBe('Heritage');
  expect(composed.searchParams.get('sort_by')).toBe('model_number');
  expect(composed.searchParams.get('sort_direction')).toBe('desc');
  expect(composed.searchParams.get('page')).toBe('1');
  await expect(page.getByText('Active filters', { exact: true })).toBeVisible();
  await expect(page.locator('.active-filter-chips button')).toHaveCount(3);

  await page.getByRole('tab', { name: 'Former Items' }).click();
  const lifecycle = page.getByLabel('Lifecycle');
  await expect(lifecycle.locator('option[value="lost"], option[value="disposed"]')).toHaveCount(0);
  await lifecycle.selectOption('sold');
  await page.getByRole('button', { name: 'Apply filters' }).click();
  await expect.poll(() => requests.at(-1)?.searchParams.get('lifecycle')).toBe('sold');
  expect(requests.at(-1)?.searchParams.get('view')).toBe('former');
  expect(requests.at(-1)?.searchParams.get('page')).toBe('1');

  await page.locator('#filter-brand').fill('Missing');
  await page.getByRole('button', { name: 'Apply filters' }).click();
  await expect(page.getByRole('heading', { name: 'No matching items' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Add manually' })).toBeHidden();

  await page.getByRole('button', { name: 'Clear filters' }).first().click();
  await page.getByRole('button', { name: 'Clear search' }).first().click();
  await expect(page.getByText('Volvo 240')).toBeVisible();
  await expect(page.getByText('Results: 25')).toBeVisible();
});

test('a late response from a previous Collection cannot replace the selected Collection results', async ({
  page,
}) => {
  await mockIdentityAndCollections(page, englishOrigin);
  let markSecondStarted!: () => void;
  const secondStarted = new Promise<void>((resolve) => (markSecondStarted = resolve));
  let releaseSecond!: () => void;
  const secondRelease = new Promise<void>((resolve) => (releaseSecond = resolve));

  await page.route('**/api/v1/collections/*/items**', async (route) => {
    const url = new URL(route.request().url());
    if (url.pathname.includes(secondCollectionId)) {
      markSecondStarted();
      await secondRelease;
      await fulfillCollectionItems(route, [
        item('late-item', 'Late second item', secondCollectionId),
      ]).catch(() => undefined);
      return;
    }
    await fulfillCollectionItems(route, [item('current-item', 'Current main item')]);
  });

  await page.goto(`${englishOrigin}/collections`);
  await expect(page.getByText('Current main item')).toBeVisible();
  await selectSingleCollectionScope(page, secondCollectionId);
  await secondStarted;
  await selectSingleCollectionScope(page, defaultCollectionId);
  await expect(page.getByText('Current main item')).toBeVisible();
  releaseSecond();
  await expect(page.getByText('Late second item')).toBeHidden();
  await expect(page.getByText('Current main item')).toBeVisible();
});

test('model-number sorting renders global natural order in both directions with missing values last', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await mockIdentityAndCollections(page, englishOrigin);
  const ascending = [
    item('natural-a1', 'Model A1', defaultCollectionId, 'owned', 'A1'),
    item('natural-a2', 'Model A2', defaultCollectionId, 'owned', 'A2'),
    item('natural-a10', 'Model A10', defaultCollectionId, 'owned', 'A10'),
    item('natural-a20', 'Model A20', defaultCollectionId, 'owned', 'A20'),
    item('natural-special', 'Special item', defaultCollectionId, 'owned', 'Special'),
    item('natural-blank', 'Blank number', defaultCollectionId, 'owned', ''),
  ];
  const descending = [
    ascending[3],
    ascending[2],
    ascending[1],
    ascending[0],
    ascending[4],
    ascending[5],
  ];
  await page.route('**/api/v1/collections/*/items**', (route) => {
    const url = new URL(route.request().url());
    const rows =
      url.searchParams.get('sort_by') === 'model_number' &&
      url.searchParams.get('sort_direction') === 'desc'
        ? descending
        : ascending;
    return fulfillCollectionItems(route, rows);
  });

  await page.goto(`${englishOrigin}/collections`);
  await page.locator('#sort').selectOption('model_number');
  await expect(page.locator('.item-card .card-title')).toHaveText([
    'Model A1',
    'Model A2',
    'Model A10',
    'Model A20',
    'Special item',
    'Blank number',
  ]);

  await page.getByLabel('Direction').selectOption('desc');
  await expect(page.locator('.item-card .card-title')).toHaveText([
    'Model A20',
    'Model A10',
    'Model A2',
    'Model A1',
    'Special item',
    'Blank number',
  ]);
});

test('personal search paginates beyond twelve results and keeps Collection context', async ({
  page,
}) => {
  await mockIdentityAndCollections(page, englishOrigin);
  const requestedPages: string[] = [];
  await page.route('**/api/v1/search/items**', (route) => {
    const url = new URL(route.request().url());
    if (url.searchParams.get('sort') === 'created') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: '{"items":[],"page":1,"page_size":8,"total":0}',
      });
    }
    const requestedPage = url.searchParams.get('page') ?? '1';
    requestedPages.push(requestedPage);
    const rows =
      requestedPage === '2'
        ? [
            {
              ...item('item-13', 'Thirteenth model'),
              collection_name: 'Main Collection',
            },
          ]
        : Array.from({ length: 12 }, (_, index) => ({
            ...item(`item-${index + 1}`, `Model ${index + 1}`),
            collection_name: 'Main Collection',
          }));
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: rows, page: Number(requestedPage), page_size: 12, total: 13 }),
    });
  });

  await page.goto(`${englishOrigin}/home`);
  await expect(page.getByText('Results: 13')).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText('Main Collection · Collection').first()).toBeVisible();
  await page.getByRole('button', { name: 'Next' }).click();
  await expect(page.getByText('Thirteenth model')).toBeVisible();
  expect(requestedPages).toContain('2');
  await expect(page.getByRole('button', { name: 'Next' })).toBeDisabled();
});

test('Russian search and filter controls remain usable at 360 px without page overflow', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await mockIdentityAndCollections(page, russianOrigin);
  await page.route('**/api/v1/collections/*/items**', (route) =>
    fulfillCollectionItems(route, [item('ru-item', 'Вольво 240')]),
  );

  await page.goto(`${russianOrigin}/collections`);
  await expect(page.getByLabel('Поиск моделей')).toBeVisible();
  await expect(page.getByLabel('Направление')).toBeVisible();
  await expect(
    page.getByLabel('Сортировка').getByRole('option', { name: 'Номер модели' }),
  ).toHaveCount(1);
  await page.getByText('Фильтры', { exact: true }).click();
  await expect(page.getByRole('textbox', { name: 'Производитель', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Применить фильтры' })).toBeVisible();
  const mobileOverflow = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
    offenders: [...document.querySelectorAll<HTMLElement>('body *')]
      .filter((element) => {
        const rect = element.getBoundingClientRect();
        return rect.right > document.documentElement.clientWidth + 1 || rect.left < -1;
      })
      .slice(0, 8)
      .map((element) => {
        const rect = element.getBoundingClientRect();
        return `${element.tagName.toLowerCase()}.${element.className}[${rect.left},${rect.right};${rect.width}]`;
      }),
  }));
  expect(mobileOverflow.scrollWidth, mobileOverflow.offenders.join('\n')).toBe(
    mobileOverflow.clientWidth,
  );
  await page.setViewportSize({ width: 820, height: 1180 });
  const tabletOverflow = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
    offenders: [...document.querySelectorAll<HTMLElement>('body *')]
      .filter((element) => {
        const rect = element.getBoundingClientRect();
        return rect.right > document.documentElement.clientWidth + 1 || rect.left < -1;
      })
      .slice(0, 8)
      .map((element) => {
        const rect = element.getBoundingClientRect();
        return `${element.tagName.toLowerCase()}.${element.className}[${rect.left},${rect.right};${rect.width}]`;
      }),
    filters: (() => {
      const element = document.querySelector<HTMLElement>('.filters');
      const parent = element?.parentElement;
      if (!element || !parent) return null;
      const style = getComputedStyle(element);
      const parentStyle = getComputedStyle(parent);
      return {
        bounds: element.getBoundingClientRect().toJSON(),
        flex: style.flex,
        width: style.width,
        parentDisplay: parentStyle.display,
        parentBounds: parent.getBoundingClientRect().toJSON(),
      };
    })(),
  }));
  expect(
    tabletOverflow.scrollWidth,
    `${tabletOverflow.offenders.join('\n')}\n${JSON.stringify(tabletOverflow.filters)}`,
  ).toBeLessThanOrEqual(tabletOverflow.clientWidth);
});

test('P2.9 Collection and Home send repeated Tag IDs with AND state and remain phone-safe', async ({
  page,
}) => {
  await mockIdentityAndCollections(page, englishOrigin);
  const collectionRequests: URL[] = [];
  const homeRequests: URL[] = [];
  await page.route('**/api/v1/collections/*/items**', (route) => {
    collectionRequests.push(new URL(route.request().url()));
    return fulfillCollectionItems(route, []);
  });
  await page.route('**/api/v1/search/items**', (route) => {
    homeRequests.push(new URL(route.request().url()));
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[],"page":1,"page_size":12,"total":0}',
    });
  });

  await page.goto(`${englishOrigin}/collections`);
  await page.locator('details.filters summary').click();
  await page.getByLabel('Favourite').check();
  await page.getByLabel('СССР').check();
  await page.getByRole('button', { name: 'Apply filters' }).click();
  expect(collectionRequests.at(-1)?.searchParams.getAll('tag_ids')).toEqual([
    'tag-favourite',
    'tag-ussr',
  ]);
  await selectSingleCollectionScope(page, secondCollectionId);
  expect(collectionRequests.at(-1)?.searchParams.getAll('tag_ids')).toEqual([
    'tag-favourite',
    'tag-ussr',
  ]);

  await page.goto(`${englishOrigin}/home`);
  await page.locator('details.tag-filter summary').click();
  await page.getByLabel('Favourite').check();
  await page.getByLabel('СССР').check();
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  expect(homeRequests.at(-1)?.searchParams.getAll('tag_ids')).toEqual([
    'tag-favourite',
    'tag-ussr',
  ]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth + 1),
  );
});
