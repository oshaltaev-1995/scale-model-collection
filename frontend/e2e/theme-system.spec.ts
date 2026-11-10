import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const json = (body: unknown) => ({
  status: 200,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

async function mockAnonymous(page: Page): Promise<void> {
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 401, contentType: 'application/json', body: '{}' }),
  );
}

async function mockAuthenticated(page: Page): Promise<void> {
  let authenticated = true;
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'theme-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/auth/csrf')) return route.fulfill(json({ code: 'ready' }));
    if (path.endsWith('/auth/me')) {
      if (!authenticated) {
        return route.fulfill({ status: 401, contentType: 'application/json', body: '{}' });
      }
      return route.fulfill(
        json({
          id: 'theme-user',
          email: 'collector@example.test',
          preferred_locale: 'en',
          preferred_currency: 'EUR',
          status: 'active',
          default_collection_id: 'theme-collection',
          default_collection_name: 'Theme collection',
          is_catalogue_reviewer: false,
        }),
      );
    }
    if (path.endsWith('/auth/logout')) {
      authenticated = false;
      return route.fulfill(json({ code: 'AUTH_LOGGED_OUT' }));
    }
    if (path.endsWith('/runtime-capabilities')) {
      return route.fulfill(
        json({ messaging_exchange_enabled: true, community_network_enabled: true }),
      );
    }
    if (path.endsWith('/notifications/unread-count')) {
      return route.fulfill(json({ unread_count: 0 }));
    }
    if (path.endsWith('/moderation/capabilities')) {
      return route.fulfill(json({ can_moderate_community: true }));
    }
    return route.fulfill({ status: 404, contentType: 'application/json', body: '{}' });
  });
}

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.evaluate(
    () =>
      new Promise<void>((resolve) => {
        requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
      }),
  );
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    result.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
}

test('blocking bootstrap applies and persists an explicit theme before Angular starts', async ({
  page,
}) => {
  await page.addInitScript(() => {
    if (localStorage.getItem('oma-verstas.theme') === null) {
      localStorage.setItem('oma-verstas.theme', 'dark');
    }
  });
  await mockAnonymous(page);
  await page.goto(`${englishOrigin}/login`, { waitUntil: 'domcontentloaded' });

  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect
    .poll(() => page.locator('body').evaluate((body) => getComputedStyle(body).backgroundColor))
    .toBe('rgb(12, 33, 29)');
  await expect(
    page.locator('app-theme-selector [data-theme-choice="dark"]').first(),
  ).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.site-brand-wordmark').first()).toHaveAttribute(
    'src',
    'brand/oma-verstas-wordmark-light.svg',
  );
  expect(await page.evaluate(() => getComputedStyle(document.body).colorScheme)).toBe('dark');

  await page.getByRole('button', { name: 'Menu', exact: true }).click();
  await page.locator('.public-drawer app-theme-selector [data-theme-choice="light"]').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  expect(await page.evaluate(() => localStorage.getItem('oma-verstas.theme'))).toBe('light');
  await page.reload({ waitUntil: 'domcontentloaded' });
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');

  const html = await (await page.request.get(`${englishOrigin}/login`)).text();
  expect(html.indexOf('theme-init.js')).toBeGreaterThan(-1);
  expect(html.indexOf('theme-init.js')).toBeLessThan(html.indexOf('</head>'));
});

test('System follows live OS changes while an explicit preference remains stable', async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.addInitScript(() => localStorage.removeItem('oma-verstas.theme'));
  await mockAnonymous(page);
  await page.goto(`${englishOrigin}/login`, { waitUntil: 'domcontentloaded' });
  await expect(
    page.locator('app-theme-selector [data-theme-choice="system"]').first(),
  ).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

  await page.emulateMedia({ colorScheme: 'light' });
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');

  await page.getByRole('button', { name: 'Menu', exact: true }).click();
  await page.locator('.public-drawer app-theme-selector [data-theme-choice="dark"]').click();
  await page.emulateMedia({ colorScheme: 'light' });
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
});

test('theme control is available in the authenticated shell and Account settings', async ({
  page,
}) => {
  await mockAuthenticated(page);
  await page.goto(`${englishOrigin}/account`);

  const accountSelector = page.locator(
    '.account-card app-theme-selector [data-theme-choice="dark"]',
  );
  await expect(accountSelector).toBeVisible();
  await accountSelector.click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(
    page.locator('.app-sidebar app-theme-selector [data-theme-choice="dark"]'),
  ).toHaveAttribute('aria-pressed', 'true');
  await expectNoSeriousAxeViolations(page);

  await page.goto(`${englishOrigin}/messages`);
  const messagesHeading = page.getByRole('heading', { name: 'Messages', exact: true });
  await expect(messagesHeading).toBeVisible();
  const messagesHeadingBox = await messagesHeading.boundingBox();
  expect(messagesHeadingBox?.y).toBeLessThan(200);
  await page.goto(`${englishOrigin}/account`);

  await page.getByRole('button', { name: 'Menu' }).click();
  await page.locator('.mobile-drawer').getByRole('button', { name: 'Log out' }).click();
  await expect(page).toHaveURL(/\/login$/u);
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  expect(await page.evaluate(() => localStorage.getItem('oma-verstas.theme'))).toBe('dark');
});

for (const [locale, origin] of [
  ['en', englishOrigin],
  ['ru', russianOrigin],
] as const) {
  test(`${locale} public dark surfaces remain responsive at required widths`, async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('oma-verstas.theme', 'dark'));
    await mockAnonymous(page);
    for (const width of [320, 390, 768, 1440, 1920]) {
      await page.setViewportSize({ width, height: width < 700 ? 844 : 1000 });
      await page.goto(`${origin}/register`);
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
      if (width <= 390) {
        await page
          .getByRole('button', { name: locale === 'ru' ? 'Меню' : 'Menu', exact: true })
          .click();
        const drawerTheme = page.locator(
          '.public-drawer app-theme-selector [data-theme-choice="dark"]',
        );
        await expect(drawerTheme).toHaveAttribute('aria-pressed', 'true');
        await expect(drawerTheme.locator('svg')).toBeVisible();
        await page
          .locator('.public-drawer')
          .getByRole('button', {
            name: locale === 'ru' ? 'Закрыть навигацию' : 'Close navigation',
            exact: true,
          })
          .click();
      } else {
        const desktopTheme = page
          .locator('header app-theme-selector [data-theme-choice="dark"]')
          .first();
        await expect(desktopTheme).toBeVisible();
        await expect(desktopTheme).toHaveAttribute('aria-pressed', 'true');
      }
      await expect
        .poll(() => page.locator('body').evaluate((body) => getComputedStyle(body).backgroundColor))
        .toBe('rgb(12, 33, 29)');
      const overflow = await page.evaluate(() => ({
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
      expect(overflow, `viewport ${width}px`).toEqual({
        clientWidth: width,
        scrollWidth: width,
        offenders: [],
      });
    }
    await expectNoSeriousAxeViolations(page);
  });
}

for (const mode of ['light', 'dark'] as const) {
  test(`${mode} representative platform visual matrix`, async ({ page }) => {
    test.slow();
    const evidence = resolve('test-results', 'community6-visual');
    await mkdir(evidence, { recursive: true });
    await page.addInitScript((theme) => localStorage.setItem('oma-verstas.theme', theme), mode);

    await mockAnonymous(page);
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto(`${englishOrigin}/login`);
    await page.screenshot({ path: resolve(evidence, `${mode}-auth-desktop.png`), fullPage: true });

    await page.unrouteAll({ behavior: 'wait' });
    await mockAuthenticated(page);
    for (const [name, path] of [
      ['community-desktop', '/community'],
      ['catalogue-detail', '/catalogue/items/theme-catalogue-item'],
      ['collection-item', '/items/theme-item'],
      ['account', '/account'],
    ] as const) {
      await page.setViewportSize({ width: 1440, height: 1000 });
      await page.goto(`${englishOrigin}${path}`);
      await expect(page.locator('html')).toHaveAttribute('data-theme', mode);
      await page.screenshot({ path: resolve(evidence, `${mode}-${name}.png`), fullPage: true });
    }

    for (const path of [
      '/home',
      '/collections',
      '/catalogue',
      '/community/posts/theme-post',
      '/u/theme-collector',
      '/messages',
      '/privacy',
      '/moderation',
    ]) {
      await page.setViewportSize({ width: 768, height: 1024 });
      await page.goto(`${englishOrigin}${path}`);
      await expect(page.locator('html')).toHaveAttribute('data-theme', mode);
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1,
        ),
      ).toBe(true);
    }

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${englishOrigin}/community`);
    await page.screenshot({
      path: resolve(evidence, `${mode}-community-mobile.png`),
      fullPage: true,
    });

    await page.goto(`${englishOrigin}/account`);
    await page.getByRole('button', { name: 'Menu' }).click();
    await expect(page.locator('.mobile-drawer')).toBeVisible();
    await expect(page.locator('.mobile-drawer [data-theme-choice="dark"] svg')).toBeVisible();
    await page.screenshot({ path: resolve(evidence, `${mode}-mobile-drawer.png`), fullPage: true });

    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1,
      ),
    ).toBe(true);
    expect(
      await page
        .locator('img')
        .evaluateAll((images) =>
          images.every((image) => getComputedStyle(image).filter === 'none'),
        ),
    ).toBe(true);
    await expectNoSeriousAxeViolations(page);
  });
}
