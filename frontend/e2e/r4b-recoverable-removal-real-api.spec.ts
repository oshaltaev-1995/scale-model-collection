import { BrowserContext, expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const evidenceDirectory = process.env['SMC_R4B_EVIDENCE_DIR'];
const itemId = '73b00000-0000-4000-8000-00000000000c';

test.skip(process.env['SMC_R4B_REAL_REMOVAL'] !== '1', 'requires the isolated R4B fixture');

test('collector removes a mistaken entry, restores it, and stale generation stays rejected', async ({
  context,
  page,
}) => {
  test.setTimeout(180_000);
  await login(context);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/items/${itemId}`);
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Remove', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Remove model' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'I no longer own this model' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'I added it by mistake' })).toBeVisible();
  await capture(page, '01-remove-choice-en-light-1440.png');

  await page.getByRole('button', { name: 'I added it by mistake' }).click();
  await expect(page.getByText(/restore this same record for 30 days/u)).toBeVisible();
  await expect(page.getByText(/personal photos and attached history/u)).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await setTheme(page, 'dark');
  await expectNoOverflow(page);
  await capture(page, '02-mistaken-confirm-en-dark-390.png');
  const firstDeleteResponse = page.waitForResponse((response) =>
    response.url().endsWith(`/api/v1/items/${itemId}/soft-delete`),
  );
  await page.getByRole('button', { name: 'Move to Recently Deleted' }).click();

  await expect(page).toHaveURL(/section=deleted/u);
  const deletedContext = page.getByText(/Added by mistake/u);
  await expect(deletedContext).toBeVisible();
  await expect(page.getByText(/Recover until/u)).toBeVisible();
  await deletedContext.scrollIntoViewIfNeeded();
  await capture(page, '03-recently-deleted-en-dark-390.png');
  const deleted = (await (await firstDeleteResponse).json()) as Record<string, unknown>;
  expect(deleted.id).toBe(itemId);
  expect(deleted.deletion_generation_id).toBeTruthy();
  expect(deleted.deleted_at).toBeTruthy();

  await page.locator('details.row-actions summary').click();
  const firstRestoreResponse = page.waitForResponse((response) =>
    response.url().endsWith(`/api/v1/items/${itemId}/restore`),
  );
  await page.getByRole('button', { name: 'Restore', exact: true }).click();
  await expect(page.getByText(/Added by mistake/u)).toHaveCount(0);
  const restored = (await (await firstRestoreResponse).json()) as Record<string, unknown>;
  expect(restored.id).toBe(itemId);
  expect(restored.deleted_at).toBeNull();

  await page.goto(`${russianOrigin}/items/${itemId}`);
  await page.setViewportSize({ width: 768, height: 850 });
  await setTheme(page, 'light');
  await page.locator('.icon-action').click();
  await page.getByRole('button', { name: 'Убрать', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Убрать модель' })).toBeVisible();
  await capture(page, '04-remove-choice-ru-light-768.png');
  await page.getByRole('button', { name: 'Я добавил модель по ошибке' }).click();
  const secondDeleteResponse = page.waitForResponse((response) =>
    response.url().endsWith(`/api/v1/items/${itemId}/soft-delete`),
  );
  await page.getByRole('button', { name: 'Переместить в «Недавно удалённые»' }).click();
  const secondDeleted = (await (await secondDeleteResponse).json()) as Record<string, unknown>;
  expect(secondDeleted.deletion_generation_id).not.toBe(deleted.deletion_generation_id);

  const stale = await context.request.post(`${gatewayOrigin}/api/v1/items/${itemId}/restore`, {
    headers: await unsafeHeaders(context),
    data: {
      confirmed: true,
      deletion_generation_id: deleted.deletion_generation_id,
      expected_deleted_at: deleted.deleted_at,
    },
  });
  expect(stale.status()).toBe(409);
  expect((await stale.json()).detail.code).toBe('ITEM_STATE_STALE');

  await page.locator('details.row-actions summary').click();
  const secondRestoreResponse = page.waitForResponse((response) =>
    response.url().endsWith(`/api/v1/items/${itemId}/restore`),
  );
  await page.getByRole('button', { name: 'Восстановить', exact: true }).click();
  expect(
    ((await (await secondRestoreResponse).json()) as Record<string, unknown>).deleted_at,
  ).toBeNull();
});

async function login(context: BrowserContext): Promise<void> {
  expect((await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`)).status()).toBe(200);
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email: 'r3b-owner@example.com', password: 'bounded R3B browser passphrase' },
  });
  expect(response.status()).toBe(200);
}

async function unsafeHeaders(context: BrowserContext): Promise<Record<string, string>> {
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === 'XSRF-TOKEN',
  )?.value;
  return { Origin: gatewayOrigin, 'X-XSRF-TOKEN': token ?? '' };
}

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  await page.evaluate((value) => {
    localStorage.setItem('oma-verstas.theme', value);
    document.documentElement.setAttribute('data-theme', value);
  }, theme);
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
  await page.screenshot({ path: join(evidenceDirectory, filename), fullPage: false });
}
