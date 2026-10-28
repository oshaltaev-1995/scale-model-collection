import AxeBuilder from '@axe-core/playwright';
import { Browser, BrowserContext, expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r2b2c-owner@example.com';
const reviewerEmail = 'r2b2c-reviewer@example.com';
const ordinaryEmail = 'r2b2c-ordinary@example.com';
const password = 'bounded R2B2C browser passphrase';
const manufacturerId = '72b2c000-0000-4000-8000-000000000003';
const manufacturerName = 'R2B2C Browser Fixture Maker';
const privateLegalSentinel = 'R2D2B-PRIVATE-LEGAL-SENTINEL exact Owner evidence.';
const evidenceDirectory = process.env['SMC_R2D2B_EVIDENCE_DIR'];

let firstLogoId = '';
let replacementLogoId = '';
let replacementOperationId = '';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R2D2B_REAL_LOGOS'] !== '1',
  'requires the guarded R2D.2B isolated real-API fixture',
);

test('Owner uses bounded target search while other roles cannot open logo administration', async ({
  browser,
}) => {
  test.setTimeout(120_000);
  const owner = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  try {
    await login(owner, ownerEmail);
    const response = await owner.request.get(
      `${gatewayOrigin}/api/v1/catalogue/logos/targets?q=R2B2C&target_kind=manufacturer&limit=1`,
    );
    expect(response.status()).toBe(200);
    const body = (await response.json()) as {
      items: Array<{ key: string; kind: string; label: string; parent_label: string | null }>;
      limit: number;
      next_cursor: string | null;
    };
    expect(body.limit).toBe(1);
    expect(body.items).toHaveLength(1);
    expect(body.items[0]).toMatchObject({
      key: manufacturerId,
      kind: 'manufacturer',
      label: manufacturerName,
      parent_label: null,
    });

    const page = await owner.newPage();
    await page.goto(`${englishOrigin}/catalogue/logos?returnTo=%2Fcatalogue%2Fmanage`);
    const picker = page.locator('app-searchable-picker input[role="combobox"]');
    await picker.fill('R2B2C Browser');
    await page.getByRole('option').filter({ hasText: manufacturerName }).click();
    await expect(page).toHaveURL(new RegExp(`target=${manufacturerId}`, 'u'));
    await expect(page.getByRole('heading', { name: manufacturerName })).toBeVisible();
    await expect(page.getByText('No logo', { exact: true }).first()).toBeVisible();
    await expectNoOverflow(page);
    await capture(page, '01-owner-target-search-en-light-1440.png');
  } finally {
    await owner.close();
  }

  for (const [email, expected] of [
    [reviewerEmail, 403],
    [ordinaryEmail, 403],
  ] as const) {
    const context = await browser.newContext();
    try {
      await login(context, email);
      const response = await context.request.get(
        `${gatewayOrigin}/api/v1/catalogue/logos/targets?q=R2B2C`,
      );
      expect(response.status()).toBe(expected);
    } finally {
      await context.close();
    }
  }

  const guest = await browser.newContext();
  try {
    const response = await guest.request.get(
      `${gatewayOrigin}/api/v1/catalogue/logos/targets?q=R2B2C`,
    );
    expect(response.status()).toBe(401);
  } finally {
    await guest.close();
  }
});

test('Owner activates, replaces, reloads, and disables exact real logo versions', async ({
  browser,
  context,
  page,
}) => {
  test.setTimeout(300_000);
  await login(context, ownerEmail);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(
    `${englishOrigin}/catalogue/logos?kind=manufacturer&target=${manufacturerId}&returnTo=%2Fcatalogue%2Fmanage`,
  );
  await expect(page.getByRole('heading', { name: manufacturerName })).toBeVisible();

  await prepareGeneratedLogo(
    page,
    await syntheticLogo(page, 'OMA FIRST', '#3d3328', '#d99c62'),
    'r2d2b-first-logo.png',
  );
  await expect(page.getByRole('button', { name: 'Save and activate' })).toBeEnabled();
  await expectNoOverflow(page);
  await capture(page, '02-first-logo-ready-en-light-1440.png');
  await saveAndActivate(page, 'Logo saved and activated.');

  let detail = await ownerTarget(context);
  firstLogoId = detail.active?.id ?? '';
  expect(firstLogoId).not.toBe('');
  const firstOperationId = detail.latest_operation?.id ?? '';
  expect(firstOperationId).not.toBe('');
  const firstPublic = await publicManufacturer(browser);
  expect(firstPublic.manufacturer.logo_url).toBeTruthy();
  expect(firstPublic.serialized).not.toContain(privateLegalSentinel);
  expect(firstPublic.manufacturer).not.toHaveProperty('legal_note');
  expect(firstPublic.manufacturer).not.toHaveProperty('original_storage_key');
  await expectImageBytes(firstPublic.context, firstPublic.manufacturer.logo_url ?? '');
  await firstPublic.context.close();

  await page.getByLabel('Appearance').selectOption('dark');
  await page.setViewportSize({ width: 768, height: 1024 });
  await prepareGeneratedLogo(
    page,
    await syntheticLogo(page, 'OMA REPLACEMENT', '#233d48', '#a6c3bf'),
    'r2d2b-replacement-logo.png',
  );
  await expect(page.locator('.current-card img')).toBeVisible();
  await expect(page.locator('.proposed-card img')).toBeVisible();
  await expectNoOverflow(page);
  await page.locator('.image-comparison').scrollIntoViewIfNeeded();
  await capture(page, '03-current-and-replacement-en-dark-768.png');
  await saveAndActivate(page, 'Logo saved and activated.');

  detail = await ownerTarget(context);
  replacementLogoId = detail.active?.id ?? '';
  replacementOperationId = detail.latest_operation?.id ?? '';
  expect(replacementLogoId).not.toBe('');
  expect(replacementLogoId).not.toBe(firstLogoId);
  expect(replacementOperationId).not.toBe(firstOperationId);
  expect(detail.history.map((row) => row.id)).toEqual(
    expect.arrayContaining([firstLogoId, replacementLogoId]),
  );

  const replacementPublic = await publicManufacturer(browser);
  expect(replacementPublic.manufacturer.logo_url).toBeTruthy();
  expect(replacementPublic.manufacturer.logo_url).not.toBe(firstPublic.manufacturer.logo_url);
  expect(replacementPublic.serialized).not.toContain(privateLegalSentinel);
  await expectImageBytes(replacementPublic.context, replacementPublic.manufacturer.logo_url ?? '');
  await replacementPublic.context.close();

  const operationStatus = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/logos/operations/${replacementOperationId}`,
  );
  expect(operationStatus.status()).toBe(200);
  const operationStatusBody = (await operationStatus.json()) as Record<string, unknown>;
  expect(operationStatusBody).toMatchObject({
    id: replacementOperationId,
    logo_id: replacementLogoId,
    status: 'succeeded',
  });
  expect(JSON.stringify(operationStatusBody)).not.toContain('preview_url');

  await page.reload();
  await expect(page.getByText('Logo activated', { exact: true })).toBeVisible();
  await expect(page.locator('.current-card img')).toBeVisible();

  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'light'));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(
    `${russianOrigin}/catalogue/logos?kind=manufacturer&target=${manufacturerId}&operation=${replacementOperationId}&returnTo=%2Fcatalogue%2Fmanage`,
  );
  await expect(page.getByText('Логотип активирован', { exact: true })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '04-reloaded-operation-ru-light-390.png');

  await page.setViewportSize({ width: 320, height: 760 });
  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'dark'));
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await prepareGeneratedLogo(
    page,
    await syntheticLogo(page, 'STALE VISUAL', '#4a2430', '#be765e'),
    'r2d2b-controlled-stale.png',
  );
  await page.route(
    '**/api/v1/catalogue/logos/upload-intent',
    (route) =>
      route.fulfill({
        status: 409,
        contentType: 'application/json',
        body: JSON.stringify({ detail: { code: 'CATALOGUE_LOGO_ACTIVE_STALE' } }),
      }),
    { times: 1 },
  );
  await page.getByRole('button', { name: 'Сохранить и активировать' }).click();
  await expect(page.getByRole('alert')).toContainText('Не удалось завершить эту активацию');
  await expect(page.locator('.proposed-card img')).toBeVisible();
  await expectNoOverflow(page);
  await page.getByRole('alert').scrollIntoViewIfNeeded();
  await capture(page, '05-controlled-stale-file-preserved-ru-dark-320.png');
  await page.unroute('**/api/v1/catalogue/logos/upload-intent');

  await page.reload();
  await expect(page.getByText('Логотип активирован', { exact: true })).toBeVisible();
  await expect(page.locator('.current-card img')).toBeVisible();
  await expectNoOverflow(page);
  await page.locator('.operation-banner').scrollIntoViewIfNeeded();
  await capture(page, '06-authoritative-recovery-ru-dark-320.png');

  const disableButton = page.getByRole('button', { name: 'Отключить логотип' });
  await disableButton.click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Отключить текущий логотип' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(disableButton).toBeFocused();
  await disableButton.click();
  const disabled = page.waitForResponse(
    (response) =>
      response.request().method() === 'POST' &&
      response.url().endsWith(`/api/v1/catalogue/logos/${replacementLogoId}/disable`) &&
      response.status() === 200,
  );
  await page
    .getByRole('dialog')
    .getByRole('button', {
      name: 'Отключить текущий логотип',
    })
    .click();
  await disabled;
  await expect(page.getByText(/Логотип отключён/u).first()).toBeVisible();
  await expect(page.getByText('Логотипа нет', { exact: true }).first()).toBeVisible();
  await expectNoOverflow(page);
  await page.getByRole('status').scrollIntoViewIfNeeded();
  await capture(page, '07-disabled-text-fallback-ru-dark-320.png');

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

test('evidence and authoritative status remain Owner-only after public disable', async ({
  browser,
}) => {
  test.setTimeout(90_000);
  expect(replacementLogoId).not.toBe('');
  expect(replacementOperationId).not.toBe('');

  const owner = await browser.newContext();
  try {
    await login(owner, ownerEmail);
    const evidence = await owner.request.get(
      `${gatewayOrigin}/api/v1/catalogue/logos/${replacementLogoId}/evidence`,
    );
    expect(evidence.status()).toBe(200);
    expect((await evidence.json()).legal_note).toBe(privateLegalSentinel);
  } finally {
    await owner.close();
  }

  for (const [email, expected] of [
    [reviewerEmail, 403],
    [ordinaryEmail, 403],
  ] as const) {
    const context = await browser.newContext();
    try {
      await login(context, email);
      expect(
        (
          await context.request.get(
            `${gatewayOrigin}/api/v1/catalogue/logos/${replacementLogoId}/evidence`,
          )
        ).status(),
      ).toBe(expected);
      expect(
        (
          await context.request.get(
            `${gatewayOrigin}/api/v1/catalogue/logos/operations/${replacementOperationId}`,
          )
        ).status(),
      ).toBe(expected);
    } finally {
      await context.close();
    }
  }

  const guest = await browser.newContext();
  try {
    expect(
      (
        await guest.request.get(
          `${gatewayOrigin}/api/v1/catalogue/logos/${replacementLogoId}/evidence`,
        )
      ).status(),
    ).toBe(401);
    expect(
      (
        await guest.request.get(
          `${gatewayOrigin}/api/v1/catalogue/logos/operations/${replacementOperationId}`,
        )
      ).status(),
    ).toBe(401);
  } finally {
    await guest.close();
  }
});

async function prepareGeneratedLogo(page: Page, buffer: Buffer, filename: string): Promise<void> {
  await page.locator('input[type="file"]').setInputFiles({
    name: filename,
    mimeType: 'image/png',
    buffer,
  });
  await page.locator('select[name="logoRights"]').selectOption('generated');
  await page
    .locator('textarea[name="logoUsage"]')
    .fill('Catalogue navigation for this exact synthetic manufacturer target.');
  await page.locator('textarea[name="logoLegal"]').fill(privateLegalSentinel);
  const confirmation = page.locator('input[name="logoRightsConfirmed"]');
  if (!(await confirmation.isChecked())) await confirmation.check();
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

async function ownerTarget(context: BrowserContext): Promise<{
  active: { id: string } | null;
  history: Array<{ id: string }>;
  latest_operation: { id: string } | null;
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
  const context: BrowserContext = await browser.newContext();
  const response = await context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/manufacturers/${manufacturerId}`,
  );
  expect(response.status()).toBe(200);
  const manufacturer = (await response.json()) as {
    manufacturer: { logo_url: string | null; [key: string]: unknown };
  };
  return {
    context,
    manufacturer: manufacturer.manufacturer,
    serialized: JSON.stringify(manufacturer),
  };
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
      context.font = 'bold 72px sans-serif';
      context.textAlign = 'center';
      context.fillText(imageLabel, canvas.width / 2, canvas.height / 2);
      context.font = '30px sans-serif';
      context.fillText('isolated R2D.2B logo', canvas.width / 2, canvas.height / 2 + 62);
      return canvas.toDataURL('image/png');
    },
    { imageLabel: label, start: startColour, end: endColour },
  );
  return Buffer.from(dataUrl.split(',')[1] ?? '', 'base64');
}

async function capture(page: Page, filename: string): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate(() => {
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    document.querySelector<HTMLElement>('.skip-link')?.style.setProperty('visibility', 'hidden');
  });
  try {
    await page.screenshot({ path: join(evidenceDirectory, filename), fullPage: false });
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
