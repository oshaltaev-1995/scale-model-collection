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
const successSurvivorId = '72d2a000-0000-4000-8000-000000000101';
const successDuplicateId = '72d2a000-0000-4000-8000-000000000102';
const staleSurvivorId = '72d2a000-0000-4000-8000-000000000103';
const staleDuplicateId = '72d2a000-0000-4000-8000-000000000104';
const mergeReason = 'R2D.2A isolated browser evidence confirms one canonical model.';
const evidenceDirectory = process.env['SMC_R2D2A_EVIDENCE_DIR'];

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R2D2A_REAL_MERGE'] !== '1',
  'requires the guarded R2D.2A isolated real-API fixture',
);

test('Reviewer can compare while Reviewer, Ordinary, and Guest cannot execute', async ({
  browser,
}) => {
  test.setTimeout(120_000);
  const reviewer = await browser.newContext({ viewport: { width: 390, height: 844 } });
  try {
    await login(reviewer, reviewerEmail);
    const page = await reviewer.newPage();
    await openPair(page, englishOrigin, staleSurvivorId, staleDuplicateId, 'R2D2A Stale Preview');
    await previewPair(page);
    await expect(page.locator('textarea[name="reason"]')).toHaveCount(0);
    await expect(page.locator('button.danger')).toHaveCount(0);
    const readOnlyNotice = page.getByText(/review is read-only/u);
    await expect(readOnlyNotice).toBeVisible();
    await readOnlyNotice.scrollIntoViewIfNeeded();
    await expectNoOverflow(page);
    await capture(page, '07-reviewer-read-only-en-light-390.png');

    const preview = await reviewer.request.post(
      `${gatewayOrigin}/api/v1/catalogue-merge-reviews/preview`,
      {
        headers: await unsafeHeaders(reviewer),
        data: { survivor_item_id: staleSurvivorId, duplicate_item_id: staleDuplicateId },
      },
    );
    expect(preview.status()).toBe(200);
    const previewBody = (await preview.json()) as { preview_sha256: string };
    const forbidden = await reviewer.request.post(
      `${gatewayOrigin}/api/v1/catalogue-merge-reviews/execute`,
      {
        headers: await unsafeHeaders(reviewer),
        data: {
          survivor_item_id: staleSurvivorId,
          duplicate_item_id: staleDuplicateId,
          preview_sha256: previewBody.preview_sha256,
          reason: 'Reviewer must not execute.',
          confirmed: true,
        },
      },
    );
    expect(forbidden.status()).toBe(403);
  } finally {
    await reviewer.close();
  }

  const ordinary = await browser.newContext();
  try {
    await login(ordinary, ordinaryEmail);
    const search = await ordinary.request.get(
      `${gatewayOrigin}/api/v1/catalogue-merge-reviews/search?q=R2D2A`,
    );
    expect(search.status()).toBe(403);
    const preview = await ordinary.request.post(
      `${gatewayOrigin}/api/v1/catalogue-merge-reviews/preview`,
      {
        headers: await unsafeHeaders(ordinary),
        data: { survivor_item_id: staleSurvivorId, duplicate_item_id: staleDuplicateId },
      },
    );
    expect(preview.status()).toBe(403);
    const execute = await ordinary.request.post(
      `${gatewayOrigin}/api/v1/catalogue-merge-reviews/execute`,
      {
        headers: await unsafeHeaders(ordinary),
        data: {
          survivor_item_id: staleSurvivorId,
          duplicate_item_id: staleDuplicateId,
          preview_sha256: '0'.repeat(64),
          reason: 'Ordinary user must not execute.',
          confirmed: true,
        },
      },
    );
    expect(execute.status()).toBe(403);
  } finally {
    await ordinary.close();
  }

  const guest = await browser.newContext();
  try {
    const search = await guest.request.get(
      `${gatewayOrigin}/api/v1/catalogue-merge-reviews/search?q=R2D2A`,
    );
    expect(search.status()).toBe(401);
    const execute = await guest.request.post(
      `${gatewayOrigin}/api/v1/catalogue-merge-reviews/execute`,
      {
        data: {
          survivor_item_id: staleSurvivorId,
          duplicate_item_id: staleDuplicateId,
          preview_sha256: '0'.repeat(64),
          reason: 'Guest must not execute.',
          confirmed: true,
        },
      },
    );
    expect(execute.status()).toBe(401);
  } finally {
    await guest.close();
  }
});

test('Owner performs one real merge and the public survivor image remains valid', async ({
  context,
  page,
}) => {
  test.setTimeout(300_000);
  await login(context, ownerEmail);
  const survivorMediaId = await preparePublishedImage(
    page,
    context,
    successSurvivorId,
    'KEEPER IMAGE',
    '#713f2a',
    '#d5b178',
  );
  await preparePublishedImage(
    page,
    context,
    successDuplicateId,
    'DUPLICATE IMAGE',
    '#314d59',
    '#9bb7b4',
  );

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${englishOrigin}/catalogue/manage/items/${successSurvivorId}`);
  await expect(page.getByRole('heading', { name: 'R2D2A Merge Success Keeper' })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '08-item-workspace-after-css-en-light-1440.png');

  await page.locator('app-theme-selector [data-theme-choice="dark"]:visible').first().click();
  await page.setViewportSize({ width: 768, height: 1024 });
  await page.goto(`${englishOrigin}/catalogue/media-review?q=R2D2A%20Merge%20Success`);
  await expect(page.locator('.review-card')).toHaveCount(2);
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expectNoOverflow(page);
  await capture(page, '09-media-review-after-css-en-dark-768.png');

  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'light'));
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${russianOrigin}/catalogue/manage/items/${successSurvivorId}`);
  await expect(page.getByRole('heading', { name: 'R2D2A Merge Success Keeper' })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '10-item-workspace-after-css-ru-light-320.png');

  await page.setViewportSize({ width: 1440, height: 1000 });
  await openPair(page, englishOrigin, successSurvivorId, successDuplicateId, 'R2D2A Merge Success');
  await expectNoOverflow(page);
  await capture(page, '01-owner-selection-en-light-1440.png');

  await page.locator('app-theme-selector [data-theme-choice="dark"]:visible').first().click();
  await previewPair(page);
  const preview = page.locator('[aria-labelledby="preview-heading"]');
  await expect(preview.locator('.record-image img')).toHaveCount(2);
  await expect(preview).toContainText(
    'The image currently visible for the keeper will remain visible after this merge.',
  );
  await expect(preview).toContainText(
    "The image published for the duplicate will not become the keeper's public image.",
  );
  await expect(preview.locator('.technical-disclosure')).not.toHaveAttribute('open', '');
  await preview.scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '02-owner-comparison-en-dark-1440.png');

  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'light'));
  await page.setViewportSize({ width: 390, height: 844 });
  await openPair(page, russianOrigin, successSurvivorId, successDuplicateId, 'R2D2A Merge Success');
  await previewPair(page);
  const consequences = page.locator('.media-consequences');
  await expect(consequences).toContainText(
    'Изображение, которое сейчас видно у основной записи, останется видимым после объединения.',
  );
  await consequences.scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '03-owner-consequences-ru-light-390.png');

  await page.setViewportSize({ width: 320, height: 760 });
  await page.locator('textarea[name="reason"]').fill(mergeReason);
  await page.locator('input[name="confirmed"]').check();
  const reviewButton = page.locator('[aria-labelledby="preview-heading"] button.danger');
  await reviewButton.click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog.locator('#merge-confirm-action')).toBeFocused();
  await expectNoOverflow(page);
  await capture(page, '04-owner-confirm-ru-light-320.png');

  const executed = page.waitForResponse(
    (response) =>
      response.request().method() === 'POST' &&
      response.url().endsWith('/api/v1/catalogue-merge-reviews/execute') &&
      response.status() === 200,
  );
  await dialog.locator('#merge-confirm-action').click();
  await executed;
  const successNotice = page.getByText(/Дубликат объединён/u);
  await expect(successNotice).toBeVisible();
  await successNotice.scrollIntoViewIfNeeded();
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoOverflow(page);
  await capture(page, '06-owner-success-ru-light-390.png');

  const survivor = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/items/${successSurvivorId}`,
  );
  expect(survivor.status()).toBe(200);
  const survivorBody = (await survivor.json()) as {
    primary_image: { media_id: string; url: string } | null;
  };
  expect(survivorBody.primary_image?.media_id).toBe(survivorMediaId);
  const derivative = await context.request.get(survivorBody.primary_image?.url ?? '');
  expect(derivative.status()).toBe(200);
  expect(derivative.headers()['content-type']).toMatch(/^image\//u);

  const tombstone = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/items/${successDuplicateId}`,
  );
  expect(tombstone.status()).toBe(200);
  expect(((await tombstone.json()) as { merged_into_id: string }).merged_into_id).toBe(
    successSurvivorId,
  );
  const accessibility = await new AxeBuilder({ page }).analyze();
  expect(
    accessibility.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
});

test('an independent edit makes the reviewed preview stale without a partial merge', async ({
  browser,
  context,
  page,
}) => {
  test.setTimeout(120_000);
  await login(context, ownerEmail);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await openPair(page, englishOrigin, staleSurvivorId, staleDuplicateId, 'R2D2A Stale Preview');
  await previewPair(page);

  const independent = await browser.newContext();
  try {
    await login(independent, ownerEmail);
    const current = await independent.request.get(
      `${gatewayOrigin}/api/v1/catalogue/authoring/items/${staleDuplicateId}`,
    );
    expect(current.status()).toBe(200);
    const currentBody = (await current.json()) as { lock_version: number };
    const changed = await independent.request.patch(
      `${gatewayOrigin}/api/v1/catalogue/authoring/items/${staleDuplicateId}`,
      {
        headers: await unsafeHeaders(independent),
        data: {
          expected_lock_version: currentBody.lock_version,
          article_number: 'R2D2A-STALE-CHANGED',
        },
      },
    );
    expect(changed.status()).toBe(200);
  } finally {
    await independent.close();
  }

  await page.locator('textarea[name="reason"]').fill('This reviewed preview is now stale.');
  await page.locator('input[name="confirmed"]').check();
  await page.locator('[aria-labelledby="preview-heading"] button.danger').click();
  const staleResponse = page.waitForResponse(
    (response) =>
      response.request().method() === 'POST' &&
      response.url().endsWith('/api/v1/catalogue-merge-reviews/execute') &&
      response.status() === 409,
  );
  await page.locator('#merge-confirm-action').click();
  await staleResponse;
  await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
  const staleError = page.getByRole('alert');
  await expect(staleError).toContainText(
    'The Catalogue changed after this preview. Build and review a new preview before merging.',
  );
  await staleError.scrollIntoViewIfNeeded();
  await capture(page, '05-owner-stale-conflict-en-light-1440.png');

  const survivor = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue-merge-reviews/items/${staleSurvivorId}`,
  );
  const duplicate = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue-merge-reviews/items/${staleDuplicateId}`,
  );
  expect(survivor.status()).toBe(200);
  expect(duplicate.status()).toBe(200);
  expect(
    ((await duplicate.json()) as { item: { merged_into_id: string | null } }).item.merged_into_id,
  ).toBeNull();
});

async function openPair(
  page: Page,
  origin: string,
  survivorId: string,
  duplicateId: string,
  query: string,
): Promise<void> {
  await page.goto(`${origin}/catalogue/duplicates?catalogueItemId=${survivorId}`);
  await expect(page.locator('.selected-record').first()).toBeVisible();
  const duplicatePicker = page.locator('.record-pickers > section').nth(1);
  await duplicatePicker.locator('input').fill(query);
  await duplicatePicker.getByRole('button').click();
  await duplicatePicker.locator('select').selectOption(duplicateId);
  await expect(page.locator('.comparison').first()).toBeVisible();
}

async function previewPair(page: Page): Promise<void> {
  await page.getByRole('button', { name: /Preview merge|Предпросмотр объединения/u }).click();
  await expect(page.locator('[aria-labelledby="preview-heading"]')).toBeVisible();
}

async function preparePublishedImage(
  page: Page,
  context: BrowserContext,
  itemId: string,
  label: string,
  startColour: string,
  endColour: string,
): Promise<string> {
  await page.goto(`${englishOrigin}/catalogue/manage/items/${itemId}`);
  if ((await page.locator('input[type="file"]').count()) === 0) {
    await page.getByRole('button', { name: /Replace image|Add image/u }).click();
  }
  const buffer = await syntheticPng(page, label, startColour, endColour);
  await page.locator('input[type="file"]').setInputFiles({
    name: `${label.toLowerCase().replaceAll(' ', '-')}.png`,
    mimeType: 'image/png',
    buffer,
  });
  await page.locator('#workspace-content-kind').selectOption('prototype_illustration');
  await page.locator('#workspace-rights-basis').selectOption('generated');
  await page
    .getByLabel('Source of image')
    .fill('Owner-prepared synthetic R2D.2A browser evidence; no external source claim.');
  await page.getByRole('checkbox', { name: /I confirm the right to use this image/u }).check();
  await page.getByRole('button', { name: 'Save as candidate' }).click();
  await expect(page.getByRole('button', { name: 'Approve technical result' })).toBeVisible({
    timeout: 60_000,
  });

  const detailResponse = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}`,
  );
  expect(detailResponse.status()).toBe(200);
  const detail = (await detailResponse.json()) as {
    candidate_media_id: string;
    item_lock_version: number;
  };
  const mediaResponse = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/media/${detail.candidate_media_id}`,
  );
  expect(mediaResponse.status()).toBe(200);
  const media = (await mediaResponse.json()) as { review_fingerprint: string };
  const approved = await context.request.post(
    `${gatewayOrigin}/api/v1/catalogue/review/media/${detail.candidate_media_id}/approve`,
    {
      headers: await unsafeHeaders(context),
      data: { review_fingerprint: media.review_fingerprint, reason: 'Synthetic Owner review' },
    },
  );
  expect(approved.status()).toBe(200);
  const selected = await context.request.post(
    `${gatewayOrigin}/api/v1/catalogue/review/media/${detail.candidate_media_id}/select`,
    { headers: await unsafeHeaders(context), data: {} },
  );
  expect(selected.status()).toBe(200);
  const selectedDetail = (await (
    await context.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}`,
    )
  ).json()) as { item_lock_version: number; selection: { selection_fingerprint: string } };
  const decision = await context.request.put(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}/decision`,
    {
      headers: await unsafeHeaders(context),
      data: {
        expected_selection_fingerprint: selectedDetail.selection.selection_fingerprint,
        expected_item_lock_version: selectedDetail.item_lock_version,
        decision: 'suitable',
        comment: 'Synthetic Owner suitability review',
      },
    },
  );
  expect(decision.status()).toBe(200);
  const readiness = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}/publication`,
  );
  expect(readiness.status()).toBe(200);
  const readinessBody = (await readiness.json()) as {
    ready: boolean;
    readiness_fingerprint: string;
  };
  expect(readinessBody.ready).toBe(true);
  const published = await context.request.post(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}/publication/publish`,
    {
      headers: await unsafeHeaders(context),
      data: { expected_readiness_fingerprint: readinessBody.readiness_fingerprint },
    },
  );
  expect(published.status()).toBe(200);
  return detail.candidate_media_id;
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
      context.fillText('isolated R2D.2A evidence', canvas.width / 2, canvas.height / 2 + 62);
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
