import { expect, test } from '@playwright/test';

import { englishOrigin } from './environment';

async function blockApi(page: import('@playwright/test').Page): Promise<void> {
  await page.route('**/api/v1/**', (route) => route.abort('internetdisconnected'));
}

async function waitForInstalledShell(page: import('@playwright/test').Page): Promise<void> {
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
  await page.waitForFunction(async () => {
    const state = await fetch('/en/ngsw/state').then((response) => response.text());
    return !state.includes('Latest manifest hash: none');
  });
}

test('installed app keeps local CRUD, photos and Portable ZIP restore working offline', async ({
  browser,
}) => {
  const sourceContext = await browser.newContext({ serviceWorkers: 'allow' });
  const source = await sourceContext.newPage();
  const apiMutations: string[] = [];
  source.on('request', (request) => {
    if (request.url().includes('/api/v1/') && request.method() !== 'GET') {
      apiMutations.push(`${request.method()} ${request.url()}`);
    }
  });
  await blockApi(source);
  await source.goto(`${englishOrigin}/collections/local`);
  await waitForInstalledShell(source);
  const cachedRequests = await source.evaluate(async () => {
    const urls: string[] = [];
    for (const cacheName of await caches.keys()) {
      const cache = await caches.open(cacheName);
      urls.push(...(await cache.keys()).map((request) => request.url));
    }
    return urls;
  });
  expect(cachedRequests.some((url) => url.includes('/api/') || url.includes('/health/'))).toBe(
    false,
  );
  await source.getByPlaceholder('New local collection').fill('Offline source');
  await source.getByRole('button', { name: 'Create collection' }).click();
  await source.getByRole('button', { name: 'Add local item' }).click();
  await source.locator('#local-name').fill('Offline Moskvich');
  await source.locator('#local-issue-number').fill('01A');
  await source.locator('#local-price').fill('0');
  await source.locator('#local-currency').fill('RUB');
  await source.getByRole('button', { name: 'Save item' }).click();
  await source.locator('.photo-editor input[type=file]').setInputFiles({
    name: 'offline-model.png',
    mimeType: 'image/png',
    buffer: Buffer.from(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
      'base64',
    ),
  });
  await expect(source.getByAltText('offline-model.png')).toBeVisible();

  await sourceContext.setOffline(true);
  await source.reload();
  await expect(source.locator('body')).toContainText('Offline Moskvich');
  await expect(source.getByText(/server is unavailable/)).toBeVisible();
  await source.getByRole('button', { name: /Offline Moskvich/ }).click();
  await source.locator('#local-name').fill('Offline Moskvich edited');
  await source.locator('#local-issue-number').fill('Special-01A');
  await source.getByRole('button', { name: 'Save item' }).click();
  await expect(source.getByText('Item saved locally.')).toBeVisible();
  await source.reload();
  await expect(source.getByRole('button', { name: /Offline Moskvich edited/ })).toBeVisible();
  await source.getByRole('button', { name: /Offline Moskvich edited/ }).click();
  await expect(source.locator('#local-issue-number')).toHaveValue('Special-01A');
  await source.getByRole('button', { name: 'Close' }).click();

  const downloadPromise = source.waitForEvent('download');
  await source.getByRole('button', { name: 'Export Portable ZIP' }).click();
  const download = await downloadPromise;
  const backupPath = await download.path();
  expect(backupPath).toBeTruthy();

  const targetContext = await browser.newContext({ serviceWorkers: 'allow' });
  const target = await targetContext.newPage();
  await blockApi(target);
  await target.goto(`${englishOrigin}/collections/local`);
  await waitForInstalledShell(target);
  await targetContext.setOffline(true);
  await target.reload();
  await target.getByText('Restore Portable ZIP on this device', { exact: true }).click();
  await target.locator('input[type=file][accept*="zip"]').setInputFiles(backupPath!);
  await expect(target.getByText('Verified preview')).toBeVisible();
  await target.getByRole('button', { name: 'Create these local collections' }).click();
  await expect(target.getByRole('button', { name: /Offline Moskvich edited/ })).toBeVisible();
  await target.getByRole('button', { name: /Offline Moskvich edited/ }).click();
  await expect(target.locator('#local-issue-number')).toHaveValue('Special-01A');
  await expect(target.getByAltText('offline-model.png')).toBeVisible();
  await expect(target.locator('#local-price')).toHaveValue('0.00');
  await expect(target.locator('#local-currency')).toHaveValue('RUB');
  expect(apiMutations).toEqual([]);

  await targetContext.close();
  await sourceContext.close();
});
