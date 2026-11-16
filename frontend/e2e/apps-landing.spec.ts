import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const json = (body: unknown, status = 200) => ({
  status,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

async function mockSession(page: Page, authenticated: boolean): Promise<void> {
  await page.route('**/api/v1/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/auth/csrf')) return route.fulfill(json({ code: 'ready' }));
    if (path.endsWith('/auth/me')) {
      if (!authenticated) return route.fulfill(json({}, 401));
      return route.fulfill(
        json({
          id: 'apps-user',
          email: 'apps@example.test',
          preferred_locale: 'en',
          preferred_currency: 'EUR',
          status: 'active',
          default_collection_id: 'apps-collection',
          default_collection_name: 'Apps collection',
          is_catalogue_reviewer: false,
        }),
      );
    }
    if (path.endsWith('/runtime-capabilities')) {
      return route.fulfill(
        json({ community_network_enabled: false, messaging_exchange_enabled: false }),
      );
    }
    if (path.endsWith('/notifications/unread-count'))
      return route.fulfill(json({ unread_count: 0 }));
    if (path.endsWith('/moderation/capabilities')) {
      return route.fulfill(json({ can_moderate_community: false }));
    }
    return route.fulfill(json({}, 404));
  });
}

for (const [locale, origin, heading] of [
  ['en', englishOrigin, 'OMA VERSTAS on your devices'],
  ['ru', russianOrigin, 'OMA VERSTAS на ваших устройствах'],
] as const) {
  test(`${locale} Apps landing is public, responsive and honest`, async ({ page }) => {
    await mockSession(page, false);
    for (const [width, height] of [
      [1440, 900],
      [900, 900],
      [390, 844],
      [320, 760],
    ] as const) {
      await page.setViewportSize({ width, height });
      await page.goto(`${origin}/apps`);
      await expect(page.getByRole('heading', { name: heading })).toBeVisible();
      if (width === 1440) {
        const lines = await page.locator('h1 > span').evaluateAll((parts) =>
          parts.map((part) => {
            const range = document.createRange();
            range.selectNodeContents(part);
            return Array.from(range.getClientRects(), (rect) => rect.top);
          }),
        );
        expect(lines.map((part) => part.length)).toEqual([1, 1]);
        expect(lines[1][0]).toBeGreaterThan(lines[0][0]);
      }
      await expect(
        page.getByText(
          locale === 'en' ? 'Public version in preparation' : 'Публичная версия готовится',
        ),
      ).toHaveCount(2);
      await expect(
        page.getByRole('link', {
          name: locale === 'en' ? 'Open web version' : 'Открыть веб-версию',
        }),
      ).toHaveAttribute('href', /\/login$/u);
      await expect(page.locator('.platform-card a')).toHaveCount(0);
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1,
        ),
      ).toBe(true);
    }

    await page.reload();
    await expect(page.getByRole('heading', { name: heading })).toBeVisible();
    const result = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
      .analyze();
    expect(
      result.violations.filter((item) => ['serious', 'critical'].includes(item.impact ?? '')),
    ).toEqual([]);
  });
}

test('authenticated navigation keeps Apps compact and the public page reachable', async ({
  page,
}) => {
  await mockSession(page, true);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/apps`);
  await expect(page.locator('.app-sidebar a[routerlink="/apps"]')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'OMA VERSTAS on your devices' })).toBeVisible();
  await page.goBack();
  await page.goForward();
  await expect(page.getByRole('heading', { name: 'OMA VERSTAS on your devices' })).toBeVisible();
});
