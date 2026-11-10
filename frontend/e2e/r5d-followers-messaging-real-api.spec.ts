import { BrowserContext, expect, Locator, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const evidenceDirectory = process.env['SMC_R5D_EVIDENCE_DIR'];
const password = 'bounded R5D browser passphrase';
const ownerEmail = 'r5d-owner@example.com';
const activeEmail = 'r5d-active-follower@example.com';
const senderEmail = 'r5d-sender@example.com';
const exchangeEmail = 'r5d-exchange@example.com';
const ownerHandle = 'r5d-owner';
const activeHandle = 'r5d-active-follower';
const physicalItemId = '75d60000-0000-4000-8000-000000000014';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R5D_REAL_SOCIAL'] !== '1',
  'requires the guarded isolated R5D real-API fixture',
);

test('private incoming followers remain bounded, neutral, removable and navigable', async ({
  browser,
  context,
  page,
}) => {
  test.setTimeout(180_000);
  await login(context, ownerEmail);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/following`);
  await chooseTheme(page, 'light');
  await expect(page.getByRole('heading', { name: 'Following' })).toBeVisible();
  await expect(page.getByText('R5D Allowed Sender', { exact: true })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '01-private-following-en-light-1440.png');

  const followersTab = page.getByRole('link', { name: 'Followers', exact: true });
  await followersTab.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/en\/followers$/u);
  await expect(page.locator('.followers-count strong')).toHaveText('3');
  await expect(page.getByText('R5D Active Follower', { exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Private follower' })).toHaveCount(2);
  await expect(page.getByText('r5d-private-follower@example.com')).toHaveCount(0);
  await expect(page.getByText('R5D Blocked Follower', { exact: true })).toHaveCount(0);
  await expectNoOverflow(page);
  await capture(page, '02-private-followers-en-light-1440.png');

  const activeProfile = page.getByRole('link', { name: 'R5D Active Follower', exact: true });
  await activeProfile.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(new RegExp(`/en/u/${activeHandle}`));
  await expect(page.getByRole('heading', { name: 'R5D Active Follower' })).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(/\/en\/followers\?followersReturn=/u);
  await expect(activeProfile).toBeFocused();
  await page.goForward();
  await expect(page.getByRole('heading', { name: 'R5D Active Follower' })).toBeVisible();
  const returnLink = page.getByRole('link', { name: 'Back to followers' });
  await returnLink.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/en\/followers\?followersReturn=/u);
  await expect(activeProfile).toBeFocused();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/followers`);
  await chooseTheme(page, 'dark');
  await expect(page.locator('.followers-count strong')).toHaveText('3');
  const neutralCards = page.locator('.follower-card').filter({ hasText: 'Приватный подписчик' });
  await expect(neutralCards).toHaveCount(2);

  // Hold A's authoritative refresh until B has committed, then delay B's acknowledgement.
  // This is a deterministic network-boundary schedule over real FastAPI/PostgreSQL operations.
  const aRefreshStarted = deferred<void>();
  const releaseARefresh = deferred<void>();
  let holdNextList = true;
  let failNextList = false;
  await page.route('**/api/v1/follows/incoming?**', async (route) => {
    if (route.request().method() !== 'GET') {
      await route.continue();
      return;
    }
    if (holdNextList) {
      holdNextList = false;
      aRefreshStarted.resolve();
      await releaseARefresh.promise;
      await route.continue();
      return;
    }
    if (failNextList) {
      failNextList = false;
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({ detail: { code: 'FOLLOW_UNAVAILABLE' } }),
      });
      return;
    }
    await route.continue();
  });
  const releaseBlockedRemoval = deferred<void>();
  const blockedCommitted = deferred<void>();
  await page.route(
    '**/api/v1/follows/incoming/75d60000-0000-4000-8000-000000000022',
    async (route) => {
      const response = await route.fetch();
      blockedCommitted.resolve();
      await releaseBlockedRemoval.promise;
      await route.fulfill({ response });
    },
  );

  const privateRemoval = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/follows/incoming/75d60000-0000-4000-8000-000000000021') &&
      response.request().method() === 'DELETE',
  );
  const remove = neutralCards.first().getByRole('button', { name: 'Удалить' });
  await remove.focus();
  await page.keyboard.press('Space');
  expect((await privateRemoval).status()).toBe(204);
  await aRefreshStarted.promise;
  await expect(page.locator('.followers-count strong')).toHaveText('2');

  const blockedRemoval = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/follows/incoming/75d60000-0000-4000-8000-000000000022') &&
      response.request().method() === 'DELETE',
  );
  await page
    .locator('.follower-card')
    .filter({ hasText: 'Приватный подписчик' })
    .getByRole('button', { name: 'Удалить' })
    .click();
  await blockedCommitted.promise;
  const refreshed = page.waitForResponse(
    (response) =>
      response.url().includes('/api/v1/follows/incoming?') &&
      response.request().method() === 'GET' &&
      response.status() === 200,
  );
  releaseARefresh.resolve();
  await refreshed;
  await expect(page.locator('.followers-count strong')).toHaveText('1');
  await expect(page.getByText('R5D Active Follower', { exact: true })).toBeVisible();
  failNextList = true;
  releaseBlockedRemoval.resolve();
  expect((await blockedRemoval).status()).toBe(204);
  await expect(page.getByRole('alert')).toContainText(/не удалось|повтор/iu);
  await expect(page.locator('.followers-count strong')).toHaveText('1');
  await expect(page.getByText('R5D Active Follower', { exact: true })).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '09-overlap-recovery-ru-dark-390.png');
  await page.unroute('**/api/v1/follows/incoming?**');
  await page.unroute('**/api/v1/follows/incoming/75d60000-0000-4000-8000-000000000022');

  const privateFollower = await browser.newContext({ serviceWorkers: 'block' });
  await login(privateFollower, 'r5d-private-follower@example.com');
  const refollowed = await privateFollower.request.post(
    `${gatewayOrigin}/api/v1/follows/profiles/${ownerHandle}`,
    { headers: await unsafeHeaders(privateFollower), data: {} },
  );
  expect(refollowed.status()).toBe(200);
  await privateFollower.close();

  await page.route('**/api/v1/follows/incoming?**', async (route) => {
    const url = new URL(route.request().url());
    url.searchParams.set('page_size', '1');
    await route.continue({ url: url.toString() });
  });
  await page.goto(`${englishOrigin}/followers`);
  await chooseTheme(page, 'light');
  await expect(page.locator('.followers-count strong')).toHaveText('2');
  const firstRelationship = await page
    .locator('[data-follower-id]')
    .getAttribute('data-follower-id');
  expect(firstRelationship).toBeTruthy();
  const firstDeleteStarted = deferred<void>();
  const releaseFirstDelete = deferred<void>();
  await page.route(`**/api/v1/follows/incoming/${firstRelationship}`, async (route) => {
    const response = await route.fetch();
    firstDeleteStarted.resolve();
    await releaseFirstDelete.promise;
    await route.fulfill({ response });
  });
  const firstRemoval = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/api/v1/follows/incoming/${firstRelationship}`) &&
      response.request().method() === 'DELETE',
  );
  await page.getByRole('button', { name: 'Remove' }).click();
  await firstDeleteStarted.promise;
  await page.getByRole('link', { name: 'Next' }).click();
  await expect(page).toHaveURL(/\/en\/followers\?cursor=/u);
  await expect(page.getByText('R5D Active Follower', { exact: true })).toBeVisible();
  releaseFirstDelete.resolve();
  expect((await firstRemoval).status()).toBe(204);
  await expect(
    page.getByRole('button', { name: 'Remove' }),
    'the new page must accept a removal after the old DELETE acknowledgement',
  ).toBeEnabled();

  const activeRemoval = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/follows/incoming/75d60000-0000-4000-8000-000000000020') &&
      response.request().method() === 'DELETE',
  );
  await page.getByRole('button', { name: 'Remove' }).click();
  expect((await activeRemoval).status()).toBe(204);
  await expect(page.locator('.followers-count strong')).toHaveText('0');
  await expect(page.getByRole('heading', { name: 'No followers yet' })).toBeVisible();

  // The continuous delayed-DELETE journey ends above. Seed two fresh, real relationships before
  // exercising later-page profile return as a separate navigation step.
  const activeFollower = await browser.newContext({ serviceWorkers: 'block' });
  const senderFollower = await browser.newContext({ serviceWorkers: 'block' });
  await login(activeFollower, activeEmail);
  await login(senderFollower, senderEmail);
  expect(
    (
      await activeFollower.request.post(`${gatewayOrigin}/api/v1/follows/profiles/${ownerHandle}`, {
        headers: await unsafeHeaders(activeFollower),
        data: {},
      })
    ).status(),
  ).toBe(200);
  expect(
    (
      await senderFollower.request.post(`${gatewayOrigin}/api/v1/follows/profiles/${ownerHandle}`, {
        headers: await unsafeHeaders(senderFollower),
        data: {},
      })
    ).status(),
  ).toBe(200);
  await activeFollower.close();
  await senderFollower.close();

  await page.goto(`${englishOrigin}/followers`);
  await expect(page.locator('.followers-count strong')).toHaveText('2');
  await page.getByRole('link', { name: 'Next' }).click();
  await expect(page).toHaveURL(/\/en\/followers\?cursor=/u);
  const laterProfile = page.getByRole('link', { name: 'R5D Active Follower', exact: true });
  await laterProfile.click();
  await expect(page).toHaveURL(new RegExp(`/en/u/${activeHandle}`));
  await page.getByRole('link', { name: 'Back to followers' }).click();
  await expect(page).toHaveURL(/\/en\/followers\?/u);
  expect(new URL(page.url()).searchParams.get('cursor')).toBeTruthy();
  expect(new URL(page.url()).searchParams.get('followersReturn')).toBeTruthy();
  await expect(laterProfile).toBeFocused();
  await expectNoOverflow(page);
  await capture(page, '10-delayed-delete-next-page-en-light-390.png');

  const remaining = await context.request.get(
    `${gatewayOrigin}/api/v1/follows/incoming?page_size=48`,
  );
  expect(remaining.status()).toBe(200);
  const remainingRows = (await remaining.json()) as {
    items: { relationship_id: string }[];
  };
  expect(remainingRows.items).toHaveLength(2);
  for (const row of remainingRows.items) {
    const cleaned = await context.request.delete(
      `${gatewayOrigin}/api/v1/follows/incoming/${row.relationship_id}`,
      { headers: await unsafeHeaders(context), data: {} },
    );
    expect(cleaned.status()).toBe(204);
  }
  await page.unroute('**/api/v1/follows/incoming?**');
  await page.unroute(`**/api/v1/follows/incoming/${firstRelationship}`);
});

test('saving public fields preserves an independent unsaved message-policy draft', async ({
  context,
  page,
}) => {
  test.setTimeout(180_000);
  await login(context, ownerEmail);
  await page.setViewportSize({ width: 768, height: 900 });
  await page.goto(`${englishOrigin}/profile`);
  await chooseTheme(page, 'dark');
  await page.getByRole('radio', { name: 'Nobody', exact: true }).check();
  await page
    .getByRole('textbox', { name: 'Display name', exact: true })
    .fill('R5D Draft-safe Owner');
  await page
    .getByText('I voluntarily consent to publication of this exact field selection')
    .click();
  const saved = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/public-profile') && response.request().method() === 'PATCH',
  );
  await page.getByRole('button', { name: 'Save profile' }).click();
  expect((await saved).status()).toBe(200);
  await expect(page.getByText('Your public profile was saved.')).toBeVisible();
  const nobody = page.getByRole('radio', { name: 'Nobody', exact: true });
  await expect(nobody).toBeChecked();
  await expect(page.getByRole('button', { name: 'Save conversation preference' })).toBeEnabled();
  await nobody.scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '11-policy-draft-en-dark-768.png');
  await page.getByRole('button', { name: 'Cancel' }).click();
  await expect(page.getByRole('radio', { name: 'People I follow', exact: true })).toBeChecked();
});

test('ordinary initiation follows recipient policy while existing history remains usable', async ({
  browser,
}) => {
  test.setTimeout(180_000);
  const wrongDirection = await browser.newContext({ serviceWorkers: 'block' });
  await login(wrongDirection, activeEmail);
  const wrongPage = await wrongDirection.newPage();
  await wrongPage.setViewportSize({ width: 768, height: 900 });
  await wrongPage.goto(`${englishOrigin}/u/${ownerHandle}`);
  await chooseTheme(wrongPage, 'dark');
  const deniedMessage = wrongPage.getByRole('button', { name: 'Message', exact: true });
  await expect(deniedMessage).toBeDisabled();
  await expect(
    wrongPage.getByText('A new ordinary conversation is not available with this collector.'),
  ).toBeVisible();
  await expectNoOverflow(wrongPage);
  await capture(wrongPage, '04-wrong-follow-direction-en-dark-768.png');
  await wrongDirection.close();

  const sender = await browser.newContext({ serviceWorkers: 'block' });
  await login(sender, senderEmail);
  const senderPage = await sender.newPage();
  await senderPage.setViewportSize({ width: 390, height: 844 });
  await senderPage.goto(`${englishOrigin}/u/${ownerHandle}`);
  await chooseTheme(senderPage, 'light');
  const message = senderPage.getByRole('button', { name: 'Message', exact: true });
  await expect(message).toBeEnabled();
  await message.focus();
  await senderPage.keyboard.press('Enter');
  const dialog = senderPage.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await dialog.getByLabel('First message').fill('R5D ordinary conversation starts once.');
  await expectNoOverflow(senderPage);
  await capture(senderPage, '05-ordinary-compose-en-light-390.png');
  const firstSend = senderPage.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/direct-conversations') &&
      response.request().method() === 'POST',
  );
  await dialog.getByRole('button', { name: 'Send message' }).click();
  expect((await firstSend).status()).toBe(201);
  await expect(senderPage).toHaveURL(/\/messages\//u);

  const owner = await browser.newContext({ serviceWorkers: 'block' });
  await login(owner, ownerEmail);
  const ownerPage = await owner.newPage();
  await ownerPage.setViewportSize({ width: 320, height: 760 });
  await ownerPage.goto(`${englishOrigin}/profile`);
  await chooseTheme(ownerPage, 'light');
  const nobody = ownerPage.getByRole('radio', { name: 'Nobody', exact: true });
  await nobody.check();
  await ownerPage.getByRole('button', { name: 'Save conversation preference' }).click();
  await expect(
    ownerPage.getByText('Your preference for new conversations was saved.'),
  ).toBeVisible();
  await nobody.scrollIntoViewIfNeeded();
  await expectNoOverflow(ownerPage);
  await capture(ownerPage, '06-message-policy-en-light-320.png');
  await owner.close();

  await senderPage.goto(`${englishOrigin}/u/${ownerHandle}`);
  const openExisting = senderPage.getByRole('button', { name: 'Open conversation', exact: true });
  await expect(openExisting).toBeEnabled();
  await openExisting.click();
  await expect(senderPage).toHaveURL(/\/messages\//u);
  const reply = 'Existing conversation continues after the restrictive preference.';
  await senderPage.getByLabel('Message', { exact: true }).fill(reply);
  await senderPage.getByRole('button', { name: 'Send message' }).click();
  await expect(senderPage.getByText(reply, { exact: true })).toBeVisible();
  await sender.close();
});

test('an exact Exchange offer remains contextual under nobody and a stale offer fails closed', async ({
  browser,
}) => {
  test.setTimeout(180_000);
  const exchange = await browser.newContext({ serviceWorkers: 'block' });
  await login(exchange, exchangeEmail);
  const page = await exchange.newPage();
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${russianOrigin}/u/${ownerHandle}/items/${physicalItemId}`);
  await chooseTheme(page, 'dark');
  const propose = page.getByRole('button', { name: 'Предложить обмен' });
  await expect(propose).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '07-exchange-under-nobody-ru-dark-320.png');
  await propose.click();
  await page.getByLabel('Первое сообщение').fill('R5D exact Exchange invitation.');
  const contextualSend = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/direct-conversations') &&
      response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Отправить сообщение' }).click();
  const contextual = await contextualSend;
  expect(contextual.status()).toBe(201);
  expect((await contextual.json()).message.context.kind).toBe('exchange_offer');

  await page.goto(`${englishOrigin}/u/${ownerHandle}/items/${physicalItemId}`);
  await page.setViewportSize({ width: 390, height: 844 });
  await chooseTheme(page, 'light');
  await page.getByRole('button', { name: 'Propose exchange' }).click();
  const staleDraft = 'This exact offer becomes stale before Send.';
  await page.getByLabel('First message').fill(staleDraft);
  const owner = await browser.newContext({ serviceWorkers: 'block' });
  await login(owner, ownerEmail);
  const withdrawn = await owner.request.delete(
    `${gatewayOrigin}/api/v1/items/${physicalItemId}/exchange-offer`,
    { headers: await unsafeHeaders(owner), data: {} },
  );
  expect(withdrawn.status()).toBe(200);
  const rejected = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/direct-conversations') &&
      response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Send message' }).click();
  expect((await rejected).status()).toBe(409);
  await expect(page.getByRole('alert')).toContainText('This exchange item is no longer available.');
  await expect(page.getByLabel('First message')).toHaveValue(staleDraft);
  await expectNoOverflow(page);
  await capture(page, '08-stale-exchange-en-light-390.png');
  const restored = await owner.request.put(
    `${gatewayOrigin}/api/v1/items/${physicalItemId}/exchange-offer`,
    { headers: await unsafeHeaders(owner), data: {} },
  );
  expect(restored.status()).toBe(200);
  await owner.close();
  await exchange.close();
});

async function login(context: BrowserContext, email: string): Promise<void> {
  expect((await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`)).status()).toBe(200);
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email, password },
  });
  expect(response.status()).toBe(200);
  expect((await response.json()).email).toBe(email);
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

function deferred<T>(): {
  promise: Promise<T>;
  resolve: (value: T) => void;
} {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((complete) => {
    resolve = complete;
  });
  return { promise, resolve };
}
