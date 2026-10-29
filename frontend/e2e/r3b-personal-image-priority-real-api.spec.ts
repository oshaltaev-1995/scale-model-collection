import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Locator, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r3b-owner@example.com';
const intruderEmail = 'r3b-intruder@example.com';
const adminEmail = 'r3b-admin@example.com';
const password = 'bounded R3B browser passphrase';
const itemId = '73b00000-0000-4000-8000-00000000000c';
const catalogueItemId = '73b00000-0000-4000-8000-00000000000a';
const catalogueMediaId = '73b00000-0000-4000-8000-00000000000b';
const evidenceDirectory = process.env['SMC_R3B_EVIDENCE_DIR'];

interface OwnerProjection {
  catalogue_item_id: string | null;
  display_image: {
    source: 'personal' | 'catalogue';
    media_id: string;
    content_kind: 'personal_photo' | 'photograph' | 'prototype_illustration';
    url: string | null;
    is_primary: boolean | null;
  } | null;
  display_delivery_state: 'ready' | 'unavailable' | 'none';
  personal_media_state: 'ready' | 'processing' | 'failed' | 'none';
  personal_media_summary: {
    ready_count: number;
    processing_count: number;
    failed_count: number;
  };
  primary_media_id?: string | null;
  primary_thumbnail_url?: string | null;
}

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R3B_REAL_PERSONAL_IMAGE'] !== '1',
  'requires the guarded R3B isolated real-API fixture',
);

test('ordinary owner sees Catalogue fallback, private priority, failure, and restored fallback', async ({
  browser,
  context,
  page,
}) => {
  test.setTimeout(300_000);
  await login(context, ownerEmail);

  const guest = await browser.newContext();
  const intruder = await browser.newContext();
  try {
    expect((await guest.request.get(`${gatewayOrigin}/api/v1/items/${itemId}`)).status()).toBe(401);
    await login(intruder, intruderEmail);
    expect((await intruder.request.get(`${gatewayOrigin}/api/v1/items/${itemId}`)).status()).toBe(
      404,
    );
  } finally {
    await guest.close();
    await intruder.close();
  }

  const initial = await ownerProjection(context, 'detail');
  expectCatalogue(initial);
  const collectionId = await defaultCollectionId(context);
  const list = await ownerList(context, collectionId);
  const search = await ownerSearch(context, 'R3B physical model');
  for (const row of [list, search]) {
    expectCatalogue(row);
    expect(row.display_image?.media_id).toBe(catalogueMediaId);
  }
  expect(JSON.stringify(initial)).not.toMatch(/storage_key|rights_basis|permission_reference/u);

  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto(`${englishOrigin}/collections`);
  const initialCard = page.locator('.item-card').filter({ hasText: 'My R3B physical model' });
  await expect(initialCard).toContainText('Catalogue photograph');
  await expectLoadedImage(initialCard);
  await expect(initialCard.locator('button.card-photo')).toHaveCount(0);
  await initialCard.scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '01-collection-catalogue-fallback-en-light-1440.png');

  await setTheme(page, 'dark');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/items/${itemId}`);
  await expect(page.getByText('Фотография из каталога', { exact: true })).toBeVisible();
  await expect(page.getByText(/не фотография вашего экземпляра/u)).toBeVisible();
  await expectLoadedImage(page.locator('.media-hero'));
  await expectNoOverflow(page);
  await capture(page, '02-detail-catalogue-fallback-ru-dark-390.png');

  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto(`${englishOrigin}/items/${itemId}`);
  await page.getByRole('button', { name: 'Add a photo of your model' }).click();
  const validFinalize = page.waitForResponse(
    (response) =>
      /\/api\/v1\/media\/[0-9a-f-]+\/finalize$/u.test(response.url()) &&
      response.request().method() === 'POST' &&
      response.status() === 200,
  );
  await page.locator('.photo-management input[type="file"]').setInputFiles({
    name: 'r3b-private-model.png',
    mimeType: 'image/png',
    buffer: await syntheticPng(page, 'MY PHYSICAL MODEL', '#1f5060', '#d47755'),
  });
  await validFinalize;
  await expect
    .poll(async () => (await ownerProjection(context, 'detail')).display_image?.source, {
      timeout: 90_000,
    })
    .toBe('personal');
  await expect(page.locator('.manage-card img')).toBeVisible({ timeout: 90_000 });
  await page.getByRole('button', { name: 'Done managing' }).click();
  await expectLoadedImage(page.locator('.media-hero'));

  const personalDetail = await ownerProjection(context, 'detail');
  const personalList = await ownerList(context, collectionId);
  const personalSearch = await ownerSearch(context, 'R3B physical model');
  for (const row of [personalDetail, personalList, personalSearch]) {
    expect(row.display_image?.source).toBe('personal');
    expect(row.display_image?.content_kind).toBe('personal_photo');
    expect(row.display_delivery_state).toBe('ready');
  }
  expect(personalDetail.primary_media_id).toBe(personalDetail.display_image?.media_id);
  expect(personalDetail.display_image?.is_primary).toBe(true);

  await setTheme(page, 'dark');
  await page.setViewportSize({ width: 768, height: 1024 });
  await expectNoOverflow(page);
  await capture(page, '03-detail-private-ready-en-dark-768.png');

  await setTheme(page, 'light');
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${russianOrigin}/collections`);
  const privateRow = page.locator('.item-card').filter({ hasText: 'My R3B physical model' });
  await expect(privateRow).toContainText('Ваше фото');
  await expectLoadedImage(privateRow);
  await privateRow.scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '04-collection-private-ready-ru-light-320.png');

  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto(`${englishOrigin}/items/${itemId}`);
  await page.getByRole('button', { name: 'Add or manage photos' }).click();
  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Delete photo' }).click();
  await expect
    .poll(async () => (await ownerProjection(context, 'detail')).display_image?.source, {
      timeout: 30_000,
    })
    .toBe('catalogue');
  await page.getByRole('button', { name: 'Done managing' }).click();
  await expect(page.getByText('Catalogue photograph', { exact: true })).toBeVisible();
  await expectLoadedImage(page.locator('.media-hero'));
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoOverflow(page);
  await capture(page, '05-detail-fallback-restored-en-light-390.png');

  await page.setViewportSize({ width: 1440, height: 950 });
  await page.getByRole('button', { name: 'Add a photo of your model' }).click();
  await page.locator('.photo-management input[type="file"]').setInputFiles({
    name: 'r3b-corrupt.jpg',
    mimeType: 'image/jpeg',
    buffer: Buffer.from('not an image'),
  });
  await expect
    .poll(
      async () => (await ownerProjection(context, 'detail')).personal_media_summary.failed_count,
      {
        timeout: 90_000,
      },
    )
    .toBe(1);
  await expect(
    page
      .getByLabel('Manage photos', { exact: true })
      .getByText('The photo file is corrupt.', { exact: true }),
  ).toBeVisible({ timeout: 90_000 });
  await setTheme(page, 'dark');
  await page.setViewportSize({ width: 320, height: 760 });
  await expectNoOverflow(page);
  await capture(page, '06-failed-upload-en-dark-320.png');
  await expectNoSeriousAxeViolations(page, '.photo-management');
  await page.getByRole('button', { name: 'Done managing' }).click();
  const afterFailure = await ownerProjection(context, 'detail');
  expectCatalogue(afterFailure);
  expect(afterFailure.personal_media_summary).toEqual({
    ready_count: 0,
    processing_count: 0,
    failed_count: 1,
  });

  const admin = await browser.newContext();
  try {
    await login(admin, adminEmail);
    const revoked = await admin.request.post(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${catalogueItemId}/publication/revoke`,
      {
        headers: await unsafeHeaders(admin),
        data: { reason: 'R3B isolated browser revocation check' },
      },
    );
    expect(revoked.status()).toBe(200);
  } finally {
    await admin.close();
  }
  await expect
    .poll(async () => (await ownerProjection(context, 'detail')).display_delivery_state)
    .toBe('none');
  const publicCatalogue = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/items/${catalogueItemId}`,
  );
  expect(publicCatalogue.status()).toBe(200);
  const publicPayload = (await publicCatalogue.json()) as Record<string, unknown>;
  expect(publicPayload['primary_image']).toBeNull();
  expect(JSON.stringify(publicPayload)).not.toContain('r3b-private-model');

  await expectNoSeriousAxeViolations(page, '.media-hero');
});

async function expectNoSeriousAxeViolations(page: Page, selector: string): Promise<void> {
  const accessibility = await new AxeBuilder({ page }).include(selector).analyze();
  expect(
    accessibility.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
}

async function ownerProjection(
  context: BrowserContext,
  imageKind: 'thumbnail' | 'detail',
): Promise<OwnerProjection> {
  const response = await context.request.get(
    `${gatewayOrigin}/api/v1/items/${itemId}?image_kind=${imageKind}`,
  );
  expect(response.status()).toBe(200);
  return response.json();
}

async function defaultCollectionId(context: BrowserContext): Promise<string> {
  const response = await context.request.get(`${gatewayOrigin}/api/v1/collections`);
  expect(response.status()).toBe(200);
  const rows = (await response.json()) as { id: string; is_default: boolean }[];
  return rows.find((row) => row.is_default)?.id ?? '';
}

async function ownerList(context: BrowserContext, collectionId: string): Promise<OwnerProjection> {
  const response = await context.request.get(
    `${gatewayOrigin}/api/v1/collections/${collectionId}/items?page_size=24`,
  );
  expect(response.status()).toBe(200);
  const payload = (await response.json()) as { items: OwnerProjection[] };
  expect(payload.items).toHaveLength(1);
  return payload.items[0];
}

async function ownerSearch(context: BrowserContext, query: string): Promise<OwnerProjection> {
  const response = await context.request.get(
    `${gatewayOrigin}/api/v1/search/items?q=${encodeURIComponent(query)}`,
  );
  expect(response.status()).toBe(200);
  const payload = (await response.json()) as { items: OwnerProjection[] };
  expect(payload.items).toHaveLength(1);
  return payload.items[0];
}

function expectCatalogue(payload: OwnerProjection): void {
  expect(payload.catalogue_item_id).toBe(catalogueItemId);
  expect(payload.display_image?.source).toBe('catalogue');
  expect(payload.display_image?.content_kind).toBe('photograph');
  expect(payload.display_image?.media_id).toBe(catalogueMediaId);
  expect(payload.display_image?.is_primary).toBeNull();
  expect(payload.display_delivery_state).toBe('ready');
  expect(payload.primary_media_id ?? null).toBeNull();
  expect(payload.primary_thumbnail_url ?? null).toBeNull();
}

async function login(context: BrowserContext, email: string): Promise<void> {
  const csrf = await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`);
  expect(csrf.status()).toBe(200);
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email, password },
  });
  expect(response.status()).toBe(200);
}

async function unsafeHeaders(context: BrowserContext): Promise<Record<string, string>> {
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === 'XSRF-TOKEN',
  )?.value;
  expect(token).toBeTruthy();
  return { Origin: gatewayOrigin, 'X-XSRF-TOKEN': token ?? '' };
}

async function syntheticPng(
  page: Page,
  label: string,
  startColour: string,
  endColour: string,
): Promise<Buffer> {
  const dataUrl = await page.evaluate(
    ({ label: imageLabel, startColour: start, endColour: end }) => {
      const canvas = document.createElement('canvas');
      canvas.width = 960;
      canvas.height = 720;
      const context = canvas.getContext('2d');
      if (!context) throw new Error('Canvas unavailable');
      const gradient = context.createLinearGradient(0, 0, canvas.width, canvas.height);
      gradient.addColorStop(0, start);
      gradient.addColorStop(1, end);
      context.fillStyle = gradient;
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.fillStyle = '#fffaf0';
      context.font = 'bold 52px sans-serif';
      context.textAlign = 'center';
      context.fillText(imageLabel, canvas.width / 2, canvas.height / 2);
      context.font = '28px sans-serif';
      context.fillText('isolated R3B personal media', canvas.width / 2, canvas.height / 2 + 58);
      return canvas.toDataURL('image/png');
    },
    { label, startColour, endColour },
  );
  return Buffer.from(dataUrl.split(',')[1] ?? '', 'base64');
}

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  await page.evaluate((value) => {
    localStorage.setItem('oma-verstas.theme', value);
    document.documentElement.setAttribute('data-theme', value);
  }, theme);
}

async function expectLoadedImage(scope: Locator): Promise<void> {
  const image = scope.locator('img').first();
  await expect(image).toBeVisible();
  await expect
    .poll(() =>
      image.evaluate(
        (node) => node instanceof HTMLImageElement && node.complete && node.naturalWidth > 0,
      ),
    )
    .toBe(true);
}

async function expectNoOverflow(page: Page): Promise<void> {
  const dimensions = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(dimensions.scroll).toBeLessThanOrEqual(dimensions.client + 1);
}

async function capture(page: Page, filename: string): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.screenshot({
    path: join(evidenceDirectory, filename),
    fullPage: false,
    timeout: 30_000,
  });
}
