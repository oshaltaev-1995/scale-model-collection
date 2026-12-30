import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const conversationId = '74000000-0000-4000-8000-000000000001';
const firstMessageId = '74000000-0000-4000-8000-000000000002';
const replyMessageId = '74000000-0000-4000-8000-000000000003';
const reportId = '74000000-0000-4000-8000-000000000004';

test('collector A starts a conversation, collector B reads, replies, blocks, reports, and an administrator reviews bounded evidence', async ({
  page,
}) => {
  const state: MockState = {
    persona: 'a',
    replied: false,
    blocked: false,
    reported: false,
    resolved: false,
  };
  await installMessagingApi(page, state);
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.goto(`${englishOrigin}/u/collector-b`);
  await page.getByRole('button', { name: 'Message', exact: true }).click();
  await page.getByLabel('First message').fill('Hello from collector A');
  await page.getByRole('button', { name: 'Send message' }).click();
  await expect(page).toHaveURL((url) => url.pathname === `/en/messages/${conversationId}`);
  await expect(
    page.getByLabel('Message history').getByText('Hello from collector A', { exact: true }),
  ).toBeVisible();
  await expectNoSeriousAxeViolations(page);
  await captureVisual(page, 'desktop-conversation-a');

  state.persona = 'b';
  await page.goto(`${englishOrigin}/messages`);
  await expect(page.getByRole('heading', { name: 'Inbox' })).toBeVisible();
  await expect(page.getByLabel('Unread conversation', { exact: true })).toBeVisible();
  await expectNoSeriousAxeViolations(page);
  await captureVisual(page, 'desktop-inbox-b');
  await page.getByRole('button', { name: /Collector A/u }).click();
  await expect(
    page.getByLabel('Message history').getByText('Hello from collector A', { exact: true }),
  ).toBeVisible();
  await expectNoSeriousAxeViolations(page);

  await page.getByLabel('Message', { exact: true }).fill('Reply from collector B');
  await page.getByRole('button', { name: 'Send message' }).click();
  await expect(page.getByText('Reply from collector B', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Message actions' }).first().click();
  await page.getByRole('button', { name: 'Report', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'Report message' })).toBeVisible();
  await expectNoSeriousAxeViolations(page);
  await captureVisual(page, 'desktop-report-dialog');
  await page.getByRole('button', { name: 'Submit report' }).click();
  await expect(page.getByText('Report submitted for administrator review.')).toBeVisible();
  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Conversation actions' }).click();
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  await expect(page.getByText('You blocked this collector for direct messaging.')).toBeVisible();

  state.persona = 'administrator';
  await page.goto(`${englishOrigin}/moderation`);
  await page.locator('.filters select').selectOption('direct_message');
  await page.getByRole('button', { name: 'Review report' }).click();
  await expect(page.getByText('Hello from collector A', { exact: true })).toBeVisible();
  await expect(page.getByText(/rest of the private conversation is not available/u)).toBeVisible();
  await expect(page.getByText('Reply from collector B')).toHaveCount(0);
  await expectNoSeriousAxeViolations(page);
  await captureVisual(page, 'desktop-moderator-detail');
  await page.getByLabel('Administrator note').fill('Bounded review complete');
  await page.getByRole('button', { name: 'No action' }).click();
  await expect(page.getByText('The report decision was saved.')).toBeVisible();

  expect(state.replied).toBe(true);
  expect(state.blocked).toBe(true);
  expect(state.reported).toBe(true);
  expect(state.resolved).toBe(true);
});

test('compact composer, receipts, selection and file upload at 320px', async ({ page }) => {
  const state: MockState = {
    persona: 'b',
    replied: true,
    blocked: false,
    reported: false,
    resolved: false,
  };
  await installMessagingApi(page, state);
  let delivered = 0;
  let read = 0;
  await page.route('**/direct-conversations/' + conversationId, (route) =>
    route.fulfill(json({ ...conversation(state), receipts: { delivered, read } })),
  );
  await page.setViewportSize({ width: 320, height: 680 });
  await page.goto(englishOrigin + '/messages/' + conversationId);
  const receipt = page.locator('.message-history app-message-receipt');
  await expect(receipt.locator('[title="Sent"]')).toHaveCount(1);
  delivered = 2;
  await page.reload();
  await expect(receipt.locator('[title="Delivered"]')).toHaveCount(1);
  read = 2;
  await page.reload();
  await expect(receipt.locator('.read')).toHaveAttribute('title', 'Read');
  const draft = page.locator('#message-draft');
  const send = page.locator('.composer .send');
  await draft.fill('x'.repeat(3949));
  await expect(page.locator('.countdown')).toHaveCount(0);
  await draft.fill('x'.repeat(3950));
  await expect(page.locator('.countdown')).toContainText('50');
  const button = await send.boundingBox();
  const area = await draft.boundingBox();
  expect(button!.x + button!.width).toBeLessThanOrEqual(320);
  expect(area!.x + area!.width).toBeLessThan(button!.x);
  await draft.fill('Hi');
  await page.getByRole('button', { name: 'Emoji' }).click();
  const first = page.locator('.tray.emoji button').first();
  const emoji = (await first.innerText()).trim();
  await first.click();
  await expect(draft).toHaveValue('Hi' + emoji);
  const actions = page.getByRole('button', { name: 'Message actions' });
  await actions.first().click();
  await page.getByRole('button', { name: 'Reply', exact: true }).click();
  await expect(draft).toHaveValue('> Hello from collector A\nHi' + emoji);
  await actions.last().click();
  await page.getByRole('button', { name: 'Select message', exact: true }).click();
  await page.locator('.toggle[aria-pressed=false]').click();
  await expect(page.locator('.message-bubble.chosen')).toHaveCount(2);
  await expectNoOverflow(page);
  await page.getByRole('button', { name: 'Cancel selection' }).click();
  await expect(draft).toHaveValue('> Hello from collector A\nHi' + emoji);
  const file = page.locator('.attach input').last();
  await file.setInputFiles({
    name: 'invalid.zip',
    mimeType: 'application/zip',
    buffer: Buffer.from('abc'),
  });
  await expect(send).toBeDisabled();
  await page.getByRole('button', { name: 'Dismiss' }).click();
  await draft.fill('');
  await page.getByRole('button', { name: 'Attach', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Photo', exact: true })).toBeVisible();
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('button', { name: 'File', exact: true }).click();
  await (
    await chooser
  ).setFiles({ name: 'sample.md', mimeType: 'text/markdown', buffer: Buffer.from('test') });
  await expect(page.locator('.picked')).toContainText('sample.md');
  await page.route('**/direct-conversations/' + conversationId + '/attachments', (route) =>
    route.fulfill(
      json({
        ...message(state, 'b', '74000000-0000-4000-8000-000000000022', 3, 'sample.md'),
        attachment: { name: 'sample.md', size: 4, photo: false },
      }),
    ),
  );
  const request = page.waitForRequest('**/direct-conversations/' + conversationId + '/attachments');
  await send.click();
  expect((await request).postDataJSON()).toMatchObject({
    name: 'sample.md',
    photo: false,
    data: 'dGVzdA==',
    body: '',
  });
  await expect(page.locator('.message-history .chat-file')).toHaveAttribute(
    'download',
    'sample.md',
  );
  await expect(page.locator('.picked')).toHaveCount(0);
  await expectNoOverflow(page);
});

test('Russian mobile inbox uses route-based list and full conversation views', async ({ page }) => {
  const state: MockState = {
    persona: 'b',
    replied: false,
    blocked: false,
    reported: false,
    resolved: false,
  };
  await installMessagingApi(page, state);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/messages`);
  await expect(page.getByRole('heading', { name: 'Входящие' })).toBeVisible();
  await page.getByRole('button', { name: /Collector A/u }).click();
  await expect(page).toHaveURL(new RegExp(`/messages/${conversationId}$`, 'u'));
  await expect(page.getByRole('button', { name: 'Назад к входящим' })).toBeVisible();
  await expectNoOverflow(page);
  await captureVisual(page, 'mobile-390-ru-conversation');
  await page.getByRole('button', { name: 'Назад к входящим' }).click();
  await expect(page).toHaveURL(/\/messages$/u);
  await expect(page.getByRole('heading', { name: 'Входящие' })).toBeVisible();

  for (const viewport of [
    { width: 320, height: 760 },
    { width: 768, height: 1024 },
    { width: 1920, height: 1080 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
    await captureVisual(page, `inbox-${viewport.width}-ru`);
  }
});

test('mobile conversation recovers an interrupted open and keeps drafts across reconnect and rotation', async ({
  page,
}) => {
  const state: MockState = {
    persona: 'b',
    replied: false,
    blocked: false,
    reported: false,
    resolved: false,
  };
  await installMessagingApi(page, state);
  await page.setViewportSize({ width: 390, height: 844 });
  let interrupted = true;
  const sends: string[] = [];
  await page.route(`**/direct-conversations/${conversationId}/messages*`, async (route) => {
    if (route.request().method() === 'POST') sends.push(route.request().method());
    if (interrupted && route.request().method() === 'GET')
      return route.abort('internetdisconnected');
    return route.fallback();
  });
  await page.goto(`${russianOrigin}/messages/${conversationId}`);
  const retry = page.locator('.retry-conversation');
  await expect(retry).toBeVisible();
  await expectNoOverflow(page);
  await page.context().setOffline(true);
  interrupted = false;
  await page.context().setOffline(false);
  const draft = page.locator('#message-draft');
  await expect(draft).toBeVisible();
  await draft.fill('я'.repeat(3949));
  const counter = page.locator('.composer .countdown');
  await expect(counter).toBeHidden();
  await draft.fill('я'.repeat(3950));
  await expect(counter).toContainText('50');
  await draft.fill('я'.repeat(4000));
  await expect(counter).toContainText('0');
  await draft.fill('Сверю номер на днище');
  await expect(counter).toBeHidden();
  const send = page.locator('.composer button[type=submit]');
  await page.context().setOffline(true);
  await page.setViewportSize({ width: 844, height: 390 });
  await expect(draft).toBeInViewport({ ratio: 0.99 });
  await expect(send).toBeInViewport({ ratio: 0.99 });
  await expectNoOverflow(page);
  // Safari on iPhone XR leaves just 116 to 152 CSS pixels above the landscape keyboard.
  for (const height of [116, 152]) {
    await page.setViewportSize({ width: 896, height: 360 });
    await expect(page.locator('.inbox-pane')).toBeHidden();
    await page.evaluate((height) => {
      const viewport = window.visualViewport!;
      Object.defineProperty(viewport, 'height', { configurable: true, value: height });
      viewport.dispatchEvent(new Event('resize'));
      // Safari may pan to the caret after the initial resize.
      return new Promise<void>((resolve) =>
        requestAnimationFrame(() =>
          requestAnimationFrame(() => {
            Object.defineProperty(viewport, 'offsetTop', { configurable: true, value: 64 });
            viewport.dispatchEvent(new Event('scroll'));
            resolve();
          }),
        ),
      );
    }, height);
    await expect
      .poll(() =>
        page.evaluate(() => {
          const viewport = window.visualViewport!;
          return ['#message-draft', '.composer button[type=submit]'].every((selector) => {
            const box = document.querySelector(selector)!.getBoundingClientRect();
            return (
              box.top >= viewport.offsetTop - 1 &&
              box.bottom <= viewport.offsetTop + viewport.height + 1
            );
          });
        }),
      )
      .toBe(true);
    await expectNoOverflow(page);
  }
  await page.evaluate(() => {
    const viewport = window.visualViewport!;
    Reflect.deleteProperty(viewport, 'offsetTop');
    Reflect.deleteProperty(viewport, 'height');
    viewport.dispatchEvent(new Event('resize'));
  });
  await page.setViewportSize({ width: 390, height: 420 });
  await expect(draft).toBeInViewport({ ratio: 0.99 });
  await expect(send).toBeInViewport({ ratio: 0.99 });
  await page.context().setOffline(false);
  await page.waitForFunction(() => navigator.onLine);
  await expect(draft).toHaveValue('Сверю номер на днище');
  await expectNoOverflow(page);
  await expect(retry).toHaveCount(0);
  expect(sends).toHaveLength(0);
});

test('message report controls fit inside the dialog on narrow screens in both locales', async ({
  page,
}) => {
  const state: MockState = {
    persona: 'b',
    request: true,
    replied: false,
    reported: false,
    blocked: false,
    resolved: false,
  };
  await installMessagingApi(page, state);
  for (const origin of [russianOrigin, englishOrigin]) {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(origin + '/messages/' + conversationId);
    await page.locator('app-message-tools button.toggle').click();
    await page.locator('app-message-tools .report-action').click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    for (const width of [320, 390, 412, 430, 768]) {
      await page.setViewportSize({ width, height: 844 });
      await expect
        .poll(() => dialog.evaluate((element) => element.scrollWidth - element.clientWidth))
        .toBeLessThanOrEqual(1);
      await expectNoOverflow(page);
    }
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
  }
  expect(state.reported).toBe(false);
});

test('a first contact waits for a reply, while the recipient can report, block or reply', async ({
  page,
}) => {
  const state: MockState = {
    persona: 'a',
    request: true,
    replied: false,
    reported: false,
    blocked: false,
    resolved: false,
  };
  await installMessagingApi(page, state);
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(russianOrigin + '/messages/' + conversationId);
  await expect(
    page.getByText('Следующее сообщение можно отправить после ответа собеседника.'),
  ).toBeVisible();
  await expect(page.locator('#message-draft')).toHaveCount(0);
  await expect(page.locator('.report-action')).toHaveCount(0);
  await expectNoOverflow(page);
  await captureVisual(page, 'request-wait');
  state.persona = 'b';
  for (const width of [320, 768, 1280]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(russianOrigin + '/messages/' + conversationId);
    await expect(page.locator('.contact-label label')).toHaveText('Запрос на переписку');
    const trigger = page.getByRole('button', { name: 'Действия с сообщением' });
    await trigger.click();
    const flag = page.getByRole('button', { name: 'Пожаловаться', exact: true });
    await expect(flag).toBeVisible();
    await expect(flag.locator('svg')).toBeVisible();
    await flag.focus();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('dialog')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(trigger).toBeFocused();
    const info = page.getByRole('button', { name: 'Как работает запрос на переписку' });
    await info.click();
    await expect(page.locator('.contact-label [role=note]')).toBeVisible();
    await expectNoOverflow(page);
    await captureVisual(page, 'request-help-' + width);
    await page.keyboard.press('Escape');
    await captureVisual(page, 'request-incoming-' + width);
  }
  expect(state.replied).toBe(false);
  await page.goto(englishOrigin + '/messages/' + conversationId);
  const actions = page.getByRole('button', { name: 'Conversation actions' });
  const block = page.getByRole('button', { name: 'Block', exact: true });
  await expect(block).toBeHidden();
  await actions.click();
  await expect(block).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(block).toBeHidden();
  await expect(actions).toBeFocused();
  await page.locator('#message-draft').fill('Reply from collector B');
  await page.getByRole('button', { name: 'Reply', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Send message', exact: true })).toBeVisible();
  expect(state.replied).toBe(true);
  state.persona = 'a';
  await page.reload();
  await expect(page.locator('#message-draft')).toBeEnabled();
  await expect(
    page.locator('.message-history').getByText('Reply from collector B', { exact: true }),
  ).toBeVisible();
});

test('privacy links to the message rules and preserves the Exchange exception', async ({
  page,
}) => {
  await installMessagingApi(page, {
    persona: 'a',
    replied: false,
    blocked: false,
    reported: false,
    resolved: false,
  });
  const owner = {
    handle: 'collector-a',
    display_name: 'Collector A',
    status: 'active',
    bio: null,
    location: null,
    interests: [],
    links: [],
    joined_at: '2026-09-17T00:00:00Z',
    directory_discoverable: false,
    incoming_message_policy: 'people_i_follow',
    updated_at: '2026-09-17T00:00:00Z',
    publication_consent_version: '2026-10-17',
    publication_consent_fields: ['handle', 'display_name'],
  };
  await page.route('**/api/v1/privacy/overview**', (route) =>
    route.fulfill(
      json({
        profile: {
          exists: true,
          status: owner.status,
          handle: owner.handle,
          display_name: owner.display_name,
        },
        public_collection_count: 0,
        public_item_count: 0,
        active_share_link_count: 0,
        public_collections: [],
        public_items: [],
        active_share_links: [],
        wishlist: { visibility: 'private' },
      }),
    ),
  );
  await page.route('**/api/v1/public-profile', async (route) => {
    const req = route.request();
    if (req.method() === 'PATCH') {
      expect(req.postDataJSON()).toEqual({
        expected_updated_at: owner.updated_at,
        incoming_message_policy: 'nobody',
      });
      owner.incoming_message_policy = 'nobody';
    }
    await route.fulfill(json(owner));
  });
  await page.setViewportSize({ width: 320, height: 680 });
  await page.goto(`${russianOrigin}/privacy`);
  await page.getByRole('link', { name: 'Кто может писать первым' }).click();
  const panel = page.locator('.message-preference');
  await expect(panel.getByRole('heading')).toBeInViewport();
  await expect(
    panel.locator('#exchange-enquiries').filter({ hasText: /предложение обмена/ }),
  ).toBeVisible();
  await expect(panel.getByRole('note')).toHaveCount(0);
  await panel.getByRole('button', { name: 'Как работают запросы на переписку' }).click();
  await expect(panel.getByRole('link', { name: 'Мои подписки' })).toHaveAttribute(
    'href',
    /\/following$/u,
  );
  await expect(panel.getByRole('note')).toContainText('один запрос');
  await page.keyboard.press('Escape');
  await expect(panel.getByRole('note')).toHaveCount(0);
  await panel.getByRole('radio', { name: 'Никто' }).check();
  await panel.getByRole('button', { name: 'Сохранить выбор' }).click();
  await expect.poll(() => owner.incoming_message_policy).toBe('nobody');
  await page.reload();
  await expect(panel.getByRole('radio', { name: 'Никто' })).toBeChecked();
  for (const width of [320, 768, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    await expect
      .poll(() => panel.evaluate((el) => el.scrollWidth <= el.clientWidth + 1))
      .toBe(true);
    if (process.env['SMC_M4_VISUAL_CAPTURE']) {
      await panel.screenshot({ path: '/tmp/oma-verstas-m4-rules-' + width + '.png', scale: 'css' });
    }
  }
});

interface MockState {
  request?: boolean;
  persona: 'a' | 'b' | 'administrator';
  replied: boolean;
  blocked: boolean;
  reported: boolean;
  resolved: boolean;
}

async function installMessagingApi(page: Page, state: MockState): Promise<void> {
  await page.route('**/health/live', (route) => route.fulfill({ status: 200, body: '{}' }));
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'm4-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();

    if (path.endsWith('/runtime-capabilities'))
      return route.fulfill(json({ messaging_exchange_enabled: true }));

    if (path.endsWith('/auth/csrf')) return route.fulfill(json({ code: 'ready' }));
    if (path.endsWith('/auth/me')) return route.fulfill(json(authUser(state.persona)));
    if (path.endsWith('/notifications/unread-count'))
      return route.fulfill(json({ unread_count: 0 }));
    if (path.endsWith('/moderation/capabilities')) {
      return route.fulfill(json({ can_moderate_community: state.persona === 'administrator' }));
    }
    if (path.endsWith('/direct-conversations/unread-count')) {
      return route.fulfill(json({ unread_conversation_count: state.persona === 'b' ? 1 : 0 }));
    }
    if (path.endsWith('/public-profiles/collector-b') && !path.endsWith('/content')) {
      return route.fulfill(json(publicProfile('b')));
    }
    if (path.endsWith('/public-profiles/collector-b/content')) {
      return route.fulfill(json(emptyPublicContent()));
    }
    if (path.endsWith('/public-profiles/collector-b/exchange-offers')) {
      return route.fulfill(json({ items: [], total: 0, next_cursor: null }));
    }
    if (path.endsWith('/follows/profiles/collector-b/state')) {
      return route.fulfill(json({ is_following: false, may_follow: true, reason: 'available' }));
    }
    if (path.endsWith('/direct-conversations/by-participant/collector-b')) {
      return route.fulfill(
        json({ conversation: null, new_conversation_available: true, reason: 'available' }),
      );
    }
    if (path.endsWith('/direct-conversations') && method === 'POST') {
      return route.fulfill(json(sendResponse(state, true), 201));
    }
    if (path.endsWith('/direct-conversations') && method === 'GET') {
      return route.fulfill(
        json({
          conversations: [{ ...conversation(state), latest_message: latestMessage(state) }],
          next_cursor: null,
        }),
      );
    }
    if (path.endsWith(`/direct-conversations/${conversationId}`)) {
      return route.fulfill(json(conversation(state)));
    }
    if (path.endsWith(`/direct-conversations/${conversationId}/messages`) && method === 'GET') {
      return route.fulfill(
        json({ messages: [...history(state)].reverse(), next_before_sequence: null }),
      );
    }
    if (path.endsWith(`/direct-conversations/${conversationId}/messages`) && method === 'POST') {
      state.replied = true;
      return route.fulfill(json(message(state, 'b', replyMessageId, 2, 'Reply from collector B')));
    }
    if (path.endsWith(`/direct-conversations/${conversationId}/read`)) {
      return route.fulfill(
        json({ last_read_sequence: 2, last_incoming_sequence: 1, unread: false }),
      );
    }
    if (path.endsWith(`/direct-conversations/${conversationId}/block-other`)) {
      if (!hasExplicitEmptyJsonRequest(route.request())) {
        return route.fulfill(json({ detail: { code: 'AUTH_JSON_REQUIRED' } }, 415));
      }
      state.blocked = method === 'PUT';
      return route.fulfill(
        json({ viewer_blocked_other: state.blocked, send_available: !state.blocked }),
      );
    }
    if (path.endsWith('/direct-message-reports/state')) {
      return route.fulfill(json({ reported_message_ids: state.reported ? [firstMessageId] : [] }));
    }
    if (path.endsWith(`/direct-messages/${firstMessageId}/reports`)) {
      state.reported = true;
      return route.fulfill(
        json({ message_id: firstMessageId, reported: true, created: true }, 201),
      );
    }
    if (path.endsWith('/moderation/reports')) {
      return route.fulfill(json({ reports: [], page: 1, page_size: 25, total: 0 }));
    }
    if (path.endsWith('/moderation/direct-message-reports')) {
      return route.fulfill(
        json({
          reports: state.resolved ? [] : [moderationSummary()],
          page: 1,
          page_size: 25,
          total: state.resolved ? 0 : 1,
        }),
      );
    }
    if (path.endsWith(`/moderation/direct-message-reports/${reportId}/resolve`)) {
      state.resolved = true;
      return route.fulfill(json(moderationDetail(true)));
    }
    if (path.endsWith(`/moderation/direct-message-reports/${reportId}`)) {
      return route.fulfill(json(moderationDetail(state.resolved)));
    }
    return route.fulfill(json({}));
  });
}

function hasExplicitEmptyJsonRequest(request: {
  headers(): Record<string, string>;
  postData(): string | null;
}): boolean {
  return (
    request.headers()['content-type']?.split(';')[0]?.trim() === 'application/json' &&
    request.postData() === '{}'
  );
}

function authUser(persona: MockState['persona']) {
  return {
    id: persona === 'a' ? 'user-a' : persona === 'b' ? 'user-b' : 'administrator',
    email: `${persona}@example.test`,
    preferred_locale: 'en',
    preferred_currency: 'EUR',
    status: 'active',
    default_collection_id: 'collection-1',
    default_collection_name: 'Private shelf',
    closed_alpha_participant: true,
    is_catalogue_reviewer: false,
    is_site_admin: persona === 'administrator',
    is_owner_admin: false,
  };
}

function publicProfile(persona: 'a' | 'b') {
  return {
    handle: `collector-${persona}`,
    display_name: persona === 'a' ? 'Collector A' : 'Collector B',
    bio: null,
    location: null,
    interests: [],
    links: [],
    joined_at: '2026-10-01T00:00:00Z',
  };
}

function emptyPublicContent() {
  return {
    collections: [],
    collections_page: 1,
    collections_page_size: 6,
    collections_total: 0,
    items: [],
    items_page: 1,
    items_page_size: 12,
    items_total: 0,
  };
}

function conversation(state: MockState) {
  const other = state.persona === 'a' ? publicProfile('b') : publicProfile('a');
  return {
    id: conversationId,
    other_participant: {
      state: 'available',
      handle: other.handle,
      display_name: other.display_name,
      label_code: null,
    },
    last_message_at: state.replied ? '2026-10-05T10:02:00Z' : '2026-10-05T10:01:00Z',
    last_sequence: state.replied ? 2 : 1,
    last_read_sequence: state.persona === 'b' ? 0 : 1,
    last_incoming_sequence: state.persona === 'b' ? 1 : state.replied ? 2 : 0,
    unread: state.persona === 'b' && !state.replied,
    contact_request:
      state.request && !state.replied ? (state.persona === 'a' ? 'outgoing' : 'incoming') : null,
    send_available: !state.blocked && !(state.request && !state.replied && state.persona === 'a'),
    viewer_blocked_other: state.blocked && state.persona === 'b',
  };
}

function message(state: MockState, sender: 'a' | 'b', id: string, sequence: number, body: string) {
  const viewer = state.persona;
  return {
    id,
    sequence,
    sender: viewer === sender ? 'self' : 'other',
    state: 'available',
    body,
    label_code: null,
    created_at: sequence === 1 ? '2026-10-05T10:01:00Z' : '2026-10-05T10:02:00Z',
  };
}

function history(state: MockState) {
  const rows = [message(state, 'a', firstMessageId, 1, 'Hello from collector A')];
  if (state.replied) rows.push(message(state, 'b', replyMessageId, 2, 'Reply from collector B'));
  return rows;
}

function latestMessage(state: MockState) {
  return history(state).at(-1)!;
}

function sendResponse(state: MockState, created: boolean) {
  return {
    conversation: conversation(state),
    message: history(state)[0],
    conversation_created: created,
    message_created: true,
  };
}

function moderationSummary() {
  return {
    id: reportId,
    reason: 'harassment_or_abuse',
    reported_at: '2026-10-05T10:03:00Z',
    reporter_present: true,
    status: 'open',
    outcome: null,
    evidence_state: 'available',
    retention_hold_active: false,
  };
}

function moderationDetail(resolved: boolean) {
  return {
    ...moderationSummary(),
    status: resolved ? 'resolved' : 'open',
    outcome: resolved ? 'no_action' : null,
    details: 'Submitted reporter context',
    evidence_message_body: 'Hello from collector A',
    evidence_message_created_at: '2026-10-05T10:01:00Z',
    evidence_conversation_created_at: '2026-10-05T10:00:00Z',
    sender_identity: { handle: 'collector-a', display_name: 'Collector A' },
    resolution: resolved
      ? {
          outcome: 'no_action',
          note: 'Bounded review complete',
          created_at: '2026-10-05T10:05:00Z',
        }
      : null,
    evidence_purge_after: resolved ? '2027-01-03T10:05:00Z' : null,
    evidence_purged_at: null,
  };
}

function json(body: unknown, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}

async function expectNoOverflow(page: Page): Promise<void> {
  const widths = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(widths.scroll).toBeLessThanOrEqual(widths.client + 1);
}

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    result.violations
      .filter((violation) => ['serious', 'critical'].includes(violation.impact ?? ''))
      .map((violation) => violation.id),
  ).toEqual([]);
}

async function captureVisual(page: Page, name: string): Promise<void> {
  if (!process.env['SMC_M4_VISUAL_CAPTURE']) return;
  await page.screenshot({
    path: `/tmp/oma-verstas-m4-${name}.png`,
    fullPage: true,
  });
}
