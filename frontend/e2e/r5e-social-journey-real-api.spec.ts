import { BrowserContext, expect, Locator, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const evidenceDirectory = process.env['SMC_R5E_EVIDENCE_DIR'];
const password = 'bounded R5D browser passphrase';
const ownerEmail = 'r5d-owner@example.com';
const activeEmail = 'r5d-active-follower@example.com';
const senderEmail = 'r5d-sender@example.com';
const ownerHandle = 'r5d-owner';
const senderHandle = 'r5d-sender';
const physicalItemId = '75d60000-0000-4000-8000-000000000014';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R5E_REAL_SOCIAL'] !== '1',
  'requires the guarded isolated R5E real-API fixture',
);

test('Community and profile preserve bounded late-page return state', async ({ browser }) => {
  test.setTimeout(180_000);
  const owner = await browser.newContext({ serviceWorkers: 'block' });
  const sender = await browser.newContext({ serviceWorkers: 'block' });
  await login(owner, ownerEmail);
  await login(sender, senderEmail);
  const page = await owner.newPage();
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/community?feed=following`);
  await chooseTheme(page, 'light');
  await expect(page.getByRole('tab', { name: 'Following' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await page.getByRole('button', { name: 'Load more' }).click();
  const laterCard = page
    .locator('[data-community-post]')
    .filter({ hasText: 'R5E bounded journey post 20' });
  await expect(laterCard).toBeVisible();

  const author = laterCard.getByRole('link', { name: 'R5D Allowed Sender', exact: true });
  await author.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(new RegExp(`/en/u/${senderHandle}\\?socialReturn=`));
  await expect(page.getByRole('heading', { name: 'R5D Allowed Sender' })).toBeVisible();
  await page.getByRole('link', { name: 'Back to Community' }).click();
  await expect(page).toHaveURL(/\/en\/community\?feed=following&socialReturn=/u);
  await expect(laterCard.getByRole('link', { name: 'Open post' })).toBeFocused();

  const discuss = laterCard.getByRole('link', { name: /^Discuss/u });
  await discuss.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/community\/posts\/.*\?socialReturn=.*#discussion/u);
  await expect(page.getByRole('heading', { name: 'Discussion' })).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(/\/community\?feed=following&socialReturn=/u);
  await expect(laterCard.getByRole('link', { name: 'Open post' })).toBeFocused();
  await expectNoOverflow(page);
  await capture(page, '01-community-late-page-return-en-light-1440.png');
  await page.goForward();
  await expect(page.getByRole('heading', { name: 'Discussion' })).toBeVisible();

  const postId = new URL(page.url()).pathname.split('/').at(-1) ?? '';
  const removed = await sender.request.delete(`${gatewayOrigin}/api/v1/community/posts/${postId}`, {
    headers: await unsafeHeaders(sender),
    data: {},
  });
  expect(removed.status()).toBe(204);
  await page.goBack();
  await expect(page.getByRole('heading', { name: 'Community posts' })).toBeFocused();
  await expect(page.getByText('R5E bounded journey post 20')).toHaveCount(0);
  await page.goForward();
  await expect(page.getByText('This post is unavailable.')).toBeVisible();
  await page.getByRole('link', { name: 'Back to Community' }).click();
  await expect(page.getByRole('heading', { name: 'Community posts' })).toBeFocused();

  await sender.close();
  await owner.close();
});

test('profile compose cancellation and existing-conversation open remain source-aware', async ({
  browser,
}) => {
  test.setTimeout(120_000);
  const sender = await browser.newContext({ serviceWorkers: 'block' });
  await login(sender, senderEmail);
  const page = await sender.newPage();
  await page.setViewportSize({ width: 768, height: 900 });
  await page.goto(`${englishOrigin}/u/${ownerHandle}`);
  await chooseTheme(page, 'dark');
  const message = page.getByRole('button', { name: 'Message', exact: true });
  await message.focus();
  await page.keyboard.press('Enter');
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  const lookupBefore = await sender.request.get(
    `${gatewayOrigin}/api/v1/direct-conversations/by-participant/${ownerHandle}`,
  );
  expect(lookupBefore.status()).toBe(200);
  expect((await lookupBefore.json()).conversation).toBeNull();

  await message.click();
  await page.getByLabel('First message').fill('R5E source-aware first message.');
  const created = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/direct-conversations') &&
      response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Send message' }).click();
  expect((await created).status()).toBe(201);
  await expect(page).toHaveURL(/\/messages\/.*\?socialReturn=/u);
  await expect(page.getByRole('link', { name: 'Back to collector profile' })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '02-messages-profile-return-en-dark-768.png');

  await page.getByRole('link', { name: 'Back to collector profile' }).click();
  const openExisting = page.getByRole('button', { name: 'Open conversation', exact: true });
  await expect(openExisting).toBeFocused();
  let postCount = 0;
  page.on('request', (request) => {
    if (
      request.method() === 'POST' &&
      new URL(request.url()).pathname.endsWith('/api/v1/direct-conversations')
    ) {
      postCount += 1;
    }
  });
  await openExisting.click();
  await expect(page).toHaveURL(/\/messages\/.*\?socialReturn=/u);
  expect(postCount).toBe(0);
  await page.getByRole('button', { name: 'Back to inbox' }).click();
  await expect(page.getByRole('link', { name: 'Back to collector profile' })).toBeVisible();

  await page.goto(`${englishOrigin}/u/${ownerHandle}/items/${physicalItemId}`);
  await expect(page.getByRole('button', { name: 'Propose exchange' })).toBeVisible();
  await sender.close();
});

test('Notifications keep the exact anchor, read semantics and explicit return', async ({
  browser,
}) => {
  test.setTimeout(120_000);
  const owner = await browser.newContext({ serviceWorkers: 'block' });
  const active = await browser.newContext({ serviceWorkers: 'block' });
  await login(owner, ownerEmail);
  await login(active, activeEmail);
  const post = await unsafeJson(owner, 'POST', '/api/v1/community/posts', {
    body: 'R5E notification journey post.',
    audience: 'public',
    links: [],
  });
  expect(post.status()).toBe(201);
  const postId = ((await post.json()) as { id: string }).id;
  const comment = await unsafeJson(active, 'POST', `/api/v1/community/posts/${postId}/comments`, {
    body: 'R5E notification journey comment.',
    parent_comment_id: null,
  });
  expect(comment.status()).toBe(201);

  const page = await owner.newPage();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/notifications`);
  await chooseTheme(page, 'dark');
  const source = page.getByRole('link', { name: 'Открыть публикацию сообщества' }).first();
  const marked = page.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/notifications/') &&
      response.url().endsWith('/read') &&
      response.request().method() === 'PUT',
  );
  await source.focus();
  await page.keyboard.press('Enter');
  expect((await marked).status()).toBe(200);
  await expect(page).toHaveURL(/\/community\/posts\/.*\?socialReturn=.*#discussion/u);
  await expect(page.getByRole('heading', { name: 'Обсуждение' })).toBeVisible();
  await page.goBack();
  await expect(source).toBeFocused();
  await expect(page.getByText('Прочитано', { exact: true }).first()).toBeVisible();
  await page.goForward();
  const returnLink = page.getByRole('link', { name: 'Назад к уведомлениям' });
  await returnLink.focus();
  await page.keyboard.press('Enter');
  await expect(source).toBeFocused();
  await expectNoOverflow(page);
  await capture(page, '03-notification-return-ru-dark-390.png');

  const cleanedPost = await unsafeJson(owner, 'DELETE', `/api/v1/community/posts/${postId}`);
  expect(cleanedPost.status()).toBe(204);

  await owner.close();
  await active.close();
});

test('Saved empty cursor page keeps its known Previous recovery', async ({ context, page }) => {
  test.setTimeout(120_000);
  await login(context, ownerEmail);
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${englishOrigin}/saved?kind=posts`);
  await chooseTheme(page, 'light');
  const next = page.getByRole('link', { name: 'Next', exact: true });
  const secondPageLoaded = page.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/saved/unified?kind=posts') &&
      response.url().includes('&cursor=') &&
      response.request().method() === 'GET',
  );
  await next.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/saved\?kind=posts&cursor=/u);
  expect((await secondPageLoaded).status()).toBe(200);
  await expect(page.getByText('R5E bounded journey post 25')).toBeVisible();

  const target = page.getByRole('link', { name: 'Open discussion' }).first();
  await target.focus();
  await page.keyboard.press('Enter');
  await page.getByRole('link', { name: 'Back to Bookmarks' }).click();
  await expect(page.getByRole('link', { name: 'Open discussion' }).first()).toBeFocused();

  expect(await page.getByRole('button', { name: 'Remove from bookmarks' }).count()).toBe(2);
  for (let index = 0; index < 2; index += 1) {
    const row = page.locator('[data-saved-entry]').first();
    const entryKey = await row.getAttribute('data-saved-entry');
    expect(entryKey).toBeTruthy();
    const removed = page.waitForResponse(
      (response) =>
        response.url().includes('/api/v1/saved/unified/post/') &&
        response.request().method() === 'DELETE',
    );
    const refreshed = page.waitForResponse(
      (response) =>
        response.url().includes('/api/v1/saved/unified?kind=posts') &&
        response.request().method() === 'GET',
    );
    await row.getByRole('button', { name: 'Remove from bookmarks' }).click();
    expect((await removed).status()).toBe(204);
    expect((await refreshed).status()).toBe(200);
    await expect(page.locator(`[data-saved-entry="${entryKey}"]`)).toHaveCount(0);
  }
  await expect(page.getByRole('heading', { name: 'No bookmarks here yet' })).toBeVisible();
  const previous = page.getByRole('button', { name: 'Previous', exact: true });
  await expect(previous).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '04-saved-empty-cursor-recovery-en-light-320.png');
  await previous.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('R5E bounded journey post 01')).toBeVisible();
});

async function login(context: BrowserContext, email: string): Promise<void> {
  expect((await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`)).status()).toBe(200);
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email, password },
  });
  expect(response.status()).toBe(200);
}

async function unsafeJson(
  context: BrowserContext,
  method: 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  data: object = {},
) {
  return context.request.fetch(`${gatewayOrigin}${path}`, {
    method,
    headers: await unsafeHeaders(context),
    data,
  });
}

async function unsafeHeaders(context: BrowserContext): Promise<Record<string, string>> {
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === 'XSRF-TOKEN',
  )?.value;
  return { Origin: gatewayOrigin, 'X-XSRF-TOKEN': token ?? '' };
}

async function chooseTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  let selector = await renderedThemeSelector(page);
  let openedMobileMenu = false;
  if (!selector) {
    const menu = page.locator('#mobile-menu-button');
    if (!(await menu.isVisible())) throw new Error('No rendered theme preference control');
    await menu.click();
    openedMobileMenu = true;
    await expect(page.locator('#mobile-navigation')).toBeVisible();
    selector = await renderedThemeSelector(page);
  }
  if (!selector) throw new Error('No rendered theme preference control');
  await selector.locator(`[data-theme-choice="${theme}"]`).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
  if (openedMobileMenu) {
    await page.keyboard.press('Escape');
    await expect(page.locator('#mobile-navigation')).toHaveCount(0);
  }
}

async function renderedThemeSelector(page: Page): Promise<Locator | null> {
  const selectors = page.locator('app-theme-selector .theme-options');
  for (let index = 0; index < (await selectors.count()); index += 1) {
    const selector = selectors.nth(index);
    const bounds = await selector.boundingBox();
    if (bounds && bounds.width >= 1 && bounds.height >= 1) return selector;
  }
  return null;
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
