import { BrowserContext, expect, Page, test } from '@playwright/test';
import { mkdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r3b-owner@example.com';
const password = 'bounded R3B browser passphrase';
const defaultCollectionId = '73b00000-0000-4000-8000-000000000002';
const evidenceDirectory = process.env['SMC_R3D1_EVIDENCE_DIR'];

interface TransferStatusPayload {
  status: string;
  error_code?: string | null;
  source_sha256?: string | null;
  result?: { collection_ids?: string[] };
}

test.skip(
  process.env['SMC_R3D1_REAL_NAVIGATOR'] !== '1',
  'requires the guarded isolated R3D.1 real-API fixture',
);

test('navigator replay, truthful filters, layout and Portable interop remain coherent', async ({
  context,
  page,
}) => {
  test.setTimeout(300_000);
  page.setDefaultTimeout(20_000);
  await login(context);
  const fixture = await seedNavigator(context);
  const listRequests: string[] = [];
  page.on('request', (request) => {
    if (/\/api\/v1\/collections\/[^/]+\/items\?/u.test(request.url())) {
      listRequests.push(request.url());
    }
  });

  const sharedState = '&section=collection&sort=name&direction=asc&page=1&view=gallery';
  const aUrl =
    `${englishOrigin}/collections?collection=${defaultCollectionId}` +
    `&category_id=${fixture.categoryA}&q=R3D1%20history%20A${sharedState}`;
  const bUrl =
    `${englishOrigin}/collections?collection=${fixture.collectionB}` +
    `&category_id=${fixture.categoryB}&q=R3D1%20history%20B${sharedState}`;
  await page.goto(aUrl);
  await expect(page.getByRole('link', { name: 'R3D1 history A', exact: true })).toBeVisible();
  await page.goto(bUrl);
  await expect(page.getByRole('link', { name: 'R3D1 history B', exact: true })).toBeVisible();
  listRequests.length = 0;
  await page.goBack();
  await expect(page.getByRole('link', { name: 'R3D1 history A', exact: true })).toBeVisible();
  expect(lastListRequest(listRequests)).toContain(`/collections/${defaultCollectionId}/items?`);
  expect(lastListRequest(listRequests)).toContain(`category_id=${fixture.categoryA}`);
  expect(lastListRequest(listRequests)).not.toContain('R3D1%20history%20B');
  listRequests.length = 0;
  await page.goForward();
  await expect(page.getByRole('link', { name: 'R3D1 history B', exact: true })).toBeVisible();
  expect(lastListRequest(listRequests)).toContain(`/collections/${fixture.collectionB}/items?`);
  expect(lastListRequest(listRequests)).toContain(`category_id=${fixture.categoryB}`);

  await page.goto(
    `${englishOrigin}/collections?collection=${defaultCollectionId}` +
      '&section=collection&q=R3D1%20history%20A&sort=name&direction=asc&page=1&view=gallery',
  );
  await page.getByRole('link', { name: 'R3D1 history A', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'R3D1 history A' })).toBeVisible();
  await page
    .getByRole('link', { name: /Collections/u })
    .first()
    .click();
  await expect(page.getByRole('link', { name: 'R3D1 history A', exact: true })).toBeVisible();
  await setHoldingRole(context, fixture.historyA, 'duplicate');
  await page.getByRole('link', { name: 'R3D1 history A', exact: true }).click();
  await page.reload();
  await page.getByRole('link', { name: 'R3B ordinary collection', exact: true }).click();
  await expect(page).toHaveURL(/section=duplicate/u);
  await expect(page.getByRole('link', { name: 'R3D1 history A', exact: true })).toBeVisible();

  await page.goto(
    `${englishOrigin}/collections?collection=${defaultCollectionId}&section=collection` +
      '&q=R3D1%20absence&acquisition_state=missing&acquisition_date_state=missing' +
      '&seller_state=missing&price_state=missing&sort=seller&direction=asc&page=1&view=gallery',
  );
  await expect(page.getByRole('link', { name: 'R3D1 absence', exact: true })).toBeVisible();
  await expect(page).toHaveURL(/acquisition_date_state=missing/u);
  await expect(page).toHaveURL(/sort=seller/u);

  await page.goto(
    `${englishOrigin}/collections?collection=${defaultCollectionId}&section=collection` +
      '&q=R3D1%20priced&sort=created_at&direction=desc&page=1&view=gallery',
  );
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(page.url().replace('/en/', '/ru/'));
  await setTheme(page, 'dark');
  const filters = page.locator('details.filters');
  await expect(filters).not.toHaveAttribute('open', '');
  await page.getByLabel('Сортировка').selectOption('acquisition_price');
  await expect(filters).toHaveAttribute('open', '');
  await expect(page.getByRole('alert')).toContainText('валют');
  await expect(page.getByLabel('Валюта для фильтра по цене')).toBeFocused();
  await expect(page.getByLabel('Сортировка')).toHaveValue('created_at');
  await expectNoOverflow(page);
  await capture(page, '03-price-sort-recovery-ru-dark-320.png');
  await page.getByLabel('Валюта для фильтра по цене').fill('RUB');
  await page.getByRole('button', { name: 'Применить фильтры' }).click();
  await page.getByLabel('Сортировка').selectOption('acquisition_price');
  await expect(page).toHaveURL(/price_currency=RUB/u);
  await expect(page).toHaveURL(/sort=acquisition_price/u);
  await expect(page).toHaveURL(/direction=desc/u);
  const pricedLinks = page.locator('[data-collection-item-link]');
  await expect(pricedLinks).toHaveCount(2);
  const pricedNames = await pricedLinks.evaluateAll((links) =>
    links.map((link) => link.textContent?.trim()),
  );
  expect(pricedNames).toEqual(['R3D1 priced hundred', 'R3D1 priced ten']);
  await page.setViewportSize({ width: 390, height: 844 });
  await setTheme(page, 'light');
  await page.locator('.result-count').scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '04-applied-price-order-ru-light-390.png');

  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto(
    `${englishOrigin}/collections?collection=${defaultCollectionId}&section=collection` +
      '&sort=name&direction=asc&page=1&view=gallery',
  );
  await setTheme(page, 'light');
  await page.getByText('Filters', { exact: true }).click();
  await assertFilterGeometry(page);
  await capture(page, '01-expanded-filters-en-light-1440.png');
  await page.setViewportSize({ width: 768, height: 900 });
  await setTheme(page, 'dark');
  await assertFilterGeometry(page);
  await capture(page, '02-expanded-filters-en-dark-768.png');

  const serverArchive = await createPortableExport(context, fixture.collectionB);
  await page.goto(`${englishOrigin}/collections/local`);
  await page.getByText('Restore Portable ZIP on this device', { exact: true }).click();
  await page.locator('input[type=file][accept*="zip"]').setInputFiles({
    name: 'server-portable-v1.3.zip',
    mimeType: 'application/zip',
    buffer: serverArchive,
  });
  await expect(page.getByText('Verified preview')).toBeVisible();
  await page.getByRole('button', { name: 'Create these local collections' }).click();
  await page.getByRole('button', { name: /R3D1 portable bridge/u }).click();
  await expect(page.locator('#local-issue-number')).toHaveValue('01A');
  await page.locator('#local-issue-number').fill('01A-LOCAL');
  await page.getByRole('button', { name: 'Save item' }).click();
  await expect(page.getByText('Item saved locally.')).toBeVisible();
  await page.reload();
  await page.getByRole('button', { name: /R3D1 portable bridge/u }).click();
  await expect(page.locator('#local-issue-number')).toHaveValue('01A-LOCAL');
  await page.getByRole('button', { name: 'Close' }).click();
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export Portable ZIP' }).click();
  const download = await downloadPromise;
  const localArchivePath = await download.path();
  expect(localArchivePath).toBeTruthy();
  const localArchive = await readFile(localArchivePath!);
  const restoredCollectionId = await restorePortable(context, localArchive);
  const restoredItems = await listItems(context, restoredCollectionId);
  expect(
    restoredItems.find((item) => item['name'] === 'R3D1 portable bridge')?.['issue_number'],
  ).toBe('01A-LOCAL');
});

async function seedNavigator(context: BrowserContext): Promise<{
  collectionB: string;
  categoryA: string;
  categoryB: string;
  historyA: string;
}> {
  const headers = await unsafeHeaders(context);
  const collectionResponse = await context.request.post(`${gatewayOrigin}/api/v1/collections`, {
    headers,
    data: { name: 'R3D1 second collection', description: 'Synthetic navigator target' },
  });
  expect(collectionResponse.status()).toBe(201);
  const collectionB = String((await collectionResponse.json()).id);
  const categoryA = await createCategory(context, defaultCollectionId, 'R3D1 Category A');
  const categoryB = await createCategory(context, collectionB, 'R3D1 Category B');
  const historyA = await createItem(context, defaultCollectionId, {
    name: 'R3D1 history A',
    category_id: categoryA,
    issue_number: 'A-01',
  });
  await createItem(context, collectionB, {
    name: 'R3D1 history B',
    category_id: categoryB,
    issue_number: 'B-01',
  });
  await createItem(context, defaultCollectionId, { name: 'R3D1 absence' });
  const pricedTen = await createItem(context, defaultCollectionId, { name: 'R3D1 priced ten' });
  const pricedHundred = await createItem(context, defaultCollectionId, {
    name: 'R3D1 priced hundred',
  });
  await putAcquisition(context, pricedTen, '10');
  await putAcquisition(context, pricedHundred, '100');
  await createItem(context, collectionB, {
    name: 'R3D1 portable bridge',
    issue_number: '01A',
  });
  return { collectionB, categoryA, categoryB, historyA };
}

async function createCategory(
  context: BrowserContext,
  collectionId: string,
  name: string,
): Promise<string> {
  const response = await context.request.post(
    `${gatewayOrigin}/api/v1/collections/${collectionId}/categories`,
    { headers: await unsafeHeaders(context), data: { name, sort_order: 0 } },
  );
  expect(response.status()).toBe(201);
  return String((await response.json()).id);
}

async function createItem(
  context: BrowserContext,
  collectionId: string,
  body: Record<string, unknown>,
): Promise<string> {
  const response = await context.request.post(
    `${gatewayOrigin}/api/v1/collections/${collectionId}/items`,
    { headers: await unsafeHeaders(context), data: body },
  );
  expect(response.status()).toBe(201);
  return String((await response.json()).id);
}

async function putAcquisition(
  context: BrowserContext,
  itemId: string,
  price: string,
): Promise<void> {
  const response = await context.request.put(
    `${gatewayOrigin}/api/v1/items/${itemId}/acquisition`,
    {
      headers: await unsafeHeaders(context),
      data: {
        acquisition_type: 'purchase',
        date: { start: '2024-01-01', end: null, precision: 'exact_day', display_text: null },
        seller_name: 'R3D1 Seller',
        source: 'Synthetic R3D.1 acceptance fixture',
        price,
        currency: 'RUB',
        notes: null,
      },
    },
  );
  expect(response.status()).toBe(200);
}

async function setHoldingRole(
  context: BrowserContext,
  itemId: string,
  holdingRole: 'collection' | 'duplicate',
): Promise<void> {
  const response = await context.request.post(
    `${gatewayOrigin}/api/v1/items/${itemId}/holding-role`,
    {
      headers: await unsafeHeaders(context),
      data: { holding_role: holdingRole },
    },
  );
  expect(response.status()).toBe(200);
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
  const body = await grant.json();
  const downloaded = await context.request.get(String(body.url));
  expect(downloaded.status()).toBe(200);
  return downloaded.body();
}

async function restorePortable(context: BrowserContext, archive: Buffer): Promise<string> {
  const created = await context.request.post(`${gatewayOrigin}/api/v1/restores`, {
    headers: await unsafeHeaders(context),
    data: { filename: 'local-edited-portable-v1.3.zip' },
  });
  expect(created.status()).toBe(201);
  const intent = await created.json();
  const multipart: Record<string, string | { name: string; mimeType: string; buffer: Buffer }> = {
    ...intent.upload.fields,
    file: {
      name: 'local-edited-portable-v1.3.zip',
      mimeType: 'application/zip',
      buffer: archive,
    },
  };
  const uploaded = await context.request.post(String(intent.upload.url), { multipart });
  expect([200, 204]).toContain(uploaded.status());
  const restoreId = String(intent.job.id);
  const finalized = await context.request.post(
    `${gatewayOrigin}/api/v1/restores/${restoreId}/finalize`,
    { headers: await unsafeHeaders(context), data: {} },
  );
  expect(finalized.status()).toBe(200);
  const ready = await waitForStatus(context, `/api/v1/restores/${restoreId}`, ['ready_to_apply']);
  expect(ready.source_sha256).toMatch(/^[0-9a-f]{64}$/u);
  const applied = await context.request.post(
    `${gatewayOrigin}/api/v1/restores/${restoreId}/apply`,
    {
      headers: await unsafeHeaders(context),
      data: { source_sha256: ready.source_sha256, collection_name: null },
    },
  );
  expect(applied.status()).toBe(200);
  const completed = await waitForStatus(context, `/api/v1/restores/${restoreId}`, ['completed']);
  expect(completed.result?.collection_ids?.[0]).toBeTruthy();
  return String(completed.result?.collection_ids?.[0]);
}

async function waitForStatus(
  context: BrowserContext,
  path: string,
  expected: string[],
): Promise<TransferStatusPayload> {
  for (let attempt = 0; attempt < 120; attempt += 1) {
    const response = await context.request.get(`${gatewayOrigin}${path}`);
    expect(response.status()).toBe(200);
    const payload = (await response.json()) as TransferStatusPayload;
    if (expected.includes(String(payload.status))) return payload;
    if (payload.status === 'failed') throw new Error(`transfer failed: ${payload.error_code}`);
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`transfer did not settle: ${path}`);
}

async function listItems(
  context: BrowserContext,
  collectionId: string,
): Promise<Record<string, unknown>[]> {
  const response = await context.request.get(
    `${gatewayOrigin}/api/v1/collections/${collectionId}/items?page_size=100`,
  );
  expect(response.status()).toBe(200);
  return (await response.json()).items;
}

async function login(context: BrowserContext): Promise<void> {
  const csrf = await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`);
  expect(csrf.status()).toBe(200);
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email: ownerEmail, password },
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

function lastListRequest(requests: string[]): string {
  expect(requests.length).toBeGreaterThan(0);
  return requests.at(-1) ?? '';
}

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  await page.evaluate((value) => {
    localStorage.setItem('oma-verstas.theme', value);
    document.documentElement.setAttribute('data-theme', value);
  }, theme);
}

async function assertFilterGeometry(page: Page): Promise<void> {
  await expectNoOverflow(page);
  const violations = await page.locator('.filter-grid').evaluate((grid) => {
    const boundary = grid.getBoundingClientRect();
    return [...grid.querySelectorAll('input, select, fieldset, button')]
      .filter((element) => (element as HTMLElement).offsetParent !== null)
      .map((element) => ({
        id: element.id || element.tagName,
        rect: element.getBoundingClientRect(),
      }))
      .filter(({ rect }) => rect.left < boundary.left - 1 || rect.right > boundary.right + 1)
      .map(({ id }) => id);
  });
  expect(violations).toEqual([]);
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
