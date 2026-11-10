import { BrowserContext, expect, Page, Request, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r3b-owner@example.com';
const password = 'bounded R3B browser passphrase';
const defaultCollectionId = '73b00000-0000-4000-8000-000000000002';
const foreignCollectionId = '73b00000-0000-4000-8000-000000000004';
const evidenceDirectory = process.env['SMC_R3F_EVIDENCE_DIR'];

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R3F_REAL_ANALYTICS'] !== '1',
  'requires the guarded isolated R3F real-API fixture',
);

test('owner applies one, selected, and All Analytics scopes with durable URL state', async ({
  context,
  page,
  request,
}) => {
  test.setTimeout(300_000);
  page.setDefaultTimeout(20_000);
  await login(context);
  const fixture = await seedAnalytics(context);

  const guest = await request.get(`${gatewayOrigin}/api/v1/analytics/summary?scope=all`);
  expect(guest.status()).toBe(401);
  await assertApiPopulation(context, fixture);

  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto(`${englishOrigin}/analytics`);
  await setTheme(page, 'light');
  await expect(page.getByRole('heading', { name: 'Analytics' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3F Collection C model' })).toBeVisible();
  await expectNoOverflow(page);

  await openScopeChooser(page);
  await page.locator('input[name="analyticsScopeDraft"][value="collection"]').check();
  await page.locator('#analytics-collection').selectOption(fixture.secondCollectionId);
  await applyScope(page);
  await expect(page).toHaveURL(/scope=collection/u);
  expect(new URL(page.url()).searchParams.getAll('collection')).toEqual([
    fixture.secondCollectionId,
  ]);
  await expect(page.getByRole('link', { name: 'R3F Collection B model' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3F Collection A model' })).toHaveCount(0);
  await expect(page.getByText('25 EUR', { exact: true })).toBeVisible();

  await page.locator('#analytics-period').selectOption('month');
  await page.locator('#valuation-scope').selectOption('owned');
  await openScopeChooser(page);
  await page.locator('input[name="analyticsScopeDraft"][value="selected"]').check();
  await page.locator(`[data-collection-id="${defaultCollectionId}"]`).check();
  await page.locator(`[data-collection-id="${fixture.secondCollectionId}"]`).check();
  await applyScope(page);
  await expect(page).toHaveURL(/scope=selected/u);
  await expect(page).toHaveURL(/period=month/u);
  await expect(page).toHaveURL(/valuation_scope=owned/u);
  expect(new URL(page.url()).searchParams.getAll('collection').sort()).toEqual(
    [defaultCollectionId, fixture.secondCollectionId].sort(),
  );
  await expect(page.getByRole('link', { name: 'R3F Collection A model' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3F Collection B model' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3F Collection C model' })).toHaveCount(0);
  await expect(page.getByText('100 RUB', { exact: true })).toBeVisible();
  await expect(page.getByText('25 EUR', { exact: true })).toBeVisible();
  await expect(page.getByText('2 collections selected', { exact: true })).toBeVisible();
  await expect(page.getByText('Monthly')).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '01-settings-first-selected-en-light-1440.png');

  await page.reload();
  await expect(page.getByText('2 collections selected', { exact: true })).toBeVisible();
  await expect(page.getByText('Monthly')).toBeVisible();

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(
    `${russianOrigin}/analytics?scope=collection&collection=${fixture.secondCollectionId}` +
      '&period=year&valuation_scope=curated',
  );
  await setTheme(page, 'dark');
  await page.setViewportSize({ width: 768, height: 900 });
  await expect(page.getByRole('heading', { name: 'Аналитика' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3F Collection B model' })).toBeVisible();
  await expectNoOverflow(page);

  await assertBackForward(page, fixture);
  await assertSettingsApplyWithUnavailableChoices(page, fixture);
  await assertObsoleteRequestFenced(page, fixture);
  await assertTransientRetry(page, fixture);
  await assertInvalidRecovery(page, fixture);
  await assertVisibleUnconfirmedValidation(page, fixture);
});

async function assertApiPopulation(
  context: BrowserContext,
  fixture: AnalyticsFixture,
): Promise<void> {
  const all = await context.request.get(
    `${gatewayOrigin}/api/v1/analytics/summary?scope=all&period=year&valuation_scope=owned`,
  );
  const selectedParams = new URLSearchParams([
    ['scope', 'selected'],
    ['collection_id', defaultCollectionId],
    ['collection_id', fixture.secondCollectionId],
    ['period', 'year'],
    ['valuation_scope', 'owned'],
  ]);
  const selected = await context.request.get(
    `${gatewayOrigin}/api/v1/analytics/summary?${selectedParams}`,
  );
  expect(all.status()).toBe(200);
  expect(selected.status()).toBe(200);
  const allPayload = await all.json();
  const selectedPayload = await selected.json();
  expect(selectedPayload.scope.collections.map((row: { id: string }) => row.id).sort()).toEqual(
    [defaultCollectionId, fixture.secondCollectionId].sort(),
  );
  expect(selectedPayload.acquisitions.purchase_spending).toEqual(
    expect.arrayContaining([
      expect.objectContaining({ currency: 'EUR', amount: '25.0000' }),
      expect.objectContaining({ currency: 'RUB', amount: '100.0000' }),
    ]),
  );
  expect(JSON.stringify(selectedPayload)).not.toContain('R3F Collection C model');
  expect(JSON.stringify(selectedPayload)).not.toContain('storage_key');

  const allIds = [defaultCollectionId, fixture.secondCollectionId, fixture.thirdCollectionId];
  const selectedAllParams = new URLSearchParams([
    ['scope', 'selected'],
    ...allIds.map((id) => ['collection_id', id] as [string, string]),
    ['period', 'year'],
    ['valuation_scope', 'owned'],
  ]);
  const selectedAll = await context.request.get(
    `${gatewayOrigin}/api/v1/analytics/summary?${selectedAllParams}`,
  );
  expect(selectedAll.status()).toBe(200);
  const selectedAllPayload = await selectedAll.json();
  expect(selectedAllPayload.overview.state).toEqual(allPayload.overview.state);
  expect(selectedAllPayload.overview.wishlist.active).toBeLessThan(
    allPayload.overview.wishlist.active,
  );

  const mixed = new URLSearchParams([
    ['scope', 'selected'],
    ['collection_id', defaultCollectionId],
    ['collection_id', foreignCollectionId],
  ]);
  const denied = await context.request.get(`${gatewayOrigin}/api/v1/analytics/summary?${mixed}`);
  expect(denied.status()).toBe(404);
  expect(await denied.text()).not.toContain('My Collection');
}

async function assertBackForward(page: Page, fixture: AnalyticsFixture): Promise<void> {
  const selectedUrl =
    `${englishOrigin}/analytics?scope=selected&collection=${defaultCollectionId}` +
    `&collection=${fixture.secondCollectionId}&period=year&valuation_scope=curated`;
  await page.goto(selectedUrl);
  await expect(page.getByText('2 collections selected', { exact: true })).toBeVisible();
  await openScopeChooser(page);
  await page.locator('input[name="analyticsScopeDraft"][value="all"]').check();
  await applyScope(page);
  await expect(page).toHaveURL(/scope=all/u);
  await expect(page.getByRole('link', { name: 'R3F Collection C model' })).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(/scope=selected/u);
  await expect(page.getByRole('link', { name: 'R3F Collection C model' })).toHaveCount(0);
  await page.goForward();
  await expect(page).toHaveURL(/scope=all/u);
  await expect(page.getByRole('link', { name: 'R3F Collection C model' })).toBeVisible();
}

async function assertObsoleteRequestFenced(page: Page, fixture: AnalyticsFixture): Promise<void> {
  await page.goto(
    `${englishOrigin}/analytics?scope=collection&collection=${fixture.secondCollectionId}` +
      '&period=year&valuation_scope=curated',
  );
  let releaseRequest: (() => void) | undefined;
  const release = new Promise<void>((resolve) => (releaseRequest = resolve));
  let interceptedResolve: ((request: Request) => void) | undefined;
  const intercepted = new Promise<Request>((resolve) => (interceptedResolve = resolve));
  await page.route('**/api/v1/analytics/summary?*', async (route) => {
    const url = new URL(route.request().url());
    if (
      url.searchParams.get('scope') === 'selected' &&
      url.searchParams.getAll('collection_id').length === 2
    ) {
      interceptedResolve?.(route.request());
      await release;
    }
    try {
      await route.continue();
    } catch {
      // Unsubscribing the obsolete XHR is an accepted terminal state.
    }
  });

  await openScopeChooser(page);
  await page.locator('input[name="analyticsScopeDraft"][value="selected"]').check();
  await page.locator(`[data-collection-id="${defaultCollectionId}"]`).check();
  await page.locator(`[data-collection-id="${fixture.secondCollectionId}"]`).check();
  await applyScope(page);
  const heldRequest = await intercepted;
  const terminal = requestTerminal(page, heldRequest);

  await openScopeChooser(page);
  await page.locator('input[name="analyticsScopeDraft"][value="all"]').check();
  await applyScope(page);
  await expect(page.getByRole('link', { name: 'R3F Collection C model' })).toBeVisible();
  releaseRequest?.();
  await terminal;
  await expect(page).toHaveURL(/scope=all/u);
  await expect(page.getByRole('link', { name: 'R3F Collection C model' })).toBeVisible();
  await page.unroute('**/api/v1/analytics/summary?*');

  await setTheme(page, 'light');
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoOverflow(page);
}

async function assertSettingsApplyWithUnavailableChoices(
  page: Page,
  fixture: AnalyticsFixture,
): Promise<void> {
  let releaseChoices: (() => void) | undefined;
  const release = new Promise<void>((resolve) => (releaseChoices = resolve));
  let interceptedResolve: ((request: Request) => void) | undefined;
  const intercepted = new Promise<Request>((resolve) => (interceptedResolve = resolve));
  await page.route('**/api/v1/collections', async (route) => {
    interceptedResolve?.(route.request());
    await release;
    await route.fulfill({ status: 503, contentType: 'application/json', body: '{}' });
  });

  const selectedUrl =
    `${englishOrigin}/analytics?scope=selected&collection=${defaultCollectionId}` +
    `&collection=${fixture.secondCollectionId}&period=year&valuation_scope=curated`;
  await page.goto(selectedUrl);
  const heldRequest = await intercepted;
  const terminal = requestTerminal(page, heldRequest);
  await expect(page.getByText('2 collections selected', { exact: true })).toBeVisible();

  await page.locator('#analytics-period').selectOption('month');
  await page.locator('#valuation-scope').selectOption('owned');
  await applyFilters(page);
  await expect(page).toHaveURL(/scope=selected/u);
  await expect(page).toHaveURL(/period=month/u);
  await expect(page).toHaveURL(/valuation_scope=owned/u);
  await expect(page.getByText('Monthly')).toBeVisible();
  await expect(page.getByText('2 collections selected', { exact: true })).toBeVisible();

  releaseChoices?.();
  await terminal;
  const choicesAlert = page
    .getByRole('alert')
    .filter({ hasText: 'Could not load collection choices' });
  await expect(choicesAlert).toBeVisible();
  await openScopeChooser(page);
  await page.unroute('**/api/v1/collections');
  await choicesAlert.getByRole('button', { name: 'Try again' }).click();
  await expect(page.locator(`[data-collection-id="${defaultCollectionId}"]`)).toBeChecked();
  await expect(page.locator(`[data-collection-id="${fixture.secondCollectionId}"]`)).toBeChecked();
  await expect(page.locator('#analytics-period')).toHaveValue('month');
  await expect(page.locator('#valuation-scope')).toHaveValue('owned');
  await page.locator('#analytics-scope-chooser').getByRole('button', { name: 'Cancel' }).click();
}

async function assertTransientRetry(page: Page, fixture: AnalyticsFixture): Promise<void> {
  const initialUrl =
    `${englishOrigin}/analytics?scope=selected&collection=${defaultCollectionId}` +
    `&collection=${fixture.secondCollectionId}&period=year&valuation_scope=curated`;
  await page.goto(initialUrl);
  await expect(page.getByText('2 collections selected', { exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3F Collection B model' })).toBeVisible();

  let targetFailureDelivered = false;
  const transientPattern = '**/api/v1/analytics/summary**';
  await page.route(transientPattern, async (route) => {
    const requestUrl = new URL(route.request().url());
    const isTargetRequest =
      requestUrl.searchParams.get('scope') === 'selected' &&
      JSON.stringify(requestUrl.searchParams.getAll('collection_id').sort()) ===
        JSON.stringify([defaultCollectionId, fixture.secondCollectionId].sort()) &&
      requestUrl.searchParams.get('period') === 'month' &&
      requestUrl.searchParams.get('valuation_scope') === 'owned';
    if (isTargetRequest && !targetFailureDelivered) {
      targetFailureDelivered = true;
      await route.fulfill({ status: 503, contentType: 'application/json', body: '{}' });
      return;
    }
    await route.continue();
  });
  await page.locator('#analytics-period').selectOption('month');
  await page.locator('#valuation-scope').selectOption('owned');
  await applyFilters(page);
  const alert = page.getByRole('alert').filter({ hasText: 'Could not load analytics' });
  await expect(alert).toBeVisible();
  expect(targetFailureDelivered).toBe(true);
  const failedUrl = new URL(page.url());
  expect(failedUrl.searchParams.get('scope')).toBe('selected');
  expect(failedUrl.searchParams.getAll('collection').sort()).toEqual(
    [defaultCollectionId, fixture.secondCollectionId].sort(),
  );
  expect(failedUrl.searchParams.get('period')).toBe('month');
  expect(failedUrl.searchParams.get('valuation_scope')).toBe('owned');
  await alert.getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByText('2 collections selected', { exact: true })).toBeVisible();
  await expect(page).toHaveURL(/period=month/u);
  await expect(page).toHaveURL(/valuation_scope=owned/u);
  await page.unroute(transientPattern);
}

async function assertInvalidRecovery(page: Page, fixture: AnalyticsFixture): Promise<void> {
  const invalid =
    `${russianOrigin}/analytics?scope=selected&collection=${foreignCollectionId}` +
    '&period=year&valuation_scope=curated';
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(invalid);
  await setTheme(page, 'dark');
  await page.setViewportSize({ width: 320, height: 760 });
  const alert = page.getByRole('alert').filter({ hasText: 'недоступен' });
  await expect(alert).toBeVisible();
  await expect(alert.getByRole('button', { name: 'Выберите коллекции' })).toBeVisible();
  expect(page.url()).toBe(invalid);
  await expectNoOverflow(page);

  await alert.getByRole('button', { name: 'Выберите коллекции' }).click();
  await page.locator('input[name="analyticsScopeDraft"][value="selected"]').check();
  await page.locator(`[data-collection-id="${defaultCollectionId}"]`).check();
  await page.locator(`[data-collection-id="${fixture.secondCollectionId}"]`).check();
  await page.locator('#analytics-scope-chooser').getByRole('button', { name: 'Применить' }).click();
  await expect(page).toHaveURL(/scope=selected/u);
  await expect(page.getByText('Выбрано коллекций: 2', { exact: true })).toBeVisible();
}

async function assertVisibleUnconfirmedValidation(
  page: Page,
  fixture: AnalyticsFixture,
): Promise<void> {
  await page.route('**/api/v1/collections', async (route) => {
    await route.fulfill({ status: 503, contentType: 'application/json', body: '{}' });
  });
  await page.route('**/api/v1/analytics/summary?*', async (route) => {
    await route.fulfill({ status: 503, contentType: 'application/json', body: '{}' });
  });
  const selectedUrl =
    `${russianOrigin}/analytics?scope=selected&collection=${defaultCollectionId}` +
    `&collection=${fixture.secondCollectionId}&period=year&valuation_scope=curated`;
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(selectedUrl);
  await setTheme(page, 'dark');
  await page.setViewportSize({ width: 320, height: 760 });
  await page.locator('#analytics-period').selectOption('month');
  await applyFilters(page);

  const validation = page
    .locator('form.analytics-filters')
    .getByRole('alert')
    .filter({ hasText: 'Данные о коллекциях недоступны' });
  await expect(validation).toBeVisible();
  expect(page.url()).toBe(selectedUrl);
  await expectNoOverflow(page);
  await capture(page, '02-unconfirmed-scope-validation-ru-dark-320.png');
  await page.unroute('**/api/v1/analytics/summary?*');
  await page.unroute('**/api/v1/collections');
}

interface AnalyticsFixture {
  secondCollectionId: string;
  thirdCollectionId: string;
}

async function seedAnalytics(context: BrowserContext): Promise<AnalyticsFixture> {
  const headers = await unsafeHeaders(context);
  const secondCollectionId = await createCollection(context, headers, 'R3F Collection B');
  const thirdCollectionId = await createCollection(context, headers, 'R3F Collection C');
  const firstItem = await createItem(
    context,
    headers,
    defaultCollectionId,
    'R3F Collection A model',
  );
  const secondItem = await createItem(
    context,
    headers,
    secondCollectionId,
    'R3F Collection B model',
  );
  const thirdItem = await createItem(context, headers, thirdCollectionId, 'R3F Collection C model');
  await putAcquisition(context, headers, firstItem, '100.0000', 'RUB', '2026-01-12');
  await putAcquisition(context, headers, secondItem, '25.0000', 'EUR', '2026-02-14');
  await putAcquisition(context, headers, thirdItem, '500.0000', 'USD', '2026-03-16');
  await addValuation(context, headers, firstItem, '150.0000', 'RUB');
  await addValuation(context, headers, secondItem, '35.0000', 'EUR');
  await createWishlist(context, headers, 'R3F targeted Wishlist', secondCollectionId);
  await createWishlist(context, headers, 'R3F untargeted Wishlist');
  return { secondCollectionId, thirdCollectionId };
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
): Promise<string> {
  const response = await context.request.post(
    `${gatewayOrigin}/api/v1/collections/${collectionId}/items`,
    { headers, data: { name, model_manufacturer: 'R3F Models', scale: '1:43' } },
  );
  expect(response.status()).toBe(201);
  return String((await response.json()).id);
}

async function putAcquisition(
  context: BrowserContext,
  headers: Record<string, string>,
  itemId: string,
  price: string,
  currency: string,
  day: string,
): Promise<void> {
  const response = await context.request.put(
    `${gatewayOrigin}/api/v1/items/${itemId}/acquisition`,
    {
      headers,
      data: {
        acquisition_type: 'purchase',
        date: { start: day, end: null, precision: 'exact_day', display_text: day },
        seller_name: `R3F ${currency} seller`,
        source: 'R3F isolated browser fixture',
        price,
        currency,
      },
    },
  );
  expect(response.status()).toBe(200);
}

async function addValuation(
  context: BrowserContext,
  headers: Record<string, string>,
  itemId: string,
  amount: string,
  currency: string,
): Promise<void> {
  const response = await context.request.post(
    `${gatewayOrigin}/api/v1/items/${itemId}/valuations`,
    {
      headers,
      data: {
        date: {
          start: '2026-10-30',
          end: null,
          precision: 'exact_day',
          display_text: '2026-10-30',
        },
        amount,
        currency,
        source: 'R3F isolated browser fixture',
      },
    },
  );
  expect(response.status()).toBe(201);
}

async function createWishlist(
  context: BrowserContext,
  headers: Record<string, string>,
  name: string,
  targetCollectionId?: string,
): Promise<void> {
  const response = await context.request.post(`${gatewayOrigin}/api/v1/wishlist`, {
    headers,
    data: {
      name,
      priority: 'normal',
      ...(targetCollectionId ? { target_collection_id: targetCollectionId } : {}),
    },
  });
  expect(response.status()).toBe(201);
}

async function openScopeChooser(page: Page): Promise<void> {
  await page
    .getByRole('button', { name: /Choose Collections|Выбрать коллекции/u })
    .first()
    .click();
  await expect(page.locator('#analytics-scope-chooser')).toBeVisible();
}

async function applyScope(page: Page): Promise<void> {
  await page.locator('#analytics-scope-chooser').getByRole('button', { name: 'Apply' }).click();
}

async function applyFilters(page: Page): Promise<void> {
  await page
    .locator('form.analytics-filters')
    .getByRole('button', { name: /Apply|Применить/u })
    .click();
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

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  const selector = page.locator(`.app-sidebar app-theme-selector [data-theme-choice="${theme}"]`);
  const mobileMenuButton = page.locator('#mobile-menu-button');
  if (!(await mobileMenuButton.isVisible())) {
    await selector.scrollIntoViewIfNeeded();
    await selector.click();
  } else {
    await mobileMenuButton.click();
    const mobileSelector = page.locator(
      `#mobile-navigation app-theme-selector [data-theme-choice="${theme}"]`,
    );
    await mobileSelector.click();
    await page.locator('#mobile-navigation .mobile-drawer-header .icon-button').click();
    await expect(page.locator('#mobile-navigation')).toHaveCount(0);
  }
  await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
}

async function expectNoOverflow(page: Page): Promise<void> {
  const dimensions = await page.evaluate(() => ({
    documentClient: document.documentElement.clientWidth,
    documentScroll: document.documentElement.scrollWidth,
    analyticsClient: document.querySelector<HTMLElement>('.analytics')?.clientWidth ?? 0,
    analyticsScroll: document.querySelector<HTMLElement>('.analytics')?.scrollWidth ?? 0,
  }));
  expect(dimensions.documentScroll).toBeLessThanOrEqual(dimensions.documentClient + 1);
  expect(dimensions.analyticsScroll).toBeLessThanOrEqual(dimensions.analyticsClient + 1);
}

async function capture(page: Page, filename: string): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.screenshot({ path: join(evidenceDirectory, filename), fullPage: false });
}
