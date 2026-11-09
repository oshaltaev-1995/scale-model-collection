import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const conversationId = '74000000-0000-4000-8000-000000000001';
const firstMessageId = '74000000-0000-4000-8000-000000000002';
const replyMessageId = '74000000-0000-4000-8000-000000000003';
const reportId = '74000000-0000-4000-8000-000000000004';

test('collector A starts a conversation, collector B reads, replies, blocks, reports, and a moderator reviews bounded evidence', async ({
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
  await page.getByRole('button', { name: 'Report' }).click();
  await expect(page.getByRole('dialog', { name: 'Report message' })).toBeVisible();
  await expectNoSeriousAxeViolations(page);
  await captureVisual(page, 'desktop-report-dialog');
  await page.getByRole('button', { name: 'Submit report' }).click();
  await expect(page.getByText('Report submitted for moderator review.')).toBeVisible();
  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Block', exact: true }).click();
  await expect(page.getByText('You blocked this collector for direct messaging.')).toBeVisible();

  state.persona = 'moderator';
  await page.goto(`${englishOrigin}/moderation`);
  await page.getByRole('button', { name: 'Direct-message reports' }).click();
  await page.getByRole('button', { name: 'Review report' }).click();
  await expect(page.getByText('Hello from collector A', { exact: true })).toBeVisible();
  await expect(page.getByText(/rest of the private conversation is not available/u)).toBeVisible();
  await expect(page.getByText('Reply from collector B')).toHaveCount(0);
  await expectNoSeriousAxeViolations(page);
  await captureVisual(page, 'desktop-moderator-detail');
  await page.getByLabel('Moderator note').fill('Bounded review complete');
  await page.getByRole('button', { name: 'No action' }).click();
  await expect(page.getByText('The report decision was saved.')).toBeVisible();

  expect(state.replied).toBe(true);
  expect(state.blocked).toBe(true);
  expect(state.reported).toBe(true);
  expect(state.resolved).toBe(true);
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

interface MockState {
  persona: 'a' | 'b' | 'moderator';
  replied: boolean;
  blocked: boolean;
  reported: boolean;
  resolved: boolean;
}

async function installMessagingApi(page: Page, state: MockState): Promise<void> {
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
      return route.fulfill(json({ can_moderate_community: state.persona === 'moderator' }));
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
    id: persona === 'a' ? 'user-a' : persona === 'b' ? 'user-b' : 'moderator',
    email: `${persona}@example.test`,
    preferred_locale: 'en',
    preferred_currency: 'EUR',
    status: 'active',
    default_collection_id: 'collection-1',
    default_collection_name: 'Private shelf',
    closed_alpha_participant: true,
    is_catalogue_reviewer: false,
    is_community_moderator: persona === 'moderator',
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
    send_available: !state.blocked,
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
