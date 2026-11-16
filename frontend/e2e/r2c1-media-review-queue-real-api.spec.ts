import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Page, test } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r2b2c-owner@example.com';
const reviewerEmail = 'r2b2c-reviewer@example.com';
const ordinaryEmail = 'r2b2c-ordinary@example.com';
const password = 'bounded R2B2C browser passphrase';
const manufacturerId = '72b2c000-0000-4000-8000-000000000003';
const seriesId = '72b2c000-0000-4000-8000-000000000004';
const evidenceDirectory = process.env['SMC_R2C1_EVIDENCE_DIR'];
const fixturePrefix = `R2C1 Queue ${randomUUID().slice(0, 8)}`;
const fixtureQuery = encodeURIComponent(fixturePrefix);
const names = {
  noImage: `${fixturePrefix} No Image`,
  pending: `${fixturePrefix} Pending`,
  ready: `${fixturePrefix} Ready`,
  published: `${fixturePrefix} Published`,
  replacement: `${fixturePrefix} Replacement`,
};

let noImageId = '';
let pendingId = '';
let readyId = '';
let publishedId = '';
let replacementId = '';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R2C1_REAL_QUEUE'] !== '1',
  'requires the guarded R2C.1 isolated real-API fixture',
);

test('real Owner queue excludes completed work, keeps replacement and previews a bounded subset', async ({
  context,
  page,
}) => {
  test.setTimeout(300_000);
  await login(context, ownerEmail);

  noImageId = await createPublishedItem(context, names.noImage, '001');
  pendingId = await createPublishedItem(context, names.pending, '002');
  readyId = await createPublishedItem(context, names.ready, '003');
  publishedId = await createPublishedItem(context, names.published, '004');
  replacementId = await createPublishedItem(context, names.replacement, '005');

  await uploadCandidate(page, pendingId, 'PENDING', '#4c3426', '#c9774d');
  await uploadCandidate(page, readyId, 'READY', '#183f36', '#d3a75f');
  await makeSuitable(context, readyId);
  await uploadCandidate(page, publishedId, 'PUBLISHED', '#243d5b', '#bf9362');
  await makeSuitable(context, publishedId);
  await publishImage(context, publishedId);
  await uploadCandidate(page, replacementId, 'PUBLIC A', '#3c3159', '#c39158');
  await makeSuitable(context, replacementId);
  await publishImage(context, replacementId);
  await uploadCandidate(page, replacementId, 'STAGED B', '#61353d', '#d58a67');

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${englishOrigin}/catalogue/media-review?q=${fixtureQuery}`);
  await expect(page.locator('.review-card')).toHaveCount(4);
  await expect(card(page, names.noImage)).toContainText('No image');
  await expect(card(page, names.pending)).toContainText('Needs review');
  await expect(card(page, names.ready)).toContainText('Ready to publish');
  await expect(card(page, names.published)).toHaveCount(0);
  await expect(page.locator('.queue-overview')).toContainText('4 models in this view');
  await expect(card(page, names.replacement)).toContainText('Replacement prepared');
  await expectNoOverflow(page);
  await capture(page, '01-owner-queue-en-light-1440.png');

  await page.getByRole('button', { name: 'Images', exact: true }).click();
  const publishedImage = page.locator('.candidate-card').filter({ hasText: names.published });
  await expect(publishedImage).toContainText('Visible in the Catalogue');
  await page.goBack();
  await expect(page.locator('.review-card')).toHaveCount(4);

  await card(page, names.ready).getByRole('checkbox', { name: 'Select model' }).check();
  await card(page, names.noImage).getByRole('checkbox', { name: 'Select model' }).check();
  await expect
    .poll(() => new URL(page.url()).searchParams.get('selected'))
    .toBe(`${readyId},${noImageId}`);
  await page.getByRole('button', { name: 'Preview readiness' }).click();
  const preview = page.locator('.batch-preview');
  await expect(preview).toContainText(/Ready:\s*1/u);
  await expect(preview).toContainText(/Blocked:\s*1/u);
  await expect(preview).toContainText('No image is selected.');
  await expect(preview.getByRole('button', { name: 'Publish: 1' })).toBeVisible();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  const readyGallery = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/media/items/${readyId}/gallery`,
  );
  expect(readyGallery.status()).toBe(200);
  expect((await readyGallery.json()).items).toHaveLength(0);
  await capture(page, '02-owner-batch-preview-en-light-1440.png');

  await page.reload();
  await expect(page.getByText(/Selected:\s*2/u)).toBeVisible();
  await expect(page.locator('.review-card')).toHaveCount(4);
  await page.locator('app-theme-selector [data-theme-choice="dark"]:visible').first().click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.setViewportSize({ width: 768, height: 1024 });
  await expectNoOverflow(page);
  await capture(page, '03-owner-queue-en-dark-768.png');

  const accessibility = await new AxeBuilder({ page }).analyze();
  expect(
    accessibility.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
});

test('status/source URL filters, exact-item return focus and RU mobile remain usable', async ({
  context,
  page,
}) => {
  test.setTimeout(120_000);
  await login(context, ownerEmail);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(
    `${russianOrigin}/catalogue/media-review?q=${fixtureQuery}&status=ready&source=manual_upload`,
  );
  await expect(page.locator('.review-card')).toHaveCount(1);
  await expect(page.getByText(names.ready, { exact: true })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '04-owner-ready-filter-ru-light-390.png');

  const open = page.getByRole('button', { name: 'Проверить модель' });
  await open.focus();
  await open.click();
  await expect.poll(() => new URL(page.url()).searchParams.get('item')).toBe(readyId);
  await expect(page.getByRole('heading', { name: names.ready })).toBeVisible();
  await page.locator('.back-link').click();
  await expect.poll(() => new URL(page.url()).searchParams.get('item')).toBeNull();
  await expect(page.getByRole('button', { name: 'Проверить модель' })).toBeFocused();

  await page.setViewportSize({ width: 320, height: 760 });
  await expectNoOverflow(page);
  await capture(page, '05-owner-ready-filter-ru-light-320.png');
});

test('Reviewer can inspect and preview while Ordinary and Guest cannot enter the queue', async ({
  browser,
}) => {
  test.setTimeout(120_000);
  const reviewer = await browser.newContext({ viewport: { width: 390, height: 844 } });
  try {
    await login(reviewer, reviewerEmail);
    const page = await reviewer.newPage();
    await page.goto(`${englishOrigin}/catalogue/media-review?q=${fixtureQuery}`);
    await expect(page.locator('.review-card')).toHaveCount(4);
    await card(page, names.ready).getByRole('checkbox', { name: 'Select model' }).check();
    await card(page, names.noImage).getByRole('checkbox', { name: 'Select model' }).check();
    await page.getByRole('button', { name: 'Preview readiness' }).click();
    await expect(page.locator('.batch-preview')).toContainText(/Blocked:\s*1/u);
    await expect(page.getByRole('button', { name: /Publish selected/iu })).toHaveCount(0);
    await card(page, names.ready).getByRole('button', { name: 'Review model' }).click();
    await expect(page.locator('.detail-panel')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Mark suitable' })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Require replacement' })).toHaveCount(0);
    await expectNoOverflow(page);
    await capture(page, '06-reviewer-read-only-en-light-390.png');
  } finally {
    await reviewer.close();
  }

  const ordinary = await browser.newContext();
  try {
    await login(ordinary, ordinaryEmail);
    const response = await ordinary.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items`,
    );
    expect(response.status()).toBe(403);
    const preview = await ordinary.request.post(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/batch-preview`,
      { headers: await unsafeHeaders(ordinary), data: { item_ids: [readyId] } },
    );
    expect(preview.status()).toBe(403);
  } finally {
    await ordinary.close();
  }

  const guest = await browser.newContext();
  try {
    expect(
      (
        await guest.request.get(`${gatewayOrigin}/api/v1/catalogue/review/illustrations/items`)
      ).status(),
    ).toBe(401);
    expect(
      (
        await guest.request.post(
          `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/batch-preview`,
          { data: { item_ids: [readyId] } },
        )
      ).status(),
    ).toBe(401);
  } finally {
    await guest.close();
  }
});

function card(page: Page, name: string) {
  return page.locator('.review-card').filter({ hasText: name });
}

async function createPublishedItem(
  context: BrowserContext,
  name: string,
  article: string,
): Promise<string> {
  const created = await context.request.post(`${gatewayOrigin}/api/v1/catalogue/authoring/items`, {
    headers: await unsafeHeaders(context),
    data: {
      manufacturer_id: manufacturerId,
      series_id: seriesId,
      name,
      display_name_en: name,
      display_name_ru: name,
      article_number: `${fixturePrefix}-${article}`,
      prototype_model: 'Synthetic isolated R2C.1 acceptance model',
      aliases: [],
    },
  });
  expect(created.status()).toBe(201);
  const item = (await created.json()) as { id: string; lock_version: number };
  const published = await context.request.post(
    `${gatewayOrigin}/api/v1/catalogue/authoring/items/${item.id}/publish`,
    {
      headers: await unsafeHeaders(context),
      data: { expected_lock_version: item.lock_version },
    },
  );
  expect(published.status()).toBe(200);
  return item.id;
}

async function uploadCandidate(page: Page, itemId: string, label: string, a: string, b: string) {
  await page.goto(`${englishOrigin}/catalogue/manage/items/${itemId}`);
  if ((await page.locator('input[type="file"]').count()) === 0) {
    await page.getByRole('button', { name: /Replace image|Add image/u }).click();
  }
  const buffer = await syntheticPng(page, label, a, b);
  await page
    .locator('input[type="file"]')
    .setInputFiles({ name: `${label.toLowerCase()}.png`, mimeType: 'image/png', buffer });
  await page.locator('#workspace-content-kind').selectOption('prototype_illustration');
  await page.locator('#workspace-rights-basis').selectOption('generated');
  await page
    .getByLabel('Source of image')
    .fill('Owner-prepared synthetic R2C.1 browser evidence; no external source claim.');
  await page.getByRole('checkbox', { name: /I confirm the right to use this image/u }).check();
  await page.getByRole('button', { name: 'Save as candidate' }).click();
  await expect(page.getByRole('button', { name: 'Approve technical result' })).toBeVisible({
    timeout: 60_000,
  });
}

async function makeSuitable(context: BrowserContext, itemId: string): Promise<void> {
  const itemResponse = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}`,
  );
  expect(itemResponse.status()).toBe(200);
  const item = (await itemResponse.json()) as {
    candidate_media_id: string;
    item_lock_version: number;
  };
  const mediaResponse = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/media/${item.candidate_media_id}`,
  );
  expect(mediaResponse.status()).toBe(200);
  const media = (await mediaResponse.json()) as { review_fingerprint: string };
  const approved = await context.request.post(
    `${gatewayOrigin}/api/v1/catalogue/review/media/${item.candidate_media_id}/approve`,
    {
      headers: await unsafeHeaders(context),
      data: { review_fingerprint: media.review_fingerprint, reason: 'Synthetic Owner review' },
    },
  );
  expect(approved.status()).toBe(200);
  const selected = await context.request.post(
    `${gatewayOrigin}/api/v1/catalogue/review/media/${item.candidate_media_id}/select`,
    { headers: await unsafeHeaders(context), data: {} },
  );
  expect(selected.status()).toBe(200);
  const selectedItem = (await (
    await context.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}`,
    )
  ).json()) as {
    item_lock_version: number;
    selection: { selection_fingerprint: string };
  };
  const decision = await context.request.put(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}/decision`,
    {
      headers: await unsafeHeaders(context),
      data: {
        expected_selection_fingerprint: selectedItem.selection.selection_fingerprint,
        expected_item_lock_version: selectedItem.item_lock_version,
        decision: 'suitable',
        comment: null,
      },
    },
  );
  expect(decision.status()).toBe(200);
}

async function publishImage(context: BrowserContext, itemId: string): Promise<void> {
  const readiness = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}/publication`,
  );
  expect(readiness.status()).toBe(200);
  const body = (await readiness.json()) as { readiness_fingerprint: string; ready: boolean };
  expect(body.ready).toBe(true);
  const published = await context.request.post(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}/publication/publish`,
    {
      headers: await unsafeHeaders(context),
      data: { expected_readiness_fingerprint: body.readiness_fingerprint },
    },
  );
  expect(published.status()).toBe(200);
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
    ({ imageLabel, start, end }) => {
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
      context.font = 'bold 58px sans-serif';
      context.textAlign = 'center';
      context.fillText(imageLabel, canvas.width / 2, canvas.height / 2);
      context.font = '30px sans-serif';
      context.fillText('isolated R2C.1 evidence', canvas.width / 2, canvas.height / 2 + 62);
      return canvas.toDataURL('image/png');
    },
    { imageLabel: label, start: startColour, end: endColour },
  );
  return Buffer.from(dataUrl.split(',')[1] ?? '', 'base64');
}

async function capture(page: Page, name: string): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate(() => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    document.querySelector<HTMLElement>('.skip-link')?.style.setProperty('visibility', 'hidden');
  });
  try {
    await page.screenshot({ path: join(evidenceDirectory, name), fullPage: false });
  } finally {
    await page.evaluate(() =>
      document.querySelector<HTMLElement>('.skip-link')?.style.removeProperty('visibility'),
    );
  }
}

async function expectNoOverflow(page: Page): Promise<void> {
  const widths = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(widths.scroll).toBeLessThanOrEqual(widths.client + 1);
}
