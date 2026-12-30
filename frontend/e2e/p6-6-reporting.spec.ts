import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const itemId = '66000000-0000-4000-8000-000000000001';
const rootId = '66000000-0000-4000-8000-000000000002';
const replyId = '66000000-0000-4000-8000-000000000003';
const timestamp = '2026-09-29T10:00:00Z';

test('authenticated account without a PublicProfile reports visible content privately', async ({
  page,
}) => {
  const submitted: Array<{ commentId: string; reason: string; details: string | null }> = [];
  const reported = new Set<string>();
  await mockPublicDiscussion(page, { authenticated: true, reported, submitted });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/u/discussion-owner/items/${itemId}`);
  await expect(page.getByText('Create and activate a public profile')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Report', exact: true })).toHaveCount(2);
  await expect(page.getByRole('button', { name: 'Post comment' })).toHaveCount(0);

  await page.getByRole('button', { name: 'Report', exact: true }).first().click();
  const dialog = page.getByRole('dialog', { name: 'Report comment' });
  await expect(dialog).toBeVisible();
  await dialog.getByLabel('Why are you reporting this?').selectOption('other');
  await dialog.getByLabel('Additional details').fill('<script>private plain text</script>');
  await dialog.getByRole('button', { name: 'Submit report' }).click();

  await expect(dialog).toHaveCount(0);
  await expect(page.getByText('Report submitted.')).toBeVisible();
  await expect(page.getByText('Visible reported root')).toBeVisible();
  await expect(page.locator('.comment-body script')).toHaveCount(0);
  expect(submitted).toEqual([
    {
      commentId: rootId,
      reason: 'other',
      details: '<script>private plain text</script>',
    },
  ]);
  await expect(page.getByText('Reported', { exact: true })).toBeVisible();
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

test('report state is private, localized, and absent for anonymous viewers', async ({ page }) => {
  const reported = new Set([replyId]);
  await mockPublicDiscussion(page, { authenticated: true, reported, submitted: [] });
  await page.goto(`${russianOrigin}/u/discussion-owner/items/${itemId}`);
  await expect(page.getByText('Жалоба отправлена', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Пожаловаться', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Пожаловаться на комментарий' });
  await expect(dialog.getByRole('option', { name: 'Ненависть или дискриминация' })).toHaveCount(1);
  await dialog.getByRole('button', { name: 'Отмена' }).click();

  const anonymous = await page.context().newPage();
  await mockPublicDiscussion(anonymous, {
    authenticated: false,
    reported: new Set(),
    submitted: [],
  });
  await anonymous.goto(`${englishOrigin}/u/discussion-owner/items/${itemId}`);
  await expect(anonymous.getByRole('button', { name: 'Report', exact: true })).toHaveCount(0);
  await expect(anonymous.getByText('Sign in to comment')).toBeVisible();
});

async function mockPublicDiscussion(
  page: Page,
  options: {
    authenticated: boolean;
    reported: Set<string>;
    submitted: Array<{ commentId: string; reason: string; details: string | null }>;
  },
): Promise<void> {
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p6-6-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    options.authenticated
      ? route.fulfill(
          json({
            id: '66000000-0000-4000-8000-000000000004',
            email: 'private-reporter@example.test',
            preferred_locale: 'en',
            preferred_currency: 'EUR',
            status: 'active',
            default_collection_id: '66000000-0000-4000-8000-000000000005',
            default_collection_name: 'Private shelf',
            is_catalogue_reviewer: false,
          }),
        )
      : route.fulfill({
          status: 401,
          contentType: 'application/json',
          body: error('AUTH_REQUIRED'),
        }),
  );
  await page.route('**/api/v1/public-profile', (route) =>
    route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: error('PROFILE_NOT_FOUND'),
    }),
  );
  await page.route('**/api/v1/community/posting-restriction', (route) =>
    route.fulfill(json({ restricted: false, expires_at: null })),
  );
  await page.route('**/api/v1/saved/items/**/state', (route) =>
    route.fulfill(
      json({ can_save: true, viewer_saved: false, saved_id: null, reason: 'available' }),
    ),
  );
  await page.route('**/api/v1/discussion-reports/state**', (route) =>
    route.fulfill(json({ reported_comment_ids: [...options.reported] })),
  );
  await page.route('**/api/v1/comments/*/reports', async (route) => {
    const commentId = new URL(route.request().url()).pathname.split('/').at(-2)!;
    const body = route.request().postDataJSON() as { reason: string; details: string | null };
    options.submitted.push({ commentId, ...body });
    options.reported.add(commentId);
    await route.fulfill(json({ reported: true }, 201));
  });
  await page.route(
    (url) =>
      url.pathname.endsWith(`/public-profiles/discussion-owner/items/${itemId}`) &&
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
              ...comment(rootId, 'Visible reported root'),
              replies: [comment(replyId, 'Visible reply')],
              reply_count: 1,
              has_more_replies: false,
            },
            {
              kind: 'unavailable',
              id: '66000000-0000-4000-8000-000000000006',
              replies: [],
              reply_count: 0,
              has_more_replies: false,
            },
          ],
          page: 1,
          page_size: 20,
          total: 2,
          comment_count: 2,
        }),
      ),
  );
}

function comment(id: string, body: string) {
  return {
    kind: 'comment',
    id,
    author: { handle: 'public-author', display_name: 'Public Author' },
    body,
    mentions: [],
    created_at: timestamp,
    edited_at: null,
  };
}

function publicItem() {
  return {
    public_id: itemId,
    name: 'Reporting model',
    description: 'Public discussion reporting.',
    vehicle_type: null,
    prototype_brand: null,
    prototype_model: null,
    model_manufacturer: 'Example Works',
    model_number: 'P6-6',
    article_number: null,
    series: null,
    scale: '1:43',
    colour: null,
    colour_hex: null,
    production_date: null,
    condition: 'excellent',
    catalogue: null,
    owner: { handle: 'discussion-owner', display_name: 'Discussion Owner' },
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
