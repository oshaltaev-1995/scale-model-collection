import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r2b2b-owner@example.com';
const reviewerEmail = 'r2b2b-reviewer@example.com';
const password = 'bounded R2B2B browser passphrase';
const manufacturerName = 'R2B2B Browser Fixture Maker';
const seriesName = 'R2B2B Browser Fixture Series';
const itemName = 'R2B2B Guided Synthetic Model';
const evidenceDirectory = process.env['SMC_R2B2B_EVIDENCE_DIR'];

let publishedItemId = '';
let publishedMediaId = '';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R2B2B_REAL_OWNER'] !== '1',
  'requires the guarded R2B.2B isolated real-API fixture',
);

test('Owner creates, resumes, publishes and safely replaces one model image', async ({
  context,
  page,
}) => {
  test.setTimeout(300_000);
  await page.setViewportSize({ width: 1440, height: 1000 });
  const factoryRequests: string[] = [];
  const uploadIntentRequests: string[] = [];
  try {
    await login(context, ownerEmail);
    const me = await context.request.get(`${gatewayOrigin}/api/v1/auth/me`);
    expect(me.status()).toBe(200);
    expect(await me.json()).toMatchObject({ is_owner_admin: true });

    page.on('request', (request) => {
      if (/illustration-(?:jobs|factory)|\/factory(?:\/|$)/u.test(request.url())) {
        factoryRequests.push(request.url());
      }
      if (/\/api\/v1\/catalogue\/media\/items\/[^/]+\/upload-intent$/u.test(request.url())) {
        uploadIntentRequests.push(request.url());
      }
    });

    await page.goto(`${englishOrigin}/catalogue/manage`);
    await page.getByRole('link', { name: 'Create model' }).click();
    await expect(page).toHaveURL(/\/en\/catalogue\/manage\/items\/new/u);
    await expect(
      page.getByRole('heading', { level: 1, name: 'New Catalogue model' }),
    ).toBeVisible();
    await capture(page, '01-create-model-light-1440.png');
    await page.setViewportSize({ width: 320, height: 760 });
    await expectNoOverflow(page);
    await captureViewport(page, '01a-create-model-light-320-viewport.png');
    await page.setViewportSize({ width: 1440, height: 1000 });

    await page.locator('#workspace-name').fill(itemName);
    const manufacturer = page.getByRole('combobox', { name: 'Manufacturer / publisher' });
    await manufacturer.fill(manufacturerName);
    await manufacturer.press('Enter');
    await expect(
      page.locator('#catalogue-workspace-record-form').getByText(manufacturerName, { exact: true }),
    ).toBeVisible();
    const series = page.getByRole('combobox', { name: 'Series' });
    await series.fill(seriesName);
    await series.press('Enter');
    await page.getByLabel('Article').fill('R2B2B-GUIDED-1');
    await page.getByLabel('Prototype model').fill('Synthetic acceptance model');
    await page
      .locator('#catalogue-workspace-record-form')
      .getByRole('button', { name: 'Save', exact: true })
      .click();

    await expect(page).toHaveURL(/\/en\/catalogue\/manage\/items\/[0-9a-f-]+/u);
    const workspaceUrl = page.url();
    publishedItemId = workspaceUrl.match(/\/items\/([0-9a-f-]+)/u)?.[1] ?? '';
    expect(publishedItemId).not.toBe('');
    await expect(
      page.getByText('Draft saved. You can add its image without leaving this workspace.'),
    ).toBeVisible();
    await expect(
      page.getByRole('heading', { level: 2, name: 'Add or replace the image' }),
    ).toBeVisible();
    await page.setViewportSize({ width: 390, height: 844 });
    await expectNoOverflow(page);
    await captureViewport(page, '01b-empty-model-light-390-viewport.png');
    await page.setViewportSize({ width: 1440, height: 1000 });

    await chooseCandidateFile(
      page,
      await syntheticPng(page, 'R2B2B SYNTHETIC', '#17433a', '#d8ae5f'),
      'r2b2b-synthetic.png',
    );
    await capture(page, '02-manual-upload-light-1440.png');
    await page.setViewportSize({ width: 390, height: 844 });
    await page
      .getByRole('heading', { level: 2, name: 'Add or replace the image' })
      .scrollIntoViewIfNeeded();
    await expectNoOverflow(page);
    await captureViewport(page, '02a-manual-upload-light-390-viewport.png', false);
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.route(
      '**/api/v1/catalogue/media/*/finalize',
      async (route) => {
        await new Promise((resolve) => setTimeout(resolve, 2500));
        await route.continue();
      },
      { times: 1 },
    );
    await page.getByRole('button', { name: 'Upload candidate' }).click();
    await expect(page).toHaveURL(workspaceUrl);
    await expect(
      page.getByRole('button', { name: 'Uploading and validating image…' }),
    ).toBeVisible();
    await expect(
      page.getByRole('heading', { level: 2, name: 'Image processing is still running' }),
    ).toBeVisible();
    await capture(page, '03-processing-light-1440.png');
    await expect(page.getByRole('button', { name: 'Approve technical result' })).toBeVisible({
      timeout: 60_000,
    });
    expect(uploadIntentRequests).toHaveLength(1);
    await expect(page.locator('.public-stage')).toHaveCount(0);
    await expect(page.locator('.candidate-stage img')).toBeVisible();
    await capture(page, '04-pending-review-light-1440.png');
    await page.setViewportSize({ width: 390, height: 844 });
    await expectNoOverflow(page);
    await captureViewport(page, '04a-pending-review-light-390-viewport.png');
    const candidateImageButton = page.getByRole('button', {
      name: 'Enlarge the prepared candidate',
    });
    await candidateImageButton.click();
    await expect(page.getByRole('dialog', { name: 'Photo viewer' })).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(candidateImageButton).toBeFocused();
    await page.setViewportSize({ width: 1440, height: 1000 });

    // An explicit candidate choice is stored in the URL and survives a direct refresh without
    // another upload.
    const existingCandidate = page.locator('.candidate-card:not([disabled])').first();
    await existingCandidate.click();
    const rememberedCandidate = new URL(page.url()).searchParams.get('candidate');
    expect(rememberedCandidate).toBeTruthy();
    await page.reload();
    await expect(page).toHaveURL(new RegExp(`candidate=${rememberedCandidate}`, 'u'));
    await expect(
      page.getByRole('heading', { level: 2, name: 'Choose without re-uploading' }),
    ).toBeVisible();
    await expect(page.getByRole('button', { name: 'Approve technical result' })).toBeVisible();
    await expect(existingCandidate).toHaveAttribute('aria-pressed', 'true');
    expect(uploadIntentRequests).toHaveLength(1);

    await page.getByRole('button', { name: 'Approve technical result' }).click();
    await expect(page.getByRole('button', { name: 'Select this candidate' })).toBeVisible();
    await capture(page, '05-approved-existing-candidate-light-1440.png');
    await page.setViewportSize({ width: 320, height: 760 });
    await expectNoOverflow(page);
    await captureViewport(page, '05a-candidate-selection-light-320-viewport.png');
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.getByRole('button', { name: 'Select this candidate' }).click();
    await expect(page.getByRole('button', { name: 'Confirm suitability' }).first()).toBeVisible();
    await page.setViewportSize({ width: 390, height: 844 });
    await expectNoOverflow(page);
    await captureViewport(page, '05b-suitability-light-390-viewport.png');
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.getByRole('button', { name: 'Confirm suitability' }).first().click();
    await expect(page.getByRole('button', { name: 'Publish Catalogue record' })).toBeVisible();
    await capture(page, '06-suitable-record-draft-light-1440.png');

    await page.getByRole('button', { name: 'Publish Catalogue record' }).click();
    await page.getByRole('button', { name: 'Publish record', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Publish public image' })).toBeVisible();
    await capture(page, '07-ready-to-publish-light-1440.png');
    await page.setViewportSize({ width: 390, height: 844 });
    await expectNoOverflow(page);
    await captureViewport(page, '07a-ready-to-publish-light-390-viewport.png');
    await page.setViewportSize({ width: 1440, height: 1000 });

    // Change the exact suitability decision outside this loaded preview. The first UI publish must
    // fail stale, reload, and never silently retry with the new fingerprint.
    const reviewBeforeStale = await itemReview(context, publishedItemId);
    const staleMutation = await context.request.put(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${publishedItemId}/decision`,
      {
        headers: await unsafeHeaders(context),
        data: {
          expected_selection_fingerprint: reviewBeforeStale.selection.selection_fingerprint,
          expected_item_lock_version: reviewBeforeStale.item_lock_version,
          decision: 'suitable',
          comment: 'Synthetic concurrent Owner decision for stale recovery',
        },
      },
    );
    expect(staleMutation.status()).toBe(200);
    let itemPublishRequests = 0;
    page.on('request', (request) => {
      if (request.url().endsWith(`/items/${publishedItemId}/publication/publish`)) {
        itemPublishRequests += 1;
      }
    });
    await page.getByRole('button', { name: 'Publish public image' }).click();
    await page.getByRole('button', { name: 'Publish image', exact: true }).click();
    await expect(page.getByText(/changed after you reviewed it/u)).toBeVisible();
    expect(itemPublishRequests).toBe(1);
    await capture(page, '08-stale-conflict-light-1440.png');

    await page.getByRole('button', { name: 'Publish public image' }).click();
    await page.getByRole('button', { name: 'Publish image', exact: true }).click();
    await expect(page.getByText('Public image verified', { exact: true })).toBeVisible({
      timeout: 30_000,
    });
    expect(itemPublishRequests).toBe(2);
    await expect(page.getByRole('heading', { level: 2, name: 'Image published' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Add replacement' })).toHaveCount(1);
    await capture(page, '09-published-light-1440.png');

    const firstPublicItem = await publicItem(context, publishedItemId);
    expect(firstPublicItem.primary_image).toMatchObject({ content_kind: 'photograph' });
    const firstPublicMediaId = firstPublicItem.primary_image?.media_id ?? '';
    expect(firstPublicMediaId).not.toBe('');

    const accessibility = await new AxeBuilder({ page }).analyze();
    expect(
      accessibility.violations.filter((violation) =>
        ['serious', 'critical'].includes(violation.impact ?? ''),
      ),
    ).toEqual([]);

    // Stage image B while image A remains the public projection.
    await page.getByRole('button', { name: 'Add replacement' }).click();
    await chooseCandidateFile(
      page,
      await syntheticPng(page, 'R2B2B REPLACEMENT', '#542f43', '#d27f5e'),
      'r2b2b-replacement.png',
    );
    await page.getByRole('button', { name: 'Upload candidate' }).click();
    await expect(page.getByRole('button', { name: 'Approve technical result' })).toBeVisible({
      timeout: 60_000,
    });
    expect(uploadIntentRequests).toHaveLength(2);
    await expect(page.getByText('Images: 2', { exact: true })).toBeVisible();
    const candidates = page.locator('.candidate-card:not([disabled])');
    await expect(candidates).toHaveCount(2);
    await page.getByRole('button', { name: 'Approve technical result' }).click();
    await page.getByRole('button', { name: 'Select this candidate' }).click();
    await expect(page.getByText('Replacement staged.', { exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'Confirm suitability' }).first().click();
    await expect(page.getByRole('button', { name: 'Replace published image' })).toBeVisible();

    const stagedPublicItem = await publicItem(context, publishedItemId);
    expect(stagedPublicItem.primary_image?.media_id).toBe(firstPublicMediaId);
    const stagedPublication = await context.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${publishedItemId}/publication`,
    );
    expect(stagedPublication.status()).toBe(200);
    expect(await stagedPublication.json()).toMatchObject({
      publication_state: 'replacement_staged',
      ready: true,
    });
    await capture(page, '10-replacement-staged-light-1440.png');
    await page.setViewportSize({ width: 390, height: 844 });
    await expectNoOverflow(page);
    await captureViewport(page, '10a-replacement-staged-light-390-viewport.png');
    await page.setViewportSize({ width: 1440, height: 1000 });

    await page.getByRole('button', { name: 'Replace published image' }).click();
    const replacementPublication = page.waitForResponse(
      (response) =>
        response.url().endsWith(`/items/${publishedItemId}/publication/publish`) &&
        response.request().method() === 'POST' &&
        response.status() === 200,
    );
    await page.getByRole('button', { name: 'Replace image now', exact: true }).click();
    await replacementPublication;
    await expect(
      page.getByText('The image is published and loaded from the public Catalogue projection.'),
    ).toBeVisible({ timeout: 30_000 });
    const replacedPublicItem = await publicItem(context, publishedItemId);
    expect(replacedPublicItem.primary_image?.media_id).not.toBe(firstPublicMediaId);
    const reviewAfterReplacement = await itemReview(context, publishedItemId);
    expect(reviewAfterReplacement.media_history).toHaveLength(2);
    publishedMediaId = reviewAfterReplacement.selection.media_id;
    expect(reviewAfterReplacement.media_history.map((entry) => entry.id)).toContain(
      reviewBeforeStale.selection.media_id,
    );
    expect(factoryRequests).toEqual([]);
    await capture(page, '11-replacement-published-light-1440.png');

    await page.evaluate(() => {
      document.documentElement.dataset['theme'] = 'dark';
    });
    await capture(page, '12-replacement-published-dark-1440.png');

    await page.setViewportSize({ width: 768, height: 1024 });
    await expectNoOverflow(page);
    await capture(page, '13-replacement-published-dark-768.png');

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${russianOrigin}/catalogue/manage/items/${publishedItemId}`);
    await expect(page.getByText('Публичное изображение проверено')).toBeVisible();
    await expectNoOverflow(page);
    await captureViewport(page, '14-replacement-published-ru-390-viewport.png');

    await page.setViewportSize({ width: 320, height: 760 });
    await expectNoOverflow(page);
  } finally {
    // The Playwright fixture owns context cleanup.
  }
});

test('Reviewer sees the same evidence read-only and direct mutations remain forbidden', async ({
  context,
  page,
}) => {
  test.setTimeout(60_000);
  expect(publishedItemId).not.toBe('');
  expect(publishedMediaId).not.toBe('');
  await page.setViewportSize({ width: 1440, height: 1000 });
  try {
    await login(context, reviewerEmail);
    const me = await context.request.get(`${gatewayOrigin}/api/v1/auth/me`);
    expect(me.status()).toBe(200);
    expect(await me.json()).toMatchObject({
      is_catalogue_reviewer: true,
      is_owner_admin: false,
    });

    await page.goto(`${englishOrigin}/catalogue/manage/items/${publishedItemId}`);
    await expect(page.getByText('Review only', { exact: true })).toBeVisible();
    await expect(page.getByText('Review only', { exact: true })).toHaveCount(1);
    await expect(page.getByRole('heading', { level: 2, name: 'Model images' })).toBeVisible();
    for (const name of [
      'Add replacement',
      'Approve technical result',
      'Select this candidate',
      'Confirm suitability',
      'Publish public image',
      'Revoke public image',
    ]) {
      await expect(page.getByRole('button', { name })).toHaveCount(0);
    }
    await expect
      .poll(() =>
        page
          .locator('.candidate-thumb img')
          .evaluateAll(
            (images) => images.length === 2 && images.every((image) => image.naturalWidth > 0),
          ),
      )
      .toBe(true);
    await capture(page, '16-reviewer-read-only-light-1440.png');
    await page.setViewportSize({ width: 390, height: 844 });
    await expectNoOverflow(page);
    await captureViewport(page, '16a-reviewer-read-only-light-390-viewport.png');

    const forbiddenPublication = await context.request.post(
      `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${publishedItemId}/publication/publish`,
      {
        headers: await unsafeHeaders(context),
        data: { expected_readiness_fingerprint: 'a'.repeat(64) },
      },
    );
    expect(forbiddenPublication.status()).toBe(403);

    const media = await context.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/media/${publishedMediaId}`,
    );
    expect(media.status()).toBe(200);
    const mediaPayload = (await media.json()) as { review_fingerprint: string };
    const forbiddenApproval = await context.request.post(
      `${gatewayOrigin}/api/v1/catalogue/review/media/${publishedMediaId}/approve`,
      {
        headers: await unsafeHeaders(context),
        data: { review_fingerprint: mediaPayload.review_fingerprint, reason: 'forbidden' },
      },
    );
    expect(forbiddenApproval.status()).toBe(403);

    const accessibility = await new AxeBuilder({ page }).analyze();
    expect(
      accessibility.violations.filter((violation) =>
        ['serious', 'critical'].includes(violation.impact ?? ''),
      ),
    ).toEqual([]);
  } finally {
    // The Playwright fixture owns context cleanup.
  }
});

test('factory-linked canonical selection resumes without a manual re-upload', async ({ page }) => {
  test.setTimeout(60_000);
  expect(publishedItemId).not.toBe('');
  expect(publishedMediaId).not.toBe('');
  await page.setViewportSize({ width: 1440, height: 1000 });
  await login(page.context(), ownerEmail);

  // A factory result that already converged into canonical CatalogueMedia must resume at the
  // selected media, not ask the Owner to upload the same bytes again. This focused UI contract
  // projection reuses the real published item and starts no factory job.
  const factoryDetailPattern = new RegExp(
    `/api/v1/catalogue/review/illustrations/items/${publishedItemId}(?:\\?.*)?$`,
    'u',
  );
  await page.route(factoryDetailPattern, async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as {
      selection: { attempt_id: string | null; detail_url: string | null };
      media_history: Array<Record<string, unknown>>;
    };
    body.selection.attempt_id = '72b2b000-0000-4000-8000-000000000099';
    body.media_history.push({
      source: 'illustration_attempt',
      id: body.selection.attempt_id,
      attempt_number: 1,
      illustration_job_id: '72b2b000-0000-4000-8000-000000000098',
      qa_recommendation: 'approve',
      url: body.selection.detail_url,
    });
    await route.fulfill({ response, json: body });
  });
  await page.goto(
    `${englishOrigin}/catalogue/manage/items/${publishedItemId}?candidate=${publishedMediaId}`,
  );
  await expect(page.locator('.candidate-card')).toHaveCount(2);
  const technical = page.locator('.technical-panel');
  const factoryLineage = technical.getByText(/Selected from the factory lineage/u);
  await expect(factoryLineage).toBeHidden();
  await expect(page.getByRole('button', { name: 'Add image', exact: true })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Replace image', exact: true })).toHaveCount(1);
  await technical.locator('summary').click();
  await expect(factoryLineage).toBeVisible();
  await expect(technical.getByText('Factory history', { exact: true })).toBeVisible();
  await factoryLineage.scrollIntoViewIfNeeded();
  await capture(page, '17-factory-lineage-light-1440.png');
});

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

async function chooseCandidateFile(page: Page, buffer: Buffer, name: string): Promise<void> {
  await page.locator('input[type="file"]').setInputFiles({ name, mimeType: 'image/png', buffer });
  await page
    .getByRole('checkbox', {
      name: /I confirm that OMA VERSTAS may use this image/u,
    })
    .check();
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
      context.font = 'bold 54px sans-serif';
      context.textAlign = 'center';
      context.fillText(imageLabel, canvas.width / 2, canvas.height / 2);
      context.font = '32px sans-serif';
      context.fillText('isolated test media', canvas.width / 2, canvas.height / 2 + 62);
      return canvas.toDataURL('image/png');
    },
    { label, startColour, endColour },
  );
  return Buffer.from(dataUrl.split(',')[1] ?? '', 'base64');
}

async function itemReview(
  context: BrowserContext,
  itemId: string,
): Promise<{
  item_lock_version: number;
  selection: { media_id: string; selection_fingerprint: string };
  media_history: Array<{ id: string }>;
}> {
  const response = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${itemId}`,
  );
  expect(response.status()).toBe(200);
  return response.json();
}

async function publicItem(
  context: BrowserContext,
  itemId: string,
): Promise<{ primary_image: { content_kind: string; media_id: string; url: string } | null }> {
  const response = await context.request.get(`${gatewayOrigin}/api/v1/catalogue/items/${itemId}`);
  expect(response.status()).toBe(200);
  return response.json();
}

async function capture(page: Page, name: string): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate(() => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    const skipLink = document.querySelector<HTMLElement>('.skip-link');
    if (skipLink) skipLink.style.visibility = 'hidden';
  });
  try {
    await page.screenshot({ path: join(evidenceDirectory, name), fullPage: false });
  } finally {
    await page.evaluate(() => {
      document.querySelector<HTMLElement>('.skip-link')?.style.removeProperty('visibility');
    });
  }
}

async function captureViewport(page: Page, name: string, scrollToTop = true): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate((resetScroll) => {
    if (resetScroll) window.scrollTo(0, 0);
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    const skipLink = document.querySelector<HTMLElement>('.skip-link');
    if (skipLink) skipLink.style.visibility = 'hidden';
  }, scrollToTop);
  try {
    await page.screenshot({ path: join(evidenceDirectory, name), fullPage: false });
  } finally {
    await page.evaluate(() => {
      document.querySelector<HTMLElement>('.skip-link')?.style.removeProperty('visibility');
    });
  }
}

async function expectNoOverflow(page: Page): Promise<void> {
  const widths = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(widths.scroll).toBeLessThanOrEqual(widths.client + 1);
}
