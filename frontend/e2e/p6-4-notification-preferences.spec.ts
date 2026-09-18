import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

test('notification preferences are independent, durable, responsive, and accessible', async ({
  page,
}) => {
  const settings = {
    item_comment_created: true,
    comment_reply_created: true,
    mention_created: true,
    email_delivery_enabled: false,
  };
  await mockAuthenticatedPreferences(page, settings);

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/notifications/preferences`);
  await expect(page.getByRole('heading', { name: 'Notification settings' })).toBeVisible();
  const comments = page.getByRole('switch', { name: /Comments on my items/u });
  const replies = page.getByRole('switch', { name: /Replies to my comments/u });
  const mentions = page.getByRole('switch', { name: /Mentions/u });
  const email = page.getByRole('switch', { name: /Send email copies/u });
  await expect(comments).toBeChecked();
  await expect(replies).toBeChecked();
  await expect(mentions).toBeChecked();
  await expect(email).not.toBeChecked();

  await email.check();
  await expect(email).toBeChecked();

  await comments.uncheck();
  await expect(comments).not.toBeChecked();
  await expect(replies).toBeChecked();
  await page.reload();
  await expect(comments).not.toBeChecked();
  await expect(replies).toBeChecked();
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

test('inbox links to localized settings without requiring a PublicProfile', async ({ page }) => {
  const settings = {
    item_comment_created: true,
    comment_reply_created: false,
    mention_created: true,
    email_delivery_enabled: false,
  };
  await mockAuthenticatedPreferences(page, settings);
  await page.goto(`${russianOrigin}/notifications`);
  const link = page.getByRole('link', { name: 'Настройки уведомлений' });
  await expect(link).toBeVisible();
  await link.click();
  await expect(page.getByRole('heading', { name: 'Настройки уведомлений' })).toBeVisible();
  await expect(page.getByText('Комментарии к моим моделям')).toBeVisible();
  await expect(page.getByText('Ответы на мои комментарии')).toBeVisible();
  await expect(page.getByText('Упоминания')).toBeVisible();
  await expect(page.getByText('Уведомления по электронной почте')).toBeVisible();
  await expect(page.getByRole('switch', { name: /Комментарии к моим моделям/u })).toBeChecked();
  await expect(page.getByRole('switch', { name: /Ответы на мои комментарии/u })).not.toBeChecked();
  await expect(
    page.getByRole('switch', { name: /Отправлять копии по электронной почте/u }),
  ).not.toBeChecked();
});

async function mockAuthenticatedPreferences(
  page: Page,
  settings: {
    item_comment_created: boolean;
    comment_reply_created: boolean;
    mention_created: boolean;
    email_delivery_enabled: boolean;
  },
): Promise<void> {
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p6-4-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '64000000-0000-4000-8000-000000000001',
        email: 'preferences-no-profile@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '64000000-0000-4000-8000-000000000002',
        default_collection_name: 'Private shelf',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill(json({ unread_count: 0 })),
  );
  await page.route(
    (url) => url.pathname.endsWith('/api/v1/notifications'),
    (route) => route.fulfill(json({ notifications: [], page: 1, page_size: 20, total: 0 })),
  );
  await page.route('**/api/v1/notification-preferences**', async (route) => {
    if (route.request().method() === 'GET') {
      await route.fulfill(json(settings));
      return;
    }
    const requested = route.request().url().split('/').at(-1);
    const type = (
      requested === 'email_delivery' ? 'email_delivery_enabled' : requested
    ) as keyof typeof settings;
    const body = route.request().postDataJSON() as { enabled: boolean };
    settings[type] = body.enabled;
    await route.fulfill(json(settings));
  });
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
