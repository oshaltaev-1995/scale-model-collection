import { expect, Locator, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const evidenceDirectory = process.env['SMC_R3C_EVIDENCE_DIR'];
const boundaryEvidenceOnly = process.env['SMC_R3C2_BOUNDARY_EVIDENCE_ONLY'] === '1';

test.use({ serviceWorkers: 'allow' });
test.skip(
  process.env['SMC_R3C_LOCAL_WORKSPACE'] !== '1',
  'requires the guarded R3C isolated browser-storage run',
);

test('local primary and order survive reload and an offline localized restart', async ({
  page,
}) => {
  test.setTimeout(180_000);
  page.setDefaultTimeout(15_000);
  const apiMutations: string[] = [];
  await page.route('**/api/v1/**', (route) => {
    if (!['GET', 'HEAD'].includes(route.request().method())) {
      apiMutations.push(`${route.request().method()} ${route.request().url()}`);
    }
    if (route.request().url().endsWith('/auth/me')) {
      return route.fulfill({ status: 401, contentType: 'application/json', body: '{}' });
    }
    return route.fulfill({ status: 200, contentType: 'application/json', body: '{}' });
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/collections/local`);
  await page.getByPlaceholder('New local collection').fill('R3C offline shelf');
  await page.getByRole('button', { name: 'Create collection' }).click();
  await page.getByRole('button', { name: 'Add local item' }).click();
  await page.locator('#local-name').fill('R3C local model');
  await page.getByRole('button', { name: 'Save item' }).click();

  const imageBytes = await Promise.all([
    syntheticPng(page, 'FIRST', '#7c4937'),
    syntheticPng(page, 'SECOND', '#3b596a'),
    syntheticPng(page, 'THIRD PRIMARY', '#3d684a'),
  ]);
  await page.locator('.photo-editor input[type="file"]').setInputFiles([
    { name: 'first.png', mimeType: 'image/png', buffer: imageBytes[0] },
    { name: 'second.png', mimeType: 'image/png', buffer: imageBytes[1] },
    { name: 'third.png', mimeType: 'image/png', buffer: imageBytes[2] },
  ]);
  await expect(page.locator('.photo-grid figure')).toHaveCount(3);
  await page.getByRole('button', { name: 'Make third.png the primary photo' }).click();
  await page.getByRole('button', { name: 'Move third.png earlier' }).click();
  await page.getByRole('button', { name: 'Move third.png earlier' }).click();
  const firstCard = page.locator('.photo-grid figure').first();
  await expect(firstCard).toContainText('third.png');
  await expect(firstCard).toContainText('Primary photo');
  await expectNoOverflow(page);
  await capture(page, '07-local-primary-order-en-light-390.png');

  await page.getByRole('button', { name: 'Close', exact: true }).click();
  await page.getByRole('button', { name: 'Add local item' }).click();
  await page.locator('#local-name').fill('R3C second local model');
  await page.getByRole('button', { name: 'Save item' }).click();
  const secondItemBytes = await syntheticPng(page, 'SECOND ITEM ONLY', '#694357');
  await page.locator('.photo-editor input[type="file"]').setInputFiles({
    name: 'second-item-only.png',
    mimeType: 'image/png',
    buffer: secondItemBytes,
  });
  await expect(page.locator('.photo-grid figure')).toHaveCount(1);
  await expect(page.locator('.photo-grid')).toContainText('second-item-only.png');
  await expect(page.locator('.photo-grid')).not.toContainText('third.png');

  await page.getByRole('button', { name: 'Close', exact: true }).click();
  await page.getByRole('button', { name: /R3C local model/u }).click();
  await expect(page.locator('.photo-grid figure')).toHaveCount(3);
  await expect(page.locator('.photo-grid')).toContainText('third.png');
  await expect(page.locator('.photo-grid')).not.toContainText('second-item-only.png');

  await page.getByRole('button', { name: 'Close', exact: true }).click();
  await page.getByRole('button', { name: /R3C second local model/u }).click();
  await expect(page.locator('.photo-grid figure')).toHaveCount(1);
  await expect(page.locator('.photo-grid')).toContainText('second-item-only.png');
  await expect(page.locator('.photo-grid')).not.toContainText('first.png');
  await page.setViewportSize({ width: 320, height: 760 });
  await page.evaluate(() => {
    localStorage.setItem('oma-verstas.theme', 'dark');
    document.documentElement.setAttribute('data-theme', 'dark');
  });
  await expectLoadedImage(page.locator('.photo-grid img'));
  await page.locator('.photo-grid figure').scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '10-local-item-boundary-en-dark-320.png');

  await page.getByRole('button', { name: 'Close', exact: true }).click();
  await page.getByRole('button', { name: /R3C local model/u }).click();
  await expect(page.locator('.photo-grid figure').first()).toContainText('third.png');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => {
    localStorage.setItem('oma-verstas.theme', 'light');
    document.documentElement.setAttribute('data-theme', 'light');
  });

  await page.reload();
  const itemCard = page.getByRole('button', { name: /R3C local model/u });
  await expect(itemCard).toBeVisible();
  await expectLoadedImage(itemCard.locator('img'));
  await itemCard.click();
  await expect(page.locator('.photo-grid figure').first()).toContainText('third.png');
  await expect(page.locator('.photo-grid figure').first()).toContainText('Primary photo');

  await page.goto(`${russianOrigin}/collections/local`);
  await page.setViewportSize({ width: 320, height: 760 });
  await page.evaluate(() => {
    localStorage.setItem('oma-verstas.theme', 'dark');
    document.documentElement.setAttribute('data-theme', 'dark');
  });
  await expect(page.getByRole('button', { name: /R3C local model/u })).toBeVisible();
  await waitForInstalledShell(page, 'ru');
  await page.context().setOffline(true);
  await page.reload();
  await page.getByRole('button', { name: /R3C local model/u }).click();
  const offlinePrimary = page.locator('.photo-grid figure').first();
  await expect(offlinePrimary).toContainText('third.png');
  await expect(offlinePrimary).toContainText('Основное фото');
  await expectLoadedImage(offlinePrimary.locator('img'));
  await offlinePrimary.scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '08-local-offline-reload-ru-dark-320.png');
  expect(apiMutations).toEqual([]);
});

async function waitForInstalledShell(page: Page, locale: 'en' | 'ru'): Promise<void> {
  await page.waitForFunction(async () => {
    if (!('serviceWorker' in navigator)) return false;
    const registration = await navigator.serviceWorker.ready;
    return Boolean(registration.active);
  });
  if (!(await page.evaluate(() => Boolean(navigator.serviceWorker.controller)))) {
    await page.reload();
  }
  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
  await page.reload();
  await page.waitForFunction(async (activeLocale) => {
    const state = await fetch(`/${activeLocale}/ngsw/state`).then((response) => response.text());
    return !state.includes('Latest manifest hash: none');
  }, locale);
}

async function syntheticPng(page: Page, label: string, colour: string): Promise<Buffer> {
  const dataUrl = await page.evaluate(
    ({ imageLabel, fill }) => {
      const canvas = document.createElement('canvas');
      canvas.width = 800;
      canvas.height = 600;
      const context = canvas.getContext('2d');
      if (!context) throw new Error('Canvas unavailable');
      context.fillStyle = fill;
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.fillStyle = '#fffaf0';
      context.font = 'bold 48px sans-serif';
      context.textAlign = 'center';
      context.fillText(imageLabel, canvas.width / 2, canvas.height / 2);
      return canvas.toDataURL('image/png');
    },
    { imageLabel: label, fill: colour },
  );
  return Buffer.from(dataUrl.split(',')[1] ?? '', 'base64');
}

async function expectLoadedImage(image: Locator): Promise<void> {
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
  if (boundaryEvidenceOnly && !filename.startsWith('10-')) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.screenshot({ path: join(evidenceDirectory, filename), fullPage: false });
}
