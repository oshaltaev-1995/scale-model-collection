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
const manufacturerName = 'R2B2C Browser Fixture Maker';
const seriesName = 'R2B2C Browser Fixture Series';
const evidenceDirectory = process.env['SMC_R2B2C_EVIDENCE_DIR'];
const simulatedEvidenceDirectory = process.env['SMC_R2B2C_SIMULATED_EVIDENCE_DIR'];

let quickItemId = '';
let quickMediaId = '';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R2B2C_REAL_OWNER'] !== '1',
  'requires the guarded R2B.2C isolated real-API fixture',
);

test('standard candidate stays deferred and one Quick Publish action survives reload', async ({
  context,
  page,
}) => {
  test.setTimeout(300_000);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await login(context, ownerEmail);
  const privilegedBrowserMutations: string[] = [];
  const factoryRequests: string[] = [];
  page.on('request', (request) => {
    const url = request.url();
    if (
      /\/catalogue\/review\/media\/[^/]+\/(?:approve|select)$/u.test(url) ||
      /\/catalogue\/review\/illustrations\/items\/[^/]+\/(?:decision|publication\/publish)$/u.test(
        url,
      )
    ) {
      privilegedBrowserMutations.push(url);
    }
    if (/illustration-(?:jobs|factory)|\/factory(?:\/|$)/u.test(url)) factoryRequests.push(url);
  });

  // The ordinary path remains deliberately deferred and creates no suitability/publication.
  const deferredItemId = await createDraft(page, 'R2B2C Deferred Synthetic Model', 'DEFERRED-1');
  await chooseImage(
    page,
    await syntheticPng(page, 'DEFERRED CANDIDATE', '#183447', '#c18b50'),
    'r2b2c-deferred.png',
  );
  await page.getByRole('button', { name: 'Save as candidate' }).click();
  await expect(page.getByRole('button', { name: 'Approve technical result' })).toBeVisible({
    timeout: 60_000,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoOverflow(page);
  await captureTop(page, '01-candidate-saved-en-light-390-first-viewport.png');
  await page.setViewportSize({ width: 1440, height: 1000 });
  const deferredPublic = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/items/${deferredItemId}`,
  );
  expect(deferredPublic.status()).toBe(404);
  expect(privilegedBrowserMutations).toEqual([]);

  // A separate exact draft exercises the one-action Quick Publish contract.
  await page.goto(`${englishOrigin}/catalogue/manage`);
  quickItemId = await createDraft(page, 'R2B2C Quick Synthetic Model', 'QUICK-1');
  await chooseImage(
    page,
    await syntheticPng(page, 'OWNER CHECKED A', '#17433a', '#d8ae5f'),
    'r2b2c-owner-checked-a.png',
    false,
  );
  await expect(page.getByRole('button', { name: 'Save and publish' })).toBeDisabled();
  await page.getByRole('button', { name: 'Save and publish' }).scrollIntoViewIfNeeded();
  await capture(page, '02-rights-required-en-light-1440-cta.png');
  await page.getByRole('checkbox', { name: /I confirm the right to use this image/u }).check();
  await page.getByRole('checkbox', { name: /Also publish this model’s card/u }).check();
  await captureTop(page, '03-quick-publish-ready-en-light-1440-first-viewport.png');
  await captureFull(page, '04-quick-publish-ready-en-light-1440-full.png');
  await page.getByRole('button', { name: 'Save and publish' }).scrollIntoViewIfNeeded();
  await capture(page, '05-quick-publish-ready-en-light-1440-cta.png');
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoOverflow(page);
  await captureTop(page, '06-quick-publish-ready-en-light-390-first-viewport.png');
  await page.getByRole('button', { name: 'Save and publish' }).scrollIntoViewIfNeeded();
  await capture(page, '07-quick-publish-ready-en-light-390-cta.png');
  await page.getByLabel('About image source').scrollIntoViewIfNeeded();
  await page.getByLabel('About image source').click();
  await expect(page.getByRole('note')).toBeVisible();
  await capture(page, '08-image-source-help-en-light-390.png');
  await page.keyboard.press('Escape');
  await expect(page.getByLabel('About image source')).toBeFocused();
  await page.setViewportSize({ width: 320, height: 760 });
  await expectNoOverflow(page);
  await page.getByRole('button', { name: 'Save and publish' }).scrollIntoViewIfNeeded();
  await capture(page, '09-quick-publish-ready-en-light-320-cta.png');
  await page.setViewportSize({ width: 1440, height: 1000 });

  let quickCreateCount = 0;
  page.on('request', (request) => {
    if (/\/quick-publish-intents$/u.test(request.url()) && request.method() === 'POST') {
      quickCreateCount += 1;
    }
  });
  const finalized = page.waitForResponse(
    (response) =>
      /\/api\/v1\/catalogue\/media\/[^/]+\/finalize$/u.test(response.url()) &&
      response.request().method() === 'POST' &&
      response.status() === 200,
  );
  const quickButton = page.getByRole('button', { name: 'Save and publish' });
  await quickButton.focus();
  await expect(quickButton).toBeFocused();
  await page.keyboard.press('Enter');
  await finalized;

  // The file reached the server. The tab is then reloaded before any follow-up UI action.
  await page.reload();
  await expect(
    page.getByRole('heading', {
      name: /Preparing image|Publishing image|Image published/u,
    }),
  ).toBeVisible({ timeout: 30_000 });
  await captureTop(page, '10-durable-status-after-reload-en-light-1440.png');
  await expect(page.getByRole('heading', { name: 'Image published', exact: true })).toBeVisible({
    timeout: 90_000,
  });
  await expect(page.getByText('Public image verified', { exact: true })).toHaveCount(0);
  expect(quickCreateCount).toBe(1);
  expect(privilegedBrowserMutations).toEqual([]);
  expect(factoryRequests).toEqual([]);

  const intentResponse = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/media/items/${quickItemId}/quick-publish-intent`,
  );
  expect(intentResponse.status()).toBe(200);
  const intent = (await intentResponse.json()) as {
    catalogue_media_id: string;
    status: string;
    public_derivative_id: string | null;
    steps: { step_name: string; status: string }[];
  };
  expect(intent.status).toBe('published');
  expect(intent.public_derivative_id).toBeTruthy();
  expect(intent.steps.map((step) => [step.step_name, step.status])).toEqual([
    ['processing', 'succeeded'],
    ['technical_approval', 'succeeded'],
    ['selection', 'succeeded'],
    ['suitability', 'succeeded'],
    ['record_publication', 'succeeded'],
    ['image_publication', 'succeeded'],
    ['public_verification', 'succeeded'],
  ]);
  quickMediaId = intent.catalogue_media_id;

  const firstPublic = await publicItem(context, quickItemId);
  expect(firstPublic.primary_image?.media_id).toBe(quickMediaId);
  expect(firstPublic.primary_image).not.toHaveProperty('storage_key');
  expect(firstPublic.primary_image).not.toHaveProperty('rights_evidence');
  const derivative = await context.request.get(firstPublic.primary_image?.url ?? '');
  expect(derivative.status()).toBe(200);
  expect(derivative.headers()['content-type']).toMatch(/^image\//u);

  await captureTop(page, '11-quick-published-en-light-1440-first-viewport.png');
  await captureFull(page, '12-quick-published-en-light-1440-full.png');
  await page.locator('app-theme-selector [data-theme-choice="dark"]:visible').first().click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.setViewportSize({ width: 768, height: 1024 });
  await expectNoOverflow(page);
  await expect
    .poll(() =>
      page.getByRole('button', { name: 'Replace image' }).evaluate((node) => {
        const style = getComputedStyle(node);
        return {
          background: style.backgroundColor,
          color: style.color,
          disabled: (node as HTMLButtonElement).disabled,
          opacity: style.opacity,
        };
      }),
    )
    .toEqual({
      background: 'rgb(24, 51, 44)',
      color: 'rgb(243, 239, 229)',
      disabled: false,
      opacity: '1',
    });
  await captureTop(page, '13-quick-published-en-dark-768-first-viewport.png');

  const accessibility = await new AxeBuilder({ page }).analyze();
  expect(
    accessibility.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
});

test('Quick replacement keeps A public until B may enter the pipeline and then cuts over', async ({
  context,
  page,
}) => {
  test.setTimeout(180_000);
  expect(quickItemId).not.toBe('');
  expect(quickMediaId).not.toBe('');
  await login(context, ownerEmail);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`${englishOrigin}/catalogue/manage/items/${quickItemId}`);
  await expect(page.getByRole('button', { name: 'Replace image' })).toBeVisible();
  await page.getByRole('button', { name: 'Replace image' }).click();
  await chooseImage(
    page,
    await syntheticPng(page, 'OWNER CHECKED B', '#542f43', '#d27f5e'),
    'r2b2c-owner-checked-b.png',
  );

  let releaseFinalize: (() => void) | undefined;
  const finalizePaused = new Promise<void>((resolve) => {
    releaseFinalize = resolve;
  });
  let finalizeIntercepted: (() => void) | undefined;
  const finalizeReached = new Promise<void>((resolve) => {
    finalizeIntercepted = resolve;
  });
  await page.route(
    '**/api/v1/catalogue/media/*/finalize',
    async (route) => {
      finalizeIntercepted?.();
      await finalizePaused;
      await route.continue();
    },
    { times: 1 },
  );
  await page.getByRole('button', { name: 'Save and publish' }).click();
  await finalizeReached;
  const duringTransfer = await publicItem(context, quickItemId);
  expect(duringTransfer.primary_image?.media_id).toBe(quickMediaId);
  await captureTop(page, '14-replacement-uploading-a-still-public-en-light-1440.png');
  releaseFinalize?.();

  await expect
    .poll(
      async () => {
        const response = await context.request.get(
          `${gatewayOrigin}/api/v1/catalogue/media/items/${quickItemId}/quick-publish-intent`,
        );
        if (response.status() !== 200) return '';
        return ((await response.json()) as { status: string }).status;
      },
      { timeout: 90_000 },
    )
    .toBe('published');
  const replacementIntentResponse = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/media/items/${quickItemId}/quick-publish-intent`,
  );
  const replacementIntent = (await replacementIntentResponse.json()) as {
    catalogue_media_id: string;
  };
  expect(replacementIntent.catalogue_media_id).not.toBe(quickMediaId);
  const replaced = await publicItem(context, quickItemId);
  expect(replaced.primary_image?.media_id).toBe(replacementIntent.catalogue_media_id);
  quickMediaId = replaced.primary_image?.media_id ?? '';
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Image published', exact: true })).toBeVisible();
  const review = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/illustrations/items/${quickItemId}`,
  );
  expect(review.status()).toBe(200);
  expect(((await review.json()) as { media_history: unknown[] }).media_history).toHaveLength(2);
  await captureTop(page, '15-replacement-published-en-light-1440.png');

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/catalogue/manage/items/${quickItemId}`);
  await expect(
    page.getByRole('heading', { name: 'Изображение опубликовано', exact: true }),
  ).toBeVisible();
  await expectNoOverflow(page);
  await captureTop(page, '16-replacement-published-ru-light-390-first-viewport.png');
  await page.setViewportSize({ width: 320, height: 760 });
  await expectNoOverflow(page);
  await captureTop(page, '17-replacement-published-ru-light-320-first-viewport.png');
});

test('Quick Publish recovery states remain readable and actionable (visual presentation only)', async ({
  context,
  page,
}) => {
  test.setTimeout(90_000);
  expect(quickItemId).not.toBe('');
  await login(context, ownerEmail);
  await page.setViewportSize({ width: 390, height: 844 });
  const intentUrl = `${gatewayOrigin}/api/v1/catalogue/media/items/${quickItemId}/quick-publish-intent`;
  const response = await context.request.get(intentUrl);
  expect(response.status()).toBe(200);
  const current = (await response.json()) as Record<string, unknown>;
  const states = [
    {
      file: '18-upload-interrupted-en-light-390.png',
      status: 'awaiting_upload',
      errorCode: null,
      heading: 'File transfer incomplete',
      body: 'The file was not fully uploaded',
      retryVerification: false,
    },
    {
      file: '19-stale-item-changed-en-light-390.png',
      status: 'stale',
      errorCode: 'CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED',
      heading: 'Review required',
      body: 'The model details changed',
      retryVerification: false,
    },
    {
      file: '20-blocked-not-ready-en-light-390.png',
      status: 'blocked',
      errorCode: 'CATALOGUE_ILLUSTRATION_ITEM_NOT_READY',
      heading: 'Review required',
      body: 'not ready for image publication',
      retryVerification: false,
    },
    {
      file: '21-failed-storage-en-light-390.png',
      status: 'failed',
      errorCode: 'MEDIA_STORAGE_UNAVAILABLE',
      heading: 'Review required',
      body: 'Image storage is temporarily unavailable',
      retryVerification: false,
    },
    {
      file: '22-verification-failed-en-light-390.png',
      status: 'verification_failed',
      errorCode: 'CATALOGUE_QUICK_PUBLISH_VERIFICATION_FAILED',
      heading: 'Review required',
      body: 'could not confirm that it loads',
      retryVerification: true,
    },
  ] as const;

  for (const state of states) {
    await page.route(intentUrl, async (route) => {
      await route.fulfill({
        json: {
          ...current,
          status: state.status,
          current_step: state.status,
          error_code: state.errorCode,
          can_retry_verification: state.retryVerification,
        },
      });
    });
    await page.goto(`${englishOrigin}/catalogue/manage/items/${quickItemId}`);
    await expect(page.getByRole('heading', { name: state.heading, exact: true })).toBeVisible();
    await expect(page.getByText(state.body, { exact: false })).toBeVisible();
    await expectNoOverflow(page);
    await captureVisualState(page, state.file);
    await page.unroute(intentUrl);
  }
});

test('Reviewer, ordinary user and guest cannot create or execute an Owner intent', async ({
  browser,
}) => {
  test.setTimeout(90_000);
  expect(quickItemId).not.toBe('');
  const payload = {
    upload: {
      filename: 'forbidden.png',
      media_type: 'image/png',
      view_type: 'front',
      content_kind: 'photograph',
      prototype_granularity: null,
      client_request_id: crypto.randomUUID(),
    },
    declaration: { rights_basis: 'own_work', rights_confirmed: true },
    expected_item_lock_version: 2,
    authorize_record_publication: false,
    idempotency_key: crypto.randomUUID(),
  };

  for (const [email, expectedStatus] of [
    [reviewerEmail, 403],
    [ordinaryEmail, 403],
  ] as const) {
    const context = await browser.newContext();
    try {
      await login(context, email);
      const forbidden = await context.request.post(
        `${gatewayOrigin}/api/v1/catalogue/media/items/${quickItemId}/quick-publish-intents`,
        { headers: await unsafeHeaders(context), data: payload },
      );
      expect(forbidden.status()).toBe(expectedStatus);
      const hiddenStatus = await context.request.get(
        `${gatewayOrigin}/api/v1/catalogue/media/items/${quickItemId}/quick-publish-intent`,
      );
      expect(hiddenStatus.status()).toBe(403);
      if (email === reviewerEmail) {
        const page = await context.newPage();
        await page.goto(`${englishOrigin}/catalogue/manage/items/${quickItemId}`);
        await expect(page.getByText('Review only', { exact: true })).toBeVisible();
        await expect(page.getByRole('button', { name: 'Save and publish' })).toHaveCount(0);
        await expect(page.getByRole('button', { name: 'Save as candidate' })).toHaveCount(0);
      }
    } finally {
      await context.close();
    }
  }

  const guest = await browser.newContext();
  try {
    const response = await guest.request.post(
      `${gatewayOrigin}/api/v1/catalogue/media/items/${quickItemId}/quick-publish-intents`,
      { data: payload },
    );
    expect(response.status()).toBe(401);
  } finally {
    await guest.close();
  }
});

async function createDraft(page: Page, name: string, article: string): Promise<string> {
  await page.goto(`${englishOrigin}/catalogue/manage`);
  await page.getByRole('link', { name: 'Create model' }).click();
  await page.locator('#workspace-name').fill(name);
  const manufacturer = page.getByRole('combobox', { name: 'Manufacturer / publisher' });
  await manufacturer.fill(manufacturerName);
  await page.getByRole('option', { name: manufacturerName, exact: true }).click();
  const series = page.getByRole('combobox', { name: 'Series' });
  await series.fill(seriesName);
  await page.getByRole('option', { name: seriesName, exact: true }).click();
  await page.getByLabel('Article').fill(article);
  await page.getByLabel('Prototype model').fill('Synthetic isolated acceptance model');
  await page
    .locator('#catalogue-workspace-record-form')
    .getByRole('button', { name: 'Save', exact: true })
    .click();
  await expect(page).toHaveURL(/\/en\/catalogue\/manage\/items\/[0-9a-f-]+/u);
  const itemId = page.url().match(/\/items\/([0-9a-f-]+)/u)?.[1] ?? '';
  expect(itemId).not.toBe('');
  await expect(
    page.getByRole('heading', { level: 2, name: 'Model image', exact: true }),
  ).toBeVisible();
  return itemId;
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

async function chooseImage(
  page: Page,
  buffer: Buffer,
  name: string,
  confirmRights = true,
): Promise<void> {
  await page.locator('input[type="file"]').setInputFiles({ name, mimeType: 'image/png', buffer });
  await page.locator('#workspace-content-kind').selectOption('prototype_illustration');
  await page.locator('#workspace-rights-basis').selectOption('generated');
  await page
    .getByLabel('Source of image')
    .fill('Owner-prepared synthetic browser image; no external source or AI claim.');
  if (confirmRights) {
    await page.getByRole('checkbox', { name: /I confirm the right to use this image/u }).check();
  }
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
      context.fillText('isolated R2B.2C media', canvas.width / 2, canvas.height / 2 + 62);
      return canvas.toDataURL('image/png');
    },
    { label, startColour, endColour },
  );
  return Buffer.from(dataUrl.split(',')[1] ?? '', 'base64');
}

async function publicItem(
  context: BrowserContext,
  itemId: string,
): Promise<{
  primary_image: { content_kind: string; media_id: string; url: string } | null;
}> {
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

async function captureTop(page: Page, name: string): Promise<void> {
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'auto' }));
  await capture(page, name);
}

async function captureFull(page: Page, name: string): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate(() => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    const skipLink = document.querySelector<HTMLElement>('.skip-link');
    if (skipLink) skipLink.style.visibility = 'hidden';
  });
  try {
    await page.screenshot({ path: join(evidenceDirectory, name), fullPage: true });
  } finally {
    await page.evaluate(() => {
      document.querySelector<HTMLElement>('.skip-link')?.style.removeProperty('visibility');
    });
  }
}

async function captureVisualState(page: Page, name: string): Promise<void> {
  if (!simulatedEvidenceDirectory) return;
  await mkdir(simulatedEvidenceDirectory, { recursive: true });
  await page.evaluate(() => {
    window.scrollTo({ top: 0, behavior: 'auto' });
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    const skipLink = document.querySelector<HTMLElement>('.skip-link');
    if (skipLink) skipLink.style.visibility = 'hidden';
  });
  try {
    await page.screenshot({ path: join(simulatedEvidenceDirectory, name), fullPage: false });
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
    chain: (() => {
      const rows: Record<string, string | number>[] = [];
      let element: HTMLElement | null = document.querySelector('.image-comparison');
      while (element) {
        const rectangle = element.getBoundingClientRect();
        const style = getComputedStyle(element);
        rows.push({
          className: element.className.toString().slice(0, 120),
          display: style.display,
          grid: style.gridTemplateColumns,
          minWidth: style.minWidth,
          overflow: style.overflowX,
          tagName: element.tagName,
          width: Math.round(rectangle.width),
        });
        element = element.parentElement;
      }
      return rows;
    })(),
    offenders: [...document.querySelectorAll<HTMLElement>('body *')]
      .map((element) => {
        const rectangle = element.getBoundingClientRect();
        return {
          className: element.className.toString().slice(0, 120),
          right: Math.round(rectangle.right),
          tagName: element.tagName,
          width: Math.round(rectangle.width),
        };
      })
      .filter((element) => element.right > document.documentElement.clientWidth + 1)
      .sort((left, right) => right.right - left.right)
      .slice(0, 40),
  }));
  expect(
    widths.scroll,
    JSON.stringify({ chain: widths.chain, offenders: widths.offenders }),
  ).toBeLessThanOrEqual(widths.client + 1);
}
