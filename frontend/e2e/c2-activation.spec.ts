import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const json = (body: unknown, status = 200) => ({
  status,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

test('C2 capability cycles OFF → ON → OFF with data → ON without exposing stale UI', async ({
  page,
}) => {
  const state = { enabled: false, messagingReads: 0, offMessagingReads: 0 };
  await installApi(page, state);
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.goto(`${englishOrigin}/u/collector-b`);
  await expect(page.getByRole('button', { name: 'Message', exact: true })).toHaveCount(0);
  await expect(page.getByRole('heading', { name: 'Available for exchange' })).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Messages' })).toHaveCount(0);
  await expectNoSeriousAxeViolations(page);

  await page.goto(`${englishOrigin}/messages`);
  await expect(page).toHaveURL(/\/home$/u);
  expect(state.messagingReads).toBe(0);

  state.enabled = true;
  await page.goto(`${englishOrigin}/u/collector-b`);
  await expect(page.getByRole('button', { name: 'Message', exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Available for exchange' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Messages' }).first()).toBeVisible();
  await page.goto(`${englishOrigin}/messages`);
  await expect(page.getByRole('heading', { name: 'Inbox' })).toBeVisible();
  expect(state.messagingReads).toBeGreaterThan(0);

  await page.waitForTimeout(100);
  state.offMessagingReads = 0;
  state.enabled = false;
  await page.reload();
  await expect(page).toHaveURL(/\/home$/u);
  expect(state.offMessagingReads).toBe(0);

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/u/collector-b`);
  await expect(page.getByRole('button', { name: 'Написать', exact: true })).toHaveCount(0);
  await expectNoSeriousAxeViolations(page);

  state.enabled = true;
  await page.goto(`${russianOrigin}/messages`);
  await expect(page.getByRole('heading', { name: 'Входящие' })).toBeVisible();
});

async function installApi(
  page: Page,
  state: { enabled: boolean; messagingReads: number; offMessagingReads: number },
): Promise<void> {
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'c2-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/**', async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith('/runtime-capabilities')) {
      return route.fulfill(json({ messaging_exchange_enabled: state.enabled }));
    }
    if (path.endsWith('/auth/csrf')) return route.fulfill(json({ code: 'ready' }));
    if (path.endsWith('/auth/me')) {
      return route.fulfill(
        json({
          id: 'viewer-a',
          email: 'viewer@example.test',
          preferred_locale: 'en',
          preferred_currency: 'EUR',
          status: 'active',
          default_collection_id: 'collection-a',
          default_collection_name: 'Collection',
          is_catalogue_reviewer: false,
        }),
      );
    }
    if (path.endsWith('/notifications/unread-count'))
      return route.fulfill(json({ unread_count: 0 }));
    if (path.endsWith('/moderation/capabilities'))
      return route.fulfill(json({ can_moderate_community: false }));
    if (path.endsWith('/direct-conversations/unread-count')) {
      state.messagingReads += 1;
      if (!state.enabled) state.offMessagingReads += 1;
      return route.fulfill(json({ unread_conversation_count: 0 }));
    }
    if (path.endsWith('/direct-conversations')) {
      state.messagingReads += 1;
      if (!state.enabled) state.offMessagingReads += 1;
      return route.fulfill(json({ conversations: [], next_cursor: null }));
    }
    if (path.endsWith('/public-profiles/collector-b/content')) {
      return route.fulfill(
        json({
          collections: [],
          collections_page: 1,
          collections_page_size: 12,
          collections_total: 0,
          items: [],
          items_page: 1,
          items_page_size: 12,
          items_total: 0,
        }),
      );
    }
    if (path.endsWith('/public-profiles/collector-b/exchange-offers')) {
      return route.fulfill(
        json({
          items: [
            {
              offer_id: 'offer-a',
              offered_at: '2026-10-06T10:00:00Z',
              proposal_state: 'available',
              collector: { handle: 'collector-b', display_name: 'Collector B' },
              item: {
                public_id: 'item-a',
                name: 'Exchange item',
                condition: 'good',
                catalogue: {
                  id: 'catalogue-a',
                  name: 'Reference model',
                  manufacturer: 'Maker',
                  brand: null,
                  series: null,
                  scale: '1:43',
                  primary_image: null,
                },
              },
            },
          ],
          total: 1,
          next_cursor: null,
        }),
      );
    }
    if (path.endsWith('/public-profiles/collector-b')) {
      return route.fulfill(
        json({
          handle: 'collector-b',
          display_name: 'Collector B',
          bio: null,
          location: null,
          interests: [],
          links: [],
          joined_at: '2026-10-06T10:00:00Z',
        }),
      );
    }
    if (path.endsWith('/follows/profiles/collector-b/state')) {
      return route.fulfill(json({ is_following: false, may_follow: true, reason: 'available' }));
    }
    return route.fulfill(json({ detail: { code: 'UNMOCKED' } }, 501));
  });
}

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  const violations = await new AxeBuilder({ page }).analyze();
  expect(
    violations.violations.filter((finding) =>
      ['serious', 'critical'].includes(finding.impact ?? ''),
    ),
  ).toEqual([]);
}
