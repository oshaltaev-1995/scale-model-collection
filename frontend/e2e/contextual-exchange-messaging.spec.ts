import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const conversationId = '95000000-0000-4000-8000-000000000001';
const messageId = '95000000-0000-4000-8000-000000000002';
const offerId = '95000000-0000-4000-8000-000000000003';

test('Propose exchange creates one contextual message only after Send and follows live privacy', async ({
  page,
}) => {
  const state = await installApi(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/u/collector-b`);

  const propose = page.getByRole('button', { name: 'Propose exchange' });
  await expect(propose).toBeVisible();
  await propose.click();
  const compose = page.getByRole('dialog', { name: 'Propose exchange' });
  await expect(compose).toBeVisible();
  await expect(compose.getByText('Contextual physical model')).toBeVisible();
  expect(state.startRequests).toBe(0);
  await expectNoSeriousAxeViolations(page);

  await page.getByLabel('First message').fill('Would you consider an exchange?');
  await page.getByRole('button', { name: 'Send message' }).click();
  await expect(page).toHaveURL(new RegExp(`/messages/${conversationId}$`, 'u'));
  expect(state.startRequests).toBe(1);
  expect(state.lastStartPayload).toMatchObject({
    target_handle: 'collector-b',
    body: 'Would you consider an exchange?',
    context: { kind: 'exchange_offer', offer_id: offerId },
  });
  await expect(page.locator('.message-context-title')).toHaveText('Contextual physical model');
  await expect(page.getByText('Would you consider an exchange?', { exact: true })).toBeVisible();
  await expectNoSeriousAxeViolations(page);

  state.publicEligible = false;
  await page.reload();
  await expect(page.getByText('Exchange item unavailable')).toBeVisible();
  await expect(page.getByText('Contextual physical model')).toHaveCount(0);
  await expect(page.locator('.message-context a')).toHaveCount(0);
  await expect(page.getByText('Would you consider an exchange?', { exact: true })).toBeVisible();
  await expectNoSeriousAxeViolations(page);

  state.publicEligible = true;
  await page.reload();
  await expect(page.locator('.message-context-title')).toHaveText('Contextual physical model');

  state.withdrawn = true;
  await page.reload();
  await expect(page.getByText('Exchange item unavailable')).toBeVisible();
  state.recreated = true;
  await page.reload();
  await expect(page.getByText('Exchange item unavailable')).toBeVisible();
  await expect(page.getByText('Contextual physical model')).toHaveCount(0);
});

test('Russian contextual compose and message card fit mobile viewports', async ({ page }) => {
  await installApi(page);
  for (const width of [320, 390, 768, 1440, 1920]) {
    await page.setViewportSize({ width, height: width < 768 ? 844 : 1024 });
    await page.goto(`${russianOrigin}/u/collector-b`);
    await page.getByRole('button', { name: 'Предложить обмен' }).click();
    await expect(page.getByRole('dialog', { name: 'Предложить обмен' })).toBeVisible();
    await expect(page.getByPlaceholder('Напишите сообщение коллекционеру')).toBeVisible();
    await expectNoOverflow(page);
    await expectNoSeriousAxeViolations(page);
    await page.getByRole('button', { name: 'Отмена' }).click();
  }
});

test('blocked relationship keeps an offer visible but removes the Exchange messaging action', async ({
  page,
}) => {
  const state = await installApi(page);
  await page.goto(`${englishOrigin}/u/collector-b`);
  await expect(page.getByRole('button', { name: 'Propose exchange' })).toBeVisible();

  state.blocked = true;
  const blockedResponse = page.waitForResponse((response) =>
    response.url().includes('/public-profiles/collector-b/exchange-offers'),
  );
  const reload = page.reload();
  const blockedPayload = await (await blockedResponse).json();
  await reload;
  expect(blockedPayload.items[0].proposal_state).toBe('messaging_unavailable');
  await expect(page.getByText('Contextual physical model')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Propose exchange' })).toHaveCount(0);
  await expect(
    page.getByText('Exchange messaging is unavailable between these collectors.'),
  ).toBeVisible();

  state.blocked = false;
  await page.reload();
  await expect(page.getByRole('button', { name: 'Propose exchange' })).toBeVisible();
});

interface State {
  startRequests: number;
  lastStartPayload: Record<string, unknown> | null;
  publicEligible: boolean;
  withdrawn: boolean;
  recreated: boolean;
  sent: boolean;
  blocked: boolean;
}

async function installApi(page: Page): Promise<State> {
  const state: State = {
    startRequests: 0,
    lastStartPayload: null,
    publicEligible: true,
    withdrawn: false,
    recreated: false,
    sent: false,
    blocked: false,
  };
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'i1-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    const method = request.method();
    if (path.endsWith('/runtime-capabilities'))
      return route.fulfill(json({ messaging_exchange_enabled: true }));
    if (path.endsWith('/auth/csrf')) return route.fulfill(json({ code: 'ready' }));
    if (path.endsWith('/auth/me')) return route.fulfill(json(authUser()));
    if (path.endsWith('/notifications/unread-count'))
      return route.fulfill(json({ unread_count: 0 }));
    if (path.endsWith('/direct-conversations/unread-count'))
      return route.fulfill(json({ unread_conversation_count: 0 }));
    if (path.endsWith('/moderation/capabilities'))
      return route.fulfill(json({ can_moderate_community: false }));
    if (path.endsWith('/public-profiles/collector-b/content'))
      return route.fulfill(json(emptyContent()));
    if (path.endsWith('/public-profiles/collector-b/exchange-offers')) {
      return route.fulfill(
        json({
          items: state.withdrawn
            ? []
            : [
                {
                  ...offer,
                  proposal_state: state.blocked ? 'messaging_unavailable' : 'available',
                },
              ],
          total: state.withdrawn ? 0 : 1,
          next_cursor: null,
        }),
      );
    }
    if (path.endsWith('/public-profiles/collector-b')) return route.fulfill(json(publicProfile()));
    if (path.endsWith('/follows/profiles/collector-b/state'))
      return route.fulfill(json({ is_following: false, may_follow: true, reason: 'available' }));
    if (path.endsWith('/direct-conversations') && method === 'POST') {
      state.startRequests += 1;
      state.lastStartPayload = request.postDataJSON() as Record<string, unknown>;
      state.sent = true;
      return route.fulfill(json(sendResponse(state), 201));
    }
    if (path.endsWith('/direct-conversations') && method === 'GET') {
      return route.fulfill(
        json({
          conversations: state.sent
            ? [{ ...conversation(), latest_message: contextualMessage(state) }]
            : [],
          next_cursor: null,
        }),
      );
    }
    if (path.endsWith(`/direct-conversations/${conversationId}/messages`) && method === 'GET')
      return route.fulfill(
        json({
          messages: state.sent ? [contextualMessage(state)] : [],
          next_before_sequence: null,
        }),
      );
    if (path.endsWith(`/direct-conversations/${conversationId}/read`))
      return route.fulfill(
        json({ last_read_sequence: 0, last_incoming_sequence: 0, unread: false }),
      );
    if (path.endsWith(`/direct-conversations/${conversationId}`))
      return route.fulfill(json(conversation()));
    if (path.endsWith('/direct-message-reports/state'))
      return route.fulfill(json({ reported_message_ids: [] }));
    return route.fulfill(json({}));
  });
  return state;
}

function contextualMessage(state: State) {
  const unavailable = state.withdrawn || !state.publicEligible;
  return {
    id: messageId,
    sequence: 1,
    sender: 'self',
    state: 'available',
    body: 'Would you consider an exchange?',
    label_code: null,
    created_at: '2026-10-06T10:00:00Z',
    context: unavailable
      ? { kind: 'exchange_offer', state: 'unavailable' }
      : { kind: 'exchange_offer', state: 'available', offer },
  };
}

function sendResponse(state: State) {
  return {
    conversation: conversation(),
    message: contextualMessage(state),
    conversation_created: true,
    message_created: true,
  };
}

function conversation() {
  return {
    id: conversationId,
    other_participant: {
      state: 'available',
      handle: 'collector-b',
      display_name: 'Collector B',
      label_code: null,
    },
    last_message_at: '2026-10-06T10:00:00Z',
    last_sequence: 1,
    last_read_sequence: 0,
    last_incoming_sequence: 0,
    unread: false,
    send_available: true,
    viewer_blocked_other: false,
  };
}

function authUser() {
  return {
    id: 'user-a',
    email: 'a@example.test',
    preferred_locale: 'en',
    preferred_currency: 'EUR',
    status: 'active',
    default_collection_id: 'collection-a',
    default_collection_name: 'Private shelf',
    is_catalogue_reviewer: false,
  };
}

function publicProfile() {
  return {
    handle: 'collector-b',
    display_name: 'Collector B',
    bio: null,
    location: null,
    interests: [],
    links: [],
    joined_at: '2026-10-01T00:00:00Z',
  };
}

function emptyContent() {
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

const offer = {
  offer_id: offerId,
  offered_at: '2026-10-06T09:00:00Z',
  proposal_state: 'available',
  collector: { handle: 'collector-b', display_name: 'Collector B' },
  item: {
    public_id: 'public-item-b',
    name: 'Contextual physical model',
    condition: 'excellent',
    catalogue: {
      id: 'catalogue-b',
      name: 'Catalogue model',
      manufacturer: 'Тантал',
      brand: 'Москвич',
      series: 'Numbered',
      scale: '1:43',
      primary_image: null,
    },
  },
};

const json = (body: unknown, status = 200) => ({
  status,
  contentType: 'application/json',
  headers: { 'cache-control': 'no-store' },
  body: JSON.stringify(body),
});

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  const results = await new AxeBuilder({ page }).analyze();
  expect(
    results.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
}

async function expectNoOverflow(page: Page): Promise<void> {
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
  ).toBe(true);
}
