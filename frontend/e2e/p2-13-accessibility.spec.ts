import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { mockP213Workspace, p213ItemId, p213Origin } from './api-fixtures';

async function expectNoDocumentOverflow(page: Page, context: string): Promise<void> {
  const dimensions = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
    offenders: [...document.querySelectorAll<HTMLElement>('body *')]
      .filter((element) => {
        const rect = element.getBoundingClientRect();
        return rect.right > document.documentElement.clientWidth + 1 || rect.left < -1;
      })
      .slice(0, 8)
      .map((element) => {
        const rect = element.getBoundingClientRect();
        return `${element.tagName.toLowerCase()}.${element.className}[${rect.left},${rect.right};${rect.width}]`;
      }),
  }));
  expect(dimensions.scrollWidth, `${context}\n${dimensions.offenders.join('\n')}`).toBe(
    dimensions.clientWidth,
  );
}

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  await page.evaluate(async () => {
    const finiteAnimations = document.getAnimations().filter((animation) => {
      const timing = animation.effect?.getComputedTiming();
      return timing !== undefined && Number.isFinite(Number(timing.endTime));
    });
    await Promise.all(
      finiteAnimations.map((animation) => animation.finished.catch(() => undefined)),
    );
    await new Promise<void>((resolve) => {
      requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
    });
  });
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  const violations = result.violations.filter(
    (violation) => violation.impact === 'serious' || violation.impact === 'critical',
  );
  expect(
    violations.map((violation) => ({
      id: violation.id,
      impact: violation.impact,
      targets: violation.nodes.map((node) => node.target),
    })),
  ).toEqual([]);
}

async function openWorkspacePage(
  page: Page,
  path: string,
  heading: string | RegExp,
): Promise<void> {
  await mockP213Workspace(page);
  const pageErrors: Error[] = [];
  page.on('pageerror', (error) => pageErrors.push(error));
  await page.goto(`${p213Origin}${path}`);
  await expect(page).toHaveURL((url) => url.pathname === `/en${path}`);
  await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible();
  expect(pageErrors).toEqual([]);
}

test.describe('P2.13 bounded accessibility smoke', () => {
  test('login has no serious or critical axe violations', async ({ page }) => {
    await page.route('**/api/v1/auth/csrf', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
    );
    await page.route('**/api/v1/auth/me', (route) =>
      route.fulfill({ status: 401, contentType: 'application/json', body: '{}' }),
    );
    await page.goto(`${p213Origin}/login`);
    await expect(
      page.getByRole('heading', { level: 1, name: 'Return to your collection' }),
    ).toBeVisible();
    await expectNoSeriousAxeViolations(page);
  });

  for (const surface of [
    { name: 'Collections', path: '/collections', heading: 'My Collection' },
    { name: 'Item', path: `/items/${p213ItemId}`, heading: 'Accessible collector model' },
    { name: 'Transfers', path: '/transfers', heading: 'Export and backups' },
    { name: 'Analytics', path: '/analytics', heading: 'Analytics' },
  ]) {
    test(`${surface.name} has no serious or critical axe violations`, async ({ page }) => {
      await openWorkspacePage(page, surface.path, surface.heading);
      await expectNoSeriousAxeViolations(page);
    });
  }

  test('named Wishlist dialog has no serious or critical axe violations', async ({ page }) => {
    await openWorkspacePage(page, '/wishlist', 'Wishlist');
    const trigger = page.getByRole('button', { name: 'Add wanted model' });
    await trigger.click();
    const dialog = page.getByRole('dialog', { name: 'Add to Wishlist' });
    await expect(dialog).toBeVisible();
    await expectNoSeriousAxeViolations(page);
  });
});

test.describe('P2.13 responsive and keyboard boundaries', () => {
  test.use({ viewport: { width: 320, height: 568 } });

  test('critical auth and private surfaces remain bounded at 320px', async ({ page }) => {
    await page.route('**/api/v1/auth/csrf', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
    );
    await page.route('**/api/v1/auth/me', (route) =>
      route.fulfill({ status: 401, contentType: 'application/json', body: '{}' }),
    );
    await page.goto(`${p213Origin}/login`);
    await expect(page.getByRole('heading', { name: 'Return to your collection' })).toBeVisible();
    await expectNoDocumentOverflow(page, '/login');

    await page.unroute('**/api/v1/auth/me');
    await page.unroute('**/api/v1/auth/csrf');
    await mockP213Workspace(page);
    for (const path of [
      '/home',
      '/collections',
      `/items/${p213ItemId}`,
      '/wishlist',
      '/transfers',
      '/analytics',
    ]) {
      await page.goto(`${p213Origin}${path}`);
      await expect(page.locator('#main-content h1')).toBeVisible();
      await expectNoDocumentOverflow(page, path);
    }

    await page.goto(`${p213Origin}/wishlist`);
    await page.getByRole('button', { name: 'Add wanted model' }).click();
    const dialog = page.getByRole('dialog', { name: 'Add to Wishlist' });
    const bounds = await dialog.boundingBox();
    expect(bounds).not.toBeNull();
    expect(bounds!.x).toBeGreaterThanOrEqual(0);
    expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(320);
  });

  test('skip link, route focus, Collection tabs, and Wishlist focus return work by keyboard', async ({
    page,
  }) => {
    await mockP213Workspace(page);
    await page.goto(`${p213Origin}/home`);
    await expect(page.locator('#main-content h1')).toBeVisible();
    await page.locator('body').focus();
    await page.keyboard.press('Tab');
    const skip = page.getByRole('link', { name: 'Skip to main content' });
    await expect(skip).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page.locator('#main-content')).toBeFocused();

    await page.getByRole('button', { name: 'Menu' }).click();
    await page.locator('#mobile-navigation').getByRole('link', { name: 'Collections' }).click();
    await expect(page.locator('#main-content')).toBeFocused();
    const firstTab = page.getByRole('tab', { name: /^Collection\b/ });
    await firstTab.focus();
    await page.keyboard.press('ArrowRight');
    await expect(page.getByRole('tab', { name: 'Duplicates' })).toBeFocused();
    await page.keyboard.press('End');
    await expect(page.getByRole('tab', { name: 'Recently Deleted' })).toBeFocused();

    await page.goto(`${p213Origin}/wishlist`);
    const trigger = page.getByRole('button', { name: 'Add wanted model' });
    await trigger.focus();
    await trigger.press('Enter');
    await expect(page.getByRole('dialog', { name: 'Add to Wishlist' })).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(trigger).toBeFocused();
  });

  test('Collection filters expose their visible labels as accessible names', async ({ page }) => {
    await mockP213Workspace(page);
    await page.goto(`${p213Origin}/collections`);
    await page.getByText('Filters', { exact: true }).click();

    for (const name of ['Condition', 'Category']) {
      await expect(page.getByRole('combobox', { name, exact: true })).toBeVisible();
    }
    for (const name of ['Manufacturer', 'Brand', 'Series', 'Scale', 'Vehicle type']) {
      await expect(page.getByRole('textbox', { name, exact: true })).toBeVisible();
    }
  });

  test('session expiry leaves no private shell mounted', async ({ page }) => {
    await mockP213Workspace(page);
    await page.goto(`${p213Origin}/home`);
    await page.route('**/api/v1/collections', (route) =>
      route.fulfill({ status: 401, contentType: 'application/json', body: '{}' }),
    );
    await page.goto(`${p213Origin}/collections`);
    await expect(page).toHaveURL(/\/en\/(?:login)?$/);
    await expect(page.getByRole('heading', { name: 'Return to your collection' })).toBeVisible();
    await expect(page.locator('.app-shell')).toHaveCount(0);
  });

  test('session expiry from Item data also returns to the auth entry', async ({ page }) => {
    await mockP213Workspace(page);
    await page.goto(`${p213Origin}/home`);
    await page.route(new RegExp(`/api/v1/items/${p213ItemId}(?:\\?.*)?$`, 'u'), (route) =>
      route.fulfill({ status: 401, contentType: 'application/json', body: '{}' }),
    );
    await page.goto(`${p213Origin}/items/${p213ItemId}`);
    await expect(page).toHaveURL(/\/en\/(?:login)?$/);
    await expect(page.getByRole('heading', { name: 'Return to your collection' })).toBeVisible();
    await expect(page.locator('.app-shell')).toHaveCount(0);
  });
});

test('critical surfaces reflow under a bounded 200% text enlargement equivalent', async ({
  page,
}) => {
  // Effective CSS viewport for a 1366×768 desktop at 200% browser zoom.
  await page.setViewportSize({ width: 683, height: 384 });
  await mockP213Workspace(page);
  for (const path of ['/collections', `/items/${p213ItemId}`, '/wishlist', '/transfers']) {
    await page.goto(`${p213Origin}${path}`);
    await expect(page.locator('#main-content h1')).toBeVisible();
    await expectNoDocumentOverflow(page);
  }
});

test.describe('P2.13 reduced motion', () => {
  test.use({ reducedMotion: 'reduce' });

  test('removes nonessential card lift and collapses transition duration', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await mockP213Workspace(page);
    await page.goto(`${p213Origin}/collections`);
    expect(await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches)).toBe(
      true,
    );
    const card = page.locator('.item-card').first();
    await card.hover();
    const motion = await card.evaluate((element) => {
      const style = getComputedStyle(element);
      return { transform: style.transform, transitionDuration: style.transitionDuration };
    });
    expect(motion.transform).toBe('none');
    expect(Number.parseFloat(motion.transitionDuration)).toBeLessThanOrEqual(0.00001);
  });
});
