import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { expect, Page, test } from '@playwright/test';

import { mockP213Workspace, p213ItemId, p213Origin } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const evidenceDirectory = process.env['SMC_UIUX_EVIDENCE_DIR'];

const json = (body: unknown) => ({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

async function mockPublicCatalogue(page: Page): Promise<URL[]> {
  const itemRequests: URL[] = [];
  await page.route('**/api/v1/**', (route) =>
    route.fulfill({ status: 501, contentType: 'application/json', body: '{"detail":"unmocked"}' }),
  );
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 401, contentType: 'application/json', body: '{}' }),
  );
  await page.route('**/api/v1/catalogue/overview', (route) =>
    route.fulfill(
      json({
        manufacturer_count: 1,
        series_count: 1,
        item_count: 1,
        presentation_groups: [],
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/manufacturer-groups', (route) =>
    route.fulfill(json({ items: [], total: 0 })),
  );
  await page.route('**/api/v1/catalogue/manufacturers**', (route) =>
    route.fulfill(json({ items: [], page: 1, page_size: 100, total: 0 })),
  );
  await page.route('**/api/v1/catalogue/brands**', (route) =>
    route.fulfill(json({ items: [], page: 1, page_size: 100, total: 0 })),
  );
  await page.route('**/api/v1/catalogue/series**', (route) =>
    route.fulfill(json({ items: [], page: 1, page_size: 100, total: 0 })),
  );
  await page.route('**/api/v1/catalogue/scales**', (route) =>
    route.fulfill(json({ items: [], page: 1, page_size: 100, total: 0 })),
  );
  await page.route('**/api/v1/catalogue/items?**', (route) => {
    itemRequests.push(new URL(route.request().url()));
    return route.fulfill(
      json({
        items: [
          {
            id: '70000000-0000-4000-8000-000000000007',
            manufacturer: {
              id: '71000000-0000-4000-8000-000000000007',
              name: 'Published maker',
              created_at: '2026-10-25T00:00:00Z',
              updated_at: '2026-10-25T00:00:00Z',
            },
            brand: null,
            series: null,
            scale: null,
            name: 'Published catalogue model',
            article_number: 'A-7',
            issue_number: null,
            prototype_model: null,
            colour_name: null,
            release_date: null,
            created_at: '2026-10-25T00:00:00Z',
            updated_at: '2026-10-25T00:00:00Z',
            aliases: [],
            primary_image: null,
            owned: false,
            wishlist_state: null,
            wishlist_item_id: null,
          },
        ],
        page: 1,
        page_size: 24,
        total: 1,
      }),
    );
  });
  return itemRequests;
}

async function expectNoDocumentOverflow(page: Page): Promise<void> {
  const dimensions = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }));
  expect(dimensions.scrollWidth).toBe(dimensions.clientWidth);
}

async function captureEvidence(page: Page, name: string, fullPage = true): Promise<void> {
  if (!evidenceDirectory) return;
  const output = resolve(evidenceDirectory);
  await mkdir(output, { recursive: true });
  await page.screenshot({ path: resolve(output, `${name}.png`), fullPage });
}

test('guest Catalogue remains public and uses an explicit sign-in Wishlist action', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.addInitScript(() => localStorage.setItem('oma-verstas.theme', 'dark'));
  const requests = await mockPublicCatalogue(page);
  await page.goto(`${englishOrigin}/catalogue`);

  await expect(page).toHaveURL(`${englishOrigin}/catalogue`);
  await expect(page.getByRole('heading', { level: 1, name: 'Catalogue' })).toBeVisible();
  await expect(page.getByText('Published catalogue model')).toBeVisible();
  await expect(page.getByText('Sign in to use Wishlist')).toHaveCount(0);
  const wishlist = page.getByRole('button', { name: 'Add to Wishlist' }).first();
  await wishlist.focus();
  await page.keyboard.press('Enter');
  const prompt = page.getByRole('dialog', { name: 'Sign in to use Wishlist' });
  await expect(prompt).toBeVisible();
  await expect(prompt.getByRole('link', { name: 'Sign in' })).toHaveAttribute(
    'href',
    /\/en\/login\?returnUrl=/,
  );
  await page.keyboard.press('Escape');
  await expect(wishlist).toBeFocused();
  await expect(page.locator('#catalogue-ownership')).toHaveCount(0);
  expect(requests).toHaveLength(1);
  expect(requests[0]!.searchParams.get('ownership')).not.toBe('owned');
  expect(requests[0]!.searchParams.get('ownership')).not.toBe('missing');
  await expectNoDocumentOverflow(page);
  await captureEvidence(page, 'catalogue-mobile-dark');
});

test('RU public navigation and footer remain usable at 320 px', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 700 });
  await mockPublicCatalogue(page);
  await page.goto(`${russianOrigin}/catalogue`);

  await page.getByRole('button', { name: 'Меню' }).click();
  const navigation = page.getByRole('dialog', { name: 'Публичная навигация' });
  await expect(navigation.getByRole('link', { name: 'Каталог' })).toBeVisible();
  await expect(navigation.getByRole('link', { name: 'Приложения' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('contentinfo')).toBeVisible();
  await expectNoDocumentOverflow(page);
  await captureEvidence(page, 'public-footer-mobile-light');
});

test('Analytics and Collections use coherent responsive cards and the authenticated footer', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => localStorage.setItem('oma-verstas.theme', 'dark'));
  await mockP213Workspace(page);

  await page.goto(`${p213Origin}/analytics`);
  await expect(page.getByTestId('analytics-state-grid').locator('[data-state]')).toHaveCount(6);
  await expect(page.getByRole('contentinfo').getByRole('link', { name: 'Apps' })).toBeVisible();
  await captureEvidence(page, 'analytics-desktop-dark');

  await page.goto(`${p213Origin}/collections`);
  await expect(page.getByRole('heading', { level: 1, name: 'My Collection' })).toBeVisible();
  await expect(page.getByRole('contentinfo').getByRole('link', { name: 'Apps' })).toBeVisible();
  await expectNoDocumentOverflow(page);
  await captureEvidence(page, 'collections-desktop-dark');
  await page.getByRole('contentinfo').scrollIntoViewIfNeeded();
  await captureEvidence(page, 'authenticated-footer-desktop-dark', false);
});

test('private photo viewer opens a protected detail derivative and closes with Escape', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => localStorage.setItem('oma-verstas.theme', 'light'));
  await mockP213Workspace(page);
  const media = {
    id: 'media-a',
    collection_item_id: p213ItemId,
    original_filename: 'front.jpg',
    declared_media_type: 'image/png',
    detected_media_type: 'image/png',
    byte_size: 1234,
    width: 1672,
    height: 941,
    processing_status: 'ready',
    error_code: null,
    photo_type: 'front',
    sort_order: 0,
    is_primary: true,
    upload_expires_at: '2026-10-25T00:00:00Z',
    derivatives: ['thumbnail', 'gallery', 'detail'].map((kind) => ({
      kind,
      media_type: 'image/png',
      byte_size: 1234,
      width: 1672,
      height: 941,
      url: `${p213Origin}/brand/oma-verstas-social-preview.png`,
      url_expires_at: '2026-10-25T23:59:59Z',
    })),
    created_at: '2026-10-25T00:00:00Z',
    updated_at: '2026-10-25T00:00:00Z',
  };
  const secondMedia = {
    ...media,
    id: 'media-b',
    original_filename: 'rear.jpg',
    photo_type: 'rear',
    sort_order: 1,
    is_primary: false,
    derivatives: media.derivatives.map((derivative) => ({
      ...derivative,
      url: `${p213Origin}/brand/oma-verstas-social-preview.png?photo=rear`,
    })),
  };
  await page.route(`**/api/v1/items/${p213ItemId}/media`, (route) =>
    route.fulfill(json([media, secondMedia])),
  );
  await page.route('**/api/v1/media/*/read-grant**', (route) =>
    route.fulfill(
      json({
        media_id: route.request().url().includes('media-b') ? 'media-b' : 'media-a',
        kind: 'detail',
        url: `${p213Origin}/brand/oma-verstas-social-preview.png${
          route.request().url().includes('media-b') ? '?photo=rear' : ''
        }`,
        expires_at: '2026-10-25T23:59:59Z',
      }),
    ),
  );

  await page.goto(`${p213Origin}/items/${p213ItemId}`);
  const opener = page.getByRole('button', { name: 'Open photo full screen' });
  await opener.click();
  const viewer = page.getByRole('dialog', { name: 'Photo viewer' });
  await expect(viewer).toBeVisible();
  await expect(viewer.getByRole('img')).toHaveAttribute(
    'src',
    `${p213Origin}/brand/oma-verstas-social-preview.png`,
  );
  await expect(viewer).toContainText('1 / 2');
  await page.keyboard.press('ArrowRight');
  await expect(viewer.getByRole('img')).toHaveAttribute(
    'src',
    `${p213Origin}/brand/oma-verstas-social-preview.png?photo=rear`,
  );
  await expect(viewer).toContainText('2 / 2');
  await captureEvidence(page, 'photo-viewer-desktop-light', false);
  await page.keyboard.press('Escape');
  await expect(viewer).toBeHidden();
  await expect(opener).toBeFocused();
});
