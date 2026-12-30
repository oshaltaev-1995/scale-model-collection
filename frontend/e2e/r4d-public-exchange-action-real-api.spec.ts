import { BrowserContext, expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const evidenceDirectory = process.env['SMC_R4D_EVIDENCE_DIR'];
const baselineMode = process.env['SMC_R4D_BASELINE'] === '1';
const password = 'bounded R4D browser passphrase';
const ownerEmail = 'r4d-owner@example.com';
const visitorEmail = 'r4d-visitor@example.com';
const noProfileEmail = 'r4d-no-profile@example.com';
const ownerHandle = 'r4d-owner';
const physicalItemId = '74d00000-0000-4000-8000-000000000009';
const catalogueItemId = '74d00000-0000-4000-8000-000000000008';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R4D_REAL_EXCHANGE'] !== '1',
  'requires the guarded isolated R4D real-API fixture',
);

test('owner explicitly enables the exact physical-item exchange offer', async ({
  context,
  page,
}) => {
  test.setTimeout(120_000);
  await login(context, ownerEmail);
  const before = await ownerItem(context);
  expect(before.lifecycle_status).toBe('owned');
  expect(before.visibility).toBe('public');

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/collections/models/${physicalItemId}`);
  await setTheme(page, 'light');
  await page.getByRole('button', { name: 'Offer for exchange' }).click();
  const panel = page.getByRole('dialog', { name: 'Exchange fund' });
  const help = panel.getByRole('button', { name: 'Who can contact me about an exchange' });
  await expect(panel.getByRole('note')).toHaveCount(0);
  await help.click();
  await expect(panel.getByRole('note')).toContainText('one request');
  await help.click();
  await panel.getByLabel('What would you like in exchange?').fill('A similar model');
  await panel.getByRole('checkbox').check();
  const saved = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/api/v1/items/${physicalItemId}/exchange-listing`) &&
      response.request().method() === 'POST',
  );
  await panel.getByRole('button', { name: 'Confirm' }).click();
  expect((await (await saved).json()).effectively_public).toBe(true);
  await expect(page.getByRole('button', { name: 'Withdraw offer' })).toBeVisible();
  const after = await ownerItem(context);
  expect(after.lifecycle_status).toBe(before.lifecycle_status);
  expect(after.visibility).toBe(before.visibility);
  expect(after.collection_id).toBe(before.collection_id);
  await expectNoOverflow(page);
  if (!baselineMode) await capture(page, '01-owner-offer-enabled-en-light-1440.png');
});

test('authenticated visitor without an active public profile sees a readable offer without a misleading action', async ({
  context,
  page,
}) => {
  await login(context, noProfileEmail);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/u/${ownerHandle}`);
  await page.getByRole('button', { name: 'Exchange fund', exact: true }).click();
  await setTheme(page, 'dark');
  const exchangeHeading = page.getByLabel('Available for exchange').getByRole('heading', {
    name: 'R4D physical exchange model',
  });
  await expect(exchangeHeading).toBeVisible();
  await exchangeHeading.scrollIntoViewIfNeeded();
  await capture(
    page,
    baselineMode
      ? 'baseline/01-no-profile-misleading-action-en-dark-390.png'
      : '02-no-profile-unavailable-en-dark-390.png',
  );
  await expect(page.getByRole('button', { name: 'Propose exchange' })).toHaveCount(0);
  await expect(
    page.getByText('Exchange messaging is unavailable between these collectors.'),
  ).toBeVisible();
  await expectNoOverflow(page);
});

test('active visitor cancels safely, sends one exact contextual message, and live eligibility is revalidated', async ({
  browser,
  context,
  page,
}) => {
  test.setTimeout(180_000);
  await login(context, visitorEmail);
  const publicItemUrl = `${russianOrigin}/u/${ownerHandle}/items/${physicalItemId}`;
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(publicItemUrl);
  await setTheme(page, 'dark');
  const proposeRussian = page.getByRole('button', { name: 'Предложить обмен' });
  await expect(proposeRussian).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '03-public-item-action-ru-dark-390.png');

  await proposeRussian.click();
  const russianDialog = page.getByRole('dialog', { name: 'Предложить обмен' });
  await expect(russianDialog).toBeVisible();
  await expect(russianDialog.getByText('R4D physical exchange model')).toBeVisible();
  await expectNoOverflow(page);
  await capture(page, '04-contextual-composer-ru-dark-390.png');
  await russianDialog.getByRole('button', { name: 'Отмена' }).click();
  await expect(russianDialog).toHaveCount(0);
  await expect(proposeRussian).toBeFocused();
  const emptyInbox = await context.request.get(`${gatewayOrigin}/api/v1/direct-conversations`);
  expect(emptyInbox.status()).toBe(200);
  expect((await emptyInbox.json()).conversations).toEqual([]);

  await page.setViewportSize({ width: 768, height: 900 });
  await page.goto(`${englishOrigin}/u/${ownerHandle}`);
  await page.getByRole('button', { name: 'Exchange fund', exact: true }).click();
  await setTheme(page, 'light');
  const profilePropose = page.getByRole('button', { name: 'Propose exchange' });
  await expect(profilePropose).toBeVisible();
  await profilePropose.click();
  await expect(page.getByRole('dialog', { name: 'Propose exchange' })).toBeVisible();
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  await expect(profilePropose).toBeFocused();

  await page.goto(`${englishOrigin}/catalogue/items/${catalogueItemId}`);
  const cataloguePropose = page.getByRole('button', { name: 'Propose exchange' });
  await expect(cataloguePropose).toBeVisible();
  await cataloguePropose.click();
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  await expect(cataloguePropose).toBeFocused();
  const stillEmpty = await context.request.get(`${gatewayOrigin}/api/v1/direct-conversations`);
  expect((await stillEmpty.json()).conversations).toEqual([]);

  await page.goto(`${englishOrigin}/u/${ownerHandle}/items/${physicalItemId}`);
  const directPropose = page.getByRole('button', { name: 'Propose exchange' });
  await directPropose.click();
  const body = 'Could we discuss exchanging this exact R4D model?';
  await page.getByLabel('First message').fill(body);
  const sentResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/direct-conversations') &&
      response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Send message' }).click();
  const sent = await sentResponse;
  expect(sent.status()).toBe(201);
  const sentPayload = (await sent.json()) as Record<string, any>;
  const conversationId = String(sentPayload.conversation.id);
  expect(sentPayload.conversation.contact_request).toBe('outgoing');
  const offerId = String(sentPayload.message.context.offer.offer_id);
  expect(sentPayload.message.body).toBe(body);
  expect(sentPayload.message.context.kind).toBe('exchange_offer');
  expect(sentPayload.message.context.state).toBe('available');
  expect(sentPayload.conversation.other_participant.handle).toBe(ownerHandle);
  await expect(page).toHaveURL(new RegExp(`/messages/${conversationId}$`, 'u'));
  await expect(page.getByText(body, { exact: true })).toBeVisible();

  const history = await context.request.get(
    `${gatewayOrigin}/api/v1/direct-conversations/${conversationId}/messages`,
  );
  expect(history.status()).toBe(200);
  const messages = (await history.json()).messages as Record<string, any>[];
  expect(messages).toHaveLength(1);
  expect(messages[0]?.context.offer.offer_id).toBe(offerId);
  expect(messages[0]?.body).toBe(body);

  const blocked = await context.request.put(
    `${gatewayOrigin}/api/v1/direct-conversations/${conversationId}/block-other`,
    { headers: await unsafeHeaders(context), data: {} },
  );
  expect(blocked.status()).toBe(200);
  await page.goto(`${englishOrigin}/u/${ownerHandle}`);
  await page.getByRole('button', { name: 'Exchange fund', exact: true }).click();
  await expect(page.getByText('R4D physical exchange model').first()).toBeVisible();
  await expect(page.getByRole('button', { name: 'Propose exchange' })).toHaveCount(0);
  await expect(
    page.getByText('Exchange messaging is unavailable between these collectors.'),
  ).toBeVisible();
  const unblocked = await context.request.delete(
    `${gatewayOrigin}/api/v1/direct-conversations/${conversationId}/block-other`,
    { headers: await unsafeHeaders(context), data: {} },
  );
  expect(unblocked.status()).toBe(200);

  const ownerContext = await browser.newContext({ serviceWorkers: 'block' });
  await login(ownerContext, ownerEmail);
  const recipient = await ownerContext.newPage();
  await recipient.goto(`${englishOrigin}/messages/${conversationId}`);
  await expect(recipient.locator('.contact-label label')).toHaveText('Message request');
  await expect(recipient.getByText(body, { exact: true })).toBeVisible();

  await page.goto(`${englishOrigin}/u/${ownerHandle}/items/${physicalItemId}`);
  await page.getByRole('button', { name: 'Propose exchange' }).click();
  const waiting = page.getByRole('dialog', { name: 'Propose exchange' });
  await expect(waiting.getByText('Wait for a reply before sending another message.')).toBeVisible();
  await expect(waiting.locator('textarea')).toHaveCount(0);
  await waiting.getByRole('button', { name: 'Open conversation' }).click();
  await expect(page).toHaveURL(new RegExp(`/messages/${conversationId}$`, 'u'));
  await expect(page.getByText('Wait for a reply before sending another message.')).toBeVisible();

  await recipient.locator('#message-draft').fill('Thanks for your enquiry.');
  await recipient.getByRole('button', { name: 'Reply', exact: true }).click();
  await expect(recipient.locator('.message-history')).toContainText('Thanks for your enquiry.');
  await expect(recipient.locator('.contact-label')).toHaveCount(0);

  await page.goto(`${englishOrigin}/u/${ownerHandle}/items/${physicalItemId}`);
  await page.getByRole('button', { name: 'Propose exchange' }).click();
  await page.getByLabel('First message').fill('This draft must survive a stale offer.');
  const withdrawn = await ownerContext.request.delete(
    `${gatewayOrigin}/api/v1/items/${physicalItemId}/exchange-offer`,
    { headers: await unsafeHeaders(ownerContext), data: {} },
  );
  expect(withdrawn.status()).toBe(200);
  const rejectedResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/direct-conversations') &&
      response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Send message' }).click();
  expect((await rejectedResponse).status()).toBe(409);
  await expect(page.getByRole('alert')).toContainText('This exchange item is no longer available.');
  await expect(page.getByLabel('First message')).toHaveValue(
    'This draft must survive a stale offer.',
  );
  await page.setViewportSize({ width: 320, height: 760 });
  await setTheme(page, 'light');
  await expectNoOverflow(page);
  await capture(page, '05-stale-offer-draft-preserved-en-light-320.png');
  const restored = await ownerContext.request.put(
    `${gatewayOrigin}/api/v1/items/${physicalItemId}/exchange-offer`,
    { headers: await unsafeHeaders(ownerContext), data: {} },
  );
  expect(restored.status()).toBe(200);
  await ownerContext.close();

  const finalHistory = await context.request.get(
    `${gatewayOrigin}/api/v1/direct-conversations/${conversationId}/messages`,
  );
  expect((await finalHistory.json()).messages as unknown[]).toHaveLength(2);
});

test('guest and item owner can read the public offer without a proposal action', async ({
  browser,
}) => {
  const guest = await browser.newContext({ serviceWorkers: 'block' });
  const guestPage = await guest.newPage();
  await guestPage.goto(`${englishOrigin}/u/${ownerHandle}/items/${physicalItemId}`);
  await expect(guestPage.getByText('Available for exchange')).toBeVisible();
  await expect(guestPage.getByRole('button', { name: 'Propose exchange' })).toHaveCount(0);
  await guest.close();

  const owner = await browser.newContext({ serviceWorkers: 'block' });
  await login(owner, ownerEmail);
  const ownerPage = await owner.newPage();
  await ownerPage.goto(`${englishOrigin}/u/${ownerHandle}/items/${physicalItemId}`);
  await expect(ownerPage.getByText('Available for exchange')).toBeVisible();
  await expect(ownerPage.getByRole('button', { name: 'Propose exchange' })).toHaveCount(0);
  await owner.close();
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

async function ownerItem(context: BrowserContext): Promise<Record<string, unknown>> {
  const response = await context.request.get(`${gatewayOrigin}/api/v1/items/${physicalItemId}`);
  expect(response.status()).toBe(200);
  return (await response.json()) as Record<string, unknown>;
}

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  await page.evaluate((value) => {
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
