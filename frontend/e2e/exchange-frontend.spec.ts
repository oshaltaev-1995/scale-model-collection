import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { mockP213Workspace, p213CollectionId, p213ItemId } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const catalogueId = '94000000-0000-4000-8000-000000000001';
const offerId = '94000000-0000-4000-8000-000000000002';
const handle = 'exchange-collector';

const json = (body: unknown, status = 200) => ({
  status,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

const catalogue = {
  id: catalogueId,
  manufacturer: { id: 'maker', name: 'Тантал', created_at: '', updated_at: '' },
  brand: { id: 'brand', name: 'Москвич' },
  series: {
    id: 'series',
    manufacturer_id: 'maker',
    name: 'Саратовская серия',
    created_at: '',
    updated_at: '',
  },
  scale: { id: 'scale', denominator: 43, display_name: '1:43', created_at: '', updated_at: '' },
  name: 'Москвич-426',
  article_number: 'A1',
  issue_number: '27',
  prototype_model: '426',
  colour_name: 'Зелёный',
  release_date: null,
  created_at: '',
  updated_at: '',
  aliases: [],
  merged_into_id: null,
  merged_at: null,
  primary_image: {
    media_id: 'catalogue-media',
    url: `${new URL(englishOrigin).origin}/x3b-assets/catalogue.svg`,
    url_expires_at: '2026-10-06T00:00:00Z',
    media_type: 'image/svg+xml',
    width: 960,
    height: 720,
    view_type: 'front_three_quarter',
    content_kind: 'prototype_illustration',
    prototype_granularity: 'exact_modification',
    alt_text: 'Catalogue illustration of Moskvich 426',
    attribution_required: false,
    public_attribution: null,
  },
};

const ownerItem = {
  id: p213ItemId,
  collection_id: p213CollectionId,
  catalogue_item_id: catalogueId,
  name: 'My green Москвич-426',
  lifecycle_status: 'owned',
  holding_role: 'collection',
  visibility: 'private',
  vehicle_type: 'Passenger car',
  prototype_brand: 'Москвич',
  prototype_model: '426',
  model_manufacturer: 'Тантал',
  model_number: 'A1',
  article_number: 'A1',
  series: 'Саратовская серия',
  scale: '1:43',
  colour: 'Green',
  colour_hex: '#315b52',
  production_date: null,
  condition: 'excellent',
  category_id: null,
  description: null,
  private_notes: 'private note must never enter Exchange projections',
  archived_at: null,
  deleted_at: null,
  purge_after: null,
  primary_media_id: 'private-photo',
  primary_thumbnail_url: 'https://private.invalid/personal-photo.webp',
  primary_thumbnail_expires_at: '2026-10-06T00:00:00Z',
};

const publicOffer = {
  offer_id: offerId,
  offered_at: '2026-10-05T10:00:00Z',
  proposal_state: 'available',
  collector: { handle, display_name: 'Exchange Collector' },
  item: {
    public_id: p213ItemId,
    name: ownerItem.name,
    condition: ownerItem.condition,
    catalogue: {
      id: catalogueId,
      name: catalogue.name,
      manufacturer: catalogue.manufacturer.name,
      brand: catalogue.brand.name,
      series: catalogue.series.name,
      scale: catalogue.scale.display_name,
      primary_image: catalogue.primary_image,
    },
  },
};

test('owner intent becomes public only after explicit privacy change, then disappears on withdrawal', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  const state = await mockExchangeWorkspace(page);

  await page.goto(`${englishOrigin}/items/${p213ItemId}`);
  await expect(page.getByRole('heading', { level: 1, name: ownerItem.name })).toBeVisible();
  const exchangeToggle = page.getByRole('checkbox', { name: 'Available for exchange' });
  await expect(exchangeToggle).not.toBeChecked();
  await exchangeToggle.click();
  await expect.poll(() => state.exchangeMutations.length).toBe(1);
  expect(state.exchangeMutations[0]).toEqual({
    method: 'PUT',
    contentType: 'application/json',
    body: '{}',
  });
  await expect(exchangeToggle).toBeChecked();
  await expect(page.getByText('Marked for exchange, but the item is private.')).toBeVisible();
  expect(state.privacyPuts).toBe(0);

  await page.getByText('Visibility & sharing').click();
  await page.getByLabel('Visibility').selectOption('public');
  await expect(page.getByText('Visible in the exchange fund')).toBeVisible();
  expect(state.privacyPuts).toBe(1);
  await expectNoSeriousAxeViolations(page);

  await page.goto(`${englishOrigin}/catalogue/items/${catalogueId}`);
  await expect(page.getByRole('heading', { name: 'Available for exchange' })).toBeVisible();
  await expect(page.getByText('Exchange Collector')).toBeVisible();
  await expect(page.getByText('@exchange-collector')).toBeVisible();
  await expect(page.locator('.exchange-section img')).toHaveCount(0);
  await expectNoSeriousAxeViolations(page);

  await page.getByRole('link', { name: 'Exchange Collector' }).click();
  await expect(page).toHaveURL(`${englishOrigin}/u/${handle}`);
  await expect(page.locator('.exchange-section img')).toHaveAttribute(
    'src',
    /x3b-assets\/catalogue\.svg/,
  );
  await expect(page.getByText('private note must never')).toHaveCount(0);
  await expectNoSeriousAxeViolations(page);

  await page.getByRole('link', { name: 'View physical item' }).click();
  await expect(page).toHaveURL(`${englishOrigin}/u/${handle}/items/${p213ItemId}`);
  await expect(page.locator('.exchange-status')).toContainText('Available for exchange');
  await expect(page.getByText('Private parent collection')).toHaveCount(0);
  await expect(page.locator('img[src*="personal-photo"]')).toHaveCount(0);
  await expectNoSeriousAxeViolations(page);

  await page.goto(`${englishOrigin}/items/${p213ItemId}`);
  await exchangeToggle.click();
  await expect(exchangeToggle).not.toBeChecked();
  await expect(page.getByText('Not available for exchange')).toBeVisible();
  await page.goto(`${englishOrigin}/catalogue/items/${catalogueId}`);
  await expect(
    page.getByText('No collectors have marked this model for exchange yet.'),
  ).toBeVisible();
  await page.goto(`${englishOrigin}/u/${handle}`);
  await expect(page.getByRole('heading', { name: 'Available for exchange' })).toHaveCount(0);
  await page.goto(`${englishOrigin}/u/${handle}/items/${p213ItemId}`);
  await expect(page.getByText('Available for exchange')).toHaveCount(0);
});

test('Exchange surfaces are responsive and Russian owner/public wording is natural', async ({
  page,
}) => {
  await mockExchangeWorkspace(page, 'ru');
  for (const width of [320, 390, 768, 1440, 1920]) {
    await page.setViewportSize({ width, height: width < 768 ? 844 : 1000 });
    await page.goto(`${russianOrigin}/items/${p213ItemId}`);
    await expect(page.getByRole('checkbox', { name: 'Готов к обмену' })).toBeVisible();
    await expectNoOverflow(page);
    await page.goto(`${russianOrigin}/catalogue/items/${catalogueId}`);
    await expect(page.getByRole('heading', { name: 'Доступно для обмена' })).toBeVisible();
    await expectNoOverflow(page);
    await page.goto(`${russianOrigin}/u/${handle}`);
    await expect(page.getByRole('heading', { name: 'Для обмена' })).toBeVisible();
    await expectNoOverflow(page);
  }
});

async function mockExchangeWorkspace(page: Page, locale: 'en' | 'ru' = 'en') {
  await mockP213Workspace(page);
  let offered = locale === 'ru';
  let visibility: 'private' | 'public' = locale === 'ru' ? 'public' : 'private';
  const state = {
    privacyPuts: 0,
    exchangeMutations: [] as Array<{
      method: string;
      contentType: string | undefined;
      body: string | null;
    }>,
  };

  await page.route('**/x3b-assets/catalogue.svg', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'image/svg+xml',
      body: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 720"><rect width="960" height="720" fill="#f7f4ed"/><path d="M120 470h720l-70-155-165-70H350l-150 90z" fill="#315b52"/></svg>',
    }),
  );
  await page.route(new RegExp(`/api/v1/items/${p213ItemId}(?:\\?.*)?$`, 'u'), (route) =>
    route.fulfill(json({ ...ownerItem, visibility })),
  );
  await page.route(`**/api/v1/items/${p213ItemId}/exchange-offer`, async (route) => {
    const method = route.request().method();
    if (method === 'PUT' || method === 'DELETE') {
      state.exchangeMutations.push({
        method,
        contentType: route.request().headers()['content-type']?.split(';')[0]?.trim(),
        body: route.request().postData(),
      });
    }
    if (
      (method === 'PUT' || method === 'DELETE') &&
      !hasExplicitEmptyJsonRequest(route.request())
    ) {
      return route.fulfill(json({ detail: { code: 'AUTH_JSON_REQUIRED' } }, 415));
    }
    if (method === 'PUT') offered = true;
    if (method === 'DELETE') offered = false;
    await route.fulfill(
      json({
        offered,
        effectively_public: offered && visibility === 'public',
        reason: !offered
          ? 'no_offer'
          : visibility === 'public'
            ? 'public_eligible'
            : 'item_private',
        offer: offered
          ? {
              id: offerId,
              created_at: publicOffer.offered_at,
              updated_at: publicOffer.offered_at,
            }
          : null,
      }),
    );
  });
  await page.route(`**/api/v1/privacy/items/${p213ItemId}`, async (route) => {
    if (route.request().method() === 'PUT') {
      state.privacyPuts += 1;
      visibility = (route.request().postDataJSON() as { visibility: 'private' | 'public' })
        .visibility;
    }
    await route.fulfill(
      json({
        visibility,
        effectively_public: visibility === 'public',
        reason: visibility === 'public' ? 'public_eligible' : 'resource_private',
        updated_at: '2026-10-05T10:00:00Z',
      }),
    );
  });
  await page.route('**/api/v1/public-profile', (route) =>
    route.fulfill(
      json({
        handle,
        display_name: 'Exchange Collector',
        bio: null,
        location: null,
        interests: [],
        links: [],
        joined_at: '2026-10-05T10:00:00Z',
        status: 'active',
        updated_at: '2026-10-05T10:00:00Z',
      }),
    ),
  );
  await page.route('**/api/v1/share-links/items/*', (route) =>
    route.fulfill(json({ target_type: 'item', active: false, token_hint: null, updated_at: null })),
  );
  await page.route(`**/api/v1/catalogue/items/${catalogueId}`, (route) =>
    route.fulfill(json(catalogue)),
  );
  await page.route(`**/api/v1/catalogue/items/${catalogueId}/provenance`, (route) =>
    route.fulfill(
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
    ),
  );
  await page.route(`**/api/v1/catalogue/items/${catalogueId}/exchange-offers**`, (route) =>
    route.fulfill(
      json({
        items: offered && visibility === 'public' ? [publicOffer] : [],
        total: offered && visibility === 'public' ? 1 : 0,
        next_cursor: null,
      }),
    ),
  );
  await page.route(`**/api/v1/public-profiles/${handle}/exchange-offers**`, (route) =>
    route.fulfill(
      json({
        items: offered && visibility === 'public' ? [publicOffer] : [],
        total: offered && visibility === 'public' ? 1 : 0,
        next_cursor: null,
      }),
    ),
  );
  await page.route(`**/api/v1/public-profiles/${handle}/content**`, (route) =>
    route.fulfill(
      json({
        collections: [],
        collections_page: 1,
        collections_page_size: 6,
        collections_total: 0,
        items: [],
        items_page: 1,
        items_page_size: 12,
        items_total: 0,
      }),
    ),
  );
  await page.route(`**/api/v1/public-profiles/${handle}`, (route) =>
    route.fulfill(
      json({
        handle,
        display_name: 'Exchange Collector',
        bio: null,
        location: null,
        interests: [],
        links: [],
        joined_at: '2026-10-05T10:00:00Z',
      }),
    ),
  );
  await page.route(`**/api/v1/public-profiles/${handle}/items/${p213ItemId}`, (route) =>
    route.fulfill(
      json({
        ...publicOffer.item,
        description: null,
        vehicle_type: ownerItem.vehicle_type,
        prototype_brand: ownerItem.prototype_brand,
        prototype_model: ownerItem.prototype_model,
        model_manufacturer: ownerItem.model_manufacturer,
        model_number: ownerItem.model_number,
        article_number: ownerItem.article_number,
        series: ownerItem.series,
        scale: ownerItem.scale,
        colour: ownerItem.colour,
        colour_hex: ownerItem.colour_hex,
        production_date: null,
        catalogue: {
          ...publicOffer.item.catalogue,
          primary_image: catalogue.primary_image,
        },
        owner: publicOffer.collector,
        collection: null,
      }),
    ),
  );
  await page.route(
    `**/api/v1/public-profiles/${handle}/items/${p213ItemId}/exchange-offer`,
    (route) =>
      offered && visibility === 'public'
        ? route.fulfill(json(publicOffer))
        : route.fulfill(json({ detail: { code: 'PUBLIC_RESOURCE_NOT_FOUND' } }, 404)),
  );
  await page.route(`**/api/v1/public-profiles/${handle}/items/${p213ItemId}/comments**`, (route) =>
    route.fulfill(json({ comments: [], page: 1, page_size: 20, total: 0, comment_count: 0 })),
  );
  return state;
}

function hasExplicitEmptyJsonRequest(request: {
  headers(): Record<string, string>;
  postData(): string | null;
}): boolean {
  return (
    request.headers()['content-type']?.split(';')[0]?.trim() === 'application/json' &&
    request.postData() === '{}'
  );
}

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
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
    offenders: [...document.querySelectorAll<HTMLElement>('*')]
      .filter(
        (element) =>
          element.getBoundingClientRect().right > document.documentElement.clientWidth + 1,
      )
      .slice(0, 6)
      .map((element) => ({
        className: element.className,
        computedWidth: getComputedStyle(element).width,
        grid: getComputedStyle(element).gridTemplateColumns,
        minWidth: getComputedStyle(element).minWidth,
        parent: element.parentElement?.className,
        right: element.getBoundingClientRect().right,
        tag: element.tagName,
        text: element.textContent?.trim().slice(0, 80),
      })),
  }));
  expect(width.scroll, JSON.stringify(width.offenders)).toBeLessThanOrEqual(width.client + 1);
}
