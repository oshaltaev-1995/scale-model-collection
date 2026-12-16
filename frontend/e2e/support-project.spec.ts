import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

async function mockAnonymousShell(page: Page): Promise<void> {
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: '{"detail":{"code":"AUTH_SESSION_EXPIRED"}}',
    }),
  );
  await page.route('**/api/v1/runtime-capabilities', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"messaging_exchange_enabled":true,"community_network_enabled":true}',
    }),
  );
}

for (const [locale, origin, disclosure] of [
  ['en', englishOrigin, 'The bank displays the recipient as “Oleg Sh.”'],
  ['ru', russianOrigin, 'Банк показывает получателя как «Олег Ш.»'],
] as const) {
  test(
    `${locale} project-support channel is public, responsive and externally bounded`,
    { tag: '@web-release' },
    async ({ page }) => {
      await mockAnonymousShell(page);

      for (const viewport of [
        { width: 390, height: 844 },
        { width: 1440, height: 900 },
      ]) {
        await page.setViewportSize(viewport);
        await page.goto(`${origin}/support-project`);

        await expect(page).toHaveURL(`${origin}/support-project`);
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
        await expect(page.getByTestId('support-payment-unavailable')).toHaveCount(0);
        const paymentLink = page.locator('.payment-link');
        await expect(paymentLink).toHaveAttribute(
          'href',
          'https://finance.ozon.ru/apps/sbp/ozonbankpay/fab14e8f-28e3-441c-a2af-c5bc5915bd7c',
        );
        await expect(paymentLink).toHaveAttribute('target', '_blank');
        await expect(paymentLink).toHaveAttribute('rel', /noopener.*noreferrer.*nofollow/u);
        await expect(page.locator('.provider-note')).toContainText(disclosure);
        await expect(page.locator('.payment-card img')).toHaveAttribute(
          'src',
          'support/ozon-bank-support-qr.jpg',
        );
        await expect(page.locator('footer a[href$="/support-project"]')).toBeVisible();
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
    },
  );
}
