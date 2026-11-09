import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import type { CommunityPost } from '../src/app/core/community.service';
import { englishOrigin, russianOrigin } from './environment';

const postId = '97000000-0000-4000-8000-000000000001';
const json = (body: unknown, status = 200) => ({
  status,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

test('Community composer publishes a plain-text Post and opens its safe structured detail', async ({
  page,
}) => {
  const fixture = await mockCommunity(page, { isOwner: false });
  await page.goto(`${englishOrigin}/community`);
  await expect(page.getByRole('heading', { level: 1, name: 'Community' })).toBeVisible();
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Neutral catalogue model' })).toBeVisible();
  await expect(page.getByRole('tab', { name: 'For You' })).toHaveAttribute('aria-selected', 'true');

  await page.getByRole('tab', { name: 'Following' }).click();
  await expect(page.getByText('Follow collectors to see their public')).toBeVisible();
  await page.getByRole('button', { name: 'Explore Latest' }).click();
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();

  await page.getByText('Share with the community', { exact: true }).click();
  await page.getByLabel('Post text').fill('A newly shared plain-text note.');
  await page.getByLabel('Audience').selectOption('followers');
  await page.getByRole('button', { name: 'Publish' }).click();
  await expect(page.getByText('Your post was shared.')).toBeVisible();
  expect(fixture.createdBodies()).toEqual(['A newly shared plain-text note.']);
  expect(fixture.createdAudiences()).toEqual(['followers']);

  await page.getByRole('link', { name: 'Open post' }).first().click();
  await expect(page).toHaveURL((url) => url.pathname === `/en/community/posts/${postId}`);
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  await expect(page.getByText('owner_user_id')).toHaveCount(0);
  await expectNoSeriousAxeViolations(page);
});

test('Community is localized, responsive, accessible, and fails closed while OFF', async ({
  page,
}) => {
  const fixture = await mockCommunity(page, { isOwner: false });
  for (const width of [320, 390, 768, 1440, 1920]) {
    await page.setViewportSize({ width, height: width < 768 ? 844 : 1000 });
    await page.goto(`${russianOrigin}/community`);
    await expect(page.getByRole('heading', { level: 1, name: 'Сообщество' })).toBeVisible();
    await page.getByText('Поделиться с сообществом', { exact: true }).click();
    await expect(page.getByRole('button', { name: 'Опубликовать' })).toBeVisible();
    await expect(page.getByLabel('Параметры рекомендаций')).toBeVisible();
    await expectNoOverflow(page, width);
  }
  await expectNoSeriousAxeViolations(page);

  fixture.disable();
  await page.goto(`${englishOrigin}/community`);
  await expect(page).toHaveURL(/\/home$/u);
  await expect(page.getByRole('link', { name: 'Community', exact: true })).toHaveCount(0);
});

test('Community detail supports calm reactions, saves, discussion, reporting, mobile, and Axe', async ({
  page,
}) => {
  const fixture = await mockCommunity(page, { isOwner: false });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/community/posts/${postId}`);

  const appreciate = page.getByRole('button', { name: /Appreciate/u });
  await appreciate.click();
  await expect(appreciate).toHaveAttribute('aria-pressed', 'true');
  await expect(appreciate).toContainText('1');

  const save = page.getByRole('button', { name: 'Save' });
  await save.click();
  await expect(save).toHaveAttribute('aria-pressed', 'true');

  await page.getByLabel('Comment').fill('A thoughtful public reply.');
  await page.getByRole('button', { name: 'Add comment' }).click();
  await expect(page.getByText('A thoughtful public reply.')).toBeVisible();

  await page.getByRole('button', { name: 'Report' }).first().click();
  await expect(page.getByRole('dialog', { name: 'Report content' })).toBeVisible();
  await page.getByRole('button', { name: 'Submit report' }).click();
  await expect(page.getByText('Report received. Thank you.')).toBeVisible();

  expect(fixture.reactionMutations()).toBe(1);
  expect(fixture.saveMutations()).toBe(1);
  expect(fixture.createdComments()).toEqual(['A thoughtful public reply.']);
  expect(fixture.reports()).toBe(1);
  await expectNoOverflow(page, 390);
  await expectNoSeriousAxeViolations(page);
});

test('For You records rendered impressions and keeps reversible feedback separate from safety', async ({
  page,
}) => {
  const fixture = await mockCommunity(page, { isOwner: false });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/community`);
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  await page.locator('app-community-post-card').scrollIntoViewIfNeeded();
  await expect.poll(() => fixture.impressionBatches().length).toBe(1);
  expect(fixture.impressionBatches()[0]).toEqual(['signed-delivery-a']);

  await page.getByLabel('Recommendation options').click();
  await expect(page.getByRole('button', { name: 'Not interested' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Hide post' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Don’t recommend this collector' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Report' })).toBeVisible();
  await page.getByRole('button', { name: 'Not interested' }).click();
  await expect(page.getByText('Your recommendations have been adjusted.')).toBeVisible();
  await expect(page.getByText('An editorial collector observation.')).toHaveCount(0);
  expect(fixture.feedbackKinds()).toEqual(['not_interested']);

  await page.getByRole('button', { name: 'Undo' }).click();
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  expect(fixture.feedbackClears()).toBe(1);

  await page.getByLabel('Recommendation options').click();
  await page.getByRole('button', { name: 'Hide post' }).click();
  await expect(page.getByText('Post hidden from For You.')).toBeVisible();
  await expect(page.getByText('An editorial collector observation.')).toHaveCount(0);
  await page.getByRole('button', { name: 'Undo' }).click();
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();

  await page.getByLabel('Recommendation options').click();
  await page.getByRole('button', { name: 'Don’t recommend this collector' }).click();
  await expect(page.getByText('This collector will no longer be recommended')).toBeVisible();
  await expect(page.getByText('An editorial collector observation.')).toHaveCount(0);
  await page.getByRole('button', { name: 'Undo' }).click();
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();

  expect(fixture.feedbackKinds()).toEqual(['not_interested', 'hide', 'suppress']);
  expect(fixture.feedbackClears()).toBe(3);
  await expectNoOverflow(page, 390);
  await expectNoSeriousAxeViolations(page);
});

async function mockCommunity(
  page: Page,
  options: { isOwner?: boolean } = {},
): Promise<{
  createdBodies: () => string[];
  createdAudiences: () => string[];
  createdComments: () => string[];
  reactionMutations: () => number;
  saveMutations: () => number;
  reports: () => number;
  impressionBatches: () => string[][];
  feedbackKinds: () => string[];
  feedbackClears: () => number;
  disable: () => void;
}> {
  let enabled = true;
  let reactionMutations = 0;
  let saveMutations = 0;
  let reports = 0;
  let feedbackClears = 0;
  const impressionBatches: string[][] = [];
  const feedbackKinds: string[] = [];
  const createdBodies: string[] = [];
  const createdAudiences: string[] = [];
  const createdComments: string[] = [];
  const comments: Array<{
    id: string;
    post_id: string;
    parent_comment_id: string | null;
    author: CommunityPost['author'];
    state: 'available';
    body: string;
    created_at: string;
    updated_at: string;
    edited_at: null;
    is_owner: boolean;
  }> = [];
  let post: CommunityPost = {
    id: postId,
    author: { state: 'active', handle: 'editorial-collector', display_name: 'Editorial Collector' },
    body: 'An editorial collector observation.',
    audience: 'public',
    created_at: '2026-10-09T12:00:00Z',
    updated_at: '2026-10-09T12:00:00Z',
    edited_at: null,
    linked_objects: [
      {
        kind: 'catalogue_item',
        role: 'subject',
        state: 'available',
        title: 'Neutral catalogue model',
        subtitle: 'Reference maker',
        route: '/catalogue/items/catalogue-a',
        image: null,
      },
      {
        kind: 'collection_item',
        role: 'reference',
        state: 'unavailable',
        title: null,
        subtitle: null,
        route: null,
        image: null,
      },
    ],
    media: [],
    is_owner: options.isOwner ?? true,
    reaction_count: 0,
    comment_count: 0,
    viewer_reacted: false,
    viewer_saved: false,
  };
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'community-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace(/^\/(?:en|ru)/u, '');
    if (path === '/api/v1/auth/csrf') return route.fulfill(json({ code: 'ready' }));
    if (path === '/api/v1/runtime-capabilities') {
      return route.fulfill(
        json({ messaging_exchange_enabled: false, community_network_enabled: enabled }),
      );
    }
    if (path === '/api/v1/auth/me') {
      return route.fulfill(
        json({
          id: '97000000-0000-4000-8000-000000000002',
          email: 'community@example.test',
          preferred_locale: 'en',
          preferred_currency: 'EUR',
          status: 'active',
          default_collection_id: '97000000-0000-4000-8000-000000000003',
          default_collection_name: 'My Collection',
          is_catalogue_reviewer: false,
        }),
      );
    }
    if (path === '/api/v1/notifications/unread-count') {
      return route.fulfill(json({ unread_count: 0 }));
    }
    if (path === '/api/v1/moderation/capabilities') {
      return route.fulfill(json({ can_moderate_community: false }));
    }
    if (path === '/api/v1/public-profile') {
      return route.fulfill(
        json({
          handle: 'editorial-collector',
          display_name: 'Editorial Collector',
          bio: null,
          location: null,
          interests: [],
          links: [],
          status: 'active',
        }),
      );
    }
    if (path === '/api/v1/collections') return route.fulfill(json([]));
    if (path === '/api/v1/community/feed/latest') {
      return route.fulfill(
        json({ source: 'latest', items: [post], next_cursor: null, impression_tokens: {} }),
      );
    }
    if (path === '/api/v1/community/feed/for-you') {
      return route.fulfill(
        json({
          source: 'for_you',
          items: [post],
          next_cursor: null,
          impression_tokens: { [post.id]: 'signed-delivery-a' },
        }),
      );
    }
    if (path === '/api/v1/community/feed/following') {
      return route.fulfill(
        json({ source: 'following', items: [], next_cursor: null, impression_tokens: {} }),
      );
    }
    if (path === '/api/v1/community/saved') {
      return route.fulfill(json({ items: [], next_cursor: null }));
    }
    if (path === '/api/v1/community/feed/impressions') {
      const payload = route.request().postDataJSON() as { tokens: string[] };
      impressionBatches.push(payload.tokens);
      return route.fulfill(json({ accepted: payload.tokens.length }));
    }
    if (path === `/api/v1/community/feed/preferences/posts/${postId}`) {
      if (route.request().method() === 'DELETE') {
        feedbackClears += 1;
        return route.fulfill({ status: 204 });
      }
      const payload = route.request().postDataJSON() as { kind: string };
      feedbackKinds.push(payload.kind);
      return route.fulfill(json({ id: 'preference-a', kind: payload.kind }));
    }
    if (path === '/api/v1/community/feed/preferences/authors/editorial-collector') {
      if (route.request().method() === 'DELETE') {
        feedbackClears += 1;
        return route.fulfill({ status: 204 });
      }
      feedbackKinds.push('suppress');
      return route.fulfill(json({ id: 'author-preference-a', kind: 'suppress' }));
    }
    if (path === '/api/v1/community/posts' && route.request().method() === 'POST') {
      const payload = route.request().postDataJSON() as { body: string; audience: string };
      createdBodies.push(payload.body);
      createdAudiences.push(payload.audience);
      return route.fulfill(json({ ...post, body: payload.body, audience: payload.audience }, 201));
    }
    if (
      path === `/api/v1/community/posts/${postId}/reaction` &&
      route.request().method() === 'PUT'
    ) {
      reactionMutations += 1;
      post = { ...post, reaction_count: 1, viewer_reacted: true };
      return route.fulfill(json({ reaction_count: 1, viewer_reacted: true }));
    }
    if (path === `/api/v1/community/posts/${postId}/save` && route.request().method() === 'PUT') {
      saveMutations += 1;
      post = { ...post, viewer_saved: true };
      return route.fulfill(
        json({ viewer_saved: true, saved_id: '97000000-0000-4000-8000-000000000005' }),
      );
    }
    if (path === `/api/v1/community/posts/${postId}/comments`) {
      if (route.request().method() === 'GET') {
        return route.fulfill(json({ items: comments, next_cursor: null }));
      }
      const payload = route.request().postDataJSON() as {
        body: string;
        parent_comment_id: string | null;
      };
      createdComments.push(payload.body);
      const comment = {
        id: '97000000-0000-4000-8000-000000000006',
        post_id: postId,
        parent_comment_id: payload.parent_comment_id,
        author: post.author,
        state: 'available' as const,
        body: payload.body,
        created_at: '2026-10-10T08:00:00Z',
        updated_at: '2026-10-10T08:00:00Z',
        edited_at: null,
        is_owner: true,
      };
      comments.unshift(comment);
      return route.fulfill(json(comment, 201));
    }
    if (path === `/api/v1/community/posts/${postId}/reports`) {
      reports += 1;
      return route.fulfill(
        json({ report_id: '97000000-0000-4000-8000-000000000007', created: true }, 201),
      );
    }
    if (path === `/api/v1/community/posts/${postId}`) return route.fulfill(json(post));
    return route.fulfill(json({ detail: { code: 'UNMOCKED' } }, 501));
  });
  return {
    createdBodies: () => createdBodies,
    createdAudiences: () => createdAudiences,
    createdComments: () => createdComments,
    reactionMutations: () => reactionMutations,
    saveMutations: () => saveMutations,
    reports: () => reports,
    impressionBatches: () => impressionBatches,
    feedbackKinds: () => feedbackKinds,
    feedbackClears: () => feedbackClears,
    disable: () => {
      enabled = false;
    },
  };
}

async function expectNoOverflow(page: Page, expectedWidth: number): Promise<void> {
  const overflow = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
    offenders: [...document.querySelectorAll<HTMLElement>('body *')]
      .filter((element) => {
        const rect = element.getBoundingClientRect();
        return rect.right > document.documentElement.clientWidth + 1 || rect.left < -1;
      })
      .slice(0, 8)
      .map((element) => {
        const rect = element.getBoundingClientRect();
        return `${element.tagName.toLowerCase()}.${element.className}[${rect.left},${rect.right};${rect.width}]`;
      }),
  }));
  expect(overflow, `viewport ${expectedWidth}px`).toEqual({
    clientWidth: expectedWidth,
    scrollWidth: expectedWidth,
    offenders: [],
  });
}

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  const results = await new AxeBuilder({ page }).analyze();
  expect(
    results.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
}
