import { expect, Page, Route, test } from '@playwright/test';
import { mkdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const catalogueId = 'b1000000-0000-4000-8000-000000000001';
const manufacturerId = 'b1000000-0000-4000-8000-000000000002';
const seriesId = 'b1000000-0000-4000-8000-000000000003';
const scaleId = 'b1000000-0000-4000-8000-000000000004';
const realCatalogueId = '711b0000-0000-4000-8000-000000000004';
const realCatalogueQuery = 'R1B Browser Fixture Model';
const gatewayOrigin = new URL(englishOrigin).origin;
const exchangePath = `/api/v1/catalogue/items/${catalogueId}/exchange-offers`;
const evidenceDirectory = resolve('..', 'artifacts', 'renovation-2026', 'R1B-20261027-01');

const imageUrl =
  'data:image/svg+xml;base64,' +
  Buffer.from(
    '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="640"><rect width="960" height="640" fill="#efe4d2"/><path d="M180 390h600" stroke="#173a31" stroke-width="24"/></svg>',
  ).toString('base64');

const manufacturer = {
  id: manufacturerId,
  name: 'Тантал',
  display_name: 'Тантал',
  public_slug: 'tantal',
  item_count: 1,
  series_count: 1,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

const series = {
  id: seriesId,
  manufacturer_id: manufacturerId,
  name: 'Саратовская серия',
  display_name: 'Саратовская серия',
  public_slug: 'saratov-series',
  item_count: 1,
  release_state: 'completed',
  catalogue_completeness: 'complete',
  expected_item_count: 1,
  release_start: '1972-01-01',
  release_end: '1972-12-31',
  release_date_precision: 'year',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

const scale = {
  id: scaleId,
  denominator: 43,
  display_name: '1:43',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

const catalogueItem = {
  id: catalogueId,
  manufacturer,
  brand: { id: 'b1000000-0000-4000-8000-000000000005', name: 'Москвич' },
  series,
  scale,
  name: 'Москвич-426',
  article_number: 'A1',
  issue_number: '27',
  prototype_model: '426',
  colour_name: 'Зелёный',
  release_date: '1972-01-01',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  aliases: ['Moskvich 426'],
  merged_into_id: null,
  merged_at: null,
  owned: false,
  wishlist_state: null,
  wishlist_item_id: null,
  catalogue_section: null,
  primary_image: {
    media_id: 'b1000000-0000-4000-8000-000000000006',
    url: imageUrl,
    url_expires_at: '2026-10-27T00:00:00Z',
    media_type: 'image/svg+xml',
    width: 960,
    height: 640,
    view_type: 'front',
    content_kind: 'prototype_illustration',
    prototype_granularity: 'exact_modification',
    alt_text: 'Тантал Москвич-426',
    attribution_required: false,
    public_attribution: null,
  },
};

const json = (body: unknown, status = 200) => ({
  status,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

async function mockCatalogueApis(page: Page): Promise<void> {
  await page.route('**/api/v1/catalogue/**', async (route: Route) => {
    const url = new URL(route.request().url());
    const path = url.pathname;
    if (path === exchangePath) {
      await route.continue();
      return;
    }
    if (path === '/api/v1/catalogue/overview') {
      await route.fulfill(
        json({ manufacturer_count: 1, series_count: 1, item_count: 1, presentation_groups: [] }),
      );
      return;
    }
    if (path === '/api/v1/catalogue/manufacturers') {
      await route.fulfill(json({ items: [manufacturer], page: 1, page_size: 100, total: 1 }));
      return;
    }
    if (path === '/api/v1/catalogue/manufacturer-groups') {
      await route.fulfill(json({ items: [], total: 0 }));
      return;
    }
    if (path === '/api/v1/catalogue/manufacturers/tantal') {
      await route.fulfill(json({ manufacturer, series: [series], item_count: 1 }));
      return;
    }
    if (path === '/api/v1/catalogue/brands') {
      await route.fulfill(
        json({ items: [catalogueItem.brand], page: 1, page_size: 100, total: 1 }),
      );
      return;
    }
    if (path === '/api/v1/catalogue/series') {
      await route.fulfill(json({ items: [series], page: 1, page_size: 100, total: 1 }));
      return;
    }
    if (path === '/api/v1/catalogue/series/saratov-series') {
      await route.fulfill(json({ series, manufacturer, item_count: 1 }));
      return;
    }
    if (path === '/api/v1/catalogue/scales') {
      await route.fulfill(json({ items: [scale], page: 1, page_size: 100, total: 1 }));
      return;
    }
    if (path === `/api/v1/catalogue/items/${catalogueId}/provenance`) {
      await route.fulfill(
        json({
          requested_catalogue_item_id: catalogueId,
          catalogue_item_id: catalogueId,
          summary: {
            fact_count: 0,
            supported_fact_count: 0,
            unsupported_fact_count: 0,
            conflicting_fact_count: 0,
            multiple_source_fact_count: 0,
            assertion_count: 0,
            truncated: false,
          },
          facts: [],
          specialized_evidence: {
            variants: 0,
            article_assignments: 0,
            price_evidence: 0,
            production_assignments: 0,
          },
          media_provenance_separate: true,
        }),
      );
      return;
    }
    if (path === `/api/v1/catalogue/items/${catalogueId}`) {
      await route.fulfill(json(catalogueItem));
      return;
    }
    if (path === '/api/v1/catalogue/items') {
      await route.fulfill(json({ items: [catalogueItem], page: 1, page_size: 24, total: 1 }));
      return;
    }
    await route.fulfill(json({ detail: { code: 'R1B_UNEXPECTED_CATALOGUE_REQUEST' } }, 501));
  });
}

async function expectNoOverflow(page: Page): Promise<void> {
  const width = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(width.scroll).toBeLessThanOrEqual(width.client + 1);
}

async function capture(page: Page, name: string): Promise<void> {
  if (process.env['SMC_CAPTURE_R1B'] !== '1') return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.screenshot({ path: resolve(evidenceDirectory, name), fullPage: true });
}

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/gu, '\\$&');
}

test('guest Catalogue remains continuous in EN/RU while the protected Exchange API stays private', async ({
  page,
}) => {
  const capabilities = await page.request.get(`${gatewayOrigin}/api/v1/runtime-capabilities`);
  expect(capabilities.status()).toBe(200);
  expect((await capabilities.json()).messaging_exchange_enabled).toBe(true);
  await page
    .context()
    .addCookies([{ name: 'smc-test-session', value: 'expired-r1b-session', url: gatewayOrigin }]);
  const authStatus = (await page.request.get(`${gatewayOrigin}/api/v1/auth/me`)).status();
  const protectedExchangeStatus = (
    await page.request.get(`${gatewayOrigin}${exchangePath}`)
  ).status();
  expect(authStatus).toBe(401);
  expect(protectedExchangeStatus).toBe(401);

  await mockCatalogueApis(page);
  await page.setViewportSize({ width: 390, height: 844 });
  const exchangeRequests: string[] = [];
  page.on('request', (request) => {
    if (new URL(request.url()).pathname === exchangePath) exchangeRequests.push(request.url());
  });

  await page.goto(`${englishOrigin}/catalogue/items/${catalogueId}`);
  await expect(page).toHaveURL(`${englishOrigin}/catalogue/items/${catalogueId}`);
  await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();
  await expect(page.getByRole('img', { name: 'Тантал Москвич-426' })).toBeVisible();
  await expect(page.getByText('Sign in to view exchange offers from collectors.')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Sign in', exact: true }).last()).toHaveAttribute(
    'href',
    `/en/login?returnUrl=%2Fcatalogue%2Fitems%2F${catalogueId}`,
  );
  await expect(page.getByText('private@example.test')).toHaveCount(0);
  await expect(page.getByText('private owner notes')).toHaveCount(0);
  await expectNoOverflow(page);
  await capture(page, 'guest-catalogue-en-390.png');
  await page.reload();
  await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();

  await page.goto(`${englishOrigin}/catalogue`);
  await expect(page.getByRole('heading', { level: 1, name: 'Catalogue' })).toBeVisible();
  await page.getByRole('link', { name: /Москвич-426/ }).click();
  await expect(page).toHaveURL(`${englishOrigin}/catalogue/items/${catalogueId}`);
  await page.goBack();
  await expect(page).toHaveURL(`${englishOrigin}/catalogue`);
  await expect(page.getByRole('heading', { level: 1, name: 'Catalogue' })).toBeVisible();

  await page.goto(`${englishOrigin}/catalogue/items/${catalogueId}`);
  await page
    .getByRole('navigation', { name: 'Breadcrumbs' })
    .getByRole('link', { name: 'Тантал' })
    .click();
  await expect(page).toHaveURL(`${englishOrigin}/catalogue/manufacturers/tantal`);
  await expect(page.getByRole('heading', { level: 1, name: 'Тантал' })).toBeVisible();
  await page.goto(`${englishOrigin}/catalogue/items/${catalogueId}`);
  await page
    .getByRole('navigation', { name: 'Breadcrumbs' })
    .getByRole('link', { name: 'Саратовская серия' })
    .click();
  await expect(page).toHaveURL(`${englishOrigin}/catalogue/series/saratov-series`);
  await expect(page.getByRole('heading', { level: 1, name: 'Саратовская серия' })).toBeVisible();

  await page.goto(`${russianOrigin}/catalogue/items/${catalogueId}`);
  await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();
  await expect(
    page.getByText('Войдите, чтобы посмотреть предложения коллекционеров по обмену.'),
  ).toBeVisible();
  await expect(page.getByRole('link', { name: 'Войти', exact: true }).last()).toHaveAttribute(
    'href',
    `/ru/login?returnUrl=%2Fcatalogue%2Fitems%2F${catalogueId}`,
  );
  await page.setViewportSize({ width: 320, height: 844 });
  await expectNoOverflow(page);
  await capture(page, 'guest-catalogue-ru-320.png');
  await page.reload();
  await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();

  await page.goto(`${russianOrigin}/catalogue`);
  await expect(page.getByRole('heading', { level: 1, name: 'Каталог' })).toBeVisible();
  await page.getByRole('link', { name: /Москвич-426/u }).click();
  await expect(page).toHaveURL(`${russianOrigin}/catalogue/items/${catalogueId}`);
  await page.goBack();
  await expect(page).toHaveURL(`${russianOrigin}/catalogue`);
  await expect(page.getByRole('heading', { level: 1, name: 'Каталог' })).toBeVisible();

  await page.goto(`${russianOrigin}/catalogue/items/${catalogueId}`);
  await page
    .getByRole('navigation', { name: 'Навигационная цепочка' })
    .getByRole('link', { name: 'Тантал' })
    .click();
  await expect(page).toHaveURL(`${russianOrigin}/catalogue/manufacturers/tantal`);
  await expect(page.getByRole('heading', { level: 1, name: 'Тантал' })).toBeVisible();
  await page.goto(`${russianOrigin}/catalogue/items/${catalogueId}`);
  await page
    .getByRole('navigation', { name: 'Навигационная цепочка' })
    .getByRole('link', { name: 'Саратовская серия' })
    .click();
  await expect(page).toHaveURL(`${russianOrigin}/catalogue/series/saratov-series`);
  await expect(page.getByRole('heading', { level: 1, name: 'Саратовская серия' })).toBeVisible();
  expect(exchangeRequests).toEqual([]);
  if (process.env['SMC_CAPTURE_R1B'] === '1') {
    await writeFile(
      resolve(evidenceDirectory, 'synthetic-network-summary.json'),
      `${JSON.stringify(
        {
          run_id: 'R1B-20261027-01',
          synthetic_catalogue_fixture: true,
          auth_me_status: authStatus,
          protected_exchange_status: protectedExchangeStatus,
          guest_page_exchange_requests: exchangeRequests,
          locales: ['en', 'ru'],
          viewport_widths: [390, 320],
        },
        null,
        2,
      )}\n`,
      'utf8',
    );
  }
});

test(
  'real isolated Catalogue APIs keep guest hard-load and refresh on the public detail',
  { tag: '@web-release' },
  async ({ page }) => {
    test.skip(
      process.env['SMC_R1B_REAL_CATALOGUE'] !== '1',
      'requires the guarded fixture installed by make e2e-web or make e2e',
    );
    const cataloguePage = await page.request.get(
      `${gatewayOrigin}/api/v1/catalogue/items?q=${encodeURIComponent(realCatalogueQuery)}&page=1&page_size=1`,
    );
    expect(cataloguePage.status()).toBe(200);
    const pagePayload = (await cataloguePage.json()) as {
      items: Array<{
        id: string;
        name: string;
        manufacturer: { id: string; name: string; public_slug: string | null };
        series: { id: string; name: string; public_slug: string | null } | null;
      }>;
    };
    expect(pagePayload.items).toHaveLength(1);
    const published = pagePayload.items[0]!;
    expect(published.id).toBe(realCatalogueId);
    const realExchangePath = `/api/v1/catalogue/items/${published.id}/exchange-offers`;
    const realExchangeRequests: string[] = [];
    page.on('request', (request) => {
      if (new URL(request.url()).pathname === realExchangePath) {
        realExchangeRequests.push(request.url());
      }
    });
    await page
      .context()
      .addCookies([
        { name: 'smc-test-session', value: 'expired-r1b-real-session', url: gatewayOrigin },
      ]);
    const authStatus = (await page.request.get(`${gatewayOrigin}/api/v1/auth/me`)).status();
    const protectedExchangeStatus = (
      await page.request.get(`${gatewayOrigin}${realExchangePath}`)
    ).status();
    const publicDetail = await page.request.get(
      `${gatewayOrigin}/api/v1/catalogue/items/${published.id}`,
    );
    expect(authStatus).toBe(401);
    expect(protectedExchangeStatus).toBe(401);
    expect(publicDetail.status()).toBe(200);
    const publicDetailPayload = (await publicDetail.json()) as Record<string, unknown>;
    expect(publicDetailPayload['owned']).toBe(false);
    expect(publicDetailPayload['wishlist_state']).toBeNull();
    expect(publicDetailPayload['wishlist_item_id']).toBeNull();
    for (const privateKey of [
      'owner_user_id',
      'purchase_price',
      'private_notes',
      'tags',
      'photos',
      'acquisition',
    ]) {
      expect(publicDetailPayload).not.toHaveProperty(privateKey);
    }
    await page.setViewportSize({ width: 390, height: 844 });

    await page.goto(`${englishOrigin}/catalogue/items/${published.id}`);
    await expect(page).toHaveURL(`${englishOrigin}/catalogue/items/${published.id}`);
    await expect(page.getByRole('heading', { level: 1, name: published.name })).toBeVisible();
    await expect(page.getByText('Sign in to view exchange offers from collectors.')).toHaveCount(0);
    await expectNoOverflow(page);
    await page.reload();
    await expect(page.getByRole('heading', { level: 1, name: published.name })).toBeVisible();

    await page.goto(
      `${englishOrigin}/catalogue/search?q=${encodeURIComponent(realCatalogueQuery)}`,
    );
    await page
      .getByRole('link', { name: new RegExp(escapeRegExp(published.name), 'u') })
      .first()
      .click();
    await expect(page).toHaveURL(`${englishOrigin}/catalogue/items/${published.id}`);
    await page.goBack();
    await expect(page).toHaveURL(
      `${englishOrigin}/catalogue/search?q=${encodeURIComponent(realCatalogueQuery)}`,
    );

    const manufacturerPath = published.manufacturer.public_slug ?? published.manufacturer.id;
    await page.goto(`${englishOrigin}/catalogue/items/${published.id}`);
    await page
      .getByRole('navigation', { name: 'Breadcrumbs' })
      .getByRole('link', { name: published.manufacturer.name })
      .click();
    await expect(page).toHaveURL(`${englishOrigin}/catalogue/manufacturers/${manufacturerPath}`);
    await expect(
      page.getByRole('heading', { level: 1, name: published.manufacturer.name }),
    ).toBeVisible();
    if (published.series) {
      const seriesPath = published.series.public_slug ?? published.series.id;
      await page.goto(`${englishOrigin}/catalogue/items/${published.id}`);
      await page
        .getByRole('navigation', { name: 'Breadcrumbs' })
        .getByRole('link', { name: published.series.name })
        .click();
      await expect(page).toHaveURL(`${englishOrigin}/catalogue/series/${seriesPath}`);
      await expect(
        page.getByRole('heading', { level: 1, name: published.series.name }),
      ).toBeVisible();
    }

    await page.goto(`${russianOrigin}/catalogue/items/${published.id}`);
    await expect(page.getByRole('heading', { level: 1, name: published.name })).toBeVisible();
    await expect(
      page.getByText('Войдите, чтобы посмотреть предложения коллекционеров по обмену.'),
    ).toHaveCount(0);
    await capture(page, 'guest-catalogue-real-api-detail-ru-390.png');
    await page.reload();
    await expect(page.getByRole('heading', { level: 1, name: published.name })).toBeVisible();
    await page.goto(
      `${russianOrigin}/catalogue/search?q=${encodeURIComponent(realCatalogueQuery)}`,
    );
    await page
      .getByRole('link', { name: new RegExp(escapeRegExp(published.name), 'u') })
      .first()
      .click();
    await expect(page).toHaveURL(`${russianOrigin}/catalogue/items/${published.id}`);
    await page.goBack();
    await expect(page).toHaveURL(
      `${russianOrigin}/catalogue/search?q=${encodeURIComponent(realCatalogueQuery)}`,
    );

    await page.goto(`${russianOrigin}/catalogue/items/${published.id}`);
    await page
      .getByRole('navigation', { name: 'Навигационная цепочка' })
      .getByRole('link', { name: published.manufacturer.name })
      .click();
    await expect(page).toHaveURL(`${russianOrigin}/catalogue/manufacturers/${manufacturerPath}`);
    if (published.series) {
      const seriesPath = published.series.public_slug ?? published.series.id;
      await page.goto(`${russianOrigin}/catalogue/items/${published.id}`);
      await page
        .getByRole('navigation', { name: 'Навигационная цепочка' })
        .getByRole('link', { name: published.series.name })
        .click();
      await expect(page).toHaveURL(`${russianOrigin}/catalogue/series/${seriesPath}`);
    }
    expect(realExchangeRequests).toEqual([]);
    if (process.env['SMC_CAPTURE_R1B'] === '1') {
      await writeFile(
        resolve(evidenceDirectory, 'real-api-network-summary.json'),
        `${JSON.stringify(
          {
            run_id: 'R1B-20261027-01',
            synthetic_catalogue_fixture: false,
            auth_me_status: authStatus,
            public_detail_status: publicDetail.status(),
            protected_exchange_status: protectedExchangeStatus,
            guest_page_exchange_requests: realExchangeRequests,
            locales: ['en', 'ru'],
            viewport_widths: [390],
            checked_navigation: ['list-detail-back', 'manufacturer', 'series'],
          },
          null,
          2,
        )}\n`,
        'utf8',
      );
    }
  },
);

test(
  'disabled Exchange capability keeps guest Catalogue free of Exchange UI and requests',
  { tag: '@web-release' },
  async ({ page }) => {
    await page.route('**/api/v1/runtime-capabilities', (route) =>
      route.fulfill(json({ messaging_exchange_enabled: false, community_network_enabled: false })),
    );
    await mockCatalogueApis(page);
    const exchangeRequests: string[] = [];
    page.on('request', (request) => {
      if (new URL(request.url()).pathname === exchangePath) exchangeRequests.push(request.url());
    });

    await page.goto(`${englishOrigin}/catalogue/items/${catalogueId}`);
    await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Available for exchange' })).toHaveCount(0);
    await expect(page.getByText('Sign in to view exchange offers from collectors.')).toHaveCount(0);
    expect(exchangeRequests).toEqual([]);
  },
);

test('an expired authenticated shell still redirects on the real protected Exchange 401', async ({
  page,
}) => {
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: 'b1000000-0000-4000-8000-000000000010',
        email: 'expired@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: 'b1000000-0000-4000-8000-000000000011',
        default_collection_name: 'Expired session fixture',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/public-profile', (route) =>
    route.fulfill(
      json({
        handle: 'expired-fixture',
        display_name: 'Expired Fixture',
        bio: null,
        location: null,
        interests: [],
        links: [],
        status: 'active',
        updated_at: '2026-10-26T00:00:00Z',
      }),
    ),
  );
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill(json({ unread_count: 0 })),
  );
  await page.route('**/api/v1/direct-conversations/unread-count', (route) =>
    route.fulfill(json({ unread_conversation_count: 0 })),
  );
  await page.route('**/api/v1/moderation/capabilities', (route) =>
    route.fulfill(json({ can_moderate_community: false })),
  );
  await mockCatalogueApis(page);

  const exchangeResponse = page.waitForResponse(
    (response) => new URL(response.url()).pathname === exchangePath,
  );
  await page.goto(`${englishOrigin}/catalogue/items/${catalogueId}`);
  expect((await exchangeResponse).status()).toBe(401);
  await expect(page).toHaveURL(`${englishOrigin}/login`);
});
