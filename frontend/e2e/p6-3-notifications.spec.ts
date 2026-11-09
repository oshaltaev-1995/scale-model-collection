import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const timestamp = '2026-09-26T10:00:00Z';

test('private notification inbox is readable, durable, responsive, and accessible', async ({
  page,
}) => {
  let unread = 1;
  let readAt: string | null = null;
  await mockAuthenticatedInbox(
    page,
    () => unread,
    () => readAt,
  );
  await page.route('**/api/v1/notifications/notification-1/read', async (route) => {
    unread = 0;
    readAt = '2026-09-26T10:10:00Z';
    await route.fulfill(
      json({ notification_id: 'notification-1', is_read: true, read_at: readAt }),
    );
  });
  await page.route('**/api/v1/notifications/read-all', async (route) => {
    unread = 0;
    await route.fulfill(json({ marked_read: 0, unread_count: 0 }));
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/notifications`);
  await expect(page.getByRole('heading', { name: 'Notifications' })).toBeVisible();
  await expect(page.getByText('commented on your item', { exact: true })).toBeVisible();
  await expect(page.getByText('Public Author')).toBeVisible();
  await expect(page.getByText('Public model')).toBeVisible();
  await expect(page.getByText('Notification unavailable')).toBeVisible();
  await expect(page.getByText('PRIVATE COMMENT BODY')).toHaveCount(0);
  await expect(page.locator('.notification-badge').first()).toHaveText('1');
  await expectNoOverflow(page);
  await expectNoSeriousAxeViolations(page);

  for (const viewport of [
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
  }

  const markReadRequest = page.waitForRequest((request) =>
    request.url().endsWith('/api/v1/notifications/notification-1/read'),
  );
  await page.getByRole('link', { name: 'Public model' }).click();
  await markReadRequest;
  await expect(page).toHaveURL(
    (url) => url.pathname === '/en/u/public-owner/items/63000000-0000-4000-8000-000000000003',
  );
  await expect(page.locator('.notification-badge')).toHaveCount(0);
});

test('Russian inbox uses neutral localized event wording', async ({ page }) => {
  await mockAuthenticatedInbox(
    page,
    () => 1,
    () => null,
  );
  await page.goto(`${russianOrigin}/notifications`);
  await expect(page.getByRole('heading', { name: 'Уведомления' })).toBeVisible();
  await expect(page.getByText('— новый комментарий к вашей модели', { exact: true })).toBeVisible();
  await expect(page.getByText('Уведомление недоступно')).toBeVisible();
});

async function mockAuthenticatedInbox(
  page: Page,
  unread: () => number,
  readAt: () => string | null,
): Promise<void> {
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p6-3-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '63000000-0000-4000-8000-000000000001',
        email: 'private-recipient@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '63000000-0000-4000-8000-000000000002',
        default_collection_name: 'Private shelf',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill(json({ unread_count: unread() })),
  );
  await page.route(
    (url) => url.pathname.endsWith('/api/v1/notifications'),
    (route) =>
      route.fulfill(
        json({
          notifications: [
            {
              kind: 'notification',
              id: 'notification-1',
              notification_type: 'item_comment_created',
              actor: { handle: 'public-author', display_name: 'Public Author' },
              source: {
                item_name: 'Public model',
                route: '/u/public-owner/items/63000000-0000-4000-8000-000000000003',
              },
              created_at: timestamp,
              read_at: readAt(),
              is_read: readAt() !== null,
            },
            {
              kind: 'unavailable',
              id: 'notification-2',
              created_at: '2026-09-26T09:00:00Z',
              read_at: timestamp,
              is_read: true,
            },
          ],
          page: 1,
          page_size: 20,
          total: 2,
        }),
      ),
  );
}

function json(body: unknown) {
  return { status: 200, contentType: 'application/json', body: JSON.stringify(body) };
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
