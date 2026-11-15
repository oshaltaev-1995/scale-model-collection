import { BrowserContext, expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r3b-owner@example.com';
const password = 'bounded R3B browser passphrase';
const collectionId = '73b00000-0000-4000-8000-000000000002';
const evidenceDirectory = process.env['SMC_R3D_EVIDENCE_DIR'];

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R3D_REAL_NAVIGATOR'] !== '1',
  'requires the guarded isolated R3D real-API fixture',
);

test('ordinary owner filters one Collection and keeps canonical navigation state', async ({
  context,
  page,
}) => {
  test.setTimeout(240_000);
  page.setDefaultTimeout(20_000);
  await login(context);
  const created = await seedNavigatorItems(context);

  const listRequests: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes(`/api/v1/collections/${collectionId}/items?`)) {
      listRequests.push(request.url());
    }
  });

  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto(
    `${englishOrigin}/collections?collection=${collectionId}&section=collection` +
      '&sort=name&direction=asc&page=1&view=gallery',
  );
  await setTheme(page, 'light');
  await page.getByText('Filters', { exact: true }).click();
  await page.getByLabel('Exact issue number').fill('01');
  await page.getByLabel('Acquisition year').fill('2020');
  await expect(page.getByLabel('Acquired from')).toHaveValue('2020-01-01');
  await expect(page.getByLabel('Acquired to')).toHaveValue('2020-12-31');
  await page.getByRole('group', { name: 'Date ranges' }).scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '01-advanced-draft-en-light-1440.png');

  await page.getByRole('button', { name: 'Apply filters' }).click();
  await expect(page.getByRole('link', { name: 'R3D issue zero one', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3D issue one', exact: true })).toHaveCount(0);
  await expect(page).toHaveURL(/issue_number_exact=01/u);
  await expect(page).toHaveURL(/acquired_from=2020-01-01/u);
  await expect(page.getByText('Exact issue number: 01', { exact: true })).toBeVisible();

  await page.setViewportSize({ width: 768, height: 900 });
  await setTheme(page, 'dark');
  await page.locator('.active-filter-state').scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '02-applied-chips-result-en-dark-768.png');

  const canonicalParams = new URL(page.url()).searchParams;
  canonicalParams.delete('returnContext');
  listRequests.length = 0;
  await page.reload();
  await expect(page.getByRole('link', { name: 'R3D issue zero one', exact: true })).toBeVisible();
  expect(listRequests[0]).toContain('issue_number_exact=01');
  expect(listRequests[0]).toContain('acquired_from=2020-01-01');
  expect(listRequests.some((url) => !url.includes('issue_number_exact=01'))).toBe(false);
  const reloadedParams = new URL(page.url()).searchParams;
  reloadedParams.delete('returnContext');
  expect(reloadedParams.toString()).toBe(canonicalParams.toString());

  const originLink = page.getByRole('link', { name: 'R3D issue zero one', exact: true });
  await originLink.click();
  await expect(page).toHaveURL(new RegExp(`/items/${created.issueZeroOne}`));
  await expect(page.getByText('01', { exact: true })).toBeVisible();
  await page.goBack();
  await expect(page.getByRole('link', { name: 'R3D issue zero one', exact: true })).toBeVisible();
  await expect(page.getByText('Exact issue number: 01', { exact: true })).toBeVisible();
  await page.goForward();
  await expect(page.getByRole('heading', { name: 'R3D issue zero one' })).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(/issue_number_exact=01/u);

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(page.url().replace('/en/', '/ru/'));
  await setTheme(page, 'light');
  await expect(page.getByText('Точный номер выпуска: 01', { exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3D issue zero one', exact: true })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '03-applied-result-ru-light-390.png');

  await page.getByText('Фильтры', { exact: true }).click();
  await page.getByLabel('Минимальная').fill('10');
  await page.getByLabel('Валюта для фильтра по цене').fill('');
  await page.getByRole('button', { name: 'Применить фильтры' }).click();
  await expect(page.getByRole('alert')).toContainText('выберите и примените валюту');
  await expect(page.getByLabel('Валюта для фильтра по цене')).toBeFocused();
  await page.setViewportSize({ width: 320, height: 760 });
  await setTheme(page, 'dark');
  await page.getByRole('alert').scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '04-price-validation-ru-dark-320.png');

  await page.getByLabel('Минимальная').fill('');
  await page.getByRole('button', { name: 'Применить фильтры' }).click();
  await page.getByRole('button', { name: /Точный номер выпуска: 01/u }).click();
  await expect(page).not.toHaveURL(/issue_number_exact/u);
  await expect(page).toHaveURL(/page=1/u);

  await page.getByRole('textbox', { name: 'Точный номер выпуска', exact: true }).fill('999');
  await page.getByRole('button', { name: 'Применить фильтры' }).click();
  await expect(page.getByRole('heading', { name: 'Подходящие модели не найдены' })).toBeVisible();
  await page
    .getByRole('heading', { name: 'Подходящие модели не найдены' })
    .scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '05-no-results-ru-dark-320.png');

  await page.getByRole('button', { name: 'Очистить', exact: true }).click();
  await expect(page).not.toHaveURL(/issue_number_exact/u);
  await expect(page).toHaveURL(new RegExp(`collection=${collectionId}`));
  await expect(page).toHaveURL(/view=gallery/u);

  await page.goto(`${englishOrigin}/items/${created.issueZeroOne}`);
  await page.setViewportSize({ width: 768, height: 900 });
  await setTheme(page, 'light');
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Edit details', exact: true }).click();
  await expect(page.getByLabel('Issue number')).toHaveValue('01');
  await page.getByLabel('Issue number').fill('01A');
  await expectNoOverflow(page);
  await capture(page, '06-issue-editor-en-light-768.png');
  await page.getByRole('button', { name: 'Save item information' }).click();
  await expect(page.getByText('Overview saved.', { exact: true })).toBeVisible();
  expect((await getItem(context, created.issueZeroOne)).issue_number).toBe('01A');

  await page.goto(
    `${englishOrigin}/collections?collection=${collectionId}&section=collection` +
      '&price_currency=RUB&sort=acquisition_price&direction=asc&page=1&view=table',
  );
  await page.setViewportSize({ width: 1440, height: 950 });
  await setTheme(page, 'dark');
  await expect(page.getByRole('button', { name: 'Table', exact: true })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await expect(page.getByRole('link', { name: 'R3D issue zero one', exact: true })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '07-price-sort-table-en-dark-1440.png');

  let delayed = true;
  await page.route(`**/api/v1/collections/${collectionId}/items?*`, async (route) => {
    const url = new URL(route.request().url());
    if (delayed && url.searchParams.get('issue_number_exact') === '01A') {
      delayed = false;
      await new Promise((resolve) => setTimeout(resolve, 600));
    }
    await route.continue();
  });
  await page.getByText('Filters', { exact: true }).click();
  await page.getByLabel('Exact issue number').fill('01A');
  await page.getByRole('button', { name: 'Apply filters' }).click();
  await page.getByLabel('Exact issue number').fill('1');
  await page.getByRole('button', { name: 'Apply filters' }).click();
  await expect(page.getByRole('link', { name: 'R3D issue one', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'R3D issue zero one', exact: true })).toHaveCount(0);
  await expect(page).toHaveURL(/issue_number_exact=1(?:&|$)/u);
});

async function seedNavigatorItems(
  context: BrowserContext,
): Promise<{ issueZeroOne: string; issueOne: string }> {
  const zeroOne = await createItem(context, {
    name: 'R3D issue zero one',
    model_number: 'A2',
    issue_number: '01',
    series: 'R3D Magazine',
    production_date: {
      start: '1990-01-01',
      end: '1990-12-31',
      precision: 'year',
      display_text: null,
    },
  });
  const one = await createItem(context, {
    name: 'R3D issue one',
    model_number: 'A20',
    issue_number: '1',
    series: 'R3D Magazine',
  });
  await putAcquisition(context, zeroOne, {
    acquisition_type: 'exchange',
    date: {
      start: '2020-01-01',
      end: '2020-12-31',
      precision: 'year',
      display_text: null,
    },
    seller_name: 'R3D Alpha Shop',
    source: 'Synthetic acceptance fixture',
    price: '0',
    currency: 'RUB',
    notes: null,
  });
  await putAcquisition(context, one, {
    acquisition_type: 'gift',
    date: { start: null, end: null, precision: 'unknown', display_text: null },
    seller_name: null,
    source: null,
    price: '100',
    currency: 'RUB',
    notes: null,
  });
  await createItem(context, {
    name: 'R3D alphanumeric issue',
    model_number: 'A2B',
    issue_number: 'Special-A',
  });
  await createItem(context, { name: 'R3D missing acquisition', model_number: null });
  return { issueZeroOne: zeroOne, issueOne: one };
}

async function createItem(context: BrowserContext, body: Record<string, unknown>): Promise<string> {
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
  body: Record<string, unknown>,
): Promise<void> {
  const response = await context.request.put(
    `${gatewayOrigin}/api/v1/items/${itemId}/acquisition`,
    { headers: await unsafeHeaders(context), data: body },
  );
  expect(response.status()).toBe(200);
}

async function getItem(context: BrowserContext, itemId: string): Promise<Record<string, unknown>> {
  const response = await context.request.get(`${gatewayOrigin}/api/v1/items/${itemId}`);
  expect(response.status()).toBe(200);
  return response.json();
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
