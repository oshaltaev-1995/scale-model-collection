import { expect, test } from '@playwright/test';
import { englishOrigin, russianOrigin } from './environment';

for (const origin of [englishOrigin, russianOrigin]) {
  test('retired demo links cannot start a second workspace at ' + origin, async ({ page }) => {
    const requests: string[] = [];
    page.on('request', (request) => {
      if (/\/demo-assets\/|\/demo\.routes-/u.test(request.url())) requests.push(request.url());
    });
    await page.goto(origin + '/demo');
    await expect(page).toHaveURL(origin + '/');
    await page.goto(origin + '/demo/collections');
    await expect(page).toHaveURL(origin + '/unavailable');
    await expect(page.locator('app-demo-shell')).toHaveCount(0);
    expect(requests).toEqual([]);
  });
}
