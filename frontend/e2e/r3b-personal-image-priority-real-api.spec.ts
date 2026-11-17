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
const creditItemId = '73b00000-0000-4000-8000-00000000000f';
const evidenceDirectory = process.env['SMC_R3B_EVIDENCE_DIR'];

interface OwnerProjection {
  id: string;
  catalogue_item_id: string | null;
  display_image: {
    source: 'personal' | 'catalogue';
    media_id: string;
    content_kind: 'personal_photo' | 'photograph' | 'prototype_illustration';
    url: string | null;
    is_primary: boolean | null;
    attribution_required?: boolean;
    public_attribution?: string | null;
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
  await expect(initialCard).not.toContainText('Catalogue illustration');
  await expect(initialCard).not.toContainText('Synthetic R3B');
  await expectLoadedImage(initialCard);
  await expect(initialCard.locator('button.card-photo')).toHaveCount(0);
  await expectNoOverflow(page);

  await setTheme(page, 'dark');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/items/${itemId}`);
  await expect(page.getByText('Из каталога', { exact: true })).toBeVisible();
  await expect(page.getByText(/не фотография вашего физического экземпляра/u)).toHaveCount(0);
  await expectLoadedImage(page.locator('.media-hero'));
  await expectNoOverflow(page);
  await capture(page, '01-detail-catalogue-fallback-ru-dark-390.png');
  const catalogueInfo = page.getByRole('button', { name: 'Об этом изображении' });
  await catalogueInfo.click();
  await expect(page.getByText(/не фотография вашего физического экземпляра/u)).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(catalogueInfo).toBeFocused();

  await page.setViewportSize({ width: 768, height: 900 });
  await setTheme(page, 'light');
  await page.goto(`${englishOrigin}/items/${creditItemId}`);
  await expect(page.getByText('Artwork © R3B Named Artist', { exact: true })).toBeVisible();
  await expect(page.getByText('From Catalogue', { exact: true })).toBeVisible();
  await expectLoadedImage(page.locator('.media-hero'));
  expect(JSON.stringify(await ownerProjection(context, 'detail', creditItemId))).not.toMatch(
    /rights_basis|evidence_note|permission_reference|generation/u,
  );
  await expectNoOverflow(page);
  await capture(page, '02-explicit-credit-en-light-768.png');

  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto(`${englishOrigin}/items/${itemId}`);
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Edit details', exact: true }).click();
  await page.getByLabel('Colour', { exact: true }).fill('Terracotta red');
  await page.getByRole('button', { name: 'Save item information' }).click();
  await expect(page.getByRole('status')).toContainText('Overview saved');
  await expectLoadedImage(page.locator('.media-hero'));
  expectCatalogue(await ownerProjection(context, 'detail'));
  await expect(page.getByRole('button', { name: 'More item actions' })).toBeFocused();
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
  await page.getByRole('button', { name: 'Close', exact: true }).click();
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

  await setTheme(page, 'light');
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${russianOrigin}/collections`);
  const privateRow = page.locator('.item-card').filter({ hasText: 'My R3B physical model' });
  await expect(privateRow).not.toContainText('Ваше фото');
  await expectLoadedImage(privateRow);
  await expectNoOverflow(page);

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
  await page.getByRole('button', { name: 'Close', exact: true }).click();
  await expect(page.getByText('From Catalogue', { exact: true })).toBeVisible();
  await expectLoadedImage(page.locator('.media-hero'));
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoOverflow(page);

  const heroImage = page.locator('.prototype-hero-image');
  const initialDeliveryUrl = await heroImage.getAttribute('src');
  expect(initialDeliveryUrl).toBeTruthy();
  const initialDeliveryAbsoluteUrl = new URL(initialDeliveryUrl!, page.url()).toString();
  const deliveryPath = new URL(initialDeliveryAbsoluteUrl).pathname;
  const failedDeliveryUrls: string[] = [];
  let detailRefreshRequests = 0;
  const countDetailRefresh = (request: { method(): string; url(): string }) => {
    const url = new URL(request.url());
    if (
      request.method() === 'GET' &&
      url.pathname === `/api/v1/items/${itemId}` &&
      url.searchParams.get('image_kind') === 'detail'
    ) {
      detailRefreshRequests += 1;
    }
  };
  page.on('request', countDetailRefresh);
  await page.route(
    (url) => url.pathname === deliveryPath,
    (route) => {
      failedDeliveryUrls.push(route.request().url());
      return route.abort('failed');
    },
    { times: 2 },
  );
  await page.waitForTimeout(1100);
  await heroImage.evaluate(async (node) => {
    const image = node as HTMLImageElement;
    const source = image.src;
    image.removeAttribute('src');
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
    image.src = source;
  });
  await expect(page.getByText('Image temporarily unavailable.', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Retry' })).toBeVisible();
  expect(failedDeliveryUrls).toHaveLength(2);
  expect(failedDeliveryUrls[1]).not.toBe(initialDeliveryAbsoluteUrl);
  expect(detailRefreshRequests).toBe(1);
  await capture(page, '03-injected-unavailable-en-light-390.png');
  await page.getByRole('button', { name: 'Retry' }).click();
  expect(detailRefreshRequests).toBe(2);
  await expectLoadedImage(page.locator('.media-hero'));
  page.off('request', countDetailRefresh);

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
  const recoveredFinalize = page.waitForResponse(
    (response) =>
      /\/api\/v1\/media\/[0-9a-f-]+\/finalize$/u.test(response.url()) &&
      response.request().method() === 'POST' &&
      response.status() === 200,
  );
  await page.locator('.photo-management input[type="file"]').setInputFiles({
    name: 'r3b-recovered-model.png',
    mimeType: 'image/png',
    buffer: await syntheticPng(page, 'RECOVERED MODEL PHOTO', '#384b2f', '#ce7a51'),
  });
  await recoveredFinalize;
  await expect
    .poll(async () => (await ownerProjection(context, 'detail')).display_image?.source, {
      timeout: 90_000,
    })
    .toBe('personal');
  await expect(
    page.getByText('Upload complete. The private photo is ready.', { exact: true }),
  ).toBeVisible({ timeout: 90_000 });
  await expectLoadedImage(page.locator('.photo-management'));
  await setTheme(page, 'dark');
  await page.setViewportSize({ width: 320, height: 760 });
  await page
    .getByText('Upload complete. The private photo is ready.', { exact: true })
    .scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '04-current-upload-success-with-old-failure-en-dark-320.png');
  await expectNoSeriousAxeViolations(page, '.photo-management');
  const afterRecovery = await ownerProjection(context, 'detail');
  expect(afterRecovery.display_image?.source).toBe('personal');
  expect(afterRecovery.personal_media_summary).toEqual({
    ready_count: 1,
    processing_count: 0,
    failed_count: 1,
  });
  const readyPersonalMediaId = afterRecovery.display_image?.media_id;
  expect(readyPersonalMediaId).toBeTruthy();
  const foreignAfterReady = await browser.newContext();
  try {
    await login(foreignAfterReady, intruderEmail);
    const denied = await foreignAfterReady.request.get(
      `${gatewayOrigin}/api/v1/media/${readyPersonalMediaId}/read-grant?kind=detail`,
    );
    expect(denied.status()).toBe(404);
  } finally {
    await foreignAfterReady.close();
  }
  const deletedRecovered = await context.request.delete(
    `${gatewayOrigin}/api/v1/media/${readyPersonalMediaId}`,
    { headers: await unsafeHeaders(context), data: {} },
  );
  expect(deletedRecovered.status()).toBe(204);
  await expect
    .poll(async () => (await ownerProjection(context, 'detail')).display_image?.source)
    .toBe('catalogue');
  await page.getByRole('button', { name: 'Close', exact: true }).click();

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
  targetItemId = itemId,
): Promise<OwnerProjection> {
  const response = await context.request.get(
    `${gatewayOrigin}/api/v1/items/${targetItemId}?image_kind=${imageKind}`,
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
  const item = payload.items.find((row) => row.id === itemId);
  expect(item).toBeTruthy();
  return item!;
}

async function ownerSearch(context: BrowserContext, query: string): Promise<OwnerProjection> {
  const response = await context.request.get(
    `${gatewayOrigin}/api/v1/search/items?q=${encodeURIComponent(query)}`,
  );
  expect(response.status()).toBe(200);
  const payload = (await response.json()) as { items: OwnerProjection[] };
  const item = payload.items.find((row) => row.id === itemId);
  expect(item).toBeTruthy();
  return item!;
}

function expectCatalogue(payload: OwnerProjection): void {
  expect(payload.catalogue_item_id).toBe(catalogueItemId);
  expect(payload.display_image?.source).toBe('catalogue');
  expect(payload.display_image?.content_kind).toBe('prototype_illustration');
  expect(payload.display_image?.media_id).toBe(catalogueMediaId);
  expect(payload.display_image?.is_primary).toBeNull();
  expect(payload.display_image?.attribution_required).toBe(false);
  expect(payload.display_image?.public_attribution).toBeNull();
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
