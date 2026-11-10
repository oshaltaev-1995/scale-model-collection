import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Page, test } from '@playwright/test';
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
const evidenceDirectory = process.env['SMC_R2C2_EVIDENCE_DIR'];

let readyId = '';
let currentId = '';
let blockedId = '';
let batchId = '';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R2C2_REAL_BATCH'] !== '1',
  'requires the guarded R2C.2 isolated real-API fixture',
);

test('one Owner confirmation survives reload and reports independent mixed results', async ({
  context,
  page,
}) => {
  test.setTimeout(300_000);
  await login(context, ownerEmail);

  readyId = await createPublishedItem(context, 'R2C2 Batch Ready', 'R2C2-001');
  currentId = await createPublishedItem(context, 'R2C2 Batch Current', 'R2C2-002');
  blockedId = await createPublishedItem(context, 'R2C2 Batch Blocked', 'R2C2-003');

  await uploadCandidate(page, readyId, 'READY FOR BATCH', '#17433a', '#d8ae5f');
  await makeSuitable(context, readyId);
  await uploadCandidate(page, currentId, 'ALREADY CURRENT', '#243d5b', '#bf9362');
  await makeSuitable(context, currentId);
  await publishImage(context, currentId);

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${englishOrigin}/catalogue/media-review?q=R2C2%20Batch`);
  await expect(page.locator('.review-card')).toHaveCount(3);
  await card(page, 'R2C2 Batch Ready').getByRole('checkbox', { name: 'Select model' }).check();
  await card(page, 'R2C2 Batch Current').getByRole('checkbox', { name: 'Select model' }).check();
  await card(page, 'R2C2 Batch Blocked').getByRole('checkbox', { name: 'Select model' }).check();
  await page.getByRole('button', { name: 'Preview readiness' }).click();

  const preview = page.locator('.batch-preview');
  await expect(preview).toContainText(/2\s*ready/u);
  await expect(preview).toContainText(/1\s*blocked/u);
  await expect(preview).toContainText(/1\s*unchanged/u);
  await expect(preview).toContainText('No image is selected.');
  const publish = preview.getByRole('button', { name: 'Publish: 1' });
  await expect(publish).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '01-owner-preview-en-light-1440.png');

  await publish.focus();
  await publish.click();
  const confirm = page.getByRole('dialog', { name: 'Publish selected images?' });
  await expect(confirm).toBeVisible();
  await expect(
    confirm.getByText(/Blocked:\s*1\s*These models will remain unchanged/u),
  ).toBeVisible();
  await expect(confirm.getByRole('button', { name: 'Confirm publication' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(publish).toBeFocused();
  await publish.click();
  await capture(page, '02-owner-confirm-en-light-1440.png');

  let commandCount = 0;
  page.on('request', (request) => {
    if (request.method() === 'POST' && /\/batch-publications$/u.test(request.url())) {
      commandCount += 1;
    }
  });
  const accepted = page.waitForResponse(
    (response) =>
      response.request().method() === 'POST' &&
      /\/batch-publications$/u.test(response.url()) &&
      response.status() === 202,
  );
  await confirm.getByRole('button', { name: 'Confirm publication' }).click();
  const acceptedResponse = await accepted;
  batchId = ((await acceptedResponse.json()) as { id: string }).id;
  expect(commandCount).toBe(1);
  await expect.poll(() => new URL(page.url()).searchParams.get('batch')).toBe(batchId);

  // The browser is no longer the executor: a reload follows the accepted Owner command.
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Batch complete' })).toBeVisible({
    timeout: 90_000,
  });
  const result = page.locator('.batch-progress');
  await expect(result).toContainText(/3\s*\/\s*3/u);
  await expect(result).toContainText(/Published:\s*1/u);
  await expect(result).toContainText(/Already current:\s*1/u);
  await expect(result).toContainText(/1\s*blocked/u);
  await expect(result.getByText('Published', { exact: true })).toHaveCount(1);
  await expect(result.getByText('Already current', { exact: true })).toHaveCount(1);
  await expect(result.getByText('Blocked', { exact: true })).toHaveCount(1);
  await expect(result.getByRole('button', { name: 'Review model' })).toHaveCount(1);
  await expectNoOverflow(page);
  await capture(page, '03-owner-results-en-light-1440.png');

  const publicReady = await publicItem(context, readyId);
  expect(publicReady.primary_image?.media_id).toBeTruthy();
  expect(publicReady.primary_image).not.toHaveProperty('storage_key');
  expect(publicReady.primary_image).not.toHaveProperty('rights_evidence');
  const derivative = await context.request.get(publicReady.primary_image?.url ?? '');
  expect(derivative.status()).toBe(200);
  expect(derivative.headers()['content-type']).toMatch(/^image\//u);
  const publicBlocked = await publicItem(context, blockedId);
  expect(publicBlocked.primary_image).toBeNull();

  await page.locator('app-theme-selector [data-theme-choice="dark"]:visible').first().click();
  await page.setViewportSize({ width: 768, height: 1024 });
  await expectNoOverflow(page);
  await capture(page, '04-owner-results-en-dark-768.png');

  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'light'));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(
    `${russianOrigin}/catalogue/media-review?q=R2C2%20Batch&batch=${encodeURIComponent(batchId)}`,
  );
  await expect(page.getByRole('heading', { name: 'Пакет завершён' })).toBeVisible();
  await expect(page.locator('.batch-progress')).toContainText(/3\s*\/\s*3/u);
  await expectNoOverflow(page);
  await page.locator('.batch-progress').scrollIntoViewIfNeeded();
  await capture(page, '05-owner-results-ru-light-390.png');

  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'dark'));
  await page.setViewportSize({ width: 320, height: 760 });
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Пакет завершён' })).toBeVisible();
  await expectNoOverflow(page);
  await page.locator('.batch-progress').scrollIntoViewIfNeeded();
  await capture(page, '06-owner-results-ru-dark-320.png');

  const accessibility = await new AxeBuilder({ page }).analyze();
  expect(
    accessibility.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);

  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'light'));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/catalogue/items/${readyId}`);
  const wishlist = page.getByRole('button', { name: 'Add to Wishlist' });
  await expect(wishlist).toBeVisible();
  await expect(wishlist.locator('span[aria-hidden="true"]')).toHaveText('♡');
  await expectNoOverflow(page);
  await capture(page, '07-wishlist-neutral-en-light-390.png');
  await wishlist.click();
  await expect(page.getByRole('button', { name: 'In Wishlist' })).toBeEnabled();
  await expect(
    page.getByRole('button', { name: 'In Wishlist' }).locator('span[aria-hidden="true"]'),
  ).toHaveText('♥');
  await capture(page, '08-wishlist-active-en-light-390.png');

  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'dark'));
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${russianOrigin}/catalogue/items/${readyId}`);
  const activeWishlist = page.getByRole('button', { name: 'В вишлисте' });
  await expect(activeWishlist).toBeVisible();
  await expect(activeWishlist.locator('span[aria-hidden="true"]')).toHaveText('♥');
  await expectNoOverflow(page);
  await capture(page, '09-wishlist-active-ru-dark-320.png');
  await activeWishlist.click();
  const neutralWishlist = page.getByRole('button', { name: 'В вишлист' });
  await expect(neutralWishlist.locator('span[aria-hidden="true"]')).toHaveText('♡');
  await capture(page, '10-wishlist-neutral-ru-dark-320.png');
});

test('Reviewer history is read-only and lower roles cannot execute or inspect a batch', async ({
  browser,
}) => {
  test.setTimeout(120_000);
  expect(batchId).not.toBe('');

  const reviewer = await browser.newContext({ viewport: { width: 390, height: 844 } });
  try {
    await login(reviewer, reviewerEmail);
    const detail = await reviewer.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/batch-publications/${batchId}`,
    );
    expect(detail.status()).toBe(200);
    const document = (await detail.json()) as {
      status: string;
      items: { item_id: string; result: string }[];
    };
    expect(document.status).toBe('completed');
    expect(document.items.map((item) => item.result)).toEqual(['success', 'skipped', 'blocked']);

    const preview = await reviewer.request.post(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/batch-preview`,
      { headers: await unsafeHeaders(reviewer), data: { item_ids: [readyId] } },
    );
    expect(preview.status()).toBe(200);
    const previewItem = ((await preview.json()) as { items: Record<string, string>[] }).items[0];
    const forbidden = await reviewer.request.post(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/batch-publications`,
      {
        headers: await unsafeHeaders(reviewer),
        data: {
          idempotency_key: crypto.randomUUID(),
          items: [
            {
              item_id: previewItem?.['item_id'],
              expected_publication_fingerprint: previewItem?.['readiness_fingerprint'],
            },
          ],
        },
      },
    );
    expect(forbidden.status()).toBe(403);

    const page = await reviewer.newPage();
    await page.goto(
      `${englishOrigin}/catalogue/media-review?q=R2C2%20Batch&batch=${encodeURIComponent(batchId)}`,
    );
    await expect(page.getByRole('heading', { name: 'Batch complete' })).toBeVisible();
    await expect(page.getByRole('button', { name: /Publish:\s*\d+/u })).toHaveCount(0);
    await expectNoOverflow(page);
    await page.locator('.batch-progress').scrollIntoViewIfNeeded();
    await capture(page, '11-reviewer-results-read-only-en-light-390.png');
  } finally {
    await reviewer.close();
  }

  const ordinary = await browser.newContext();
  try {
    await login(ordinary, ordinaryEmail);
    const hidden = await ordinary.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/batch-publications/${batchId}`,
    );
    expect(hidden.status()).toBe(403);
  } finally {
    await ordinary.close();
  }

  const guest = await browser.newContext();
  try {
    const hidden = await guest.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/batch-publications/${batchId}`,
    );
    expect(hidden.status()).toBe(401);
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
      article_number: article,
      prototype_model: 'Synthetic isolated R2C.2 acceptance model',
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
    .fill('Owner-prepared synthetic R2C.2 browser evidence; no external source claim.');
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

async function publicItem(
  context: BrowserContext,
  itemId: string,
): Promise<{ primary_image: null | { media_id: string; url: string } }> {
  const response = await context.request.get(`${gatewayOrigin}/api/v1/catalogue/items/${itemId}`);
  expect(response.status()).toBe(200);
  return (await response.json()) as {
    primary_image: null | { media_id: string; url: string };
  };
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
      context.fillText('isolated R2C.2 evidence', canvas.width / 2, canvas.height / 2 + 62);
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
