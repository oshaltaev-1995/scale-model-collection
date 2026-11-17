import { BrowserContext, expect, Locator, Page, test } from '@playwright/test';
import { mkdir, readFile } from 'node:fs/promises';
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
  const actualNow = Date.now();
  await login(context);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/items/${itemId}`);
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Edit details', exact: true }).click();
  await page.locator('.edit-workspace > .section-heading > button').click();
  await page.getByRole('button', { name: 'Add a photo of your model' }).click();
  const finalizedPhoto = page.waitForResponse(
    (response) =>
      /\/api\/v1\/media\/[0-9a-f-]+\/finalize$/u.test(response.url()) &&
      response.request().method() === 'POST' &&
      response.status() === 200,
  );
  await page.locator('.photo-management input[type="file"]').setInputFiles({
    name: 'r4b1-private-model.png',
    mimeType: 'image/png',
    buffer: await syntheticPng(page),
  });
  await finalizedPhoto;
  const beforeRemoval = await waitForPersonalPhoto(context, itemId);
  const originalMediaId = String(beforeRemoval['primary_media_id']);
  const originalBytes = await personalMediaBytes(context, originalMediaId);
  await page.getByRole('button', { name: 'Close', exact: true }).click();
  const itemActions = page.getByRole('button', { name: 'More item actions' });
  await itemActions.click();
  await page.getByRole('button', { name: 'Remove model', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Remove model' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'I no longer own this model' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'I added it by mistake' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'I no longer own this model' })).toBeFocused();
  await capture(page, '01-remove-choice-en-light-1440.png');

  await page.getByRole('button', { name: 'I added it by mistake' }).click();
  await expect(page.getByText(/restore this same record for 30 days/u)).toBeVisible();
  await expect(page.getByText(/personal photos and history/u)).toBeVisible();
  const confirmRemoval = page.getByRole('button', { name: 'Move to Recently Deleted' });
  await expect(confirmRemoval).toBeFocused();
  await expect(confirmRemoval).toBeEnabled();
  await page.setViewportSize({ width: 390, height: 844 });
  await setTheme(page, 'dark');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Shift+Tab');
  await expect(confirmRemoval).toBeFocused();
  const englishDarkControl = await expectSettledEnabledControl(page, confirmRemoval, 'dark');
  console.info(`R4B2_SETTLED_EN_DARK_CONTROL=${JSON.stringify(englishDarkControl)}`);
  await expectNoOverflow(page);
  await capture(page, '02-mistaken-confirm-en-dark-390.png');
  await page.getByRole('button', { name: 'Back', exact: true }).click();
  await expect(page.getByRole('button', { name: 'I added it by mistake' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('heading', { name: 'Remove model' })).toHaveCount(0);
  await expect(itemActions).toBeFocused();
  await itemActions.click();
  await page.getByRole('button', { name: 'Remove model', exact: true }).click();
  await page.getByRole('button', { name: 'I added it by mistake' }).click();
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

  let failDeletedRefresh = true;
  const itemListPattern = '**/api/v1/collections/*/items?**';
  await page.route(itemListPattern, async (route) => {
    const requestUrl = new URL(route.request().url());
    if (
      failDeletedRefresh &&
      route.request().method() === 'GET' &&
      requestUrl.searchParams.get('view') === 'deleted'
    ) {
      failDeletedRefresh = false;
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({ detail: { code: 'CONTROLLED_R4B1_READ_FAILURE' } }),
      });
      return;
    }
    await route.continue();
  });
  await page.locator('details.row-actions summary').click();
  const firstRestoreResponse = page.waitForResponse((response) =>
    response.url().endsWith(`/api/v1/items/${itemId}/restore`),
  );
  await page.getByRole('button', { name: 'Restore', exact: true }).click();
  await expect(page.getByText(/Added by mistake/u)).toHaveCount(0);
  const restored = (await (await firstRestoreResponse).json()) as Record<string, unknown>;
  expect(restored.id).toBe(itemId);
  expect(restored.deleted_at).toBeNull();
  const restoredProjection = await ownerItem(context, itemId);
  expect(restoredProjection['primary_media_id']).toBe(originalMediaId);
  expect(await personalMediaBytes(context, originalMediaId)).toEqual(originalBytes);
  await expect(page.getByRole('alert')).toContainText('Could not load items.');
  await setTheme(page, 'light');
  await capture(page, '04-confirmed-restore-refresh-error-en-light-390.png');
  await page.unroute(itemListPattern);
  await page.getByRole('button', { name: 'Retry', exact: true }).click();
  await expect(page.getByRole('alert')).toHaveCount(0);

  await page.goto(`${russianOrigin}/items/${itemId}`);
  await page.setViewportSize({ width: 768, height: 850 });
  await setTheme(page, 'light');
  await page.locator('.icon-action').click();
  await page.getByRole('button', { name: 'Убрать модель', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Убрать модель' })).toBeVisible();
  await capture(page, '05-remove-choice-ru-light-768.png');
  await page.getByRole('button', { name: 'Я добавил модель по ошибке' }).click();
  const russianConfirmRemoval = page.getByRole('button', {
    name: 'Переместить в «Недавно удалённые»',
  });
  await expect(russianConfirmRemoval).toBeFocused();
  await page.setViewportSize({ width: 320, height: 760 });
  await setTheme(page, 'dark');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Shift+Tab');
  await expect(russianConfirmRemoval).toBeFocused();
  const russianDarkControl = await expectSettledEnabledControl(page, russianConfirmRemoval, 'dark');
  console.info(`R4B2_SETTLED_RU_DARK_CONTROL=${JSON.stringify(russianDarkControl)}`);
  await expectNoOverflow(page);
  await capture(page, '08-mistaken-confirm-ru-dark-320.png');
  const secondDeleteResponse = page.waitForResponse((response) =>
    response.url().endsWith(`/api/v1/items/${itemId}/soft-delete`),
  );
  await russianConfirmRemoval.click();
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

  await page.clock.setFixedTime(new Date('2100-01-01T12:00:00Z'));
  await page.reload();
  await page.setViewportSize({ width: 320, height: 760 });
  await setTheme(page, 'dark');
  await page.locator('details.row-actions summary').click();
  await expect(page.getByText('Срок восстановления истёк')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Восстановить', exact: true })).toHaveCount(0);
  await expectNoOverflow(page);
  await capture(page, '06-expired-recovery-ru-dark-320.png');
  await page.clock.setFixedTime(new Date(actualNow));
  await page.reload();

  const collectionsResponse = await context.request.get(`${gatewayOrigin}/api/v1/collections`);
  expect(collectionsResponse.status()).toBe(200);
  const sourceCollectionId = String((await collectionsResponse.json())[0].id);
  const deletedServerArchive = await createPortableExport(context, sourceCollectionId);
  await page.goto(`${englishOrigin}/collections/local`);
  await setTheme(page, 'light');
  await page.getByText('Restore Portable ZIP on this device', { exact: true }).click();
  await page.locator('input[type=file][accept*="zip"]').setInputFiles({
    name: 'r4b1-deleted-server-portable-v1.3.zip',
    mimeType: 'application/zip',
    buffer: deletedServerArchive,
  });
  await expect(page.getByText('Verified preview')).toBeVisible();
  await page.getByRole('button', { name: 'Create these local collections' }).click();
  await page.getByRole('button', { name: /My R3B physical model/u }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole('button', { name: 'Delete item' })).toBeVisible();
  const localWarning = new Promise<string>((resolve) => {
    page.once('dialog', async (dialog) => {
      resolve(dialog.message());
      await dialog.dismiss();
    });
  });
  await page.getByRole('button', { name: 'Delete item' }).click();
  expect(await localWarning).toContain('from this device now');
  expect(await localWarning).toContain('cannot be undone');
  await capture(page, '07-local-immediate-delete-boundary-en-light-390.png');
  await page.getByRole('button', { name: 'Close', exact: true }).click();
  const localDownload = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export Portable ZIP' }).click();
  const localArchivePath = await (await localDownload).path();
  expect(localArchivePath).toBeTruthy();
  const restoredCollectionId = await restorePortable(context, await readFile(localArchivePath!));
  const restoredDeletedPage = await context.request.get(
    `${gatewayOrigin}/api/v1/collections/${restoredCollectionId}/items`,
    { params: { view: 'deleted' } },
  );
  expect(restoredDeletedPage.status()).toBe(200);
  const restoredDeletedItems = (await restoredDeletedPage.json()).items as Record<
    string,
    unknown
  >[];
  const restoredDeleted = restoredDeletedItems.find(
    (row) => row['name'] === 'My R3B physical model',
  );
  expect(restoredDeleted).toBeTruthy();
  expect(restoredDeleted?.['id']).not.toBe(itemId);
  expect(restoredDeleted?.['lifecycle_status']).toBe('owned');
  expect(restoredDeleted?.['visibility']).toBe('private');
  expect(restoredDeleted?.['deletion_generation_id']).not.toBe(
    secondDeleted.deletion_generation_id,
  );
  expect(restoredDeleted?.['primary_media_id']).toBeTruthy();

  await page.goto(
    `${russianOrigin}/collections?collection=${sourceCollectionId}&section=deleted&sort=name&direction=asc&page=1&view=gallery`,
  );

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

async function ownerItem(context: BrowserContext, physicalItemId: string) {
  const response = await context.request.get(`${gatewayOrigin}/api/v1/items/${physicalItemId}`);
  expect(response.status()).toBe(200);
  return (await response.json()) as Record<string, unknown>;
}

async function waitForPersonalPhoto(context: BrowserContext, physicalItemId: string) {
  await expect
    .poll(async () => (await ownerItem(context, physicalItemId))['personal_media_state'], {
      timeout: 90_000,
    })
    .toBe('ready');
  return ownerItem(context, physicalItemId);
}

async function personalMediaBytes(context: BrowserContext, mediaId: string): Promise<Buffer> {
  const grant = await context.request.get(
    `${gatewayOrigin}/api/v1/media/${mediaId}/read-grant?kind=detail`,
  );
  expect(grant.status()).toBe(200);
  const delivered = await context.request.get(String((await grant.json()).url));
  expect(delivered.status()).toBe(200);
  return delivered.body();
}

async function createPortableExport(
  context: BrowserContext,
  collectionId: string,
): Promise<Buffer> {
  const created = await context.request.post(`${gatewayOrigin}/api/v1/exports`, {
    headers: await unsafeHeaders(context),
    data: {
      scope: 'collection',
      collection_id: collectionId,
      output_kind: 'portable_backup',
      locale: 'en',
    },
  });
  expect(created.status()).toBe(201);
  const exportId = String((await created.json()).id);
  await waitForStatus(context, `/api/v1/exports/${exportId}`, ['ready']);
  const grant = await context.request.post(
    `${gatewayOrigin}/api/v1/exports/${exportId}/download-grant`,
    { headers: await unsafeHeaders(context), data: {} },
  );
  expect(grant.status()).toBe(200);
  const downloaded = await context.request.get(String((await grant.json()).url));
  expect(downloaded.status()).toBe(200);
  return downloaded.body();
}

async function restorePortable(context: BrowserContext, archive: Buffer): Promise<string> {
  const created = await context.request.post(`${gatewayOrigin}/api/v1/restores`, {
    headers: await unsafeHeaders(context),
    data: { filename: 'r4b1-local-edited-portable-v1.3.zip' },
  });
  expect(created.status()).toBe(201);
  const intent = await created.json();
  const uploaded = await context.request.post(String(intent.upload.url), {
    multipart: {
      ...intent.upload.fields,
      file: {
        name: 'r4b1-local-edited-portable-v1.3.zip',
        mimeType: 'application/zip',
        buffer: archive,
      },
    },
  });
  expect([200, 204]).toContain(uploaded.status());
  const restoreId = String(intent.job.id);
  const finalized = await context.request.post(
    `${gatewayOrigin}/api/v1/restores/${restoreId}/finalize`,
    { headers: await unsafeHeaders(context), data: {} },
  );
  expect(finalized.status()).toBe(200);
  const ready = await waitForStatus(context, `/api/v1/restores/${restoreId}`, ['ready_to_apply']);
  const applied = await context.request.post(
    `${gatewayOrigin}/api/v1/restores/${restoreId}/apply`,
    {
      headers: await unsafeHeaders(context),
      data: { source_sha256: ready['source_sha256'], collection_name: null },
    },
  );
  expect(applied.status()).toBe(200);
  const completed = await waitForStatus(context, `/api/v1/restores/${restoreId}`, ['completed']);
  const result = completed['result'] as Record<string, unknown>;
  return String((result['collection_ids'] as unknown[])[0]);
}

async function waitForStatus(
  context: BrowserContext,
  path: string,
  expected: string[],
): Promise<Record<string, unknown>> {
  let current: Record<string, unknown> = {};
  await expect
    .poll(
      async () => {
        const response = await context.request.get(`${gatewayOrigin}${path}`);
        expect(response.status()).toBe(200);
        current = (await response.json()) as Record<string, unknown>;
        return String(current['status']);
      },
      { timeout: 90_000 },
    )
    .toBe(expected[0]);
  return current;
}

async function syntheticPng(page: Page): Promise<Buffer> {
  const dataUrl = await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 960;
    canvas.height = 720;
    const context = canvas.getContext('2d');
    if (!context) throw new Error('Canvas unavailable');
    const gradient = context.createLinearGradient(0, 0, canvas.width, canvas.height);
    gradient.addColorStop(0, '#264d5d');
    gradient.addColorStop(1, '#bd664b');
    context.fillStyle = gradient;
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.fillStyle = '#fffaf0';
    context.font = 'bold 52px sans-serif';
    context.textAlign = 'center';
    context.fillText('R4B.1 PRIVATE PHOTO', canvas.width / 2, canvas.height / 2);
    return canvas.toDataURL('image/png');
  });
  return Buffer.from(dataUrl.split(',')[1] ?? '', 'base64');
}

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  await page.evaluate((value) => {
    localStorage.setItem('oma-verstas.theme', value);
    document.documentElement.setAttribute('data-theme', value);
  }, theme);
  await settleVisualState(page);
}

async function settleVisualState(page: Page): Promise<void> {
  await page.evaluate(async () => {
    const finiteAnimations = document.getAnimations().filter((animation) => {
      const timing = animation.effect?.getComputedTiming();
      return timing !== undefined && Number.isFinite(Number(timing.endTime));
    });
    await Promise.all(finiteAnimations.map((animation) => animation.finished.catch(() => {})));
    await new Promise<void>((resolve) => {
      requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
    });
  });
}

async function expectSettledEnabledControl(page: Page, control: Locator, theme: 'light' | 'dark') {
  await settleVisualState(page);
  const styles = await control.evaluate((element) => {
    const button = element as HTMLButtonElement;
    const computed = getComputedStyle(button);
    return {
      theme: document.documentElement.getAttribute('data-theme'),
      disabled: button.disabled,
      focusVisible: button.matches(':focus-visible'),
      opacity: computed.opacity,
      color: computed.color,
      backgroundColor: computed.backgroundColor,
      borderColor: computed.borderColor,
      outlineStyle: computed.outlineStyle,
      outlineWidth: computed.outlineWidth,
      outlineColor: computed.outlineColor,
      boxShadow: computed.boxShadow,
    };
  });
  expect(styles.theme).toBe(theme);
  expect(styles.disabled).toBe(false);
  expect(styles.opacity).toBe('1');
  expect(styles.focusVisible).toBe(true);
  expect(styles.color).not.toBe(styles.backgroundColor);
  expect(styles.backgroundColor).not.toBe('rgba(0, 0, 0, 0)');
  expect(styles.outlineStyle).not.toBe('none');
  expect(Number.parseFloat(styles.outlineWidth)).toBeGreaterThanOrEqual(2);
  return styles;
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
  await settleVisualState(page);
  await mkdir(evidenceDirectory, { recursive: true });
  await page.screenshot({ path: join(evidenceDirectory, filename), fullPage: false });
}
