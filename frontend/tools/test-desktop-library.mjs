// Exercise the installed application only in the disposable Windows build VM.
import assert from 'node:assert/strict';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { chromium } from 'playwright';

const { GITHUB_ACTIONS, RUNNER_ENVIRONMENT, RUNNER_TEMP, OMA_TEST_PORT } = process.env;
assert.equal(GITHUB_ACTIONS, 'true');
assert.equal(RUNNER_ENVIRONMENT, 'github-hosted');
assert.match(OMA_TEST_PORT, /^\d+$/u);
const snapshot = join(RUNNER_TEMP, 'oma-test-model.json');
const mode = process.argv[2];
assert.ok(['create', 'verify'].includes(mode));
const host = process.env.OMA_TEST_ADDRESS;
assert.ok(['127.0.0.1', '[::1]'].includes(host));
const browser = await chromium.connectOverCDP('http://' + host + ':' + OMA_TEST_PORT, {
  timeout: 15000,
});
try {
  const page = browser
    .contexts()
    .flatMap((c) => c.pages())
    .find((p) => new URL(p.url()).hostname === 'tauri.localhost');
  assert.ok(page, 'Expected the packaged OMA VERSTAS WebView');
  page.setDefaultTimeout(20000);
  const external = [];
  const failures = [];
  page.on('pageerror', (e) => failures.push(e.message.slice(0, 120)));
  await page.route('**/*', (route) => {
    const url = new URL(route.request().url());
    if (
      ['tauri.localhost', 'ipc.localhost', 'asset.localhost'].includes(url.hostname) ||
      ['data:', 'blob:'].includes(url.protocol)
    )
      return route.continue();
    external.push(url.hostname);
    return route.abort();
  });
  const click = (selector) => page.locator(selector).first().click();
  const go = (path) =>
    page.evaluate((p) => {
      location.hash = '#/' + p;
    }, path);
  const image = async (selector) => {
    const img = page.locator(selector).first();
    await img.waitFor();
    await img.evaluate((el) => el.decode());
    return img.getAttribute('src');
  };
  const photos = async () => {
    await page.locator('.strip .thumb').nth(4).waitFor();
    assert.equal(await page.locator('.strip .thumb').count(), 5);
    assert.equal(
      await page.locator('.strip .thumb').nth(3).getAttribute('aria-describedby'),
      'main-photo-label',
    );
    await image('app-shelf-gallery .image img');
  };
  const title = 'Тест Windows 1975';
  const garage = 'main a[href*="collections/models"]';
  await page.locator('app-shelf-reports').waitFor();
  if (mode === 'create') {
    await go('catalogue/items/e0043d18-c72a-4bcb-a22f-f926ba51afbd');
    await page.selectOption('#catalogue-execution', { index: 1 });
    await click('app-catalogue-shade-picker .tone:not([aria-haspopup])');
    await page.waitForFunction(() =>
      /White|Белый/i.test(document.querySelector('.colour-current')?.textContent ?? ''),
    );
    const photo = await image('main img[src*="offline/"]');
    await click('app-catalogue-collect-actions button');
    await click('.garage-toggle');
    await click('dialog[open] button.shelf-button.accent');
    await click('dialog[open] a.shelf-button.accent');
    assert.equal(await image('app-shelf-gallery .image img'), photo);
    await writeFile(snapshot, JSON.stringify({ photo }));
    console.log('Offline GAZ-24 saved with the selected white illustration.');
    await go('collections/new');
    await page.fill('#shelf-name', title);
    const files = ['collection', 'duplicates', 'favourites', 'catalogue', 'archive'].map(
      (key) => 'public/images/mila-' + key + '-hero.webp',
    );
    await page.locator('app-shelf-gallery input[type=file]').setInputFiles(files);
    await page.locator('.strip .thumb').nth(3).click();
    await click('.tools .cover');
    await click('button[type=submit].accent');
    await page.waitForSelector('.remove-model');
    await photos();
    console.log('Manually created model saved with five photos and cover number four.');
  } else {
    const { photo } = JSON.parse(await readFile(snapshot, 'utf8'));
    await page.locator(garage).filter({ hasText: title }).first().click();
    await photos();
    await go('collections');
    await page
      .locator(garage)
      .filter({ hasText: /GAZ-24|ГАЗ-24/iu })
      .first()
      .click();
    assert.equal(await image('app-shelf-gallery .image img'), photo);
    await go('wishlist');
    await page.locator('a[href*="catalogue/items/e0043d18"]').first().waitFor();
    console.log(
      'Verified both models, cover, all five photos, selected illustration and favourite after restart.',
    );
  }
  assert.deepEqual(external, []);
  assert.deepEqual(failures, []);
} finally {
  await browser.close();
}
