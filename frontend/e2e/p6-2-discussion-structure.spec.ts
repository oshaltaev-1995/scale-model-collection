import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin } from './environment';

const itemId = '62000000-0000-4000-8000-000000000071';
const rootId = '62000000-0000-4000-8000-000000000072';
const timestamp = '2026-09-25T10:00:00Z';

test('shallow thread supports reply, edit, and privacy-safe root tombstone', async ({ page }) => {
  await mockActiveAuthor(page);
  let rootBody = '<img onerror=alert(1)> Root text';
  let rootEditedAt: string | null = null;
  let rootDeleted = false;
  let replies = [comment('62000000-0000-4000-8000-000000000073', 'other', 'Foreign reply')];

  await page.route(
    (url) => url.pathname.endsWith(`/items/${itemId}/comments`),
    (route) =>
      route.fulfill(
        json({
          comments: [thread(rootBody, rootEditedAt, rootDeleted, replies)],
          page: 1,
          page_size: 20,
          total: 1,
          comment_count: replies.length + (rootDeleted ? 0 : 1),
        }),
      ),
  );
  await page.route(`**/api/v1/comments/${rootId}/replies`, async (route) => {
    if (route.request().method() === 'POST') {
      const payload = (await route.request().postDataJSON()) as { body: string };
      const created = comment(
        '62000000-0000-4000-8000-000000000074',
        'active-author',
        payload.body,
      );
      replies = [...replies, created];
      await route.fulfill(json(created, 201));
      return;
    }
    await route.fulfill(json({ replies, page: 1, page_size: 20, total: replies.length }));
  });
  await page.route(`**/api/v1/comments/${rootId}`, async (route) => {
    if (route.request().method() === 'PATCH') {
      const payload = (await route.request().postDataJSON()) as { body: string };
      rootBody = payload.body;
      rootEditedAt = '2026-09-25T11:00:00Z';
      await route.fulfill(
        json({
          ...comment(rootId, 'active-author', rootBody),
          edited_at: rootEditedAt,
        }),
      );
      return;
    }
    rootDeleted = true;
    await route.fulfill({ status: 204, body: '' });
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/u/discussion-owner/items/${itemId}`);
  await expect(page.getByText('<img onerror=alert(1)> Root text')).toBeVisible();
  await expect(page.locator('.comment-body img')).toHaveCount(0);
  await expect(page.getByText('Foreign reply')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Reply', exact: true })).toHaveCount(1);

  await page.getByRole('button', { name: 'Reply', exact: true }).click();
  await page.getByLabel('Add a reply').fill('<script>safe reply</script>');
  await page.getByRole('button', { name: 'Post reply' }).click();
  await expect(page.getByText('<script>safe reply</script>')).toBeVisible();
  await expect(page.locator('.reply-card script')).toHaveCount(0);

  await page.getByRole('button', { name: 'Edit' }).first().click();
  await page.getByLabel('Edit comment').fill('Edited root text');
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText('Edited root text')).toBeVisible();
  await expect(page.getByText('Edited', { exact: true })).toBeVisible();

  await page.getByRole('button', { name: 'Delete comment' }).click();
  await expect(page.getByText('Comment unavailable')).toBeVisible();
  await expect(page.getByText('Edited root text')).toHaveCount(0);
  await expect(page.getByText('Foreign reply')).toBeVisible();
  await expect(page.getByText('<script>safe reply</script>')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Reply', exact: true })).toHaveCount(0);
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

function thread(
  body: string,
  editedAt: string | null,
  deleted: boolean,
  replies: ReturnType<typeof comment>[],
) {
  const shared = {
    id: rootId,
    replies,
    reply_count: replies.length,
    has_more_replies: false,
  };
  return deleted
    ? { kind: 'unavailable', ...shared }
    : { ...comment(rootId, 'active-author', body), edited_at: editedAt, ...shared };
}

function comment(id: string, handle: string, body: string) {
  return {
    kind: 'comment',
    id,
    author: { handle, display_name: handle === 'active-author' ? 'Active Author' : 'Other User' },
    body,
    created_at: timestamp,
    edited_at: null,
  };
}

async function mockActiveAuthor(page: Page): Promise<void> {
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p6-2-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '62000000-0000-4000-8000-000000000075',
        email: 'private@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '62000000-0000-4000-8000-000000000076',
        default_collection_name: 'Private shelf',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/public-profile', (route) =>
    route.fulfill(
      json({
        handle: 'active-author',
        display_name: 'Active Author',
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
  await page.route('**/api/v1/discussion-reports/state**', (route) =>
    route.fulfill(json({ reported_comment_ids: [] })),
  );
  await page.route(
    (url) =>
      url.pathname.endsWith(`/public-profiles/discussion-owner/items/${itemId}`) &&
      !url.pathname.endsWith('/comments'),
    (route) =>
      route.fulfill(
        json({
          public_id: itemId,
          name: 'Structured discussion model',
          description: 'One-level public Item discussion.',
          vehicle_type: null,
          prototype_brand: null,
          prototype_model: null,
          model_manufacturer: 'Example Works',
          model_number: 'P6-2',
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
        }),
      ),
  );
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
