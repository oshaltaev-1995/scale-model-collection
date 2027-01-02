import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const catalogueId = '93000000-0000-4000-8000-000000000001';
const canonicalId = '93000000-0000-4000-8000-000000000002';
const deagostiniId = '93000000-0000-4000-8000-000000000020';
const istModelsId = '93000000-0000-4000-8000-000000000021';
const reviewDirectory = resolve('..', 'artifacts', 'ui-review', 'x3a-catalogue');
const completionReviewDirectory = resolve(
  '..',
  'artifacts',
  'ui-review',
  'catalogue-ui-completion',
);
const deagostiniSeries = [
  ['93000000-0000-4000-8000-000000000030', 'Автолегенды СССР', 153],
  ['93000000-0000-4000-8000-000000000031', 'Автолегенды СССР. Грузовики', 56],
  ['93000000-0000-4000-8000-000000000032', 'Автолегенды. Новая эпоха', 39],
  ['93000000-0000-4000-8000-000000000033', 'Автомобиль на службе', 80],
  ['b39b47e8-658c-5487-87c6-9ca780b71962', 'Автолегенды СССР — Лучшее', 148],
  ['56ba47cd-f38e-55f7-9665-6c4697f38e99', 'Автолегенды СССР. Спецвыпуск «Спорт»', 9],
  ['73c1e8fc-e246-534d-b355-94f11ceef29c', 'Автолегенды СССР — Милиция СССР', 11],
  ['91697757-c5b4-5114-a000-862b113d3a41', 'Автолегенды СССР и Соцстран', 133],
  ['c3226fef-4772-5210-a351-192f2f7f24b6', 'Автолегенды СССР. Спецвыпуски', 4],
  ['7244ab28-1462-5965-9302-acdee28e1f7f', 'Автолегенды СССР. УАЗ на службе', 8],
] as const;

const json = (body: unknown) => ({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

const catalogueItem = {
  id: catalogueId,
  manufacturer: {
    id: '93000000-0000-4000-8000-000000000010',
    name: 'Тантал',
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  },
  brand: { id: '93000000-0000-4000-8000-000000000011', name: 'Москвич' },
  series: {
    id: '93000000-0000-4000-8000-000000000012',
    manufacturer_id: '93000000-0000-4000-8000-000000000010',
    name: 'Саратовская серия',
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  },
  scale: {
    id: '93000000-0000-4000-8000-000000000013',
    denominator: 43,
    display_name: '1:43',
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  },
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
  primary_image: null,
  catalogue_section: { key: 'saratov-lineage', display_name: 'Saratov line' },
};

function catalogueImage(width: number, height: number, suffix: string) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}"><rect width="100%" height="100%" fill="#f3ead8"/><path d="M${width * 0.2} ${height * 0.65}h${width * 0.6}" stroke="#173a31" stroke-width="12"/></svg>`;
  return {
    media_id: `media-${suffix}`,
    url: `data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}`,
    url_expires_at: new Date(Date.now() + 3_600_000).toISOString(),
    media_type: 'image/webp',
    width,
    height,
    view_type: 'front',
    content_kind: 'prototype_illustration',
    prototype_granularity: 'exact_modification',
    alt_text: 'Тантал Москвич-426',
    attribution_required: false,
    public_attribution: null,
  };
}

async function mockPublishedCatalogueImages(page: Page): Promise<void> {
  await page.route('**/api/v1/catalogue/items?**', (route) =>
    route.fulfill(
      json({
        items: [{ ...catalogueItem, primary_image: catalogueImage(960, 640, 'gallery') }],
        page: 1,
        page_size: 24,
        total: 1,
      }),
    ),
  );
  await page.route(`**/api/v1/catalogue/items/${catalogueId}`, (route) =>
    route.fulfill(json({ ...catalogueItem, primary_image: catalogueImage(1536, 1024, 'detail') })),
  );
}

async function mockCatalogue(page: Page, locale: 'en' | 'ru' = 'en'): Promise<void> {
  const origin = locale === 'ru' ? russianOrigin : englishOrigin;
  await page.route('**/api/v1/**', (route) => route.fulfill(json([])));
  await mockSharedAuthenticatedApis(page);
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'x3a-csrf', url: origin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '93000000-0000-4000-8000-000000000030',
        email: 'collector@example.test',
        preferred_locale: locale,
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '93000000-0000-4000-8000-000000000031',
        default_collection_name: 'My Collection',
        is_site_admin: false,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/collection-counts', (route) =>
    route.fulfill(json({ groups: { 'saratov-lineage': 1 }, manufacturers: {}, series: {} })),
  );
  await page.route('**/api/v1/catalogue/manufacturers**', (route) =>
    route.fulfill(
      json({
        items: [
          { ...catalogueItem.manufacturer, item_count: 1 },
          {
            id: istModelsId,
            name: 'IST Models',
            display_name: 'IST Models',
            description: 'Catalogue section prepared for future verified records.',
            item_count: 0,
            series_count: 0,
            is_catalogue_placeholder: true,
            created_at: '2026-01-01T00:00:00Z',
            updated_at: '2026-01-01T00:00:00Z',
          },
        ],
        page: 1,
        page_size: 100,
        total: 2,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/manufacturer-groups', (route) =>
    route.fulfill(
      json({
        items: [
          { key: 'deagostini', item_count: 641, landing_manufacturer_id: deagostiniId },
          { key: 'nash-avtoprom', item_count: 505 },
          { key: 'saratov-lineage', item_count: 52 },
        ],
        total: 3,
      }),
    ),
  );
  await page.route(`**/api/v1/catalogue/manufacturers/${deagostiniId}`, (route) =>
    route.fulfill(
      json({
        manufacturer: {
          id: deagostiniId,
          name: 'DeAgostini',
          display_name: 'DeAgostini',
          item_count: 641,
          series_count: 10,
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
        series: deagostiniSeries.map(([id, name, itemCount], index) => ({
          id,
          manufacturer_id: deagostiniId,
          name,
          display_name: name,
          item_count: itemCount,
          logo_url: catalogueImage(960, 640, `series-${index}`).url,
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        })),
        item_count: 641,
      }),
    ),
  );
  await page.route(`**/api/v1/catalogue/manufacturers/${istModelsId}`, (route) =>
    route.fulfill(
      json({
        manufacturer: {
          id: istModelsId,
          name: 'IST Models',
          display_name: 'IST Models',
          description: 'Catalogue section prepared for future verified records.',
          item_count: 0,
          series_count: 0,
          is_catalogue_placeholder: true,
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
        series: [],
        item_count: 0,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/brands**', (route) =>
    route.fulfill(json({ items: [catalogueItem.brand], page: 1, page_size: 100, total: 1 })),
  );
  await page.route('**/api/v1/catalogue/series**', (route) =>
    route.fulfill(json({ items: [catalogueItem.series], page: 1, page_size: 100, total: 1 })),
  );
  await page.route('**/api/v1/catalogue/scales**', (route) =>
    route.fulfill(json({ items: [catalogueItem.scale], page: 1, page_size: 100, total: 1 })),
  );
  await page.route('**/api/v1/catalogue/items/retired-record', (route) =>
    route.fulfill(
      json({
        ...catalogueItem,
        id: 'retired-record',
        merged_into_id: canonicalId,
        merged_at: '2026-09-01T00:00:00Z',
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/items/missing-record', (route) =>
    route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ detail: { code: 'CATALOGUE_ITEM_NOT_FOUND' } }),
    }),
  );
  await page.route(`**/api/v1/catalogue/items/${canonicalId}`, (route) =>
    route.fulfill(json({ ...catalogueItem, id: canonicalId })),
  );
  await page.route('**/api/v1/catalogue/items/*/provenance', (route) =>
    route.fulfill(
      json({
        requested_catalogue_item_id: catalogueId,
        catalogue_item_id: catalogueId,
        summary: {
          fact_count: 1,
          supported_fact_count: 1,
          unsupported_fact_count: 0,
          conflicting_fact_count: 0,
          multiple_source_fact_count: 0,
          assertion_count: 1,
          truncated: false,
        },
        facts: [
          {
            fact_key: 'name',
            current_value: 'Москвич-426',
            status: 'supported',
            supporting_source_count: 1,
            evidence: [
              {
                id: 'evidence-a',
                value: 'Москвич-426',
                supports_current_value: true,
                origin: 'manufacturer_documentation',
                status: 'supported',
                source_title: 'Factory register',
                source_reference: 'A1',
                source_url: 'https://example.test/factory-register',
                source_record_id: null,
                contribution_id: null,
                created_at: '2026-01-01T00:00:00Z',
              },
            ],
          },
        ],
        specialized_evidence: {
          variants: 0,
          article_assignments: 0,
          price_evidence: 0,
          production_assignments: 0,
        },
        media_provenance_separate: true,
      }),
    ),
  );
  await page.route(`**/api/v1/catalogue/items/${catalogueId}`, (route) =>
    route.fulfill(json(catalogueItem)),
  );
  await page.route('**/api/v1/catalogue/items/*/exchange-offers**', (route) =>
    route.fulfill(json({ items: [], total: 0, next_cursor: null })),
  );
  await page.route('**/api/v1/catalogue/items?**', (route) => {
    const url = new URL(route.request().url());
    const query = url.searchParams.get('q');
    const matches = !query || 'Москвич-426'.includes(query);
    return route.fulfill(
      json({
        items: matches ? [catalogueItem] : [],
        page: 1,
        page_size: 24,
        total: matches ? 1 : 0,
      }),
    );
  });
}

async function expectAccessible(page: Page): Promise<void> {
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    result.violations
      .filter(({ impact }) => impact === 'serious' || impact === 'critical')
      .map(({ id, nodes }) => ({ id, targets: nodes.map((node) => node.target) })),
  ).toEqual([]);
}

async function expectNoOverflow(page: Page): Promise<void> {
  const width = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(width.scroll).toBeLessThanOrEqual(width.client + 1);
}

async function capture(page: Page, name: string): Promise<void> {
  if (process.env['SMC_CAPTURE_X3A'] !== '1') return;
  await mkdir(reviewDirectory, { recursive: true });
  await page.screenshot({ path: resolve(reviewDirectory, name), fullPage: true });
}

async function captureCompletion(page: Page, name: string): Promise<void> {
  if (process.env['SMC_CAPTURE_CATALOGUE_UI'] !== '1') return;
  await mkdir(completionReviewDirectory, { recursive: true });
  await page.screenshot({ path: resolve(completionReviewDirectory, name), fullPage: true });
}

async function mockOwnerCatalogueTools(page: Page, locale: 'en' | 'ru' = 'en'): Promise<void> {
  await mockCatalogue(page, locale);
  const origin = locale === 'ru' ? russianOrigin : englishOrigin;
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '93000000-0000-4000-8000-000000000030',
        email: 'owner@example.test',
        preferred_locale: locale,
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '93000000-0000-4000-8000-000000000031',
        default_collection_name: 'My Collection',
        is_owner_admin: true,
        is_site_admin: false,
      }),
    ),
  );
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'owner-csrf', url: origin }]);
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill(
      json([
        {
          id: '93000000-0000-4000-8000-000000000031',
          name: 'My Collection',
          description: null,
          status: 'active',
          is_default: true,
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ]),
    ),
  );
  const manufacturers = [
    {
      id: catalogueItem.manufacturer.id,
      name: 'Radon historical production entity with a deliberately long factual name',
      display_name_en: 'Radon',
      display_name_ru: 'Радон',
      editorial_state: 'published',
      lock_version: 2,
    },
  ];
  const series = [
    {
      id: catalogueItem.series.id,
      manufacturer_id: catalogueItem.manufacturer.id,
      name: 'Saratov numbered releases',
      display_name_en: 'Saratov numbered releases',
      display_name_ru: 'Нумерованные саратовские выпуски',
      editorial_state: 'published',
      lock_version: 2,
    },
  ];
  const records = Array.from({ length: 24 }, (_, index) => ({
    id: `93000000-0000-4000-8000-${String(index + 100).padStart(12, '0')}`,
    manufacturer_id: catalogueItem.manufacturer.id,
    series_id: catalogueItem.series.id,
    name:
      index === 0
        ? 'A very long Catalogue record title proving that the publication status remains fully visible'
        : `Catalogue record ${index + 1}`,
    display_name_en: null,
    display_name_ru: null,
    article_number: `A${index + 1}`,
    issue_number: String(index + 1),
    editorial_state: index % 2 ? 'draft' : 'published',
    lock_version: 2,
  }));
  await page.route('**/api/v1/catalogue/authoring/overview', (route) =>
    route.fulfill(
      json({
        manufacturers: { published: 1 },
        series: { published: 1 },
        items: { published: 521, draft: 521 },
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/authoring/manufacturers**', (route) =>
    route.fulfill(json(manufacturers)),
  );
  await page.route(
    `**/api/v1/catalogue/authoring/manufacturers/${catalogueItem.manufacturer.id}`,
    (route) => route.fulfill(json(manufacturers[0])),
  );
  await page.route('**/api/v1/catalogue/authoring/series**', (route) =>
    route.fulfill(json(series)),
  );
  await page.route('**/api/v1/catalogue/authoring/items/page**', (route) =>
    route.fulfill(json({ items: records, page: 1, page_size: 24, total: 1042 })),
  );
  const logoTarget = {
    kind: 'manufacturer',
    key: catalogueItem.manufacturer.id,
    label: 'Radon',
    parent_label: null,
    editorial_state: 'published',
  };
  await page.route('**/api/v1/catalogue/logos/targets?**', (route) =>
    route.fulfill(json({ items: [logoTarget], next_cursor: null, limit: 20 })),
  );
  await page.route(
    `**/api/v1/catalogue/logos/targets/manufacturer/${catalogueItem.manufacturer.id}?**`,
    (route) =>
      route.fulfill(
        json({
          target: logoTarget,
          locale_scope: new URL(route.request().url()).searchParams.get('locale_scope'),
          active: null,
          history: [],
          history_next_cursor: null,
          latest_operation: null,
        }),
      ),
  );
  await page.route('**/api/v1/catalogue/logos', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/wishlist**', (route) =>
    route.fulfill(json({ items: [], page: 1, page_size: 24, total: 0 })),
  );
}

async function expectPlaceholderBrandAsset(page: Page): Promise<void> {
  const wordmark = page.locator('app-catalogue-media-placeholder img');
  await expect(wordmark).toBeVisible();
  await expect
    .poll(() => wordmark.evaluate((image: HTMLImageElement) => image.naturalWidth))
    .toBeGreaterThan(0);
}

test(
  'collector browses, filters, and opens a public detail without technical provenance',
  { tag: '@web-release' },
  async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await mockCatalogue(page);
    await page.goto(`${englishOrigin}/catalogue`);
    await expect(page.getByRole('heading', { level: 1, name: 'Catalogue' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Manufacturers' })).toBeVisible();
    await expect(page.locator('app-catalogue-card')).toHaveCount(0);
    await expect(page.locator('.catalogue-overview-grid app-catalogue-edit-link a')).toHaveCount(0);
    await expect(page.getByRole('link', { name: /Saratov line/ })).toContainText(
      'In my collection: 1 model',
    );
    await page.getByRole('button', { name: 'Search site', exact: true }).click();
    const headerSearch = page.getByRole('dialog', { name: 'Search' });
    await headerSearch.getByLabel('Search Catalogue').fill('Москвич');
    await headerSearch.getByRole('button', { name: 'Search', exact: true }).click();
    await expect(page).toHaveURL(/\/catalogue\/search\?q=/u);
    await expect(page.getByText('Москвич-426')).toBeVisible();
    await expect(page.getByRole('img', { name: 'No Catalogue image yet' })).toBeVisible();
    await expectPlaceholderBrandAsset(page);
    await capture(page, 'catalogue-browse-desktop.png');
    await page.getByText('Search and filters', { exact: true }).click();
    const makerPicker = page.getByLabel('Model manufacturer');
    await makerPicker.fill('Saratov');
    await page.getByRole('option', { name: /Saratov line/ }).click();
    await expect(page).toHaveURL(/\/catalogue\/sections\/saratov-lineage\?/u);
    await expect(page.getByRole('heading', { level: 1, name: 'Saratov line' })).toBeVisible();
    const scopedSearch = page.getByRole('searchbox', { name: 'Search in this section' });
    if (!(await scopedSearch.isVisible())) {
      await page.getByText('Search and filters', { exact: true }).click();
    }
    await expect(page.getByLabel('Prototype marque')).toHaveCount(0);
    await scopedSearch.fill('Москвич-426');
    await scopedSearch.press('Enter');
    await expect(page).toHaveURL(/\/catalogue\/sections\/saratov-lineage\?q=/);
    await expect(page.getByRole('heading', { level: 1, name: 'Saratov line' })).toBeVisible();
    await page.getByRole('link', { name: /Москвич-426/ }).click();
    await expect(page).toHaveURL(`${englishOrigin}/catalogue/items/${catalogueId}`);
    await expect(page.getByRole('heading', { name: 'Sources and provenance' })).toHaveCount(0);
    await expect(page.getByRole('img', { name: 'No Catalogue image yet' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Available for exchange' })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Add to Favourites' })).toBeVisible();
    await expect(page.getByText('Original name', { exact: true })).toHaveCount(0);
    await expect(page.getByRole('link', { name: 'Factory register' })).toHaveCount(0);
    await expectAccessible(page);
    await capture(page, 'catalogue-detail-desktop.png');
    await page
      .getByRole('navigation', { name: 'Breadcrumbs' })
      .getByRole('link', { name: 'Catalogue' })
      .click();
    await expect(page).toHaveURL(`${englishOrigin}/catalogue`);
  },
);

test(
  'Saratov detail breadcrumb returns to the complete public section',
  { tag: '@web-release' },
  async ({ page }) => {
    await mockCatalogue(page);
    await page.goto(`${englishOrigin}/catalogue/items/${catalogueId}`);
    const section = page
      .getByRole('navigation', { name: 'Breadcrumbs' })
      .getByRole('link', { name: 'Saratov line' });
    await expect(section).toHaveAttribute('href', '/en/catalogue/sections/saratov-lineage');
    await section.click();
    await expect(page).toHaveURL(`${englishOrigin}/catalogue/sections/saratov-lineage`);
    await expect(page.getByRole('heading', { level: 1, name: 'Saratov line' })).toBeVisible();
  },
);

test(
  'Catalogue overview opens DeAgostini series and keeps empty placeholders out of filters',
  { tag: '@web-release' },
  async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await mockCatalogue(page);
    await page.goto(`${englishOrigin}/catalogue`);

    const istCard = page.getByRole('link', { name: /IST Models/ });
    await expect(istCard).toContainText('Coming soon');
    await expect(istCard).not.toContainText('0 records');
    await expect(istCard.locator('.catalogue-description')).toBeHidden();
    await expect(istCard).not.toContainText('prepared for future verified records', {
      useInnerText: true,
    });

    const overviewCards = page.locator('.catalogue-overview-grid > li > a');
    const desktopBoxes = await overviewCards.evaluateAll((cards) =>
      cards.map((card) => {
        const box = card.getBoundingClientRect();
        return { height: box.height, left: box.left, top: box.top };
      }),
    );
    expect(Math.max(...desktopBoxes.map(({ height }) => height))).toBeCloseTo(
      Math.min(...desktopBoxes.map(({ height }) => height)),
      0,
    );
    const desktopColumns = new Set(
      desktopBoxes.filter(({ top }) => top === desktopBoxes[0]?.top).map(({ left }) => left),
    ).size;
    expect(desktopColumns).toBeGreaterThanOrEqual(3);
    expect(desktopColumns).toBeLessThanOrEqual(4);
    await capture(page, 'catalogue-overview-cards-en-1440-light.png');

    await page.setViewportSize({ width: 900, height: 1000 });
    await expectNoOverflow(page);
    const mediumBoxes = await overviewCards.evaluateAll((cards) =>
      cards.map((card) => {
        const box = card.getBoundingClientRect();
        return { left: box.left, top: box.top };
      }),
    );
    expect(
      new Set(mediumBoxes.filter(({ top }) => top === mediumBoxes[0]?.top).map(({ left }) => left))
        .size,
    ).toBeLessThanOrEqual(3);
    await capture(page, 'catalogue-overview-cards-en-900-light.png');

    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    await expectNoOverflow(page);
    const mobileBoxes = await overviewCards.evaluateAll((cards) =>
      cards.map((card) => {
        const { left, top } = card.getBoundingClientRect();
        return { left, top };
      }),
    );
    expect(new Set(mobileBoxes.map(({ left }) => left)).size).toBe(2);
    expect(mobileBoxes[0].top).toBe(mobileBoxes[1].top);
    expect(mobileBoxes[0].left).toBeLessThan(mobileBoxes[1].left);
    await capture(page, 'catalogue-overview-cards-en-390-light.png');

    await page.goto(`${russianOrigin}/catalogue`);
    await expect(page.getByRole('link', { name: /Саратовская линия/ })).toBeVisible();
    await expect(page.getByRole('link', { name: /IST Models/ })).toContainText('Готовится');
    await expectNoOverflow(page);
    await capture(page, 'catalogue-overview-cards-ru-390-light.png');

    await page.goto(`${englishOrigin}/catalogue/search?focusSearch=true`);
    const makerPicker = page.getByLabel('Model manufacturer');
    await makerPicker.click();
    await expect(page.getByRole('option', { name: /IST Models/ })).toHaveCount(0);
    await page.keyboard.press('Escape');

    await page.goto(`${englishOrigin}/catalogue`);
    await page.getByRole('link', { name: /DeAgostini/ }).click();
    await expect(page).toHaveURL(`${englishOrigin}/catalogue/manufacturers/${deagostiniId}`);
    await expect(page.getByRole('heading', { level: 1, name: 'DeAgostini' })).toBeVisible();
    for (const [seriesId, name, count] of deagostiniSeries) {
      const card = page.locator(`a[href="/en/catalogue/series/${seriesId}"]`);
      await expect(card).toContainText(name);
      await expect(card).toContainText(String(count));
      await expect(card.getByRole('img')).toBeVisible();
    }
    await expectNoOverflow(page);
  },
);

for (const mobile of [false, true]) {
  test.describe(mobile ? 'phone' : 'desktop', () => {
    test.use({
      hasTouch: mobile,
      isMobile: mobile,
      viewport: mobile ? { width: 390, height: 844 } : { width: 1440, height: 1000 },
    });

    test(
      'owner Catalogue photo pencil stays unframed',
      { tag: '@web-release' },
      async ({ page }) => {
        await mockOwnerCatalogueTools(page);
        await mockPublishedCatalogueImages(page);
        await page.goto(`${englishOrigin}/catalogue/search`);
        const pencil = page.getByRole('link', { name: 'Edit Catalogue card' });
        await expect(pencil).toHaveCSS('width', '44px');
        await expect(pencil).toHaveCSS('height', '44px');
        await expect(pencil).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
        await expect(pencil).toHaveCSS('border-width', '0px');
        await expect(pencil).toHaveCSS('box-shadow', 'none');
        await expect(pencil.locator('svg')).toHaveCSS('width', '24px');
        await expect(pencil.locator('svg')).toHaveCSS('filter', /drop-shadow/);
        if (!mobile) {
          await pencil.focus();
          await expect(pencil).toHaveCSS('outline-style', 'solid');
          await pencil.hover();
          await expect(pencil).toHaveCSS('color', 'rgb(168, 57, 60)');
          await expect(pencil).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
        }
        await pencil.click();
        await expect(page).toHaveURL(new RegExp(`/catalogue/manage/items/${catalogueId}\\?`));
      },
    );

    test(
      'maker and series pencils leave the logo, title and counts clear',
      { tag: '@web-release' },
      async ({ page }) => {
        await mockOwnerCatalogueTools(page);
        const name = 'Start Scale Models (SSM)';
        const maker = { ...catalogueItem.manufacturer, name, item_count: 524 };
        await page.route('**/api/v1/catalogue/manufacturers?**', (route) =>
          route.fulfill(json({ items: [maker], page: 1, total: 1, page_size: 100 })),
        );
        for (const [url, tile] of [
          ['', page.locator('.catalogue-overview-grid > li').filter({ hasText: name })],
          [`/manufacturers/${deagostiniId}`, page.locator('.taxonomy-cards > li').first()],
        ] as const) {
          await page.goto(`${englishOrigin}/catalogue${url}`);
          const pencil = tile.locator('app-catalogue-edit-link a');
          await expect(pencil).toHaveCSS('color', 'rgb(255, 255, 255)');
          await expect(pencil).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
          await expect(pencil.locator('svg')).toHaveCSS('width', '19px');
          await expect(pencil.locator('svg')).toHaveCSS('filter', 'none');
          await page.evaluate(() => document.fonts.ready);
          const hit = (await pencil.boundingBox())!;
          expect(hit).toMatchObject({ width: 44, height: 44 });
          for (const detail of ['.catalogue-logo, .series-logo', 'strong', 'small']) {
            const box = (await tile.locator(detail).first().boundingBox())!;
            expect(box.x + box.width <= hit.x || box.y >= hit.y + hit.height).toBe(true);
          }
          if (!mobile) {
            await pencil.hover();
            await expect(pencil).toHaveCSS('color', 'rgb(218, 84, 88)');
          }
        }
      },
    );

    test(
      'owner Catalogue pencils match on dark headings and stay distinct from image overlays',
      { tag: '@web-release' },
      async ({ page }) => {
        await mockOwnerCatalogueTools(page);
        for (const [url, label] of [
          [`manufacturers/${deagostiniId}`, 'Edit manufacturer'],
          [`items/${catalogueId}`, 'Edit model'],
        ]) {
          await page.goto(`${englishOrigin}/catalogue/${url}`);
          const pencil = page.getByRole('link', { name: label, exact: true });
          await expect(pencil).toHaveCSS('width', '44px');
          await expect(pencil).toHaveCSS('height', '44px');
          await expect(pencil).toHaveCSS('border-radius', '50%');
          await expect(pencil).toHaveCSS('border', '1px solid rgba(245, 239, 232, 0.8)');
          await expect(pencil).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
          await expect(pencil.locator('svg')).toHaveCSS('color', 'rgb(255, 255, 255)');
          if (!mobile) {
            await pencil.focus();
            await expect(pencil).toHaveCSS('outline', 'rgb(245, 239, 232) solid 3px');
            await pencil.hover();
            await expect(pencil).toHaveCSS('border', '1px solid rgba(245, 239, 232, 0.8)');
            await expect(pencil).toHaveCSS('background-color', 'rgba(245, 239, 232, 0.12)');
            await expect(pencil.locator('svg')).toHaveCSS('color', 'rgb(218, 84, 88)');
          }
        }
      },
    );
  });
}

test(
  'owner Catalogue tools and empty Favourites stay bounded at desktop and mobile widths',
  { tag: '@web-release' },
  async ({ page }) => {
    await mockOwnerCatalogueTools(page);
    for (const [width, name] of [
      [1440, 'desktop'],
      [390, 'mobile'],
    ] as const) {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 1000 });

      await page.goto(
        `${englishOrigin}/catalogue/manage?kind=manufacturers&edit=${catalogueItem.manufacturer.id}`,
      );
      await expect(
        page.getByRole('heading', { level: 1, name: 'Edit manufacturer: Radon' }),
      ).toBeVisible();
      await expect(page.getByRole('button', { name: 'Save', exact: true })).toBeVisible();
      await expectNoOverflow(page);
      await captureCompletion(page, `owner-workspace-${name}.png`);

      const englishLogo = page.locator('[data-logo-language="en"]');
      await englishLogo.getByRole('button', { name: 'Add logo' }).click();
      await englishLogo.locator('input[type="file"]').setInputFiles({
        name: 'radon-logo.png',
        mimeType: 'image/png',
        buffer: Buffer.from(
          'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
          'base64',
        ),
      });
      await englishLogo.locator('select[name="logoRights"]').selectOption('generated');
      await expect(englishLogo.getByLabel('Original source URL')).toHaveCount(0);
      await expectNoOverflow(page);
      await captureCompletion(page, `logos-${name}.png`);

      await page.goto(`${englishOrigin}/catalogue/logos`);
      await expect(page.getByRole('heading', { level: 1, name: 'Logos' })).toBeVisible();
      await expect(page.getByRole('combobox', { name: 'Category', exact: true })).toBeVisible();
      await expectNoOverflow(page);
      await page.goto(`${englishOrigin}/wishlist`);
      await expect(page.getByRole('heading', { level: 1, name: 'My Favourites' })).toBeVisible();
      await expect(page.getByText('No Favourites items in this view')).toBeVisible();
      await expect(page.getByRole('button', { name: 'Add wanted model' })).toHaveCount(0);
      await expectNoOverflow(page);
      await captureCompletion(page, `wishlist-${name}.png`);
    }
  },
);

test(
  'Russian logo form stays bounded at the intermediate width',
  { tag: '@web-release' },
  async ({ page }) => {
    await page.setViewportSize({ width: 900, height: 1000 });
    await mockOwnerCatalogueTools(page, 'ru');
    await page.goto(
      `${russianOrigin}/catalogue/manage?kind=manufacturers&edit=${catalogueItem.manufacturer.id}`,
    );
    await expect(page.getByRole('heading', { level: 1 })).toContainText('Радон');
    await expect(page.getByRole('heading', { name: 'Логотип', exact: true })).toBeVisible();
    await expectNoOverflow(page);
    await captureCompletion(page, 'logos-ru-900.png');
  },
);

test(
  'merged URLs adopt the backend canonical Catalogue identity',
  { tag: '@web-release' },
  async ({ page }) => {
    await mockCatalogue(page);
    await page.goto(`${englishOrigin}/catalogue/items/retired-record`);
    await expect(page).toHaveURL(`${englishOrigin}/catalogue/items/${canonicalId}`);
    await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();
  },
);

test(
  'invalid Catalogue identity fails safely without rendering record detail',
  { tag: '@web-release' },
  async ({ page }) => {
    await mockCatalogue(page);
    await page.goto(`${englishOrigin}/catalogue/items/missing-record`);
    await expect(
      page.getByRole('heading', { level: 1, name: 'Catalogue record not found' }),
    ).toBeVisible();
    await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toHaveCount(0);
  },
);

test(
  'mobile drawer, filters, detail, and back navigation form one bounded flow',
  { tag: '@web-release' },
  async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await mockCatalogue(page);
    await page.goto(`${englishOrigin}/catalogue/items/${canonicalId}`);
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    // Wait for the initial route to finish before opening its navigation drawer.
    await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();
    const drawer = page.getByRole('dialog', { name: 'Navigate' });
    const grid = page.locator('.catalogue-overview-grid');
    // Both entering the grid and selecting Catalogue again must close the drawer.
    for (let visit = 0; visit < 2; visit++) {
      await page.getByRole('button', { name: 'Open navigation' }).tap();
      await drawer.getByRole('link', { name: 'Catalogue', exact: true }).tap();
      await expect(drawer).toBeHidden();
      await expect(page).toHaveURL(`${englishOrigin}/catalogue`);
      await expect(grid).toBeVisible();
      await expect(page.getByRole('dialog', { name: 'Search' })).toBeHidden();
      await expect(page.locator('app-catalogue-mega-menu')).toHaveCount(0);
    }
    await capture(page, 'catalogue-browse-mobile-light.png');
    await grid.getByRole('link', { name: /Saratov line/ }).tap();
    await expect(page.getByRole('heading', { level: 1, name: 'Saratov line' })).toBeVisible();
    await expect(page.getByRole('img', { name: 'No Catalogue image yet' })).toBeVisible();
    await expectPlaceholderBrandAsset(page);
    await page.getByText('Search and filters', { exact: true }).click();
    await page.getByLabel('Search in this section').fill('Москвич');
    await page
      .locator('.catalogue-model-browser')
      .getByRole('button', { name: 'Search', exact: true })
      .click();
    await page.getByRole('link', { name: /Москвич-426/ }).click();
    await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();
    await expectNoOverflow(page);
    await page
      .getByRole('navigation', { name: 'Breadcrumbs' })
      .getByRole('link', { name: 'Catalogue' })
      .click();
    await expect(page).toHaveURL(`${englishOrigin}/catalogue`);
  },
);

test(
  'Catalogue browse and detail remain bounded at required viewport widths',
  { tag: '@web-release' },
  async ({ page }) => {
    await mockCatalogue(page);
    for (const width of [320, 390, 768, 1440, 1920]) {
      await page.setViewportSize({ width, height: width < 768 ? 844 : 1000 });
      await page.goto(`${englishOrigin}/catalogue/search`);
      await expect(page.getByRole('heading', { level: 1, name: 'Search Catalogue' })).toBeVisible();
      await expect(page.getByRole('img', { name: 'No Catalogue image yet' })).toBeVisible();
      await expectNoOverflow(page);
      await page.goto(`${englishOrigin}/catalogue/items/${catalogueId}`);
      await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();
      await expect(page.getByRole('img', { name: 'No Catalogue image yet' })).toBeVisible();
      await expectNoOverflow(page);
      if (width === 390) await capture(page, 'catalogue-detail-mobile.png');
    }
  },
);

test(
  'published Catalogue media preserves resolution in browse and detail frames',
  { tag: '@web-release' },
  async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await mockCatalogue(page);
    await mockPublishedCatalogueImages(page);
    await page.goto(`${englishOrigin}/catalogue/search`);

    const browseImage = page.getByAltText('Тантал Москвич-426');
    await expect(browseImage).toBeVisible();
    await expect(browseImage).toHaveAttribute('width', '960');
    await expect(browseImage).toHaveAttribute('height', '640');
    await expect
      .poll(() => browseImage.evaluate((image: HTMLImageElement) => image.naturalWidth))
      .toBe(960);
    expect(await browseImage.evaluate((image) => getComputedStyle(image).objectFit)).toBe(
      'contain',
    );
    expect(
      await browseImage.evaluate((image) => getComputedStyle(image.parentElement!).aspectRatio),
    ).toBe('3 / 2');

    await page.getByRole('link', { name: /Москвич-426/ }).click();
    const detailImage = page.getByAltText('Тантал Москвич-426');
    await expect(detailImage).toHaveAttribute('width', '1536');
    await expect(detailImage).toHaveAttribute('height', '1024');
    await expect
      .poll(() => detailImage.evaluate((image: HTMLImageElement) => image.naturalWidth))
      .toBe(1536);
    expect(await detailImage.evaluate((image) => getComputedStyle(image).objectFit)).toBe('cover');
    expect(
      await detailImage.evaluate((image) => getComputedStyle(image.parentElement!).aspectRatio),
    ).toBe('620 / 343');

    const imageSource = await detailImage.getAttribute('src');
    const enlarge = page.getByRole('button', { name: 'Enlarge image', exact: true });
    await enlarge.click();
    const viewer = page.getByRole('dialog', { name: 'Photo viewer', exact: true });
    await expect(viewer).toBeVisible();
    await expect(viewer.locator('img')).toHaveAttribute('src', imageSource!);
    await viewer.getByRole('button', { name: 'Close photo viewer', exact: true }).press('Escape');
    await expect(viewer).toHaveCount(0);
    await expect(enlarge).toBeFocused();

    await page.setViewportSize({ width: 390, height: 844 });
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
    await expect(detailImage).toBeVisible();
    await expectNoOverflow(page);
  },
);

test(
  'Russian Catalogue route is translated and functional',
  { tag: '@web-release' },
  async ({ page }) => {
    await mockCatalogue(page, 'ru');
    await page.goto(`${russianOrigin}/catalogue`);
    await expect(page.getByRole('heading', { level: 1, name: 'Каталог' })).toBeVisible();
    await page.goto(`${russianOrigin}/catalogue/search?focusSearch=true`);
    await expect(page.getByRole('searchbox', { name: 'Поиск по Каталогу' })).toBeVisible();
    await expect(page.getByLabel('Производитель модели')).toBeVisible();
    await expect(page.getByLabel('Марка автомобиля')).toHaveCount(0);
    await expect(page.getByText('Результатов в каталоге: 1')).toBeVisible();
    await expect(page.getByRole('img', { name: 'Изображения пока нет' })).toBeVisible();
    await capture(page, 'catalogue-browse-ru.png');
  },
);
