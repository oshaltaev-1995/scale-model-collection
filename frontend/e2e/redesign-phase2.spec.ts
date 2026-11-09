import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin } from './environment';

const collectionId = '72000000-0000-4000-8000-000000000002';
const reviewDirectory = resolve('..', 'artifacts', 'ui-review', 'redesign-phase2');

const models = [
  ['Alfa Romeo Giulia Sprint GTA', 'Autoart', '1:18', 'Rosso corsa'],
  ['Porsche 911 Carrera RS 2.7', 'Minichamps', '1:43', 'Grand Prix white'],
  ['Volvo 240 Turbo', 'Norev', '1:43', 'Petrol green'],
  ['Saab 96 V4', 'Premium X', '1:43', 'Ivory'],
] as const;

const json = (body: unknown) => ({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

function modelSvg(index: number): string {
  const colours = ['#9c4d36', '#e9e1cf', '#1f4b43'];
  const colour = colours[index % colours.length];
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 480">
    <rect width="720" height="480" fill="#eee9df"/>
    <path d="M105 297h510l-33-84-107-55H267l-99 60z" fill="${colour}"/>
    <path d="M267 176h194l74 38H222z" fill="#d9e4df"/>
    <circle cx="218" cy="306" r="52" fill="#29302e"/><circle cx="218" cy="306" r="25" fill="#d7d0c1"/>
    <circle cx="520" cy="306" r="52" fill="#29302e"/><circle cx="520" cy="306" r="25" fill="#d7d0c1"/>
  </svg>`;
}

async function mockPhase2Workspace(page: Page): Promise<void> {
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 501, contentType: 'application/json', body: '{"detail":"unmocked"}' }),
  );
  await mockSharedAuthenticatedApis(page);
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'phase2-csrf', url: englishOrigin }]);

  for (let index = 0; index < 3; index += 1) {
    await page.route(`**/phase2-assets/model-${index + 1}.svg`, (route) =>
      route.fulfill({ status: 200, contentType: 'image/svg+xml', body: modelSvg(index) }),
    );
  }

  const items = models.map(([name, maker, scale, colour], index) => ({
    id: `72000000-0000-4000-8000-${String(index + 10).padStart(12, '0')}`,
    collection_id: collectionId,
    catalogue_item_id:
      index < 3 ? `73000000-0000-4000-8000-${String(index).padStart(12, '0')}` : null,
    name,
    lifecycle_status: 'owned',
    holding_role: 'collection',
    vehicle_type: 'Passenger car',
    prototype_brand: name.split(' ')[0],
    prototype_model: name,
    model_manufacturer: maker,
    model_number: `OV-${index + 101}`,
    article_number: null,
    series: 'Collector edition',
    scale,
    colour,
    colour_hex: index === 0 ? '#9c4d36' : null,
    production_date: {
      start: `197${index}-01-01`,
      end: null,
      precision: 'year',
      display_text: `197${index}`,
    },
    condition: index === 3 ? 'good' : 'excellent',
    category_id: null,
    description: null,
    private_notes: null,
    archived_at: null,
    deleted_at: null,
    purge_after: null,
    primary_media_id:
      index < 3 ? `74000000-0000-4000-8000-${String(index).padStart(12, '0')}` : null,
    primary_thumbnail_url:
      index < 3 ? `${new URL(englishOrigin).origin}/phase2-assets/model-${index + 1}.svg` : null,
    primary_thumbnail_expires_at: null,
  }));

  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '71000000-0000-4000-8000-000000000002',
        email: 'collector@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'European Classics',
      }),
    ),
  );
  await page.route('**/api/v1/tags', (route) =>
    route.fulfill(
      json([
        { id: '75000000-0000-4000-8000-000000000001', name: 'Favourites' },
        { id: '75000000-0000-4000-8000-000000000002', name: 'Rally heritage' },
      ]),
    ),
  );
  await page.route('**/api/v1/search/items**', (route) =>
    route.fulfill(
      json({
        items: items.slice(0, 3).map((item) => ({
          id: item.id,
          collection_id: collectionId,
          collection_name: 'European Classics',
          name: item.name,
          model_manufacturer: item.model_manufacturer,
          model_number: item.model_number,
          article_number: item.article_number,
          scale: item.scale,
          holding_role: item.holding_role,
          lifecycle_status: item.lifecycle_status,
          archived_at: item.archived_at,
          primary_thumbnail_url: item.primary_thumbnail_url,
          primary_thumbnail_expires_at: null,
        })),
        page: 1,
        page_size: 12,
        total: 3,
      }),
    ),
  );
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill(
      json([
        {
          id: collectionId,
          name: 'European Classics',
          description: 'A focused collection of post-war European road and competition cars.',
          is_default: true,
          slug: 'european-classics',
          created_at: '2026-09-20T10:00:00Z',
          updated_at: '2026-09-24T10:00:00Z',
          archived_at: null,
          item_count: 4,
          duplicate_count: 1,
        },
      ]),
    ),
  );
  await page.route('**/api/v1/collections/*/categories', (route) =>
    route.fulfill(json([{ id: '76000000-0000-4000-8000-000000000001', name: 'Road cars' }])),
  );
  await page.route('**/api/v1/collections/*/characteristics', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/collections/*/items**', (route) =>
    route.fulfill(json({ items, page: 1, page_size: 24, total: items.length })),
  );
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
      .map(({ id, nodes }) => ({
        id,
        nodes: nodes.map((node) => ({
          target: node.target,
          html: node.html,
          summary: node.failureSummary,
        })),
      })),
  ).toEqual([]);
}

async function capture(page: Page, name: string): Promise<void> {
  if (process.env['SMC_CAPTURE_PHASE2'] !== '1') return;
  await mkdir(reviewDirectory, { recursive: true });
  await page.screenshot({ path: resolve(reviewDirectory, name), fullPage: true });
}

test('Phase 2 Home and Collections surfaces remain accessible and responsive', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1050 });
  await mockPhase2Workspace(page);

  await page.goto(`${englishOrigin}/home`);
  await expect(page.getByRole('heading', { level: 1, name: 'Home' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'European Classics', exact: true })).toBeVisible();
  await expect(page.locator('.result')).toHaveCount(3);
  await expectAccessible(page);
  await capture(page, 'home-desktop.png');

  await page.goto(`${englishOrigin}/collections`);
  await expect(page.getByRole('heading', { level: 1, name: 'European Classics' })).toBeVisible();
  await expect(page.locator('.gallery-grid .item-card')).toHaveCount(4);
  await expectAccessible(page);
  await capture(page, 'collections-gallery-desktop.png');

  await page.getByRole('button', { name: 'Table' }).click();
  await expect(page.locator('.desktop-item-table tbody tr')).toHaveCount(4);
  await capture(page, 'collections-table-desktop.png');

  await page.getByText('Filters', { exact: true }).click();
  await expect(page.locator('.filters')).toHaveAttribute('open', '');
  await capture(page, 'collections-filters-desktop.png');
});

test('Phase 2 mobile layouts avoid horizontal page overflow', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockPhase2Workspace(page);

  for (const [path, screenshot] of [
    ['/home', 'home-mobile.png'],
    ['/collections', 'collections-gallery-mobile.png'],
  ] as const) {
    await page.goto(`${englishOrigin}${path}`);
    await expect(page.locator('#main-content h1')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      await page.evaluate(() => document.documentElement.clientWidth + 1),
    );
    await expectAccessible(page);
    await capture(page, screenshot);
  }

  await page.getByText('Filters', { exact: true }).click();
  await expect(page.locator('.filters > summary')).toBeFocused();
  await expect(page.locator('.skip-link')).not.toBeFocused();
  await page.evaluate(() => {
    (document.activeElement as HTMLElement | null)?.blur();
    window.scrollTo(0, 0);
  });
  await capture(page, 'collections-filters-mobile.png');
  await expect(page.getByRole('img', { name: 'No photo' }).first()).toBeVisible();
  if (process.env['SMC_CAPTURE_PHASE2'] === '1') {
    await page
      .getByRole('img', { name: 'No photo' })
      .first()
      .screenshot({
        path: resolve(reviewDirectory, 'collections-no-photo-state.png'),
      });
  }
});

test('captures the final Phase 2 mobile review surfaces', async ({ page }) => {
  test.skip(process.env['SMC_CAPTURE_PHASE2'] !== '1', 'Review capture is opt-in.');
  await page.setViewportSize({ width: 390, height: 844 });
  await mockPhase2Workspace(page);

  await page.goto(`${englishOrigin}/home`);
  await capture(page, 'home-mobile-final.png');

  await page.goto(`${englishOrigin}/collections`);
  await capture(page, 'collections-gallery-mobile-final.png');

  await page.getByText('Filters', { exact: true }).click();
  await expect(page.locator('.filters > summary')).toBeFocused();
  await expect(page.locator('.skip-link')).not.toBeFocused();
  await page.evaluate(() => {
    (document.activeElement as HTMLElement | null)?.blur();
    window.scrollTo(0, 0);
  });
  await capture(page, 'collections-filters-mobile-final.png');
});
