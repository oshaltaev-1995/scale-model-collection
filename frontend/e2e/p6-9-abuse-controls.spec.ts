import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const reportId = '69000000-0000-4000-8000-000000000001';
const restrictionId = '69000000-0000-4000-8000-000000000002';
const itemId = '69000000-0000-4000-8000-000000000003';
const commentId = '69000000-0000-4000-8000-000000000004';

test('moderator imposes and revokes a bounded report-scoped posting restriction', async ({
  page,
}) => {
  let restriction: Record<string, unknown> | null = null;
  let imposed: unknown = null;
  await mockModerator(page, () => restriction);
  await page.route(
    `**/api/v1/moderation/reports/${reportId}/posting-restrictions`,
    async (route) => {
      imposed = route.request().postDataJSON();
      restriction = {
        id: restrictionId,
        starts_at: '2026-10-02T10:00:00Z',
        expires_at: '2026-10-09T10:00:00Z',
      };
      await route.fulfill(json(report(restriction)));
    },
  );
  await page.route(
    `**/api/v1/moderation/posting-restrictions/${restrictionId}/revoke`,
    async (route) => {
      restriction = null;
      await route.fulfill(
        json({
          id: restrictionId,
          starts_at: '2026-10-02T10:00:00Z',
          expires_at: '2026-10-09T10:00:00Z',
          active: false,
          revoked_at: '2026-10-02T11:00:00Z',
        }),
      );
    },
  );

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/moderation`);
  await page.getByRole('button', { name: 'Review report' }).click();
  await page.getByLabel('Duration').selectOption('7d');
  await page.getByLabel('Private reason').fill('Repeated disruptive posting');
  await page.getByRole('button', { name: 'Restrict community posting' }).click();
  expect(imposed).toEqual({ duration: '7d', reason: 'Repeated disruptive posting' });
  await expect(page.getByText('Posting is restricted until', { exact: false })).toBeVisible();
  await page.getByRole('button', { name: 'Revoke restriction' }).click();
  await expect(page.getByText('Community posting restriction revoked.')).toBeVisible();
  await expectNoOverflow(page);
  await expectNoSeriousAxeViolations(page);
});

test('restricted RU participant keeps reading and deleting while post, reply and edit stay absent', async ({
  page,
}) => {
  await mockRestrictedDiscussion(page);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/u/public-owner/items/${itemId}`);
  await expect(
    page.getByText('Публикация в сообществе для этого аккаунта временно ограничена.'),
  ).toBeVisible();
  await expect(page.getByText('Существующий публичный комментарий')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Удалить комментарий' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Ответить' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Изменить' })).toHaveCount(0);
  await expect(page.getByLabel('Добавить комментарий')).toHaveCount(0);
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

async function mockModerator(
  page: Page,
  currentRestriction: () => Record<string, unknown> | null,
): Promise<void> {
  await mockAuthenticatedShell(page, 'moderator@example.test');
  await page.route('**/api/v1/moderation/capabilities', (route) =>
    route.fulfill(json({ can_moderate_community: true })),
  );
  await page.route(
    (url) => url.pathname.endsWith('/api/v1/moderation/reports'),
    (route) =>
      route.fulfill(
        json({ reports: [report(currentRestriction())], page: 1, page_size: 25, total: 1 }),
      ),
  );
  await page.route(`**/api/v1/moderation/reports/${reportId}`, (route) =>
    route.fulfill(json(report(currentRestriction()))),
  );
}

async function mockRestrictedDiscussion(page: Page): Promise<void> {
  await mockAuthenticatedShell(page, 'restricted@example.test');
  await page.route('**/api/v1/moderation/capabilities', (route) =>
    route.fulfill(json({ can_moderate_community: false })),
  );
  await page.route('**/api/v1/public-profile', (route) =>
    route.fulfill(
      json({
        handle: 'restricted-author',
        display_name: 'Restricted Author',
        bio: null,
        location: null,
        interests: [],
        links: [],
        joined_at: '2026-10-02T10:00:00Z',
        status: 'active',
        updated_at: '2026-10-02T10:00:00Z',
      }),
    ),
  );
  await page.route('**/api/v1/community/posting-restriction', (route) =>
    route.fulfill(json({ restricted: true, expires_at: '2026-10-03T10:00:00Z' })),
  );
  await page.route('**/api/v1/saved/items/**/state', (route) =>
    route.fulfill(
      json({ can_save: true, viewer_saved: false, saved_id: null, reason: 'available' }),
    ),
  );
  await page.route(
    (url) =>
      url.pathname.endsWith(`/public-profiles/public-owner/items/${itemId}`) &&
      !url.pathname.endsWith('/comments'),
    (route) =>
      route.fulfill(
        json({
          public_id: itemId,
          name: 'Публичная модель',
          description: null,
          vehicle_type: null,
          prototype_brand: null,
          prototype_model: null,
          model_manufacturer: null,
          model_number: null,
          article_number: null,
          series: null,
          scale: '1:43',
          colour: null,
          colour_hex: null,
          production_date: null,
          condition: null,
          catalogue: null,
          owner: { handle: 'public-owner', display_name: 'Public Owner' },
          collection: null,
        }),
      ),
  );
  await page.route(
    (url) => url.pathname.endsWith(`/items/${itemId}/comments`),
    (route) =>
      route.fulfill(
        json({
          comments: [
            {
              kind: 'comment',
              id: commentId,
              author: { handle: 'restricted-author', display_name: 'Restricted Author' },
              body: 'Существующий публичный комментарий',
              created_at: '2026-10-02T10:00:00Z',
              edited_at: null,
              mentions: [],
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
  await page.route('**/api/v1/discussion-reports/state**', (route) =>
    route.fulfill(json({ reported_comment_ids: [] })),
  );
}

async function mockAuthenticatedShell(page: Page, email: string): Promise<void> {
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p6-9-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '69000000-0000-4000-8000-000000000005',
        email,
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '69000000-0000-4000-8000-000000000006',
        default_collection_name: 'Private shelf',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill(json({ unread_count: 0 })),
  );
}

function report(authorRestriction: Record<string, unknown> | null) {
  return {
    id: reportId,
    reason: 'harassment_or_abuse',
    details: 'Private report context',
    reported_body_snapshot: 'Reported public content',
    reported_at: '2026-10-02T10:00:00Z',
    reporter_present: true,
    current_target: {
      state: 'available',
      kind: 'root',
      body: 'Current public content',
      edited_at: null,
      author: { handle: 'reported-author', display_name: 'Reported Author' },
      item_name: 'Public model',
      item_route: `/u/public-owner/items/${itemId}`,
    },
    resolution: null,
    can_remove_content: true,
    author_restriction: authorRestriction,
    can_restrict_author: authorRestriction === null,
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
      .filter((violation) => violation.impact === 'serious' || violation.impact === 'critical')
      .map((violation) => violation.id),
  ).toEqual([]);
}
