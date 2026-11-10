import { BrowserContext, expect, Locator, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const evidenceDirectory = process.env['SMC_R5C_EVIDENCE_DIR'];
const password = 'bounded R5C browser passphrase';
const viewerEmail = 'r5c-viewer@example.com';
const ownerEmail = 'r5c-owner@example.com';
const ownerHandle = 'r5c-z-target';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R5C_REAL_DIRECTORY'] !== '1',
  'requires the guarded isolated R5C real-API fixture',
);

test('owner opt-in and participant search preserve an exact later-page return', async ({
  browser,
  context,
  page,
}) => {
  test.setTimeout(180_000);
  const owner = await browser.newContext({ serviceWorkers: 'block' });
  const ownerPage = await owner.newPage();
  await login(owner, ownerEmail);
  await ownerPage.setViewportSize({ width: 1440, height: 900 });
  await ownerPage.goto(`${englishOrigin}/profile`);
  await chooseTheme(ownerPage, 'light');
  const preference = ownerPage.getByRole('checkbox', {
    name: 'Show my profile in collector search',
  });
  await expect(preference).not.toBeChecked();
  await preference.scrollIntoViewIfNeeded();
  await preference.focus();
  await ownerPage.keyboard.press('Space');
  await expect(preference).toBeChecked();
  await expect(ownerPage.getByText('can now appear in collector search')).toBeVisible();
  await expectNoOverflow(ownerPage);

  await login(context, viewerEmail);
  await page.setViewportSize({ width: 768, height: 900 });
  await page.goto(`${englishOrigin}/collectors`);
  await expect(page).toHaveURL(/\/en\/collectors$/u);
  await chooseTheme(page, 'dark');
  const search = page.getByLabel('Handle or display name');
  await search.fill('  R5C  ');
  await search.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/collectors\?q=r5c$/u);
  await expect(page.getByText('R5C Collector 01', { exact: true })).toBeVisible();
  await expect(page.getByText('R5C Target Collector', { exact: true })).toHaveCount(0);
  await expectNoOverflow(page);

  const next = page.getByRole('button', { name: 'Next', exact: true });
  await next.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/collectors\?q=r5c&cursor=/u);
  const target = page.getByRole('link', { name: 'R5C Target Collector', exact: true });
  await expect(target).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await chooseTheme(page, 'light');
  await expectNoOverflow(page);
  expect(await page.locator('.collector-card').count()).toBeGreaterThan(1);
  await target.evaluate((element) => element.scrollIntoView({ block: 'center' }));
  const departureScrollY = await page.evaluate(() => window.scrollY);
  expect(departureScrollY).toBeGreaterThan(0);
  await target.click();
  await expect(page).toHaveURL(new RegExp(`/en/u/${ownerHandle}`));
  await expect(page.getByRole('heading', { name: 'R5C Target Collector' })).toBeVisible();

  await page.goBack();
  await expect(page).toHaveURL(/\/collectors\?/u);
  const directBackUrl = new URL(page.url());
  expect(directBackUrl.searchParams.get('q')).toBe('r5c');
  expect(directBackUrl.searchParams.get('cursor')).toBeTruthy();
  expect(directBackUrl.searchParams.get('directoryReturn')).toBeTruthy();
  const returnedCard = page.locator(`[data-collector-handle="${ownerHandle}"]`);
  await expect(returnedCard).toBeFocused();
  const restoredScrollY = await page.evaluate(() => window.scrollY);
  expect(Math.abs(restoredScrollY - departureScrollY)).toBeLessThanOrEqual(8);
  await capture(page, '01-direct-back-focus-en-light-390.png');

  await page.goForward();
  await expect(page).toHaveURL(new RegExp(`/en/u/${ownerHandle}`));
  await expect(page.getByRole('heading', { name: 'R5C Target Collector' })).toBeVisible();
  const returnLink = page.getByRole('link', { name: 'Back to collector search' });
  await returnLink.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/collectors\?/u);
  const returnedUrl = new URL(page.url());
  expect(returnedUrl.searchParams.get('q')).toBe('r5c');
  expect(returnedUrl.searchParams.get('cursor')).toBeTruthy();
  expect(returnedUrl.searchParams.get('directoryReturn')).toBeTruthy();
  await expect(returnedCard).toBeFocused();
  await page.reload();
  await expect(page.getByRole('link', { name: 'R5C Target Collector', exact: true })).toBeVisible();
  await expect(returnedCard).toBeFocused();
  await page.goBack();
  await expect(page.getByRole('heading', { name: 'R5C Target Collector' })).toBeVisible();
  await page.goForward();
  await expect(page.getByRole('link', { name: 'R5C Target Collector', exact: true })).toBeVisible();

  await preference.focus();
  await ownerPage.keyboard.press('Space');
  await expect(preference).not.toBeChecked();
  await expect(ownerPage.getByText('removed from collector search')).toBeVisible();
  await owner.close();

  await page.goto(`${englishOrigin}/collectors?q=r5c`);
  await expect(page.getByText('R5C Collector 01', { exact: true })).toBeVisible();
  await expect(page.getByText('R5C Target Collector', { exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Next', exact: true }).click();
  await expect(page.getByText('R5C Collector 17', { exact: true })).toBeVisible();
  await expect(page.getByText('R5C Target Collector', { exact: true })).toHaveCount(0);
  await page.goto(`${englishOrigin}/u/${ownerHandle}`);
  await expect(page.getByRole('heading', { name: 'R5C Target Collector' })).toBeVisible();
});

test('localized narrow start, no-results and injected delivery error stay truthful', async ({
  context,
  page,
}) => {
  test.setTimeout(120_000);
  await login(context, viewerEmail);
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${russianOrigin}/collectors`);
  await chooseTheme(page, 'dark');
  await expect(
    page.getByRole('heading', { name: 'Поиск по имени или имени профиля' }),
  ).toBeVisible();
  await expectNoOverflow(page);

  const search = page.getByLabel('Имя профиля или отображаемое имя');
  await search.fill('нет такого профиля');
  await search.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { name: /не найдены/u })).toBeVisible();
  await page.getByRole('heading', { name: /не найдены/u }).scrollIntoViewIfNeeded();
  await expectInViewport(page, page.getByRole('heading', { name: /не найдены/u }));
  await expectNoOverflow(page);
  await capture(page, '02-no-results-ru-dark-320.png');

  await page.setViewportSize({ width: 390, height: 844 });
  await chooseTheme(page, 'light');
  await page.route('**/api/v1/collectors?q=error-state&page_size=12', (route) =>
    route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({ detail: { code: 'COLLECTOR_DIRECTORY_UNAVAILABLE' } }),
    }),
  );
  await search.fill('error-state');
  await search.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('alert')).toContainText('временно недоступен');
  await expectNoOverflow(page);
  await page.unroute('**/api/v1/collectors?q=error-state&page_size=12');
  await page.getByRole('button', { name: 'Повторить', exact: true }).click();
  await expect(page.getByRole('heading', { name: /не найдены/u })).toBeVisible();
});

async function login(context: BrowserContext, email: string): Promise<void> {
  expect((await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`)).status()).toBe(200);
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email, password },
  });
  expect(response.status()).toBe(200);
  expect((await response.json()).email).toBe(email);
}

async function unsafeHeaders(context: BrowserContext): Promise<Record<string, string>> {
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === 'XSRF-TOKEN',
  )?.value;
  return { Origin: gatewayOrigin, 'X-XSRF-TOKEN': token ?? '' };
}

async function chooseTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  let selector = await renderedThemeSelector(page);
  let openedMobileMenu = false;
  if (!selector) {
    const menu = page.locator('#mobile-menu-button');
    if (!(await menu.isVisible())) throw new Error('No rendered theme preference control');
    await menu.click();
    openedMobileMenu = true;
    await expect(page.locator('#mobile-navigation')).toBeVisible();
    selector = await renderedThemeSelector(page);
  }
  if (!selector) throw new Error('No rendered theme preference control');
  await selector.locator(`[data-theme-choice="${theme}"]`).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
  if (openedMobileMenu) {
    await page.keyboard.press('Escape');
    await expect(page.locator('#mobile-navigation')).toHaveCount(0);
  }
}

async function renderedThemeSelector(page: Page) {
  const selectors = page.locator('app-theme-selector .theme-options');
  for (let index = 0; index < (await selectors.count()); index += 1) {
    const selector = selectors.nth(index);
    const bounds = await selector.boundingBox();
    if (bounds && bounds.width >= 1 && bounds.height >= 1) return selector;
  }
  return null;
}

async function expectNoOverflow(page: Page): Promise<void> {
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
  ).toBe(true);
}

async function expectInViewport(page: Page, locator: Locator): Promise<void> {
  const bounds = await locator.boundingBox();
  expect(bounds).not.toBeNull();
  expect(bounds?.y ?? -1).toBeGreaterThanOrEqual(0);
  expect((bounds?.y ?? 0) + (bounds?.height ?? 0)).toBeLessThanOrEqual(
    await page.evaluate(() => window.innerHeight),
  );
}

async function capture(page: Page, filename: string): Promise<void> {
  if (!evidenceDirectory) return;
  const path = join(evidenceDirectory, filename);
  await mkdir(join(path, '..'), { recursive: true });
  await page.screenshot({ path, fullPage: false });
}
