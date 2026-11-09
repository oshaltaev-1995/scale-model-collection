import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const itemId = '65000000-0000-4000-8000-000000000001';
const timestamp = '2026-09-28T10:00:00Z';

test('recognized mentions are safe links while unknown and email tokens remain plain text', async ({
  page,
}) => {
  await mockAnonymousPublicDiscussion(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/u/item-owner/items/${itemId}`);

  const mention = page.getByRole('link', { name: '@Collector' });
  await expect(mention).toHaveAttribute('href', '/en/u/collector');
  await expect(page.getByText('name@example.com @unknown-user', { exact: false })).toBeVisible();
  await expect(page.getByText('<script>', { exact: false })).toBeVisible();
  await expect(page.locator('.comment-body script')).toHaveCount(0);
  await expectNoOverflow(page);
  await expectNoSeriousAxeViolations(page);

  for (const viewport of [
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
  }
});

test('mention preference and notification integrate with the existing private inbox', async ({
  page,
}) => {
  const settings = {
    item_comment_created: true,
    comment_reply_created: true,
    mention_created: true,
  };
  await mockAuthenticatedNotificationOwner(page, settings);

  await page.goto(`${russianOrigin}/notifications/preferences`);
  const mentions = page.getByRole('switch', { name: /Упоминания/u });
  await expect(mentions).toBeChecked();
  await mentions.uncheck();
  await expect(mentions).not.toBeChecked();
  await mentions.check();
  await expect(mentions).toBeChecked();
  await expect(page.getByText(/публичный профиль/u)).toBeVisible();

  await page.goto(`${russianOrigin}/notifications`);
  await expect(page.getByText('упоминает вас', { exact: true })).toBeVisible();
  await expect(page.getByText('Public Author')).toBeVisible();
  await expect(page.getByText('PRIVATE COMMENT BODY')).toHaveCount(0);
  await expectNoOverflow(page);
  await expectNoSeriousAxeViolations(page);
});

async function mockAnonymousPublicDiscussion(page: Page): Promise<void> {
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 401, contentType: 'application/json', body: error('AUTH_REQUIRED') }),
  );
  await page.route(
    (url) =>
      url.pathname.endsWith(`/public-profiles/item-owner/items/${itemId}`) &&
      !url.pathname.endsWith('/comments'),
    (route) => route.fulfill(json(publicItem())),
  );
  await page.route(
    (url) => url.pathname.endsWith(`/items/${itemId}/comments`),
    (route) =>
      route.fulfill(
        json({
          comments: [
            {
              kind: 'comment',
              id: '65000000-0000-4000-8000-000000000002',
              author: { handle: 'author', display_name: 'Public Author' },
              body: '<script>@Collector</script> name@example.com @unknown-user',
              mentions: [{ handle: 'collector' }],
              created_at: timestamp,
              edited_at: null,
              replies: [],
              reply_count: 0,
              has_more_replies: false,
            },
          ],
          page: 1,
          page_size: 20,
          total: 1,
          comment_count: 1,
        }),
      ),
  );
}

async function mockAuthenticatedNotificationOwner(
  page: Page,
  settings: {
    item_comment_created: boolean;
    comment_reply_created: boolean;
    mention_created: boolean;
  },
): Promise<void> {
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p6-5-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '65000000-0000-4000-8000-000000000003',
        email: 'private-recipient@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '65000000-0000-4000-8000-000000000004',
        default_collection_name: 'Private shelf',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/notification-preferences**', async (route) => {
    if (route.request().method() === 'GET') {
      await route.fulfill(json(settings));
      return;
    }
    const type = route.request().url().split('/').at(-1) as keyof typeof settings;
    const payload = route.request().postDataJSON() as { enabled: boolean };
    settings[type] = payload.enabled;
    await route.fulfill(json(settings));
  });
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill(json({ unread_count: 1 })),
  );
  await page.route(
    (url) => url.pathname.endsWith('/api/v1/notifications'),
    (route) =>
      route.fulfill(
        json({
          notifications: [
            {
              kind: 'notification',
              id: '65000000-0000-4000-8000-000000000005',
              notification_type: 'mention_created',
              actor: { handle: 'public-author', display_name: 'Public Author' },
              source: { item_name: 'Public model', route: `/u/item-owner/items/${itemId}` },
              created_at: timestamp,
              read_at: null,
              is_read: false,
            },
          ],
          page: 1,
          page_size: 20,
          total: 1,
        }),
      ),
  );
}

function publicItem() {
  return {
    public_id: itemId,
    name: 'Public model',
    description: 'Mention-safe public discussion.',
    vehicle_type: null,
    prototype_brand: null,
    prototype_model: null,
    model_manufacturer: 'Example Works',
    model_number: 'P6-5',
    article_number: null,
    series: null,
    scale: '1:43',
    colour: null,
    colour_hex: null,
    production_date: null,
    condition: 'excellent',
    catalogue: null,
    owner: { handle: 'item-owner', display_name: 'Item Owner' },
    collection: null,
  };
}

function json(body: unknown, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}

function error(code: string): string {
  return JSON.stringify({ detail: { code } });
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
      .filter((violation) => violation.impact === 'serious' || violation.impact === 'critical')
      .map((violation) => violation.id),
  ).toEqual([]);
}
