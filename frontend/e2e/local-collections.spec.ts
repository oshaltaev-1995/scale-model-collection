import { expect, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

test.use({ serviceWorkers: 'allow' });

for (const [locale, origin] of [
  ['EN', englishOrigin],
  ['RU', russianOrigin],
] as const) {
  test(`${locale} on-device collection persists without sending collection mutations`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    const apiMutations: string[] = [];
    await page.route('**/api/v1/**', (route) => {
      if (!['GET', 'HEAD'].includes(route.request().method())) {
        apiMutations.push(`${route.request().method()} ${route.request().url()}`);
      }
      if (route.request().url().endsWith('/auth/me')) {
        return route.fulfill({ status: 401, contentType: 'application/json', body: '{}' });
      }
      return route.fulfill({ status: 200, contentType: 'application/json', body: '{}' });
    });

    await page.goto(`${origin}/collections/local`);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await page
      .getByPlaceholder(locale === 'RU' ? 'Новая локальная коллекция' : 'New local collection')
      .fill('Offline garage');
    await page
      .getByRole('button', { name: locale === 'RU' ? 'Создать коллекцию' : 'Create collection' })
      .click();
    await page
      .getByRole('button', {
        name: locale === 'RU' ? 'Добавить локальную модель' : 'Add local item',
      })
      .click();
    await page.locator('#local-name').fill('Moskvich-408');
    await page.locator('#local-manufacturer').fill('Tantal');
    await page.locator('#local-series').fill('Saratov');
    await page.locator('#local-scale').fill('1:43');
    await page.locator('#local-price').fill('1250.50');
    await page.locator('#local-currency').fill('RUB');
    await page
      .getByRole('button', { name: locale === 'RU' ? 'Сохранить модель' : 'Save item' })
      .click();
    await page.locator('.photo-editor input[type=file]').setInputFiles({
      name: 'model.jpg',
      mimeType: 'image/jpeg',
      buffer: Buffer.from([0xff, 0xd8, 0xff, 0xd9]),
    });
    await expect(page.getByAltText('model.jpg')).toBeVisible();

    await page.reload();
    const card = page.getByRole('button', { name: /Moskvich-408/ });
    await expect(card).toBeVisible();
    await expect(card).toContainText('Tantal · Saratov · 1:43');
    await expect(card).toContainText(locale === 'RU' ? 'Во владении' : 'Owned');
    await expect(card.locator('img')).toBeVisible();
    await expect(card).not.toContainText('— · —');
    await expect(page.locator('.restore-panel')).not.toHaveAttribute('open', '');

    await page
      .getByRole('button', { name: locale === 'RU' ? 'Меню' : 'Menu', exact: true })
      .click();
    const theme = page
      .locator('.public-drawer')
      .getByLabel(locale === 'RU' ? 'Оформление' : 'Appearance', { exact: true });
    await theme.selectOption('dark');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    await expect(page.locator('body')).not.toHaveCSS('overflow-x', 'scroll');
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
    ).toBe(true);

    await page.evaluate(async () => {
      if ('serviceWorker' in navigator) {
        await navigator.serviceWorker.ready;
      }
    });
    await page.context().setOffline(true);
    await page.reload();
    await expect(page.getByRole('button', { name: /Moskvich-408/ })).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

    await page.getByRole('button', { name: /Moskvich-408/ }).click();
    page.once('dialog', (dialog) => dialog.accept());
    await page
      .getByRole('button', { name: locale === 'RU' ? 'Удалить модель' : 'Delete item' })
      .click();
    await expect(card).toHaveCount(0);
    expect(apiMutations).toEqual([]);
  });
}
