import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

async function mockAnonymous(page: Page): Promise<void> {
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 401, contentType: 'application/json', body: '{}' }),
  );
}

for (const [locale, origin] of [
  ['en', englishOrigin],
  ['ru', russianOrigin],
] as const) {
  test(`${locale} public identity stays OMA VERSTAS on phone and desktop`, async ({ page }) => {
    await mockAnonymous(page);
    for (const viewport of [
      { width: 390, height: 844 },
      { width: 768, height: 1024 },
      { width: 1440, height: 900 },
    ]) {
      await page.setViewportSize(viewport);
      await page.goto(`${origin}/login`);
      await expect(page).toHaveTitle(
        locale === 'en'
          ? 'OMA VERSTAS — Scale Model Car Catalogue'
          : 'OMA VERSTAS — Каталог масштабных моделей автомобилей',
      );
      await expect(page.locator('.site-header .brand').first()).toContainText('OMA VERSTAS');
      await expect(page.locator('.auth-hero-caption strong')).toHaveText(
        locale === 'en' ? 'Your collection, your space.' : 'Своя коллекция — своё пространство',
      );
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1,
        ),
      ).toBe(true);
    }
    const result = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
      .analyze();
    expect(
      result.violations.filter((item) => ['serious', 'critical'].includes(item.impact ?? '')),
    ).toEqual([]);
  });
}
