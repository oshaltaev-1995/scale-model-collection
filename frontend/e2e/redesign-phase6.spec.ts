import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const reviewDirectory = resolve('..', 'artifacts', 'ui-review', 'redesign-phase6-final');

test('not-found is a real localized, responsive, accessible route', async ({ page }) => {
  await mockAnonymous(page);

  for (const viewport of [
    { width: 1440, height: 900 },
    { width: 1024, height: 768 },
    { width: 768, height: 1024 },
    { width: 430, height: 932 },
    { width: 390, height: 844 },
  ]) {
    await page.setViewportSize(viewport);
    await page.goto(`${englishOrigin}/route-that-does-not-exist`);
    await expect(page.getByRole('heading', { name: 'This road ends here' })).toBeVisible();
    await expect(page).toHaveURL(/route-that-does-not-exist/u);
    await expectNoOverflow(page);
  }

  await page.setViewportSize({ width: 1440, height: 900 });
  await expectAccessible(page);
  await capture(page, 'not-found-desktop.png');
  await page.getByRole('link', { name: 'Go to OMA VERSTAS' }).focus();
  await capture(page, 'focus-state.png', true);

  await page.goto(`${russianOrigin}/route-that-does-not-exist`);
  await expect(page.getByRole('heading', { name: 'Здесь тупик' })).toBeVisible();
  await expectAccessible(page);
  await capture(page, 'not-found-ru-desktop-final.png');

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/route-that-does-not-exist`);
  await expect(page.getByRole('heading', { name: 'Здесь тупик' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Перейти в OMA VERSTAS' })).toBeVisible();
  await expectAccessible(page);
  await expectNoOverflow(page);
  await capture(page, 'not-found-mobile.png');
  await capture(page, 'not-found-ru-mobile-final.png');

  await page.goto(`${englishOrigin}/login`);
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeDisabled();
  await expectAccessible(page);
  await capture(page, 'disabled-state.png');
});

test('not-found keeps the authenticated shell without exposing an error route as Login', async ({
  page,
}) => {
  await mockAuthenticated(page);
  await page.setViewportSize({ width: 1024, height: 768 });
  await page.goto(`${englishOrigin}/missing-private-route`);
  await expect(page.getByRole('heading', { name: 'This road ends here' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Menu' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Return to your collection' })).toHaveCount(0);
  await expectAccessible(page);

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/account`);
  await expect(page.getByRole('heading', { name: 'Account', exact: true })).toBeVisible();
  await expect(page.getByText('Your account', { exact: true })).toBeVisible();
  await expectAccessible(page);
  await capture(page, 'account-desktop-final.png');

  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoOverflow(page);
  await capture(page, 'account-mobile.png');
});

async function mockAnonymous(page: Page): Promise<void> {
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(json({ detail: { code: 'AUTH_SESSION_EXPIRED' } }, 401)),
  );
}

async function mockAuthenticated(page: Page): Promise<void> {
  await mockSharedAuthenticatedApis(page);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: 'phase6-viewer',
        email: 'collector@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: 'phase6-collection',
        default_collection_name: 'European Classics',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill(json({ unread_count: 0 })),
  );
  await page.route('**/api/v1/moderation/capabilities', (route) =>
    route.fulfill(json({ can_moderate_community: false })),
  );
}

async function expectAccessible(page: Page): Promise<void> {
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    result.violations
      .filter(({ impact }) => impact === 'serious' || impact === 'critical')
      .map(({ id, nodes }) => ({ id, targets: nodes.map((node) => node.target) })),
  ).toEqual([]);
}

async function expectNoOverflow(page: Page): Promise<void> {
  const widths = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(widths.scroll).toBeLessThanOrEqual(widths.client + 1);
}

async function capture(page: Page, name: string, preserveFocus = false): Promise<void> {
  if (process.env['SMC_CAPTURE_PHASE6'] !== '1') return;
  await mkdir(reviewDirectory, { recursive: true });
  if (!preserveFocus) {
    await page.evaluate(() => {
      (document.activeElement as HTMLElement | null)?.blur();
      window.scrollTo(0, 0);
    });
  }
  await page.screenshot({
    path: resolve(reviewDirectory, name),
    fullPage: true,
    style:
      '.mobile-header { position: relative !important; left: 0; right: 0; } ' +
      '.skip-link:not(:focus-visible) { visibility: hidden !important; }',
  });
}

function json(body: unknown, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}
