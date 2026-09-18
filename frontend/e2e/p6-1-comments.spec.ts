import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const itemId = '62000000-0000-4000-8000-000000000061';
const timestamp = '2026-09-24T10:00:00Z';
const owner = { handle: 'discussion-owner', display_name: 'Discussion Owner' };
const publicItem = {
  public_id: itemId,
  name: 'Public discussion model',
  description: 'A canonical public Item with a flat discussion.',
  vehicle_type: null,
  prototype_brand: null,
  prototype_model: null,
  model_manufacturer: 'Example Works',
  model_number: 'P6-1',
  article_number: null,
  series: null,
  scale: '1:43',
  colour: null,
  colour_hex: null,
  production_date: null,
  condition: 'excellent',
  catalogue: null,
  owner,
  collection: null,
};

test('anonymous RU discussion is readable, escaped, responsive, and accessible', async ({
  page,
}) => {
  await mockAnonymousSession(page);
  await mockPublicItem(page);
  await page.route(
    (url) => url.pathname.endsWith(`/items/${itemId}/comments`),
    (route) =>
      route.fulfill(
        json({
          comments: [
            {
              kind: 'comment',
              id: '62000000-0000-4000-8000-000000000062',
              author: { handle: 'public-commenter', display_name: 'Публичный коллекционер' },
              body: '<script>alert("x")</script> Длинный безопасный комментарий о модели',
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

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/u/${owner.handle}/items/${itemId}`);
  await expect(page.getByRole('heading', { name: 'Обсуждение' })).toBeVisible();
  await expect(page.getByText('<script>alert("x")</script>', { exact: false })).toBeVisible();
  await expect(page.locator('.comment-body script')).toHaveCount(0);
  await expect(
    page.getByRole('link', { name: 'Войдите, чтобы оставить комментарий' }),
  ).toBeVisible();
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

test('active PublicProfile author posts and deletes their own flat comment', async ({ page }) => {
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p6-1-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '62000000-0000-4000-8000-000000000063',
        email: 'private-account@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '62000000-0000-4000-8000-000000000064',
        default_collection_name: 'Private shelf',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/public-profile', (route) =>
    route.fulfill(
      json({
        handle: 'active-commenter',
        display_name: 'Active Commenter',
        bio: null,
        location: null,
        interests: [],
        links: [],
        joined_at: timestamp,
        status: 'active',
        updated_at: timestamp,
      }),
    ),
  );
  await page.route('**/api/v1/community/posting-restriction', (route) =>
    route.fulfill(json({ restricted: false, expires_at: null })),
  );
  await page.route('**/api/v1/saved/items/**/state', (route) =>
    route.fulfill(
      json({ can_save: true, viewer_saved: false, saved_id: null, reason: 'available' }),
    ),
  );
  await mockPublicItem(page);
  let comments: Array<Record<string, unknown>> = [];
  await page.route(
    (url) => url.pathname.endsWith(`/items/${itemId}/comments`),
    async (route) => {
      if (route.request().method() === 'POST') {
        const body = (await route.request().postDataJSON()) as { body: string };
        const comment = {
          kind: 'comment',
          id: '62000000-0000-4000-8000-000000000065',
          author: { handle: 'active-commenter', display_name: 'Active Commenter' },
          body: body.body,
          created_at: timestamp,
          edited_at: null,
        };
        comments = [comment];
        await route.fulfill(json(comment, 201));
        return;
      }
      await route.fulfill(
        json({
          comments: comments.map((comment) => ({
            ...comment,
            replies: [],
            reply_count: 0,
            has_more_replies: false,
          })),
          page: 1,
          page_size: 20,
          total: comments.length,
          comment_count: comments.length,
        }),
      );
    },
  );
  await page.route('**/api/v1/comments/*', (route) => {
    comments = [];
    return route.fulfill({ status: 204, body: '' });
  });

  await page.goto(`${englishOrigin}/u/${owner.handle}/items/${itemId}`);
  const textarea = page.getByLabel('Add a comment');
  await expect(textarea).toBeVisible();
  await textarea.fill('A plain public comment');
  await page.getByRole('button', { name: 'Post comment' }).click();
  await expect(page.getByText('A plain public comment')).toBeVisible();
  await expect(page.getByText('Comment posted.')).toBeVisible();
  await page.getByRole('button', { name: 'Delete comment' }).click();
  await expect(page.getByText('A plain public comment')).toHaveCount(0);
  await expect(page.getByText('Comment deleted.')).toBeVisible();
  await expect(page.getByRole('button', { name: /Report|Like/u })).toHaveCount(0);
});

async function mockAnonymousSession(page: Page): Promise<void> {
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 401, contentType: 'application/json', body: error('AUTH_REQUIRED') }),
  );
}

async function mockPublicItem(page: Page): Promise<void> {
  await page.route(
    (url) =>
      url.pathname.endsWith(`/public-profiles/${owner.handle}/items/${itemId}`) &&
      !url.pathname.endsWith('/comments'),
    (route) => route.fulfill(json(publicItem)),
  );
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
