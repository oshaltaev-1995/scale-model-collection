import { BrowserContext, expect, Page, Request, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r3b-owner@example.com';
const password = 'bounded R3B browser passphrase';
const defaultCollectionId = '73b00000-0000-4000-8000-000000000002';
const foreignCollectionId = '73b00000-0000-4000-8000-000000000004';
const evidenceDirectory = process.env['SMC_R3E_EVIDENCE_DIR'];

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R3E_REAL_NAVIGATOR'] !== '1',
  'requires the guarded isolated R3E real-API fixture',
);

test('ordinary owner moves from one to selected to All and retains truthful navigation', async ({
  context,
  page,
  request,
}) => {
  test.setTimeout(300_000);
  page.setDefaultTimeout(20_000);
  await login(context);
  const fixture = await seedNavigator(context);
  const baseQuery =
    '&section=collection&q=R3E%20browser&sort=model_number&direction=asc&page=1&view=gallery';

  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto(`${englishOrigin}/collections?collection=${defaultCollectionId}${baseQuery}`);
  await setTheme(page, 'light');
  await expect(page.getByRole('link', { name: 'R3E browser A2', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3E browser A20', exact: true })).toHaveCount(0);
  await page
    .locator('#collection')
    .getByRole('button', { name: 'Choose Collections', exact: true })
    .click();
  await expect(page.getByRole('heading', { name: 'Choose Collections' })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '01-scope-chooser-en-light-1440.png');

  const secondChoice = page.locator(`[data-collection-id="${fixture.secondCollectionId}"]`);
  await secondChoice.check();
  await page.getByRole('button', { name: 'Apply scope' }).click();
  await expect(page.getByRole('link', { name: 'R3E browser A2', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3E browser A20', exact: true })).toBeVisible();
  await expect(page.getByText('R3E second collection', { exact: true })).toBeVisible();
  await expect(page).toHaveURL(/scope=selected/u);
  expect(new URL(page.url()).searchParams.getAll('collection').sort()).toEqual(
    [defaultCollectionId, fixture.secondCollectionId].sort(),
  );
  expect(await itemNames(page)).toEqual(['R3E browser A2', 'R3E browser A20']);
  await page.setViewportSize({ width: 768, height: 900 });
  await setTheme(page, 'dark');
  await expectNoOverflow(page);
  await capture(page, '02-selected-two-en-dark-768.png');

  await page
    .locator('#collection')
    .getByRole('button', { name: 'Choose Collections', exact: true })
    .click();
  await page.locator('input[name="scopeMode"][value="all"]').check();
  await page.getByRole('button', { name: 'Apply scope' }).click();
  await expect(page.getByRole('link', { name: 'R3E browser A200', exact: true })).toBeVisible();
  expect(await itemNames(page)).toEqual(['R3E browser A2', 'R3E browser A20', 'R3E browser A200']);
  await expect(page).toHaveURL(/scope=all/u);
  expect(new URL(page.url()).searchParams.has('collection')).toBe(false);

  await page.goBack();
  await expect(page).toHaveURL(/scope=selected/u);
  await expect(page.getByRole('link', { name: 'R3E browser A20', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3E browser A200', exact: true })).toHaveCount(0);
  await page.goForward();
  await expect(page).toHaveURL(/scope=all/u);
  await expect(page.getByRole('link', { name: 'R3E browser A200', exact: true })).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(page.url().replace(`${englishOrigin}/`, `${russianOrigin}/`));
  await setTheme(page, 'light');
  await expect(page.getByRole('heading', { name: 'Все коллекции' })).toBeVisible();
  await expect(
    page.locator('.collection-context').getByText('R3E archived collection', { exact: true }),
  ).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '03-all-collections-ru-light-390.png');

  await page.goto(
    `${englishOrigin}/collections?scope=selected&collection=${defaultCollectionId}` +
      `&collection=${fixture.secondCollectionId}${baseQuery}`,
  );
  await page.getByRole('link', { name: 'R3E browser A20', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'R3E browser A20' })).toBeVisible();
  await page.locator('a.back').click();
  await expect(page).toHaveURL(/scope=selected/u);
  expect(new URL(page.url()).searchParams.getAll('collection')).toHaveLength(2);
  await expect(page.getByRole('link', { name: 'R3E browser A2', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3E browser A20', exact: true })).toBeVisible();

  await page.getByRole('link', { name: 'R3E browser A20', exact: true }).click();
  await page.getByRole('link', { name: 'R3E second collection', exact: true }).click();
  await expect(page).toHaveURL(/scope=selected/u);
  expect(new URL(page.url()).searchParams.getAll('collection')).toEqual([
    fixture.secondCollectionId,
  ]);
  await expect(page.getByRole('link', { name: 'R3E browser A20', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3E browser A2', exact: true })).toHaveCount(0);

  const catalogueFallback = await context.request.get(
    `${gatewayOrigin}/api/v1/search/items?scope=selected` +
      `&collection_id=${defaultCollectionId}&q=My%20R3B%20physical%20model`,
  );
  expect(catalogueFallback.status()).toBe(200);
  const fallbackPayload = await catalogueFallback.json();
  expect(fallbackPayload.items).toHaveLength(1);
  expect(fallbackPayload.items[0].display_image.source).toBe('catalogue');
  expect(JSON.stringify(fallbackPayload)).not.toContain('storage_key');
  await page.goto(
    `${englishOrigin}/collections?collection=${defaultCollectionId}` +
      '&section=collection&q=My%20R3B%20physical%20model&sort=name&direction=asc&page=1&view=gallery',
  );
  const fallbackCard = page.locator('article').filter({
    has: page.getByRole('link', { name: 'My R3B physical model', exact: true }),
  });
  const fallbackImage = fallbackCard.locator('img');
  await expect(fallbackImage).toBeVisible();
  await expect
    .poll(() =>
      fallbackImage.evaluate((image: HTMLImageElement) => image.complete && image.naturalWidth),
    )
    .toBeGreaterThan(0);

  const mixedParams = new URLSearchParams([
    ['scope', 'selected'],
    ['collection_id', defaultCollectionId],
    ['collection_id', foreignCollectionId],
  ]);
  const mixedScope = await context.request.get(
    `${gatewayOrigin}/api/v1/search/items?${mixedParams}`,
  );
  expect(mixedScope.status()).toBe(404);
  expect(await mixedScope.text()).not.toContain('R3E browser A2');
  const emptySelectedScope = await context.request.get(
    `${gatewayOrigin}/api/v1/search/items?scope=selected`,
  );
  expect(emptySelectedScope.status()).toBe(422);
  const guestScope = await request.get(`${gatewayOrigin}/api/v1/search/items?scope=all`);
  expect(guestScope.status()).toBe(401);

  await assertInvalidScopeRecoveryAndMetadataBoundary(page, fixture);
  await assertInactiveCategoryHistory(page, fixture);
  await assertObsoleteSelectedResponseIsFenced(page, fixture, baseQuery);
  await assertRecoverableScopeError(page, baseQuery);
});

async function assertInvalidScopeRecoveryAndMetadataBoundary(
  page: Page,
  fixture: BrowserFixture,
): Promise<void> {
  const metadataPattern = `**/api/v1/collections/${defaultCollectionId}/categories`;
  let releaseMetadata: (() => void) | undefined;
  const release = new Promise<void>((resolve) => (releaseMetadata = resolve));
  let interceptedResolve: ((request: Request) => void) | undefined;
  const intercepted = new Promise<Request>((resolve) => (interceptedResolve = resolve));
  await page.route(metadataPattern, async (route) => {
    interceptedResolve?.(route.request());
    await release;
    try {
      await route.continue();
    } catch {
      // A cancelled route is an exact terminal outcome for the obsolete metadata read.
    }
  });

  await page.goto(
    `${englishOrigin}/collections?scope=selected&collection=${defaultCollectionId}` +
      `&section=collection&category_id=${fixture.inactiveCategoryId}&sort=name&direction=asc&page=1&view=gallery`,
  );
  const heldRequest = await intercepted;
  const terminal = requestTerminal(page, heldRequest);
  const invalidPath =
    `/collections?scope=all&collection=${defaultCollectionId}` +
    '&section=collection&sort=name&direction=asc&page=1&view=gallery';
  let invalidItemRequests = 0;
  const countInvalidItemRequest = (request: Request): void => {
    const url = new URL(request.url());
    if (
      url.pathname === '/api/v1/search/items' ||
      url.pathname === `/api/v1/collections/${defaultCollectionId}/items`
    )
      invalidItemRequests += 1;
  };
  page.on('request', countInvalidItemRequest);
  await page.evaluate((path) => {
    history.pushState({}, '', path);
    window.dispatchEvent(new PopStateEvent('popstate'));
  }, invalidPath);
  await expect(page).toHaveURL(new RegExp(`scope=all.*collection=${defaultCollectionId}`, 'u'));
  const alert = page
    .getByRole('alert')
    .filter({ hasText: 'requested Collection scope is invalid' });
  await expect(alert).toBeVisible();
  await expect(
    page.getByRole('link', { name: 'R3E retained inactive item', exact: true }),
  ).toHaveCount(0);
  const rejectedUrl = page.url();
  await expect(alert.getByRole('button', { name: 'Choose Collections' })).toBeVisible();
  await page.getByRole('button', { name: 'Refresh results' }).click();
  expect(page.url()).toBe(rejectedUrl);
  await expect(alert.getByRole('button', { name: 'Choose Collections' })).toBeVisible();
  await page.getByRole('button', { name: 'Clear', exact: true }).click();
  expect(page.url()).toBe(rejectedUrl);

  releaseMetadata?.();
  await terminal;
  expect(invalidItemRequests).toBe(0);
  expect(page.url()).toBe(rejectedUrl);
  await expect(alert).toBeVisible();
  page.off('request', countInvalidItemRequest);
  await page.unroute(metadataPattern);

  await page.setViewportSize({ width: 390, height: 844 });
  await setTheme(page, 'light');
  await alert.scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '05-invalid-scope-recovery-en-light-390.png');

  await alert.getByRole('button', { name: 'Choose Collections' }).click();
  const defaultChoice = page.locator(`[data-collection-id="${defaultCollectionId}"]`);
  if (!(await defaultChoice.isChecked())) await defaultChoice.check();
  await page.getByRole('button', { name: 'Apply scope' }).click();
  await expect(page).toHaveURL(/scope=selected/u);
  expect(new URL(page.url()).searchParams.getAll('collection')).toEqual([defaultCollectionId]);
  await expect(page.getByRole('link', { name: 'R3E browser A2', exact: true })).toBeVisible();
}

async function assertInactiveCategoryHistory(page: Page, fixture: BrowserFixture): Promise<void> {
  const filteredUrl =
    `${russianOrigin}/collections?scope=selected&collection=${defaultCollectionId}` +
    `&section=collection&category_id=${fixture.inactiveCategoryId}` +
    '&sort=name&direction=asc&page=1&view=gallery';
  const unfilteredUrl =
    `${russianOrigin}/collections?scope=selected&collection=${defaultCollectionId}` +
    '&section=collection&q=R3E%20browser&sort=name&direction=asc&page=1&view=gallery';
  await page.goto(filteredUrl);
  const retainedItem = page.getByRole('link', {
    name: 'R3E retained inactive item',
    exact: true,
  });
  await expect(retainedItem).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`category_id=${fixture.inactiveCategoryId}`, 'u'));
  await page.setViewportSize({ width: 390, height: 844 });
  await setTheme(page, 'dark');
  await retainedItem.scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '06-inactive-category-ru-dark-390.png');

  await page.goto(unfilteredUrl);
  await expect(page.getByRole('link', { name: 'R3E browser A2', exact: true })).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(new RegExp(`category_id=${fixture.inactiveCategoryId}`, 'u'));
  await expect(
    page.getByRole('link', { name: 'R3E retained inactive item', exact: true }),
  ).toBeVisible();
  await page.goForward();
  await expect(page).not.toHaveURL(new RegExp(`category_id=${fixture.inactiveCategoryId}`, 'u'));
  await expect(page.getByRole('link', { name: 'R3E browser A2', exact: true })).toBeVisible();
}

async function assertObsoleteSelectedResponseIsFenced(
  page: Page,
  fixture: BrowserFixture,
  baseQuery: string,
): Promise<void> {
  await page.goto(`${englishOrigin}/collections?collection=${defaultCollectionId}${baseQuery}`);
  let delayed = false;
  let releaseRequest: (() => void) | undefined;
  const release = new Promise<void>((resolve) => (releaseRequest = resolve));
  let interceptedResolve: ((request: Request) => void) | undefined;
  const intercepted = new Promise<Request>((resolve) => (interceptedResolve = resolve));
  await page.route('**/api/v1/search/items?*', async (route) => {
    const url = new URL(route.request().url());
    if (
      !delayed &&
      url.searchParams.get('scope') === 'selected' &&
      url.searchParams.getAll('collection_id').length === 2
    ) {
      delayed = true;
      interceptedResolve?.(route.request());
      await release;
    }
    try {
      await route.continue();
    } catch {
      // The old XHR may be cancelled when the applied scope changes.
    }
  });
  await page
    .locator('#collection')
    .getByRole('button', { name: 'Choose Collections', exact: true })
    .click();
  await page.locator(`[data-collection-id="${fixture.secondCollectionId}"]`).check();
  await page.getByRole('button', { name: 'Apply scope' }).click();
  const heldRequest = await intercepted;
  const terminal = requestTerminal(page, heldRequest);
  await page
    .locator('#collection')
    .getByRole('button', { name: 'Choose Collections', exact: true })
    .click();
  await page.locator('input[name="scopeMode"][value="all"]').check();
  await page.getByRole('button', { name: 'Apply scope' }).click();
  await expect(page.getByRole('link', { name: 'R3E browser A200', exact: true })).toBeVisible();
  releaseRequest?.();
  await terminal;
  await expect(page).toHaveURL(/scope=all/u);
  expect(await itemNames(page)).toEqual(['R3E browser A2', 'R3E browser A20', 'R3E browser A200']);
  await page.unroute('**/api/v1/search/items?*');
}

async function assertRecoverableScopeError(page: Page, baseQuery: string): Promise<void> {
  const itemSearchPattern = '**/api/v1/search/items**';
  await page.route(itemSearchPattern, async (route) =>
    route.fulfill({ status: 503, contentType: 'application/json', body: '{}' }),
  );
  await page.goto(`${russianOrigin}/collections?scope=all${baseQuery}`);
  await expect(page.getByRole('alert')).toContainText('Не удалось загрузить модели');
  await expect(page.getByRole('link', { name: 'R3E browser A2', exact: true })).toHaveCount(0);
  await page.setViewportSize({ width: 320, height: 760 });
  await setTheme(page, 'dark');
  await page.getByRole('alert').scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '04-recoverable-error-ru-dark-320.png');
  await page.unroute(itemSearchPattern);
  await page.getByRole('button', { name: 'Повторить' }).click();
  await expect(page.getByRole('link', { name: 'R3E browser A200', exact: true })).toBeVisible();
}

interface BrowserFixture {
  secondCollectionId: string;
  archivedCollectionId: string;
  inactiveCategoryId: string;
}

async function seedNavigator(context: BrowserContext): Promise<BrowserFixture> {
  const headers = await unsafeHeaders(context);
  const second = await createCollection(context, headers, 'R3E second collection');
  const archived = await createCollection(context, headers, 'R3E archived collection');
  await createItem(context, headers, defaultCollectionId, 'R3E browser A2', 'A2');
  await createItem(context, headers, second, 'R3E browser A20', 'A20');
  await createItem(context, headers, archived, 'R3E browser A200', 'A200');
  const inactiveCategoryId = await createCategory(
    context,
    headers,
    defaultCollectionId,
    'R3E retained inactive category',
  );
  await createItem(
    context,
    headers,
    defaultCollectionId,
    'R3E retained inactive item',
    'IC1',
    inactiveCategoryId,
  );
  const deactivated = await context.request.patch(
    `${gatewayOrigin}/api/v1/collections/${defaultCollectionId}/categories/${inactiveCategoryId}`,
    { headers, data: { is_active: false } },
  );
  expect(deactivated.status()).toBe(200);
  const archivedResponse = await context.request.post(
    `${gatewayOrigin}/api/v1/collections/${archived}/archive`,
    { headers, data: {} },
  );
  expect(archivedResponse.status()).toBe(200);
  return { secondCollectionId: second, archivedCollectionId: archived, inactiveCategoryId };
}

async function createCategory(
  context: BrowserContext,
  headers: Record<string, string>,
  collectionId: string,
  name: string,
): Promise<string> {
  const response = await context.request.post(
    `${gatewayOrigin}/api/v1/collections/${collectionId}/categories`,
    { headers, data: { name } },
  );
  expect(response.status()).toBe(201);
  return String((await response.json()).id);
}

async function createCollection(
  context: BrowserContext,
  headers: Record<string, string>,
  name: string,
): Promise<string> {
  const response = await context.request.post(`${gatewayOrigin}/api/v1/collections`, {
    headers,
    data: { name },
  });
  expect(response.status()).toBe(201);
  return String((await response.json()).id);
}

async function createItem(
  context: BrowserContext,
  headers: Record<string, string>,
  collectionId: string,
  name: string,
  modelNumber: string,
  categoryId?: string,
): Promise<string> {
  const response = await context.request.post(
    `${gatewayOrigin}/api/v1/collections/${collectionId}/items`,
    { headers, data: { name, model_number: modelNumber, category_id: categoryId } },
  );
  expect(response.status()).toBe(201);
  return String((await response.json()).id);
}

function requestTerminal(page: Page, expected: Request): Promise<'finished' | 'failed'> {
  return new Promise((resolve) => {
    const cleanup = (): void => {
      page.off('requestfinished', finished);
      page.off('requestfailed', failed);
    };
    const finished = (request: Request): void => {
      if (request !== expected) return;
      cleanup();
      resolve('finished');
    };
    const failed = (request: Request): void => {
      if (request !== expected) return;
      cleanup();
      resolve('failed');
    };
    page.on('requestfinished', finished);
    page.on('requestfailed', failed);
  });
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

async function itemNames(page: Page): Promise<string[]> {
  return page
    .locator('[data-collection-item-link]')
    .evaluateAll((links) => links.map((link) => link.textContent?.trim() ?? ''));
}

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  await page.evaluate((value) => {
    localStorage.setItem('oma-verstas.theme', value);
    document.documentElement.setAttribute('data-theme', value);
  }, theme);
}

async function expectNoOverflow(page: Page): Promise<void> {
  const dimensions = await page.evaluate(() => ({
    documentClient: document.documentElement.clientWidth,
    documentScroll: document.documentElement.scrollWidth,
    workspaceClient: document.querySelector<HTMLElement>('.workspace')?.clientWidth ?? 0,
    workspaceScroll: document.querySelector<HTMLElement>('.workspace')?.scrollWidth ?? 0,
  }));
  expect(dimensions.documentScroll).toBeLessThanOrEqual(dimensions.documentClient + 1);
  expect(dimensions.workspaceScroll).toBeLessThanOrEqual(dimensions.workspaceClient + 1);
}

async function capture(page: Page, filename: string): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.screenshot({ path: join(evidenceDirectory, filename), fullPage: false });
}
