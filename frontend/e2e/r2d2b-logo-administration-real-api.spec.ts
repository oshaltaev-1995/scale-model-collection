import AxeBuilder from '@axe-core/playwright';
import { Browser, BrowserContext, expect, Locator, Page, Route, test } from '@playwright/test';
import { createHash, randomUUID } from 'node:crypto';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r2b2c-owner@example.com';
const reviewerEmail = 'r2b2c-reviewer@example.com';
const ordinaryEmail = 'r2b2c-ordinary@example.com';
const password = 'bounded R2B2C browser passphrase';
const manufacturerId = '72b2c000-0000-4000-8000-000000000003';
const manufacturerNameEn = 'Nordic Heritage Model Works — Archive Edition';
const manufacturerNameRu = 'Мануфактура исторических моделей «Северное наследие»';
const privateLegalSentinel = 'R2D2B1-PRIVATE-LEGAL-SENTINEL exact Owner evidence.';
const evidenceDirectory = process.env['SMC_R2D2B_EVIDENCE_DIR'];

let finalLogoId = '';
let lostResponseOperationId = '';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R2D2B_REAL_LOGOS'] !== '1',
  'requires the guarded R2D.2B.1 isolated real-API fixture',
);

test('compact Owner target view is searchable and administration remains Owner-only', async ({
  browser,
}) => {
  test.setTimeout(120_000);
  const owner = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  try {
    await login(owner, ownerEmail);
    const response = await owner.request.get(
      `${gatewayOrigin}/api/v1/catalogue/logos/targets?q=Heritage&target_kind=manufacturer&limit=1`,
      { headers: { 'X-OMA-Locale': 'en' } },
    );
    expect(response.status()).toBe(200);
    const body = (await response.json()) as {
      items: { key: string; kind: string; label: string; parent_label: string | null }[];
      limit: number;
    };
    expect(body.limit).toBe(1);
    expect(body.items).toEqual([
      {
        key: manufacturerId,
        kind: 'manufacturer',
        label: manufacturerNameEn,
        parent_label: null,
        editorial_state: 'published',
      },
    ]);

    const page = await owner.newPage();
    await page.goto(`${englishOrigin}/catalogue/logos?returnTo=%2Fcatalogue%2Fmanage`);
    const picker = page.locator('app-searchable-picker input[role="combobox"]');
    await picker.fill('Heritage');
    await page.getByRole('option').filter({ hasText: manufacturerNameEn }).click();
    await expect(page).toHaveURL(new RegExp(`target=${manufacturerId}`, 'u'));
    await expect(page.getByRole('heading', { name: manufacturerNameEn })).toBeVisible();
    await expect(page.getByText('No logo', { exact: true }).first()).toBeVisible();
    await expect(page.getByRole('button', { name: 'Add logo' })).toBeVisible();
    await expectUsefulActionInViewport(page, page.getByRole('button', { name: 'Add logo' }));
    await expectNoOverflow(page);
    await capture(page, '01-compact-empty-en-light-1440.png');
  } finally {
    await owner.close();
  }

  for (const email of [reviewerEmail, ordinaryEmail]) {
    const context = await browser.newContext();
    try {
      await login(context, email);
      const response = await context.request.get(
        `${gatewayOrigin}/api/v1/catalogue/logos/targets?q=Heritage`,
      );
      expect(response.status()).toBe(403);
    } finally {
      await context.close();
    }
  }

  const guest = await browser.newContext();
  try {
    expect(
      (
        await guest.request.get(`${gatewayOrigin}/api/v1/catalogue/logos/targets?q=Heritage`)
      ).status(),
    ).toBe(401);
  } finally {
    await guest.close();
  }
});

test('real stale conflict, reviewed retry and lost-response recovery preserve exact intent', async ({
  browser,
  context,
  page,
}) => {
  test.setTimeout(420_000);
  await login(context, ownerEmail);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(
    `${englishOrigin}/catalogue/logos?kind=manufacturer&target=${manufacturerId}&returnTo=%2Fcatalogue%2Fmanage`,
  );
  await expect(page.getByRole('heading', { name: manufacturerNameEn })).toBeVisible();

  const firstBytes = await syntheticLogo(page, 'NORDIC', '#3d3328', '#d99c62');
  await openEditorWithGeneratedLogo(page, firstBytes, 'nordic-first.png', 'Add logo');
  await expect(page.getByRole('button', { name: 'Save and activate' })).toBeEnabled();
  await expectNoOverflow(page);
  await capture(page, '02-complete-editor-en-light-1440.png', true);
  await saveAndActivate(page, 'Logo saved and activated.');

  let detail = await ownerTarget(context);
  const firstLogoId = detail.active?.id ?? '';
  expect(firstLogoId).not.toBe('');
  const firstPublic = await publicManufacturer(browser);
  expect(firstPublic.manufacturer.logo_url).toBeTruthy();
  expect(firstPublic.serialized).not.toContain(privateLegalSentinel);
  expect(firstPublic.manufacturer).not.toHaveProperty('legal_note');
  expect(firstPublic.manufacturer).not.toHaveProperty('original_storage_key');
  await expectImageBytes(firstPublic.context, firstPublic.manufacturer.logo_url ?? '');
  await firstPublic.context.close();

  await page.locator('app-theme-selector [data-theme-choice="dark"]:visible').first().click();
  await page.setViewportSize({ width: 768, height: 1024 });
  const reviewedReplacement = await syntheticLogo(page, 'REVIEWED', '#233d48', '#a6c3bf');
  await openEditorWithGeneratedLogo(
    page,
    reviewedReplacement,
    'nordic-reviewed-replacement.png',
    'Replace logo',
  );
  await expect(page.locator('.image-card img')).toHaveCount(2);
  await expectNoOverflow(page);
  await capture(page, '03-bounded-comparison-en-dark-768.png', true);

  let releaseFirstFinalize!: () => void;
  const finalizeRelease = new Promise<void>((resolve) => {
    releaseFirstFinalize = resolve;
  });
  let firstFinalizeReached!: () => void;
  const finalizeReached = new Promise<void>((resolve) => {
    firstFinalizeReached = resolve;
  });
  await page.route(
    '**/api/v1/catalogue/logos/operations/*/finalize',
    async (route) => {
      firstFinalizeReached();
      await finalizeRelease;
      await route.continue();
    },
    { times: 1 },
  );

  await page.getByRole('button', { name: 'Save and activate' }).click();
  await finalizeReached;
  const competingSession = await browser.newContext();
  try {
    await login(competingSession, ownerEmail);
    const competingBytes = await syntheticLogo(page, 'SECOND SESSION', '#553044', '#ddb484');
    const competitor = await activateViaApi(competingSession, competingBytes, firstLogoId);
    expect(competitor.status).toBe('succeeded');
  } finally {
    await competingSession.close();
  }
  releaseFirstFinalize();

  await expect(page.getByRole('alert')).toContainText(
    'The active logo changed before this operation completed',
  );
  await page.setViewportSize({ width: 320, height: 760 });
  await page.locator('.recovery-panel').scrollIntoViewIfNeeded();
  await expect(page.getByRole('button', { name: 'Review and try again' })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '04-real-stale-recovery-en-dark-320.png');

  await page.getByRole('button', { name: 'Review and try again' }).click();
  const renewedConfirmation = page.locator('input[name="logoRightsConfirmed"]');
  await expect(renewedConfirmation).not.toBeChecked();
  await renewedConfirmation.check();
  await saveAndActivate(page, 'Logo saved and activated.');

  detail = await ownerTarget(context);
  const reviewedLogoId = detail.active?.id ?? '';
  const reviewedOperationId = detail.latest_operation?.id ?? '';
  expect(reviewedLogoId).not.toBe('');
  expect(reviewedOperationId).not.toBe('');
  const reviewedHash = createHash('sha256').update(reviewedReplacement).digest('hex');
  expect(
    detail.history.filter((row) => row.technical.content_sha256 === reviewedHash),
  ).toHaveLength(1);

  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'light'));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(
    `${russianOrigin}/catalogue/logos?kind=manufacturer&target=${manufacturerId}&operation=${reviewedOperationId}&returnTo=%2Fcatalogue%2Fmanage`,
  );
  await expect(page.getByRole('heading', { name: manufacturerNameRu })).toBeVisible();
  await expect(page.getByRole('status')).toHaveText('Логотип активирован');
  await expect(page.locator('.current-stage img')).toBeVisible();
  await expectUsefulActionInViewport(page, page.getByRole('button', { name: 'Заменить логотип' }));
  await expectNoOverflow(page);
  await capture(page, '05-calm-success-ru-light-390.png');

  await page.evaluate(() => {
    localStorage.setItem('oma-verstas.theme', 'dark');
    document.documentElement.setAttribute('data-theme', 'dark');
  });
  const lostResponseBytes = await syntheticLogo(page, 'RECOVERED', '#402e58', '#d3a1b8');
  await openEditorWithGeneratedLogo(
    page,
    lostResponseBytes,
    'nordic-lost-response.png',
    'Заменить логотип',
  );
  await page.locator('.activation-actions').scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '06-mobile-editor-ru-dark-390.png', true);

  let lostResponseHandled!: () => void;
  const finalizeWasLost = new Promise<void>((resolve) => {
    lostResponseHandled = resolve;
  });
  await page.route(
    '**/api/v1/catalogue/logos/operations/*/finalize',
    async (route: Route) => {
      const serverResponse = await route.fetch();
      expect(serverResponse.status()).toBe(200);
      const result = (await serverResponse.json()) as { id: string; status: string };
      expect(result.status).toBe('succeeded');
      lostResponseOperationId = result.id;
      lostResponseHandled();
      await route.abort('failed');
    },
    { times: 1 },
  );
  await page.getByRole('button', { name: 'Сохранить и активировать' }).click();
  await finalizeWasLost;
  await expect(page.getByRole('alert')).toContainText('Не удалось завершить эту активацию');
  expect(lostResponseOperationId).not.toBe('');
  await expect(page).toHaveURL(new RegExp(`operation=${lostResponseOperationId}`, 'u'));

  await page.reload();
  await expect(page.getByRole('status')).toHaveText('Логотип активирован');
  await expect(page.locator('.current-stage img')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Заменить логотип' })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '07-lost-response-reconciled-ru-dark-390.png');

  const recovered = await ownerTarget(context);
  finalLogoId = recovered.active?.id ?? '';
  expect(finalLogoId).not.toBe('');
  expect(recovered.latest_operation?.id).toBe(lostResponseOperationId);
  expect(recovered.latest_operation?.status).toBe('succeeded');
  const recoveredHash = createHash('sha256').update(lostResponseBytes).digest('hex');
  expect(recovered.active?.technical.content_sha256).toBe(recoveredHash);

  const recoveredPublic = await publicManufacturer(browser);
  expect(recoveredPublic.manufacturer.logo_url).toBeTruthy();
  expect(recoveredPublic.serialized).not.toContain(privateLegalSentinel);
  await expectImageBytes(recoveredPublic.context, recoveredPublic.manufacturer.logo_url ?? '');
  await recoveredPublic.context.close();

  await page.setViewportSize({ width: 320, height: 760 });
  const disableButton = page.getByRole('button', { name: 'Отключить логотип' });
  await disableButton.click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('button', { name: 'Отключить текущий логотип' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(disableButton).toBeFocused();
  await disableButton.click();
  await page.getByRole('dialog').getByRole('button', { name: 'Отключить текущий логотип' }).click();
  await expect(page.getByText(/Логотип отключён/u).first()).toBeVisible();
  await expect(page.getByText('Логотипа нет', { exact: true }).first()).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '08-disabled-text-fallback-ru-dark-320.png');

  const fallbackPublic = await publicManufacturer(browser);
  expect(fallbackPublic.manufacturer.logo_url).toBeNull();
  expect(fallbackPublic.serialized).not.toContain(privateLegalSentinel);
  await fallbackPublic.context.close();

  const accessibility = await new AxeBuilder({ page }).analyze();
  expect(
    accessibility.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
});

test('private evidence, operation recovery and resume grants remain Owner-only', async ({
  browser,
}) => {
  test.setTimeout(90_000);
  expect(finalLogoId).not.toBe('');
  expect(lostResponseOperationId).not.toBe('');

  const owner = await browser.newContext();
  try {
    await login(owner, ownerEmail);
    const evidence = await owner.request.get(
      `${gatewayOrigin}/api/v1/catalogue/logos/${finalLogoId}/evidence`,
    );
    expect(evidence.status()).toBe(200);
    expect((await evidence.json()).legal_note).toBe(privateLegalSentinel);
  } finally {
    await owner.close();
  }

  const operationRoute = `${gatewayOrigin}/api/v1/catalogue/logos/operations/${lostResponseOperationId}`;
  for (const email of [reviewerEmail, ordinaryEmail]) {
    const context = await browser.newContext();
    try {
      await login(context, email);
      expect((await context.request.get(operationRoute)).status()).toBe(403);
      expect(
        (
          await context.request.post(`${operationRoute}/resume-upload`, {
            headers: await unsafeHeaders(context),
            data: {},
          })
        ).status(),
      ).toBe(403);
      expect(
        (
          await context.request.get(
            `${gatewayOrigin}/api/v1/catalogue/logos/${finalLogoId}/evidence`,
          )
        ).status(),
      ).toBe(403);
    } finally {
      await context.close();
    }
  }

  const guest = await browser.newContext();
  try {
    expect((await guest.request.get(operationRoute)).status()).toBe(401);
    expect(
      (await guest.request.post(`${operationRoute}/resume-upload`, { data: {} })).status(),
    ).toBe(401);
  } finally {
    await guest.close();
  }
});

async function openEditorWithGeneratedLogo(
  page: Page,
  buffer: Buffer,
  filename: string,
  actionName: string,
): Promise<void> {
  const chooserPromise = page.waitForEvent('filechooser');
  await page.getByRole('button', { name: actionName, exact: true }).first().click();
  const chooser = await chooserPromise;
  await chooser.setFiles({ name: filename, mimeType: 'image/png', buffer });
  await page.locator('select[name="logoRights"]').selectOption('generated');
  await page
    .locator('textarea[name="logoUsage"]')
    .fill('Catalogue navigation for this exact synthetic manufacturer target.');
  await page.locator('textarea[name="logoLegal"]').fill(privateLegalSentinel);
  const confirmation = page.locator('input[name="logoRightsConfirmed"]');
  await expect(confirmation).not.toBeChecked();
  await confirmation.check();
}

async function saveAndActivate(page: Page, successText: string): Promise<void> {
  const finalized = page.waitForResponse(
    (response) =>
      response.request().method() === 'POST' &&
      /\/api\/v1\/catalogue\/logos\/operations\/[^/]+\/finalize$/u.test(response.url()) &&
      response.status() === 200,
  );
  await page.getByRole('button', { name: /Save and activate|Сохранить и активировать/u }).click();
  await finalized;
  await expect(page.getByText(successText, { exact: true })).toBeVisible({ timeout: 60_000 });
}

async function activateViaApi(
  context: BrowserContext,
  buffer: Buffer,
  expectedActiveLogoId: string | null,
): Promise<{ id: string; logo_id: string; status: string }> {
  const payload = {
    target_kind: 'manufacturer',
    target_key: manufacturerId,
    filename: 'second-session-competitor.png',
    media_type: 'image/png',
    rights_basis: 'generated',
    source_url: null,
    rights_holder: null,
    author: null,
    usage_context: 'Synthetic second-session stale-conflict acceptance.',
    legal_note: privateLegalSentinel,
    public_attribution: null,
    rights_confirmed: true,
    idempotency_key: randomUUID(),
    expected_active_logo_id: expectedActiveLogoId,
    expected_content_sha256: createHash('sha256').update(buffer).digest('hex'),
  };
  const intentResponse = await context.request.post(
    `${gatewayOrigin}/api/v1/catalogue/logos/upload-intent`,
    { headers: await unsafeHeaders(context), data: payload },
  );
  expect(intentResponse.status()).toBe(201);
  const intent = (await intentResponse.json()) as {
    operation: { id: string };
    upload: {
      url: string;
      fields: Record<string, string>;
    };
  };
  expect(intent.upload).toBeTruthy();
  const upload = await context.request.post(intent.upload.url, {
    multipart: {
      ...intent.upload.fields,
      file: { name: payload.filename, mimeType: payload.media_type, buffer },
    },
  });
  expect(upload.status()).toBeGreaterThanOrEqual(200);
  expect(upload.status()).toBeLessThan(300);
  const finalized = await context.request.post(
    `${gatewayOrigin}/api/v1/catalogue/logos/operations/${intent.operation.id}/finalize`,
    { headers: await unsafeHeaders(context), data: {} },
  );
  expect(finalized.status()).toBe(200);
  return finalized.json();
}

async function ownerTarget(context: BrowserContext): Promise<{
  active: {
    id: string;
    technical: { content_sha256: string | null };
  } | null;
  history: { id: string; technical: { content_sha256: string | null } }[];
  latest_operation: { id: string; status: string } | null;
}> {
  const response = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/logos/targets/manufacturer/${manufacturerId}`,
  );
  expect(response.status()).toBe(200);
  return response.json();
}

async function publicManufacturer(browser: Browser): Promise<{
  context: BrowserContext;
  manufacturer: { logo_url: string | null; [key: string]: unknown };
  serialized: string;
}> {
  const context = await browser.newContext();
  const response = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/manufacturers/${manufacturerId}`,
  );
  expect(response.status()).toBe(200);
  const body = (await response.json()) as {
    manufacturer: { logo_url: string | null; [key: string]: unknown };
  };
  return { context, manufacturer: body.manufacturer, serialized: JSON.stringify(body) };
}

async function expectImageBytes(context: BrowserContext, url: string): Promise<void> {
  expect(url).not.toBe('');
  const response = await context.request.get(url);
  expect(response.status()).toBe(200);
  expect(response.headers()['content-type']).toMatch(/^image\//u);
  expect((await response.body()).byteLength).toBeGreaterThan(100);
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

async function syntheticLogo(
  page: Page,
  label: string,
  startColour: string,
  endColour: string,
): Promise<Buffer> {
  const dataUrl = await page.evaluate(
    ({ imageLabel, start, end }) => {
      const canvas = document.createElement('canvas');
      canvas.width = 900;
      canvas.height = 600;
      const context = canvas.getContext('2d');
      if (!context) throw new Error('Canvas unavailable');
      const gradient = context.createLinearGradient(0, 0, canvas.width, canvas.height);
      gradient.addColorStop(0, start);
      gradient.addColorStop(1, end);
      context.fillStyle = gradient;
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.strokeStyle = '#fff9ed';
      context.lineWidth = 12;
      context.strokeRect(36, 36, canvas.width - 72, canvas.height - 72);
      context.fillStyle = '#fff9ed';
      context.font = 'bold 64px sans-serif';
      context.textAlign = 'center';
      context.fillText(imageLabel, canvas.width / 2, canvas.height / 2);
      context.font = '30px sans-serif';
      context.fillText('isolated R2D.2B.1 logo', canvas.width / 2, canvas.height / 2 + 62);
      return canvas.toDataURL('image/png');
    },
    { imageLabel: label, start: startColour, end: endColour },
  );
  return Buffer.from(dataUrl.split(',')[1] ?? '', 'base64');
}

async function capture(page: Page, filename: string, fullPage = false): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate(() => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    document.querySelector<HTMLElement>('.skip-link')?.style.setProperty('visibility', 'hidden');
  });
  try {
    await page.screenshot({ path: join(evidenceDirectory, filename), fullPage });
  } finally {
    await page.evaluate(() =>
      document.querySelector<HTMLElement>('.skip-link')?.style.removeProperty('visibility'),
    );
  }
}

async function expectNoOverflow(page: Page): Promise<void> {
  const result = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
    offenders: [...document.querySelectorAll<HTMLElement>('body *')]
      .filter((element) => {
        const rect = element.getBoundingClientRect();
        return (
          rect.right > document.documentElement.clientWidth + 1 ||
          element.scrollWidth > element.clientWidth + 1
        );
      })
      .slice(0, 8)
      .map((element) => ({
        node: `${element.tagName.toLowerCase()}.${element.className}`,
        client: element.clientWidth,
        scroll: element.scrollWidth,
        right: Math.round(element.getBoundingClientRect().right),
      })),
  }));
  expect(result.scroll, JSON.stringify(result.offenders)).toBeLessThanOrEqual(result.client + 1);
}

async function expectUsefulActionInViewport(page: Page, action: Locator): Promise<void> {
  const box = await action.boundingBox();
  const viewport = page.viewportSize();
  expect(box).not.toBeNull();
  expect(viewport).not.toBeNull();
  expect((box?.y ?? Number.POSITIVE_INFINITY) + (box?.height ?? 0)).toBeLessThanOrEqual(
    viewport?.height ?? 0,
  );
}
