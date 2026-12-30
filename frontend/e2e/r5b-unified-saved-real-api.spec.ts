import { BrowserContext, expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const evidenceDirectory = process.env['SMC_R5B_EVIDENCE_DIR'];
const password = 'bounded R5B browser passphrase';
const targetEmail = 'r5b-target@example.com';
const viewerEmail = 'r5b-viewer@example.com';
const targetHandle = 'r5b-target';
const collectionSlug = 'r5b-public-collection';
const targetCollectionId = '75b00000-0000-4000-8000-000000000002';
const physicalItemId = '75b00000-0000-4000-8000-000000000003';
const postId = '75b00000-0000-4000-8000-000000000005';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R5B_REAL_SAVED'] !== '1',
  'requires the guarded isolated R5B real-API fixture',
);

test('collector saves all three target types and returns through bounded Saved context', async ({
  context,
  page,
}) => {
  test.setTimeout(180_000);
  await login(context, viewerEmail);

  await page.goto(`${englishOrigin}/u/${targetHandle}/collections/${collectionSlug}`);
  const collectionSave = page.getByRole('button', { name: 'Add to bookmarks', exact: true });
  await collectionSave.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: 'Remove from bookmarks' })).toBeVisible();

  await page.goto(`${englishOrigin}/u/${targetHandle}/items/${physicalItemId}`);
  const itemSave = page.getByRole('button', { name: 'Save', exact: true });
  await itemSave.focus();
  await page.keyboard.press('Space');
  await expect(page.getByRole('button', { name: 'Bookmarked' })).toBeVisible();

  await page.goto(`${englishOrigin}/community/posts/${postId}`);
  const post = page.locator('app-community-post-card');
  await post.getByRole('button', { name: 'Add to bookmarks', exact: true }).focus();
  await page.keyboard.press('Enter');
  await expect(
    post.getByRole('button', { name: 'Remove from bookmarks', exact: true }),
  ).toHaveAttribute('aria-pressed', 'true');

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/saved?kind=all`);
  await setTheme(page, 'light');
  await expect(page.getByRole('heading', { name: 'R5B Public Collection' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'R5B physical saved model' })).toBeVisible();
  await expect(
    page.getByText('R5B Community Post saved through the real interface.'),
  ).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Bookmarks', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Physical items', exact: true })).toBeVisible();
  await expect(page.getByText('3', { exact: true }).first()).toBeVisible();
  await expectNoOverflow(page);

  await page.route('**/api/v1/saved/unified?kind=posts**', (route) =>
    route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({ detail: { code: 'SAVED_READ_UNAVAILABLE' } }),
    }),
  );
  await page
    .getByRole('navigation', { name: 'Bookmark filters' })
    .getByRole('link', { name: 'Posts', exact: true })
    .click();
  await expect(page.getByRole('alert')).toContainText('Bookmarks are temporarily unavailable');
  await expect(page.getByRole('heading', { name: 'R5B Public Collection' })).toHaveCount(0);
  await expect(page.getByRole('heading', { name: 'R5B physical saved model' })).toHaveCount(0);
  await expect(page.locator('.saved-count')).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Next', exact: true })).toHaveCount(0);
  await capture(page, '02-posts-error-en-light-1440.png');
  await page.unroute('**/api/v1/saved/unified?kind=posts**');
  await page.getByRole('button', { name: 'Retry', exact: true }).click();
  await expect(
    page.getByText('R5B Community Post saved through the real interface.'),
  ).toBeVisible();

  // Exact aggregate removal is reflected by the established source state. A
  // real subsequent source Save creates a fresh relationship without dual writes.
  const collectionsResponse = page.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/saved/unified') &&
      new URL(response.url()).searchParams.get('kind') === 'collections',
  );
  await page
    .getByRole('navigation', { name: 'Bookmark filters' })
    .getByRole('link', { name: 'Collections', exact: true })
    .click();
  expect((await collectionsResponse).status()).toBe(200);
  await expect(page).toHaveURL(/saved\?kind=collections$/u);
  const collectionCard = page
    .getByRole('heading', { name: 'R5B Public Collection' })
    .locator('xpath=ancestor::li');
  await collectionCard.getByRole('button', { name: 'Remove from bookmarks', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'No bookmarks here yet' })).toBeVisible();
  await page.goto(`${englishOrigin}/u/${targetHandle}/collections/${collectionSlug}`);
  await expect(page.getByRole('button', { name: 'Add to bookmarks', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Add to bookmarks', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Remove from bookmarks' })).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/saved?kind=items`);
  await setTheme(page, 'light');
  const itemLink = page.getByRole('link', { name: 'R5B physical saved model' });
  await expect(itemLink).toBeVisible();
  await itemLink.focus();
  await page.keyboard.press('Enter');
  const returnLink = page.getByRole('link', { name: 'Back to Bookmarks' });
  await expect(returnLink).toBeVisible();
  await returnLink.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/saved\?kind=items&savedReturn=/u);
  await expect(page.getByRole('link', { name: 'R5B physical saved model' })).toBeFocused();
  await expectNoOverflow(page);
  await page.goBack();
  await expect(page.getByRole('link', { name: 'Back to Bookmarks' })).toBeVisible();
  await page.goForward();
  await expect(page.getByRole('heading', { name: 'R5B physical saved model' })).toBeVisible();
});

test('Post becomes a neutral relationship and remains removable without content access', async ({
  browser,
  context,
  page,
}) => {
  test.setTimeout(120_000);
  await login(context, viewerEmail);

  const sourceBefore = await context.request.get(`${gatewayOrigin}/api/v1/community/saved`);
  expect(sourceBefore.status()).toBe(200);
  expect((await sourceBefore.json()).items).toHaveLength(1);

  const owner = await browser.newContext({ serviceWorkers: 'block' });
  await login(owner, targetEmail);
  const deleted = await owner.request.delete(`${gatewayOrigin}/api/v1/community/posts/${postId}`, {
    headers: await unsafeHeaders(owner),
    data: {},
  });
  expect(deleted.status()).toBe(204);
  await owner.close();

  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${russianOrigin}/saved?kind=posts`);
  await setTheme(page, 'dark');
  await expect(page.getByText('Материал сейчас недоступен.', { exact: true })).toBeVisible();
  await expect(page.getByText('R5B Community Post')).toHaveCount(0);
  await expect(page.getByText('R5B Target Collector')).toHaveCount(0);
  await expect(page.locator('a[href*="community/posts"]')).toHaveCount(0);
  await page.getByText('Материал сейчас недоступен.', { exact: true }).scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '01-neutral-post-ru-dark-320.png');

  const remove = page.getByRole('button', { name: 'Убрать из закладок', exact: true });
  await remove.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { name: 'Здесь пока нет закладок' })).toBeVisible();
  const sourceAfter = await context.request.get(`${gatewayOrigin}/api/v1/community/saved`);
  expect(sourceAfter.status()).toBe(200);
  expect((await sourceAfter.json()).items).toEqual([]);

  await page.setViewportSize({ width: 768, height: 900 });
  await page.goto(`${englishOrigin}/saved?kind=items&cursor=not-base64!`);
  await setTheme(page, 'dark');
  await expect(page.getByRole('alert')).toContainText('This bookmark page is no longer available.');
  await expectNoOverflow(page);
  await page.getByRole('button', { name: 'Return to first page' }).click();
  await expect(page.getByRole('heading', { name: 'R5B physical saved model' })).toBeVisible();
});

test('the Posts filter is localized and the duplicate Community list is gone', async ({
  context,
  page,
}) => {
  await login(context, viewerEmail);
  await page.setViewportSize({ width: 768, height: 900 });
  await page.goto(`${russianOrigin}/community`);
  await setTheme(page, 'dark');
  await expect(page.getByRole('link', { name: 'Открыть публикации в закладках' })).toBeVisible();
  await expect(page.locator('app-community-post-card')).toHaveCount(0);
  await page.getByRole('link', { name: 'Открыть публикации в закладках' }).click();
  await expect(page).toHaveURL(/\/ru\/saved\?kind=posts$/u);
  await expect(page.getByRole('heading', { name: 'Здесь пока нет закладок' })).toBeVisible();
  await expectNoOverflow(page);
});

test('page 2 target return keeps a Saved predecessor independent of browser history', async ({
  browser,
  context,
  page,
}) => {
  test.setTimeout(180_000);
  await login(context, viewerEmail);
  const owner = await browser.newContext({ serviceWorkers: 'block' });
  await login(owner, targetEmail);
  for (let index = 1; index <= 24; index += 1) {
    const created = await owner.request.post(
      `${gatewayOrigin}/api/v1/collections/${targetCollectionId}/items`,
      {
        headers: await unsafeHeaders(owner),
        data: { name: `R5B page item ${String(index).padStart(2, '0')}` },
      },
    );
    expect(created.status()).toBe(201);
    const item = await created.json();
    const published = await owner.request.put(`${gatewayOrigin}/api/v1/privacy/items/${item.id}`, {
      headers: await unsafeHeaders(owner),
      data: { visibility: 'public', expected_updated_at: item.updated_at },
    });
    expect(published.status()).toBe(200);
    const saved = await context.request.put(
      `${gatewayOrigin}/api/v1/saved/items/${targetHandle}/${item.id}`,
      { headers: await unsafeHeaders(context), data: {} },
    );
    expect(saved.status()).toBe(200);
  }
  await owner.close();

  await page.setViewportSize({ width: 768, height: 900 });
  await page.goto(`${englishOrigin}/saved?kind=all`);
  await expect(page.getByRole('heading', { name: 'R5B page item 24' })).toBeVisible();
  const next = page.getByRole('link', { name: 'Next', exact: true });
  await next.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/saved\?kind=all&cursor=/u);
  await expect(page.getByRole('heading', { name: 'R5B physical saved model' })).toBeVisible();

  const itemLink = page.getByRole('link', { name: 'R5B physical saved model' });
  await itemLink.focus();
  await page.keyboard.press('Enter');
  const returnLink = page.getByRole('link', { name: 'Back to Bookmarks' });
  await returnLink.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/saved\?/u);
  await expect.poll(() => new URL(page.url()).searchParams.get('savedReturn')).not.toBeNull();
  expect(new URL(page.url()).searchParams.get('kind')).toBe('all');
  expect(new URL(page.url()).searchParams.get('cursor')).not.toBeNull();
  await expect(page.getByRole('link', { name: 'R5B physical saved model' })).toBeFocused();
  await setTheme(page, 'light');
  await expectNoOverflow(page);
  await capture(page, '03-page-2-return-en-light-768.png');

  const previous = page.getByRole('button', { name: 'Previous', exact: true });
  await previous.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/saved\?kind=all$/u);
  await expect(page.getByRole('heading', { name: 'R5B page item 24' })).toBeVisible();

  await page.goBack();
  await expect(page.getByRole('heading', { name: 'R5B physical saved model' })).toBeVisible();
  await page.goForward();
  await expect(page.getByRole('heading', { name: 'R5B page item 24' })).toBeVisible();
});

async function login(context: BrowserContext, email: string): Promise<void> {
  expect((await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`)).status()).toBe(200);
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email, password },
  });
  expect(response.status()).toBe(200);
}

async function unsafeHeaders(context: BrowserContext): Promise<Record<string, string>> {
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === 'XSRF-TOKEN',
  )?.value;
  return { Origin: gatewayOrigin, 'X-XSRF-TOKEN': token ?? '' };
}

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  await page.evaluate((value) => {
    localStorage.setItem('smc-theme-preference', value);
    document.documentElement.dataset['theme'] = value;
  }, theme);
  await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
}

async function expectNoOverflow(page: Page): Promise<void> {
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
  ).toBe(true);
}

async function capture(page: Page, filename: string): Promise<void> {
  if (!evidenceDirectory) return;
  const path = join(evidenceDirectory, filename);
  await mkdir(join(path, '..'), { recursive: true });
  await page.screenshot({ path, fullPage: false });
}
