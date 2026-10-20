import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const catalogueId = '93000000-0000-4000-8000-000000000001';
const canonicalId = '93000000-0000-4000-8000-000000000002';
const reviewDirectory = resolve('..', 'artifacts', 'ui-review', 'x3a-catalogue');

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
};

function catalogueImage(width: number, height: number, suffix: string) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}"><rect width="100%" height="100%" fill="#f3ead8"/><path d="M${width * 0.2} ${height * 0.65}h${width * 0.6}" stroke="#173a31" stroke-width="12"/></svg>`;
  return {
    media_id: `media-${suffix}`,
    url: `data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}`,
    url_expires_at: '2026-10-16T04:00:00Z',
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
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/manufacturers**', (route) =>
    route.fulfill(json({ items: [catalogueItem.manufacturer], page: 1, page_size: 100, total: 1 })),
  );
  await page.route('**/api/v1/catalogue/manufacturer-groups', (route) =>
    route.fulfill(json({ items: [{ key: 'saratov-lineage', item_count: 52 }], total: 1 })),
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
    const matches = !url.searchParams.get('q') || url.searchParams.get('q') === 'Москвич';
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

async function expectPlaceholderBrandAsset(page: Page): Promise<void> {
  const wordmark = page.locator('app-catalogue-media-placeholder img');
  await expect(wordmark).toBeVisible();
  await expect
    .poll(() => wordmark.evaluate((image: HTMLImageElement) => image.naturalWidth))
    .toBeGreaterThan(0);
}

test('collector browses, filters, opens detail, and expands provenance accessibly', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mockCatalogue(page);
  await page.goto(`${englishOrigin}/catalogue`);
  await expect(page.getByRole('heading', { level: 1, name: 'Catalogue' })).toBeVisible();
  await expect(page.getByText('Москвич-426')).toBeVisible();
  await expect(page.getByText('not a shop or marketplace')).toBeVisible();
  await expect(page.getByRole('img', { name: 'Catalogue image under review' })).toBeVisible();
  await expectPlaceholderBrandAsset(page);
  await capture(page, 'catalogue-browse-desktop.png');
  await page.getByLabel('Search Catalogue').fill('Москвич');
  const makerPicker = page.getByLabel('Scale-model maker / publisher');
  await makerPicker.fill('Saratov');
  await page.getByRole('option', { name: /Saratov line/ }).click();
  const marquePicker = page.getByLabel('Prototype marque');
  await marquePicker.fill('Москвич');
  await page.getByRole('option', { name: /Москвич/ }).click();
  await page.getByRole('button', { name: 'Show records' }).click();
  await expect(page).toHaveURL(/\/catalogue\?q=.*maker=saratov-lineage.*brand=/);
  await page.getByRole('link', { name: /Москвич-426/ }).click();
  await expect(page).toHaveURL(`${englishOrigin}/catalogue/items/${catalogueId}`);
  await expect(page.getByText('not a sale listing')).toBeVisible();
  await expect(page.getByRole('img', { name: 'Catalogue image under review' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Available for exchange' })).toBeVisible();
  await expect(
    page.getByText('No collectors have marked this model for exchange yet.'),
  ).toBeVisible();
  await page.getByText('Name', { exact: true }).click();
  await expect(page.getByRole('link', { name: 'Factory register' })).toBeVisible();
  await expectAccessible(page);
  await capture(page, 'catalogue-detail-desktop.png');
  await page
    .getByRole('navigation', { name: 'Breadcrumbs' })
    .getByRole('link', { name: 'Catalogue' })
    .click();
  await expect(page).toHaveURL(`${englishOrigin}/catalogue`);
});

test('merged URLs adopt the backend canonical Catalogue identity', async ({ page }) => {
  await mockCatalogue(page);
  await page.goto(`${englishOrigin}/catalogue/items/retired-record`);
  await expect(page).toHaveURL(`${englishOrigin}/catalogue/items/${canonicalId}`);
  await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();
});

test('invalid Catalogue identity fails safely without rendering record detail', async ({
  page,
}) => {
  await mockCatalogue(page);
  await page.goto(`${englishOrigin}/catalogue/items/missing-record`);
  await expect(
    page.getByRole('heading', { level: 1, name: 'Catalogue record not found' }),
  ).toBeVisible();
  await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toHaveCount(0);
});

test('mobile drawer, filters, detail, and back navigation form one bounded flow', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.addInitScript(() => localStorage.setItem('oma-verstas.theme', 'dark'));
  await mockCatalogue(page);
  await page.goto(`${englishOrigin}/catalogue`);
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(page.getByRole('img', { name: 'Catalogue image under review' })).toBeVisible();
  await expectPlaceholderBrandAsset(page);
  await capture(page, 'catalogue-browse-mobile-dark.png');
  await page.getByRole('button', { name: 'Menu' }).click();
  const drawer = page.locator('#mobile-navigation');
  await drawer.getByRole('link', { name: 'Catalogue', exact: true }).click();
  await page.getByLabel('Search Catalogue').fill('Москвич');
  await page.getByRole('button', { name: 'Show records' }).click();
  await page.getByRole('link', { name: /Москвич-426/ }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();
  await expectNoOverflow(page);
  await page
    .getByRole('navigation', { name: 'Breadcrumbs' })
    .getByRole('link', { name: 'Catalogue' })
    .click();
  await expect(page).toHaveURL(`${englishOrigin}/catalogue`);
});

test('Catalogue browse and detail remain bounded at required viewport widths', async ({ page }) => {
  await mockCatalogue(page);
  for (const width of [320, 390, 768, 1440, 1920]) {
    await page.setViewportSize({ width, height: width < 768 ? 844 : 1000 });
    await page.goto(`${englishOrigin}/catalogue`);
    await expect(page.getByRole('heading', { level: 1, name: 'Catalogue' })).toBeVisible();
    await expect(page.getByRole('img', { name: 'Catalogue image under review' })).toBeVisible();
    await expectNoOverflow(page);
    await page.goto(`${englishOrigin}/catalogue/items/${catalogueId}`);
    await expect(page.getByRole('heading', { level: 1, name: 'Москвич-426' })).toBeVisible();
    await expect(page.getByRole('img', { name: 'Catalogue image under review' })).toBeVisible();
    await expectNoOverflow(page);
    if (width === 390) await capture(page, 'catalogue-detail-mobile.png');
  }
});

test('published Catalogue media keeps display-sized resolution in contained 4:3 framing', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mockCatalogue(page);
  await mockPublishedCatalogueImages(page);
  await page.goto(`${englishOrigin}/catalogue`);

  const browseImage = page.getByAltText('Тантал Москвич-426');
  await expect(browseImage).toBeVisible();
  await expect(browseImage).toHaveAttribute('width', '960');
  await expect(browseImage).toHaveAttribute('height', '640');
  await expect
    .poll(() => browseImage.evaluate((image: HTMLImageElement) => image.naturalWidth))
    .toBe(960);
  expect(await browseImage.evaluate((image) => getComputedStyle(image).objectFit)).toBe('contain');
  expect(
    await browseImage.evaluate((image) => getComputedStyle(image.parentElement!).aspectRatio),
  ).toBe('4 / 3');

  await page.getByRole('link', { name: /Москвич-426/ }).click();
  const detailImage = page.getByAltText('Тантал Москвич-426');
  await expect(detailImage).toHaveAttribute('width', '1536');
  await expect(detailImage).toHaveAttribute('height', '1024');
  await expect
    .poll(() => detailImage.evaluate((image: HTMLImageElement) => image.naturalWidth))
    .toBe(1536);
  expect(await detailImage.evaluate((image) => getComputedStyle(image).objectFit)).toBe('contain');
  expect(
    await detailImage.evaluate((image) => getComputedStyle(image.parentElement!).aspectRatio),
  ).toBe('4 / 3');

  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'dark'));
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(detailImage).toBeVisible();
  await expectNoOverflow(page);
});

test('Russian Catalogue route is translated and functional', async ({ page }) => {
  await mockCatalogue(page, 'ru');
  await page.goto(`${russianOrigin}/catalogue`);
  await expect(page.getByRole('heading', { level: 1, name: 'Каталог' })).toBeVisible();
  await expect(page.getByLabel('Поиск по Каталогу')).toBeVisible();
  await expect(page.getByLabel('Изготовитель модели / издатель')).toBeVisible();
  await expect(page.getByLabel('Марка автомобиля')).toBeVisible();
  await expect(page.getByText('Записей в Каталоге: 1')).toBeVisible();
  await expect(page.getByRole('img', { name: 'Изображение Каталога на проверке' })).toBeVisible();
  await capture(page, 'catalogue-browse-ru.png');
});
