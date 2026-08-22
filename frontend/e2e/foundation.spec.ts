import { expect, test } from '@playwright/test';

test('English shell fits a representative phone viewport', async ({ page }) => {
  await page.goto('http://127.0.0.1:4200/');

  await expect(
    page.getByRole('heading', { name: 'A dependable foundation for your collection' }),
  ).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth),
  );
});

test('Russian shell is localized at phone width', async ({ page }) => {
  await page.goto('http://127.0.0.1:4201/');

  await expect(
    page.getByRole('heading', { name: 'Надёжная основа для вашей коллекции' }),
  ).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('lang', 'ru');
  await expect(page.getByRole('button', { name: 'Проверить API' })).toBeVisible();
});
