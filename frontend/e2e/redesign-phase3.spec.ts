import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin } from './environment';

type MediaState = 'personal' | 'prototype' | 'empty';

const collectionId = '82000000-0000-4000-8000-000000000001';
const itemId = '82000000-0000-4000-8000-000000000002';
const catalogueId = '82000000-0000-4000-8000-000000000003';
const reviewDirectory = resolve('..', 'artifacts', 'ui-review', 'redesign-phase3');

const json = (body: unknown) => ({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

function modelSvg(colour: string): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 720">
    <rect width="960" height="720" fill="#eee9df"/>
    <path d="M126 449h708l-52-128-143-73H348l-137 80z" fill="${colour}"/>
    <path d="M350 270h278l99 53H287z" fill="#dce8e3"/>
    <circle cx="300" cy="467" r="72" fill="#29302e"/><circle cx="300" cy="467" r="34" fill="#d7d0c1"/>
    <circle cx="688" cy="467" r="72" fill="#29302e"/><circle cx="688" cy="467" r="34" fill="#d7d0c1"/>
  </svg>`;
}

async function mockPhase3Workspace(page: Page): Promise<{ setState: (state: MediaState) => void }> {
  let state: MediaState = 'personal';
  await page.route('**/api/v1/**', (route) => route.fulfill(json([])));
  await mockSharedAuthenticatedApis(page);
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'phase3-csrf', url: englishOrigin }]);

  await page.route('**/phase3-assets/personal-*.svg', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'image/svg+xml',
      body: modelSvg(route.request().url().includes('rear') ? '#315b52' : '#a84d3c'),
    }),
  );
  await page.route('**/phase3-assets/prototype.svg', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'image/svg+xml',
      body: modelSvg('#254c43'),
    }),
  );
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '82000000-0000-4000-8000-000000000004',
        email: 'collector@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'European Classics',
      }),
    ),
  );
  await page.route(new RegExp(`/api/v1/items/${itemId}(?:\\?.*)?$`, 'u'), (route) =>
    route.fulfill(
      json({
        id: itemId,
        collection_id: collectionId,
        catalogue_item_id: state === 'empty' ? null : catalogueId,
        name: state === 'empty' ? 'Uncatalogued workshop find' : 'Moskvich 426',
        lifecycle_status: 'owned',
        holding_role: 'collection',
        vehicle_type: 'Estate car',
        prototype_brand: 'Moskvich',
        prototype_model: '426',
        model_manufacturer: 'DeAgostini',
        model_number: 'AL-042',
        article_number: 'OV-426-43',
        series: 'Autolegends USSR',
        scale: '1:43',
        colour: 'Petrol green',
        colour_hex: '#315b52',
        production_date: {
          start: '2013-01-01',
          end: '2013-12-31',
          precision: 'year',
          display_text: '2013',
        },
        condition: 'excellent',
        category_id: '82000000-0000-4000-8000-000000000005',
        description: 'A carefully preserved estate model with crisp brightwork and original box.',
        private_notes: 'Found after a long search; keep the paperwork with the display box.',
        archived_at: null,
        deleted_at: null,
        purge_after: null,
        primary_media_id: state === 'personal' ? 'personal-front' : null,
        primary_thumbnail_url: null,
        primary_thumbnail_expires_at: null,
        display_image:
          state === 'prototype'
            ? {
                source: 'catalogue',
                media_id: 'prototype-image',
                content_kind: 'prototype_illustration',
                url: `${new URL(englishOrigin).origin}/phase3-assets/prototype.svg`,
                alt_text: 'Catalogue prototype illustration of Moskvich 426',
                is_primary: null,
                attribution_required: false,
                public_attribution: null,
              }
            : null,
        display_delivery_state: state === 'prototype' ? 'ready' : 'none',
        personal_media_state: state === 'personal' ? 'ready' : 'none',
        personal_media_summary: {
          ready_count: state === 'personal' ? 2 : 0,
          processing_count: 0,
          failed_count: 0,
        },
      }),
    ),
  );
  await page.route(`**/api/v1/items/${itemId}/media`, (route) =>
    route.fulfill(
      json(
        state === 'personal'
          ? ['front', 'rear'].map((view, index) => ({
              id: `personal-${view}`,
              collection_item_id: itemId,
              original_filename: `${view}.jpg`,
              declared_media_type: 'image/jpeg',
              detected_media_type: 'image/jpeg',
              byte_size: 240000,
              width: 1200,
              height: 900,
              processing_status: 'ready',
              error_code: null,
              photo_type: view,
              sort_order: index,
              is_primary: index === 0,
              upload_expires_at: '2026-09-27T00:00:00Z',
              derivatives: ['thumbnail', 'gallery', 'detail'].map((kind) => ({
                kind,
                media_type: 'image/webp',
                byte_size: 64000,
                width: kind === 'thumbnail' ? 240 : 1200,
                height: kind === 'thumbnail' ? 180 : 900,
                url: `${new URL(englishOrigin).origin}/phase3-assets/personal-${view}.svg`,
                url_expires_at: '2026-09-27T00:00:00Z',
              })),
            }))
          : [],
      ),
    ),
  );
  await page.route(`**/api/v1/catalogue/items/${catalogueId}`, (route) =>
    route.fulfill(
      json({
        id: catalogueId,
        manufacturer: {
          id: 'maker-a',
          name: 'DeAgostini',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
        brand: { id: 'brand-a', name: 'Moskvich' },
        series: {
          id: 'series-a',
          manufacturer_id: 'maker-a',
          name: 'Autolegends USSR',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
        scale: { id: 'scale-a', denominator: 43, display_name: '1:43' },
        name: 'Moskvich 426',
        article_number: 'OV-426-43',
        issue_number: '42',
        prototype_model: '426',
        colour_name: 'Green',
        release_date: '2013-01-01',
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:00Z',
        aliases: [],
        primary_image: {
          media_id: 'prototype-image',
          url: `${new URL(englishOrigin).origin}/phase3-assets/prototype.svg`,
          url_expires_at: '2026-09-27T00:00:00Z',
          media_type: 'image/webp',
          width: 1200,
          height: 900,
          view_type: 'front_three_quarter',
          content_kind: 'prototype_illustration',
          prototype_granularity: 'exact_modification',
          alt_text: 'Catalogue prototype illustration of Moskvich 426',
          attribution_required: false,
          public_attribution: null,
        },
      }),
    ),
  );
  await page.route(`**/api/v1/catalogue/items/${catalogueId}/provenance`, (route) =>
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
            current_value: 'Moskvich 426',
            status: 'supported',
            supporting_source_count: 1,
            evidence: [
              {
                id: 'evidence-a',
                value: 'Moskvich 426',
                supports_current_value: true,
                origin: 'manufacturer_documentation',
                status: 'supported',
                source_title: 'Factory model register',
                source_reference: '426',
                source_url: 'https://example.test/register/426',
                source_record_id: '426',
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
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill(
      json([
        {
          id: collectionId,
          name: 'European Classics',
          description: null,
          is_default: true,
          slug: 'european-classics',
          archived_at: null,
          item_count: 1,
          duplicate_count: 0,
        },
      ]),
    ),
  );
  await page.route('**/api/v1/collections/*/categories', (route) =>
    route.fulfill(
      json([
        {
          id: '82000000-0000-4000-8000-000000000005',
          collection_id: collectionId,
          name: 'Estate cars',
          sort_order: 0,
          is_active: true,
        },
      ]),
    ),
  );
  await page.route('**/api/v1/collections/*/characteristics', (route) => route.fulfill(json([])));
  await page.route(`**/api/v1/items/${itemId}/acquisition`, (route) =>
    route.fulfill(
      json({
        id: 'acquisition-a',
        collection_item_id: itemId,
        acquisition_type: 'purchase',
        date: {
          start: '2025-05-18',
          end: null,
          precision: 'exact_day',
          display_text: '18 May 2025',
        },
        seller_name: 'Collector fair',
        source: 'Helsinki',
        price: '38.00',
        currency: 'EUR',
        notes: null,
      }),
    ),
  );
  await page.route(`**/api/v1/items/${itemId}/packaging`, (route) =>
    route.fulfill(
      json([
        {
          id: 'packaging-a',
          collection_item_id: itemId,
          presence: 'present',
          kind: 'original',
          condition: 'normal',
          description: 'Original display box',
          acquired_date: null,
          seller_name: null,
          source: null,
          acquisition_price: null,
          currency: null,
          notes: null,
          voided_at: null,
          void_reason: null,
          created_at: '2025-05-18T00:00:00Z',
          updated_at: '2025-05-18T00:00:00Z',
          is_current: true,
        },
      ]),
    ),
  );
  for (const path of [
    `**/api/v1/items/${itemId}/characteristics`,
    `**/api/v1/items/${itemId}/valuations`,
    `**/api/v1/items/${itemId}/dispositions`,
    `**/api/v1/items/${itemId}/custom-events`,
    `**/api/v1/items/${itemId}/timeline`,
    `**/api/v1/items/${itemId}/tags`,
  ]) {
    await page.route(path, (route) => route.fulfill(json([])));
  }
  await page.route('**/api/v1/tags', (route) => route.fulfill(json([])));
  await page.route(`**/api/v1/items/${itemId}/catalogue-suggestions`, (route) =>
    route.fulfill(json({ state: 'unlinked', suggestions: [] })),
  );

  return { setState: (next) => (state = next) };
}

async function expectAccessible(page: Page): Promise<void> {
  await page.evaluate(async () => {
    await Promise.all(
      document.getAnimations().map((animation) => animation.finished.catch(() => undefined)),
    );
  });
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    result.violations
      .filter(({ impact }) => impact === 'serious' || impact === 'critical')
      .map(({ id, nodes }) => ({ id, targets: nodes.map((node) => node.target) })),
  ).toEqual([]);
}

async function capture(page: Page, name: string, cleanMobile = false): Promise<void> {
  if (process.env['SMC_CAPTURE_PHASE3'] !== '1') return;
  await mkdir(reviewDirectory, { recursive: true });
  await page.screenshot({
    path: resolve(reviewDirectory, name),
    fullPage: true,
    style: cleanMobile
      ? '.mobile-header { position: absolute !important; left: 0; right: 0; } .skip-link:not(:focus-visible) { visibility: hidden !important; }'
      : undefined,
  });
}

async function openState(page: Page, state: MediaState): Promise<void> {
  await page.goto(`${englishOrigin}/items/${itemId}?state=${state}`);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
}

test('Phase 3 distinguishes personal, prototype, and empty media accessibly', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1050 });
  const workspace = await mockPhase3Workspace(page);

  workspace.setState('personal');
  await openState(page, 'personal');
  await expect(page.locator('.media-hero img')).toHaveAttribute('src', /personal-front/);
  await expect(page.locator('.hero-thumbnail[aria-pressed="true"]')).toHaveCount(1);
  await expectAccessible(page);
  await capture(page, 'item-personal-photos-desktop-final.png');

  workspace.setState('prototype');
  await openState(page, 'prototype');
  await expect(page.getByText('From Catalogue', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Add a photo of your model' })).toBeVisible();
  await expect(page.locator('.hero-thumbnails')).toHaveCount(0);
  await expectAccessible(page);
  await capture(page, 'item-prototype-fallback-desktop-final.png');
  await page.getByRole('button', { name: 'Add a photo of your model' }).focus();
  await capture(page, 'item-media-add-photo-state.png');

  await page.getByText('Sources', { exact: true }).click();
  await expect(page.getByRole('link', { name: 'Factory model register' })).toBeVisible();
  await capture(page, 'item-catalogue-details-desktop.png');
  const catalogueLink = page.locator('.catalogue-identity a');
  await expect(catalogueLink).toHaveAttribute(
    'href',
    new RegExp(`/catalogue/items/${catalogueId}$`),
  );
  await catalogueLink.click();
  await expect(page).toHaveURL(`${englishOrigin}/catalogue/items/${catalogueId}`);
  await expect(page.getByRole('heading', { level: 1, name: 'Moskvich 426' })).toBeVisible();

  workspace.setState('empty');
  await openState(page, 'empty');
  await expect(page.getByRole('group', { name: 'No personal or Catalogue image' })).toBeVisible();
  await expectAccessible(page);
  await capture(page, 'item-unlinked-no-photo-desktop.png');
});

test('Phase 3 Item Detail has a natural mobile reading order without overflow', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const workspace = await mockPhase3Workspace(page);

  for (const [state, screenshot] of [
    ['personal', 'item-personal-photos-mobile-final.png'],
    ['prototype', 'item-prototype-fallback-mobile-final.png'],
  ] as const) {
    workspace.setState(state);
    await openState(page, state);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      await page.evaluate(() => document.documentElement.clientWidth + 1),
    );
    expect(
      await page.locator('.skip-link').evaluate((link) => ({
        focused: link.matches(':focus-visible'),
        bottom: link.getBoundingClientRect().bottom,
      })),
    ).toEqual({ focused: false, bottom: expect.any(Number) });
    expect(
      await page.locator('.skip-link').evaluate((link) => link.getBoundingClientRect().bottom),
    ).toBeLessThanOrEqual(0);
    await expectAccessible(page);
    await page.evaluate(() => {
      if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    });
    expect(
      await page.locator('.skip-link').evaluate((link) => link.getBoundingClientRect().bottom),
    ).toBeLessThanOrEqual(0);
    await page.evaluate(() => window.scrollTo(0, 600));
    expect(
      await page.locator('.mobile-header').evaluate((header) => header.getBoundingClientRect().top),
    ).toBe(0);
    expect(
      await page.locator('.skip-link').evaluate((link) => link.getBoundingClientRect().bottom),
    ).toBeLessThanOrEqual(0);
    await page.evaluate(() => {
      if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
      window.scrollTo(0, 0);
    });
    await capture(page, screenshot, true);
  }

  await page.getByRole('heading', { name: 'Catalogue' }).scrollIntoViewIfNeeded();
  await capture(page, 'item-catalogue-mobile.png');
});
