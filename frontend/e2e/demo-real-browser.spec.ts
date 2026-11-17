import { join } from 'node:path';
import { expect, test, type Page } from '@playwright/test';
import manifest from '../public/demo-assets/v1/manifest.json';
import type { DemoState } from '../src/app/demo/demo-state';
import { englishOrigin, russianOrigin } from './environment';

const workshop = 'Workshop van';
const testItem = 'Demo browser collector miniature';
const wantedItem = 'Demo browser wishlist miniature';

async function capture(page: Page, name: string) {
  const directory = process.env['SMC_DEMO_SCREENSHOTS'];
  if (!directory || test.info().project.name !== 'chromium') return;

  await page.evaluate(() => document.fonts.ready);
  await expect
    .poll(() =>
      page.locator('img[src*="/demo-assets/v1/"]:visible').evaluateAll(
        (images) =>
          images.filter((image) => {
            const bitmap = image as HTMLImageElement;
            const bounds = bitmap.getBoundingClientRect();
            return (
              bounds.top < innerHeight &&
              bounds.bottom > 0 &&
              (!bitmap.complete || !bitmap.naturalWidth)
            );
          }).length,
      ),
    )
    .toBe(0);
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth - innerWidth))
    .toBeLessThanOrEqual(1);
  await page.screenshot({ path: join(directory, 'demo-' + name + '.png'), animations: 'disabled' });
}

function demoNav(page: Page) {
  return page.locator('app-demo-shell nav.demo-nav');
}

async function visitDemo(page: Page) {
  await page.goto(englishOrigin + '/demo');
  await expect(page).toHaveURL(/\/en\/demo\/collections(?:\?|$)/);
  await expect(page.locator('app-demo-shell')).toBeVisible();
}

async function selectCollections(page: Page, names?: string[]) {
  await page.getByRole('button', { name: 'Choose Collections', exact: true }).click();
  const chooser = page.getByRole('dialog', { name: 'Choose Collections' });
  if (names) {
    await chooser.getByRole('radio', { name: 'Selected collections' }).check();
    for (const option of await chooser.getByRole('checkbox').all()) {
      const label = (await option.locator('..').textContent()) ?? '';
      await option.setChecked(names.some((name) => label.includes(name)));
    }
  } else {
    await chooser.getByRole('radio', { name: 'All collections' }).check();
  }
  await chooser.getByRole('button', { name: 'Apply scope' }).click();
  await expect(chooser).toBeHidden();
}

async function quickAdd(page: Page, name: string) {
  await page.getByRole('button', { name: 'Quick Add', exact: true }).click();
  const quickAdd = page.getByRole('dialog', { name: 'Add an item' });
  await quickAdd.locator('#quick-collection').selectOption({ label: 'Display cabinet' });
  await quickAdd.locator('#quick-name').fill(name);
  await quickAdd.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  await expect(page).toHaveURL(/\/en\/demo\/items\/[a-f0-9-]+/);
}

async function refreshAndReadItem(page: Page, name: string) {
  await page.reload();
  await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
}

function observeDemoTraffic(page: Page) {
  const violations: string[] = [];
  const errors: string[] = [];
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.startsWith('/api/')) {
      violations.push(request.method() + ' ' + new URL(request.url()).pathname);
    }
  });
  page.on('pageerror', (error) => errors.push(error.message));
  return { violations, errors };
}

test('public demo uses persistent local data across tabs, language changes and reset', async ({
  page,
  context,
  browserName,
}) => {
  const { violations, errors } = observeDemoTraffic(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await visitDemo(page);
  if (browserName !== 'webkit') {
    await demoNav(page).getByRole('link', { name: 'Collections', exact: true }).focus();
    await page.keyboard.press('Tab');
    await expect(demoNav(page).getByRole('link', { name: 'Catalogue' })).toBeFocused();
    await page.keyboard.press('Shift+Tab');
    await expect(demoNav(page).getByRole('link', { name: 'Collections' })).toBeFocused();
  }
  await quickAdd(page, testItem);
  const itemPath = new URL(page.url()).pathname.replace(/^\/en/u, '');
  await refreshAndReadItem(page, testItem);

  const otherTab = await context.newPage();
  const otherTraffic = observeDemoTraffic(otherTab);
  await otherTab.goto(englishOrigin + itemPath);
  await expect(otherTab.getByRole('heading', { name: testItem, exact: true })).toBeVisible();

  if (browserName === 'chromium') {
    await page.getByRole('button', { name: 'Fill in details', exact: true }).click();
    await page.locator('input[name="colour"]').fill('An unsaved colour selection');
    await demoNav(otherTab).getByRole('link', { name: 'Collections', exact: true }).click();
    await quickAdd(otherTab, 'Second tab demonstration');
    await expect(page.getByRole('button', { name: 'Refresh demo' })).toBeVisible();
    await expect(page.locator('input[name="colour"]')).toHaveValue('An unsaved colour selection');
    await page.locator('.edit-workspace > .section-heading > button').click();
    await page
      .getByRole('alertdialog')
      .getByRole('button', { name: 'Leave without saving', exact: true })
      .click();
    await page.getByRole('button', { name: 'Refresh demo' }).click();
    await expect(page.getByRole('heading', { name: testItem, exact: true })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Refresh demo' })).toHaveCount(0);
    await otherTab.goto(englishOrigin + itemPath);
    await expect(otherTab.getByRole('heading', { name: testItem, exact: true })).toBeVisible();
  }

  await page.locator('.demo-preferences summary').click();
  await page.getByRole('link', { name: 'RU', exact: true }).click();
  await expect(page).toHaveURL((url) => url.pathname === '/ru' + itemPath);
  await expect(page.locator('html')).toHaveAttribute('lang', /^ru/u);
  await page.setViewportSize({ width: 320, height: 780 });
  await page.locator('.demo-preferences summary').click();
  await page.locator('[data-theme-choice="dark"]').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.locator('.demo-preferences summary').click();
  await capture(page, 'quick-add-ru-dark-320');
  await expect(page.getByRole('heading', { name: testItem, exact: true })).toBeVisible();
  await page.locator('.demo-preferences summary').click();
  await page.getByRole('link', { name: 'EN', exact: true }).click();
  await expect(page).toHaveURL((url) => url.pathname === '/en' + itemPath);

  const resetTrigger = page.getByRole('button', { name: 'Start over', exact: true });
  await resetTrigger.focus();
  await page.keyboard.press('Enter');
  const reset = page.getByRole('alertdialog', { name: 'Start over' });
  await expect(reset.getByRole('button', { name: 'Cancel', exact: true })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(reset).toBeHidden();
  await expect(resetTrigger).toBeFocused();
  await resetTrigger.click();
  await capture(page, 'reset-en-dark-320');
  await reset.getByRole('button', { name: 'Start over', exact: true }).click();
  await expect(page).toHaveURL(/\/en\/demo\/collections(?:\?|$)/);
  await expect(otherTab.getByRole('heading', { name: testItem, exact: true })).toHaveCount(0);
  await expect(otherTab.getByText(/Could not load the item/i).first()).toBeVisible();
  expect([...violations, ...otherTraffic.violations]).toEqual([]);
  expect([...errors, ...otherTraffic.errors]).toEqual([]);
});

test('existing collector pages complete the local demo journey', async ({ page }) => {
  test.setTimeout(110_000);
  const { violations, errors } = observeDemoTraffic(page);
  await page.setViewportSize({ width: 1440, height: 960 });
  await visitDemo(page);
  await expect(page.locator('[data-collection-item-link]').first()).toBeVisible();
  await capture(page, 'first-collection-en-light-1440');

  await selectCollections(page, ['Service vehicles']);
  await expect(page.getByRole('link', { name: workshop, exact: true })).toBeVisible();
  await selectCollections(page, ['Special editions']);
  await expect(page.getByRole('link', { name: 'Rally project miniature' })).toBeVisible();
  await selectCollections(page, ['Service vehicles', 'Special editions']);
  await expect(page.getByRole('link', { name: workshop, exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Rally project miniature' })).toBeVisible();
  await selectCollections(page);
  await expect(page).toHaveURL(/scope=all/u);
  await page.locator('#search').fill(workshop);
  await page.locator('#search').press('Enter');
  await page.locator('#sort').selectOption('name');
  await page.locator('details.filters summary').click();
  await page.locator('select[name="filterCondition"], #filter-condition').selectOption('good');
  await page.getByRole('button', { name: 'Apply filters', exact: true }).click();
  await expect(page).toHaveURL(/condition=good/u);
  await page.getByRole('button', { name: 'Gallery', exact: true }).click();
  await expect(page.locator('.gallery-grid [data-collection-item-link]')).toHaveCount(1);
  await expect(page.getByRole('link', { name: workshop, exact: true })).toBeVisible();

  await quickAdd(page, testItem);
  const itemUrl = page.url().split('?')[0];
  await page.getByRole('button', { name: 'Fill in details', exact: true }).click();
  await page.locator('input[name="colour"]').fill('Deep purple');
  await page.getByText('Description & private notes', { exact: true }).click();
  await page.locator('textarea[name="privateNotes"]').fill('Private browser-only note');
  await page.getByRole('button', { name: 'Save item information' }).click();
  await expect(page.getByText('Deep purple', { exact: true })).toBeVisible();
  const closeEditor = page.locator('.edit-workspace > .section-heading > button');
  await closeEditor.click();

  const itemActions = page.getByRole('button', { name: 'More item actions' });
  const itemRecord = page.locator('#item-action-disclosure');
  await itemActions.click();
  await itemRecord.getByRole('button', { name: 'Acquisition', exact: true }).click();
  await page.locator('[name="acquisitionSeller"]').fill('Demo browser test seller');
  await page.locator('[name="acquisitionStart"]').fill('2025-05-07');
  await page.locator('[name="acquisitionPrice"]').fill('15.50');
  await page.locator('[name="acquisitionCurrency"]').fill('EUR');
  await capture(page, 'acquisition-en-light-1440');
  await page.getByRole('button', { name: 'Save acquisition' }).click();
  await expect(page.getByText('Acquisition saved.', { exact: true })).toBeVisible();
  await expect(itemActions).toBeFocused();
  await itemActions.click();
  await itemRecord.getByRole('button', { name: 'Acquisition', exact: true }).click();
  await expect(page.locator('[name="acquisitionPrice"]')).toHaveValue('15.5000');
  await closeEditor.click();
  await expect(itemActions).toBeFocused();

  await itemActions.click();
  await itemRecord.getByRole('button', { name: 'Tags', exact: true }).click();
  await page.locator('#new-tag-name').fill('Demo browser tag');
  await page.getByRole('button', { name: 'Create Tag', exact: true }).click();
  await page.getByRole('button', { name: 'Save Tags', exact: true }).click();
  await expect(
    page
      .getByLabel('Assigned Tags', { exact: true })
      .getByText('Demo browser tag', { exact: true }),
  ).toBeVisible();
  await expect(itemActions).toBeFocused();

  await itemActions.click();
  await itemRecord.getByRole('button', { name: 'Packaging', exact: true }).click();
  await page.locator('[name="packagingPresence"]').selectOption('present');
  await page.locator('[name="packagingKind"]').selectOption('original');
  await page.locator('[name="packagingDescription"]').fill('Demo browser original box');
  await page.getByRole('button', { name: 'Save packaging', exact: true }).click();
  await expect(page.getByText('Packaging history saved.', { exact: true })).toBeVisible();
  await expect(itemActions).toBeFocused();
  await expect(page.getByText('Demo browser original box')).toBeVisible();

  const catalogue = manifest.assets.find(({ key }) => key === 'al-60')!;
  await itemActions.click();
  await page.locator('[data-catalogue-link-action]').click();
  await page.locator('#catalogue-search').fill('IZH-2126');
  await page.locator('form.catalogue-search button[type=submit]').click();
  await page.locator('#catalogue-link-' + catalogue.item_id).click();
  await expect(itemActions).toBeFocused();
  await expect(page.getByText('Deep purple', { exact: true })).toBeVisible();
  await expect(page.getByText('Private browser-only note')).toBeVisible();
  await expect(page.locator('img.prototype-hero-image')).toBeVisible();
  await capture(page, 'linked-personal-en-light-1440');

  await demoNav(page).getByRole('link', { name: 'Catalogue', exact: true }).click();
  await page.locator('#catalogue-query').fill('IZH-2126');
  await page.locator('form.catalogue-filters button[type=submit]').click();
  const card = page.locator('app-catalogue-card').filter({ hasText: catalogue.name.en });
  await expect(page.locator('app-catalogue-card')).toHaveCount(1);
  await capture(page, 'catalogue-filtered-en-light-1440');
  await card.locator('a[href$="/items/' + catalogue.item_id + '"]').click();
  await expect(page).toHaveURL(new RegExp('/demo/catalogue/items/' + catalogue.item_id));
  await expect(page.getByRole('button', { name: 'Open my copies', exact: true })).toBeVisible();

  const seriesLink = page.locator('a[href$="/series/' + catalogue.series!.id + '"]').first();
  await seriesLink.click();
  await expect(page).toHaveURL(new RegExp('/demo/catalogue/series/' + catalogue.series!.id));
  const progress = page.locator('.series-progress');
  await expect(progress).toContainText(/In my collection: \d+ of \d+/u);
  const alreadyOwned = await progress.innerText();
  const target = manifest.assets.find(({ key }) => key === 'al-67')!;
  const seriesCard = page.locator('app-catalogue-card').filter({ hasText: target.name.en });
  let dialog = page.getByRole('dialog');
  for (const action of ['Add to collection', 'Add another copy']) {
    await seriesCard.getByRole('button', { name: action, exact: true }).click();
    await dialog
      .getByRole('combobox', { name: 'Collection' })
      .selectOption({ label: 'Service vehicles' });
    await dialog.getByRole('button', { name: 'Add to collection', exact: true }).click();
    await dialog.getByRole('button', { name: 'Continue browsing', exact: true }).click();
    const baseline = Number(/In my collection: (\d+)/u.exec(alreadyOwned)?.[1]);
    await expect(progress).toContainText('In my collection: ' + (baseline + 1) + ' of');
  }
  await capture(page, 'series-progress-en-light-1440');
  await seriesCard.getByRole('button', { name: 'Open my copies', exact: true }).click();
  await expect(dialog.locator('.copy-list a')).toHaveCount(2);
  await expect(dialog.locator('.copy-list')).toContainText('Service vehicles');
  await page.keyboard.press('Escape');

  await demoNav(page).getByRole('link', { name: 'Wishlist', exact: true }).click();
  await page.getByRole('button', { name: 'Add wanted model' }).click();
  dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: 'Manual entry' }).click();
  await dialog.locator('[name="wishlistName"]').fill(wantedItem);
  await dialog.getByRole('button', { name: 'Save', exact: true }).click();
  const wanted = page.locator('article.wishlist-card').filter({ hasText: wantedItem });
  await expect(wanted).toBeVisible();
  const removable = 'Demo browser removable wishlist miniature';
  await page.getByRole('button', { name: 'Add wanted model' }).click();
  await dialog.getByRole('button', { name: 'Manual entry' }).click();
  await dialog.locator('[name="wishlistName"]').fill(removable);
  await dialog.getByRole('button', { name: 'Save', exact: true }).click();
  const removableCard = page.locator('article.wishlist-card').filter({ hasText: removable });
  await removableCard.locator('summary').click();
  page.once('dialog', (confirm) => confirm.accept());
  await removableCard.getByRole('button', { name: 'Remove Wishlist item ' + removable }).click();
  await expect(removableCard).toHaveCount(0);
  await wanted
    .getByRole('button', {
      name: 'Add to collection: ' + wantedItem,
      exact: true,
    })
    .click();
  await dialog
    .locator('footer')
    .getByRole('button', { name: 'Create owned item', exact: true })
    .click();
  await expect(page).toHaveURL(/\/en\/demo\/items\/[a-f0-9-]+/u);
  await expect(page.getByRole('heading', { name: wantedItem, exact: true })).toBeVisible();
  await demoNav(page).getByRole('link', { name: 'Wishlist', exact: true }).click();
  await page.getByRole('button', { name: 'Fulfilled', exact: true }).click();
  await expect(wanted).toBeVisible();

  await demoNav(page).getByRole('link', { name: 'Analytics', exact: true }).click();
  const curated = page.locator('[data-state="curated"] dd');
  await expect(curated).toHaveText('21');
  const beforeRemoval = Number(await curated.textContent());
  await capture(page, 'analytics-updated-en-light-1440');
  await page.goto(itemUrl);
  await page.getByRole('button', { name: 'More item actions', exact: true }).click();
  await page.getByRole('button', { name: 'Remove model', exact: true }).click();
  await page.getByRole('button', { name: 'I added it by mistake' }).click();
  await page.getByRole('button', { name: 'Move to Recently Deleted', exact: true }).click();
  await demoNav(page).getByRole('link', { name: 'Analytics', exact: true }).click();
  await expect(curated).toHaveText(String(beforeRemoval - 1));
  await demoNav(page).getByRole('link', { name: 'Collections', exact: true }).click();
  await page.getByRole('tab', { name: 'Recently Deleted', exact: true }).click();
  const removed = page
    .locator('tr:visible, article.mobile-item-row:visible, article.item-card:visible')
    .filter({ hasText: testItem });
  await expect(removed).toBeVisible();
  await removed.locator('summary').click();
  await capture(page, 'recently-deleted-en-light-1440');
  await removed.getByRole('button', { name: 'Restore', exact: true }).click();
  await expect(removed).toHaveCount(0);
  await page.goto(itemUrl);
  await expect(page.getByRole('heading', { name: testItem, exact: true })).toBeVisible();
  await demoNav(page).getByRole('link', { name: 'Analytics', exact: true }).click();
  await expect(curated).toHaveText(String(beforeRemoval));
  expect(violations).toEqual([]);
  expect(errors).toEqual([]);
});

test('normal login entry opens demo and exits through real app routing', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(englishOrigin + '/');
  await expect(
    page.getByRole('link', { name: 'Browse Catalogue', exact: true }).first(),
  ).toBeVisible();
  const demo = page.getByRole('link', { name: 'Try the demo', exact: true });
  await expect(demo).toBeVisible();
  await demo.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/en\/demo\/collections/u);
  await expect(page.locator('app-demo-shell')).toBeVisible();
  await expect(page.locator('[data-collection-item-link]:visible').first()).toBeVisible();
  await capture(page, 'first-collection-en-light-390');
  await page.locator('app-demo-shell a[href="/en/login"]').click();
  await expect(page).toHaveURL(/\/en\/login/u);
  await expect(demo).toBeVisible();
});

interface DemoBrowserSnapshot {
  epoch: string;
  revision: number;
  seedTitleRevision: number;
  state: DemoState;
}

function readOrReplaceDemoSnapshot(page: Page, replacement?: DemoBrowserSnapshot) {
  return page.evaluate(async (record) => {
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
      const request = indexedDB.open('oma-verstas-public-demo-v1', 1);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    try {
      return await new Promise<DemoBrowserSnapshot>((resolve, reject) => {
        const transaction = db.transaction('demo', record ? 'readwrite' : 'readonly');
        const store = transaction.objectStore('demo');
        if (record) store.put(record, 'state');
        const read = store.get('state');
        transaction.oncomplete = () => resolve(read.result);
        transaction.onabort = () => reject(transaction.error);
      });
    } finally {
      db.close();
    }
  }, replacement);
}

test('sports Pobeda title updates only its untouched demo item through IndexedDB', async ({
  browser,
  page,
}) => {
  const sportCatalogueId = '059b0628-5305-4438-ba2c-65c5b3c6913c';
  const sportSeedId = 'de000002-2025-4000-8000-000000000013';
  const oldTitle = 'GAZ-M-20 Pobeda "Victory" Sport SG1';
  const title = 'GAZ-M20V «Pobeda-Sport»';
  const russianTitle = 'ГАЗ-М20В «Победа-Спорт»';
  const { violations, errors } = observeDemoTraffic(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(englishOrigin + '/demo/catalogue/items/' + sportCatalogueId);
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible();
  await page.goto(englishOrigin + '/demo/items/' + sportSeedId);
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible();

  const freshRussian = await browser.newContext({ serviceWorkers: 'block' });
  try {
    const russianPage = await freshRussian.newPage();
    await russianPage.setViewportSize({ width: 390, height: 844 });
    await russianPage.goto(russianOrigin + '/demo/catalogue/items/' + sportCatalogueId);
    await expect(
      russianPage.getByRole('heading', { name: russianTitle, exact: true }),
    ).toBeVisible();
    await capture(russianPage, 'pobeda-catalogue-ru-390');
    await russianPage.goto(russianOrigin + '/demo/items/' + sportSeedId);
    await expect(
      russianPage.getByRole('heading', { name: russianTitle, exact: true }),
    ).toBeVisible();
  } finally {
    await freshRussian.close();
  }

  const oldSnapshot = await readOrReplaceDemoSnapshot(page);
  expect(oldSnapshot.seedTitleRevision).toBe(3);
  oldSnapshot.seedTitleRevision = 2;
  const sport = oldSnapshot.state.items.find(({ id }) => id === sportSeedId)!;
  expect(sport.catalogue_item_id).toBe(sportCatalogueId);
  sport.name = oldTitle;
  sport.private_notes = 'Original visitor note';
  oldSnapshot.state.acquisitions[sport.id].price = '41.70';
  const retainedCopy = { ...sport, id: 'e8343620-ec09-4502-b349-4d7a9f180862' };
  oldSnapshot.state.items.push(retainedCopy);
  await readOrReplaceDemoSnapshot(page, oldSnapshot);

  await page.reload();
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible();
  await expect(page.getByText('Original visitor note', { exact: true })).toBeVisible();
  await capture(page, 'pobeda-migrated-item-en-1440');
  const expected = structuredClone(oldSnapshot);
  expected.seedTitleRevision = 3;
  expected.revision++;
  expected.state.items.find(({ id }) => id === sportSeedId)!.name = title;
  expect(await readOrReplaceDemoSnapshot(page)).toEqual(expected);

  await page.goto(englishOrigin + '/demo/analytics');
  await page.locator('.recent-disclosure summary').click();
  const recent = page.locator('[aria-labelledby="recent-additions-title"]');
  await expect(recent.locator('a[href$="/' + sportSeedId + '"]')).toHaveText(title);
  await expect(recent.locator('a[href$="/' + retainedCopy.id + '"]')).toHaveText(oldTitle);
  await page.reload();
  await expect(recent.getByRole('heading', { name: 'Recent additions' })).toBeVisible();
  expect(await readOrReplaceDemoSnapshot(page)).toEqual(expected);
  expect(violations).toEqual([]);
  expect(errors).toEqual([]);
});
