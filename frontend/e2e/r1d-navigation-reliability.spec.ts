import { expect, BrowserContext, Page, test } from '@playwright/test';
import { mkdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const password = 'bounded R1D browser passphrase';
const ownerEmail = 'r1d-owner@example.com';
const commenterEmail = 'r1d-commenter@example.com';
const evidenceDirectory = resolve('..', 'artifacts', 'renovation-2026', 'R1D-20261027-01');

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R1D_REAL_NAVIGATION'] !== '1',
  'requires the guarded R1D isolated real-API fixture',
);

test('real notification navigation remains exact, localized, and privacy-safe', async ({
  browser,
}) => {
  const owner = await browser.newContext({
    serviceWorkers: 'block',
    viewport: { width: 390, height: 844 },
  });
  const commenter = await browser.newContext({
    serviceWorkers: 'block',
    viewport: { width: 390, height: 844 },
  });
  try {
    await login(owner, ownerEmail);
    await login(commenter, commenterEmail);

    const created = await unsafeJson(owner, 'POST', '/api/v1/community/posts', {
      body: 'Synthetic R1D notification route post.',
      audience: 'public',
      links: [],
    });
    expect(created.status()).toBe(201);
    const post = (await created.json()) as { id: string };
    const commented = await unsafeJson(
      commenter,
      'POST',
      `/api/v1/community/posts/${post.id}/comments`,
      { body: 'Synthetic R1D notification route comment.', parent_comment_id: null },
    );
    expect(commented.status()).toBe(201);
    const comment = (await commented.json()) as { id: string };

    const inbox = await owner.request.get(`${gatewayOrigin}/api/v1/notifications`);
    expect(inbox.status()).toBe(200);
    const initialNotification = (await inbox.json()).notifications[0];
    expect(initialNotification).toMatchObject({
      kind: 'notification',
      notification_type: 'community_post_comment_created',
      is_read: false,
      source: {
        post_id: post.id,
        route: `/community/posts/${post.id}#discussion`,
      },
    });

    const ownerPage = await owner.newPage();
    const postRequests: string[] = [];
    ownerPage.on('request', (request) => {
      const path = new URL(request.url()).pathname;
      if (path.includes('/api/v1/community/posts/')) postRequests.push(path);
    });
    await ownerPage.goto(`${englishOrigin}/notifications`);
    const unreadLink = ownerPage.getByRole('link', { name: 'Open Community post' });
    await expect(unreadLink).toHaveAttribute('href', `/en/community/posts/${post.id}#discussion`);
    const marked = ownerPage.waitForResponse(
      (response) =>
        response.request().method() === 'PUT' &&
        response.url().endsWith(`/api/v1/notifications/${initialNotification.id}/read`),
    );
    await unreadLink.click();
    expect((await marked).status()).toBe(200);
    await expect(ownerPage).toHaveURL(`${englishOrigin}/community/posts/${post.id}#discussion`);
    await expect(ownerPage.getByText('Synthetic R1D notification route post.')).toBeVisible();
    await expect(ownerPage.getByText('Synthetic R1D notification route comment.')).toBeVisible();
    expect(postRequests).toContain(`/api/v1/community/posts/${post.id}`);
    expect(postRequests.some((path) => path.includes('%23'))).toBe(false);
    await expectDiscussionInViewport(ownerPage);

    await ownerPage.evaluate(() => scrollTo(0, 0));
    await expect.poll(() => ownerPage.evaluate(() => scrollY)).toBeLessThanOrEqual(1);
    await ownerPage.getByRole('link', { name: /^Discuss/u }).click();
    await expect(ownerPage).toHaveURL(`${englishOrigin}/community/posts/${post.id}#discussion`);
    await expectDiscussionInViewport(ownerPage);

    await ownerPage.goBack();
    await expect(ownerPage).toHaveURL(`${englishOrigin}/notifications`);
    await expect(ownerPage.getByText('Read', { exact: true })).toBeVisible();
    const readLink = ownerPage.getByRole('link', { name: 'Open Community post' });
    await expect(readLink).toHaveAttribute('href', `/en/community/posts/${post.id}#discussion`);
    await readLink.click();
    await expect(ownerPage).toHaveURL(`${englishOrigin}/community/posts/${post.id}#discussion`);
    await expectDiscussionInViewport(ownerPage);

    const copiedUrl = ownerPage.url();
    const copiedPage = await owner.newPage();
    await copiedPage.goto(copiedUrl);
    await expect(copiedPage.getByText('Synthetic R1D notification route post.')).toBeVisible();
    await expectDiscussionInViewport(copiedPage);
    await copiedPage.reload();
    await expect(copiedPage.getByText('Synthetic R1D notification route post.')).toBeVisible();
    await expectDiscussionInViewport(copiedPage);
    await copiedPage.close();

    await ownerPage.goto(`${russianOrigin}/notifications`);
    const russianLink = ownerPage.getByRole('link', {
      name: 'Открыть публикацию сообщества',
    });
    await expect(russianLink).toHaveAttribute('href', `/ru/community/posts/${post.id}#discussion`);
    await russianLink.click();
    await expect(ownerPage).toHaveURL(`${russianOrigin}/community/posts/${post.id}#discussion`);
    await expect(ownerPage.getByRole('heading', { name: 'Обсуждение' })).toBeVisible();
    await expectDiscussionInViewport(ownerPage);

    const replied = await unsafeJson(owner, 'POST', `/api/v1/community/posts/${post.id}/comments`, {
      body: 'Synthetic R1D private-boundary reply.',
      parent_comment_id: comment.id,
    });
    expect(replied.status()).toBe(201);
    const currentPost = await owner.request.get(
      `${gatewayOrigin}/api/v1/community/posts/${post.id}`,
    );
    expect(currentPost.status()).toBe(200);
    const restricted = await unsafeJson(owner, 'PATCH', `/api/v1/community/posts/${post.id}`, {
      expected_updated_at: (await currentPost.json()).updated_at,
      audience: 'followers',
    });
    expect(restricted.status()).toBe(200);

    const commenterInbox = await commenter.request.get(`${gatewayOrigin}/api/v1/notifications`);
    expect(commenterInbox.status()).toBe(200);
    const commenterPayload = await commenterInbox.json();
    expect(commenterPayload.notifications[0].kind).toBe('unavailable');
    expect(JSON.stringify(commenterPayload)).not.toContain('Synthetic R1D private-boundary reply.');
    expect(JSON.stringify(commenterPayload)).not.toContain('R1D Owner');
    const denied = await commenter.request.get(
      `${gatewayOrigin}/api/v1/community/posts/${post.id}`,
    );
    expect(denied.status()).toBe(404);
    expect(await denied.json()).toEqual({ detail: { code: 'COMMUNITY_POST_NOT_FOUND' } });

    const commenterPage = await commenter.newPage();
    await commenterPage.goto(`${englishOrigin}/notifications`);
    await expect(commenterPage.getByText('Notification unavailable')).toBeVisible();
    await expect(commenterPage.locator('.source-link')).toHaveCount(0);

    await commenterPage.goto(`${englishOrigin}/community/posts/${post.id}`);
    await expect(commenterPage.getByText('This post is unavailable.')).toBeVisible();
    await expect(commenterPage.getByText('Synthetic R1D private-boundary reply.')).toHaveCount(0);
    await expect(commenterPage.getByText('R1D Owner')).toHaveCount(0);
    await commenterPage.close();

    const removed = await unsafeJson(owner, 'DELETE', `/api/v1/community/posts/${post.id}`);
    expect(removed.status()).toBe(204);
    const deletedInbox = await owner.request.get(`${gatewayOrigin}/api/v1/notifications`);
    expect(deletedInbox.status()).toBe(200);
    expect((await deletedInbox.json()).notifications[0].kind).toBe('unavailable');

    await captureEvidence('owner-soc-001-fixed.json', 'r1d-owner-soc-001-fixed-v1', {
      unread_href_fragment_preserved: true,
      read_href_fragment_preserved: true,
      exact_post_request: true,
      mark_read_then_navigation: true,
      direct_copy_refresh_anchor: true,
      same_url_anchor_reactivated: true,
      en_ru: true,
      inaccessible_projection_neutral: true,
      inaccessible_direct_ui_neutral: true,
      deleted_projection_neutral: true,
    });
  } finally {
    await owner.close();
    await commenter.close();
  }
});

test('logout-all confirmation is accessible and revokes a second real session', async ({
  browser,
}) => {
  const first = await browser.newContext({
    colorScheme: 'light',
    serviceWorkers: 'block',
    viewport: { width: 390, height: 844 },
  });
  const second = await browser.newContext({ serviceWorkers: 'block' });
  try {
    await login(first, ownerEmail);
    await login(second, ownerEmail);
    expect((await second.request.get(`${gatewayOrigin}/api/v1/auth/me`)).status()).toBe(200);

    const page = await first.newPage();
    let logoutAllRequests = 0;
    page.on('request', (request) => {
      if (
        request.method() === 'POST' &&
        new URL(request.url()).pathname === '/api/v1/auth/logout-all'
      ) {
        logoutAllRequests += 1;
      }
    });
    await page.goto(`${englishOrigin}/account`);
    const trigger = page.getByRole('button', { name: 'Log out all devices', exact: true });
    await trigger.click();
    const dialog = page.getByRole('dialog', { name: 'Log out all devices?' });
    await expect(dialog).toBeVisible();
    await expect(dialog).toHaveAttribute('aria-modal', 'true');
    await expect(dialog).toHaveAttribute('aria-labelledby', 'logout-all-dialog-title');
    await expect(dialog).toHaveAttribute('aria-describedby', 'logout-all-dialog-description');
    await expect(dialog).toContainText('including the one on this device');
    const cancel = dialog.getByRole('button', { name: 'Cancel' });
    await expect(cancel).toBeFocused();
    const bounds = await dialog.boundingBox();
    expect(bounds?.width ?? 391).toBeLessThanOrEqual(390);
    expect(bounds?.height ?? 845).toBeLessThanOrEqual(844);

    await cancel.click();
    await expect(dialog).toBeHidden();
    await expect(trigger).toBeFocused();
    expect(logoutAllRequests).toBe(0);

    await trigger.click();
    await expect(dialog).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    await expect(trigger).toBeFocused();
    expect(logoutAllRequests).toBe(0);

    await page.emulateMedia({ colorScheme: 'dark' });
    await page.goto(`${russianOrigin}/account`);
    const russianTrigger = page.getByRole('button', {
      name: 'Выйти на всех устройствах',
      exact: true,
    });
    await russianTrigger.click();
    const russianDialog = page.getByRole('dialog', { name: 'Выйти на всех устройствах?' });
    await expect(russianDialog).toContainText('включая сеанс на этом устройстве');
    await russianDialog.getByRole('button', { name: 'Отмена' }).click();
    await expect(russianDialog).toBeHidden();
    expect(logoutAllRequests).toBe(0);

    await page.goto(`${englishOrigin}/account`);
    await page.getByRole('button', { name: 'Log out all devices', exact: true }).click();
    const confirmDialog = page.getByRole('dialog', { name: 'Log out all devices?' });
    const confirm = confirmDialog.getByRole('button', {
      name: 'Log out all devices',
      exact: true,
    });
    const response = page.waitForResponse(
      (candidate) =>
        candidate.request().method() === 'POST' &&
        new URL(candidate.url()).pathname === '/api/v1/auth/logout-all',
    );
    await confirm.evaluate((button: HTMLButtonElement) => {
      button.click();
      button.click();
    });
    expect((await response).status()).toBe(200);
    await expect(page).toHaveURL(`${englishOrigin}/login`);
    expect(logoutAllRequests).toBe(1);
    expect((await second.request.get(`${gatewayOrigin}/api/v1/auth/me`)).status()).toBe(401);

    await captureEvidence('aud9-017-logout-all.json', 'r1d-aud9-017-fixed-v1', {
      en_ru_copy: true,
      cancel_and_escape_no_post: true,
      focus_and_aria: true,
      mobile_light_dark: true,
      parallel_click_guard: true,
      second_session_revoked: true,
    });
  } finally {
    await first.close();
    await second.close();
  }
});

test('route scrolling resets, restores history, and preserves Catalogue query position', async ({
  browser,
}) => {
  const context = await browser.newContext({
    serviceWorkers: 'block',
    viewport: { width: 390, height: 844 },
  });
  try {
    await login(context, ownerEmail);
    const page = await context.newPage();
    await page.goto(`${englishOrigin}/account`);
    await expect(page.getByRole('heading', { name: 'Account', exact: true })).toBeVisible();
    const accountPosition = await scrollIntoPage(page, 500);
    await page.evaluate(() => {
      const catalogue = document.querySelector<HTMLAnchorElement>('a[href="/en/catalogue"]');
      if (!catalogue) throw new Error('Catalogue navigation link is missing');
      catalogue.click();
    });
    await expect(page).toHaveURL(`${englishOrigin}/catalogue`);
    await expect(page.getByRole('heading', { name: 'Catalogue' })).toBeVisible();
    await expect.poll(() => page.evaluate(() => scrollY)).toBeLessThanOrEqual(1);

    await page.goBack();
    await expect(page).toHaveURL(`${englishOrigin}/account`);
    await expect(page.getByRole('heading', { name: 'Account', exact: true })).toBeVisible();
    await expect
      .poll(() => page.evaluate(() => scrollY))
      .toBeGreaterThanOrEqual(accountPosition - 2);

    await page.goForward();
    await expect(page).toHaveURL(`${englishOrigin}/catalogue`);
    await expect(page.getByRole('heading', { name: 'Catalogue' })).toBeVisible();
    await expect.poll(() => page.evaluate(() => scrollY)).toBeLessThanOrEqual(1);

    await page.evaluate(() => {
      const spacer = document.createElement('div');
      spacer.dataset['r1dScrollSpacer'] = 'true';
      spacer.style.height = '2400px';
      spacer.setAttribute('aria-hidden', 'true');
      document.body.append(spacer);
    });
    const search = page.getByLabel('Search Catalogue');
    await search.fill('query-only-position');
    await expect(search).toBeFocused();
    const cataloguePosition = await scrollIntoPage(page, 500);
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/en\/catalogue\?q=query-only-position$/u);
    await expect(page.getByText('No matching records')).toBeVisible();
    await expect
      .poll(() => page.evaluate(() => scrollY))
      .toBeGreaterThanOrEqual(cataloguePosition - 2);

    await captureEvidence('aud9-001-scroll.json', 'r1d-aud9-001-fixed-v1', {
      distinct_route_top: true,
      back_position_restored: true,
      forward_position_restored: true,
      query_only_position_preserved: true,
    });
  } finally {
    await context.close();
  }
});

async function login(context: BrowserContext, email: string): Promise<void> {
  const csrf = await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`);
  expect(csrf.status()).toBe(200);
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === 'XSRF-TOKEN',
  )?.value;
  expect(token).toBeTruthy();
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: { Origin: gatewayOrigin, 'X-XSRF-TOKEN': token ?? '' },
    data: { email, password },
  });
  expect(response.status()).toBe(200);
}

async function unsafeJson(
  context: BrowserContext,
  method: 'DELETE' | 'PATCH' | 'POST',
  path: string,
  data?: unknown,
) {
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === 'XSRF-TOKEN',
  )?.value;
  expect(token).toBeTruthy();
  return context.request.fetch(`${gatewayOrigin}${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      Origin: gatewayOrigin,
      'X-XSRF-TOKEN': token ?? '',
    },
    data: data ?? {},
  });
}

async function expectDiscussionInViewport(page: Page): Promise<void> {
  const discussion = page.locator('#discussion');
  await expect(discussion).toBeVisible();
  await expect
    .poll(async () => {
      const bounds = await discussion.boundingBox();
      const viewport = page.viewportSize();
      return Boolean(
        bounds && viewport && bounds.y < viewport.height && bounds.y + bounds.height > 0,
      );
    })
    .toBe(true);
}

async function scrollIntoPage(page: Page, requestedY: number): Promise<number> {
  const maximum = await page.evaluate(() =>
    Math.max(0, document.documentElement.scrollHeight - innerHeight),
  );
  expect(maximum).toBeGreaterThan(100);
  const target = Math.min(requestedY, maximum);
  await page.evaluate((y) => scrollTo(0, y), target);
  await expect.poll(() => page.evaluate(() => scrollY)).toBeGreaterThanOrEqual(target - 1);
  return target;
}

async function captureEvidence(
  filename: string,
  schema: string,
  results: Record<string, boolean>,
): Promise<void> {
  if (process.env['SMC_CAPTURE_R1D'] !== '1') return;
  await mkdir(evidenceDirectory, { recursive: true });
  await writeFile(
    resolve(evidenceDirectory, filename),
    `${JSON.stringify(
      {
        schema,
        captured_at: new Date().toISOString(),
        synthetic_accounts: 2,
        identifiers_redacted: true,
        results,
      },
      null,
      2,
    )}\n`,
  );
}
