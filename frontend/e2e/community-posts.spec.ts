import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import type { CommunityComment, CommunityPost } from '../src/app/core/community.service';
import type { UnifiedSavedEntry } from '../src/app/core/saved-content.service';
import { englishOrigin, russianOrigin } from './environment';

const postId = '97000000-0000-4000-8000-000000000001';
const createdPostId = '97000000-0000-4000-8000-000000000008';
const savedPostId = '97000000-0000-4000-8000-000000000005';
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
  await expect(page.getByRole('heading', { level: 1, name: 'Feed', exact: true })).toBeVisible();
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Neutral catalogue model' })).toBeVisible();
  await expect(page.getByRole('tab', { name: 'For You' })).toHaveAttribute('aria-selected', 'true');

  await page.getByRole('tab', { name: 'Following' }).click();
  await expect(page.getByText('Follow collectors to see their public')).toBeVisible();
  await page.getByRole('button', { name: 'Explore For You' }).click();
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  await expect(page.getByRole('tab', { name: 'For You' })).toHaveAttribute('aria-selected', 'true');

  await page.getByRole('link', { name: 'Open post' }).click();
  await expect(page).toHaveURL((url) => url.pathname === `/en/community/posts/${postId}`);
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  await page.goBack();
  await page.getByRole('button', { name: 'Create post', exact: true }).click();
  await page.getByLabel('Post text').fill('A newly shared plain-text note.');
  await page.getByLabel('Audience').selectOption('followers');
  await page.getByRole('button', { name: 'Publish' }).click();
  await expect(page).toHaveURL((url) => url.pathname === `/en/community/posts/${createdPostId}`);
  expect(fixture.createdBodies()).toEqual(['A newly shared plain-text note.']);
  expect(fixture.createdAudiences()).toEqual(['followers']);

  await expect(page.getByText('A newly shared plain-text note.')).toBeVisible();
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
    await expect(page.getByRole('heading', { level: 1, name: 'Лента', exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'Создать публикацию', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Опубликовать' })).toBeVisible();
    await expect(page.locator('summary[aria-label="Действия с публикацией"]')).toBeVisible();
    await expectNoOverflow(page, width);
  }
  await expectNoSeriousAxeViolations(page);

  fixture.disable();
  await page.goto(`${englishOrigin}/community`);
  await expect(page).toHaveURL(`${englishOrigin}/`);
  await expect(page.locator('a[href$="/community"]')).toHaveCount(0);
  await expect(page.locator('app-community-post-card')).toHaveCount(0);
});

test('Feed reactions and bookmarks remain independent across the feed, post and bookmarks', async ({
  page,
}) => {
  const fixture = await mockCommunity(page, { isOwner: false });
  await page.goto(`${englishOrigin}/community`);
  const card = page
    .locator('app-community-post-card')
    .filter({ hasText: 'An editorial collector observation.' });
  const button = (name: string) => card.getByRole('button', { name, exact: true });
  const checkState = async (liked: boolean, saved: boolean) => {
    await expect(button(liked ? 'Appreciate 1' : 'Appreciate 0')).toHaveAttribute(
      'aria-pressed',
      String(liked),
    );
    await expect(button(saved ? 'Remove from bookmarks' : 'Add to bookmarks')).toHaveAttribute(
      'aria-pressed',
      String(saved),
    );
  };
  await checkState(false, false);
  await button('Appreciate 0').click();
  await checkState(true, false);
  await button('Add to bookmarks').click();
  await checkState(true, true);
  await page.reload();
  await checkState(true, true);
  await button('Appreciate 1').click();
  await checkState(false, true);
  await button('Appreciate 0').click();
  await checkState(true, true);
  await button('Remove from bookmarks').click();
  await checkState(true, false);
  await button('Add to bookmarks').click();
  await checkState(true, true);
  expect(fixture.reactionMutations()).toBe(3);
  expect(fixture.saveMutations()).toBe(3);

  await page.goto(`${englishOrigin}/saved?kind=posts`);
  const posts = page.getByRole('link', { name: 'Posts', exact: true });
  await expect(posts).toHaveAttribute('aria-current', 'page');
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  await page.getByRole('link', { name: 'Open discussion' }).click();
  await expect(page).toHaveURL((url) => url.pathname === `/en/community/posts/${postId}`);
  await checkState(true, true);
  await page.getByRole('link', { name: /Back to Bookmarks/u }).click();
  await expect(posts).toHaveAttribute('aria-current', 'page');
  await page.getByRole('button', { name: 'Remove from bookmarks', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'No bookmarks here yet' })).toBeVisible();
  await page.goto(`${englishOrigin}/community`);
  await checkState(true, false);
});

test('Feed reaction and bookmark controls are responsive and accessible', async ({ page }) => {
  await mockCommunity(page, { isOwner: false });
  for (const width of [390, 768, 1440]) {
    await page.setViewportSize({ width, height: width < 768 ? 844 : 1000 });
    await page.goto(`${englishOrigin}/community`);
    const card = page.locator('app-community-post-card');
    await expect(card.getByRole('button', { name: 'Appreciate 0', exact: true })).toBeVisible();
    await expect(card.getByRole('button', { name: 'Add to bookmarks', exact: true })).toBeVisible();
    await expectNoOverflow(page, width);
    await expectNoSeriousAxeViolations(page);
  }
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

  await page.getByRole('button', { name: 'Add to bookmarks', exact: true }).click();
  await expect(
    page.getByRole('button', { name: 'Remove from bookmarks', exact: true }),
  ).toHaveAttribute('aria-pressed', 'true');

  await page.getByLabel('Comment').fill('A thoughtful public reply.');
  await page.getByRole('button', { name: 'Add comment' }).click();
  await expect(page.getByText('A thoughtful public reply.')).toBeVisible();

  const actions = page.locator('.recommendation-menu');
  await expect(actions.getByRole('button', { name: 'Report', exact: true })).toBeHidden();
  await actions.locator('summary').click();
  await actions.getByRole('button', { name: 'Report', exact: true }).click();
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

  const actions = page.locator('summary[aria-label="Post actions"]');
  await actions.click();
  await expect(page.getByRole('button', { name: 'Not interested' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Hide post' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Don’t recommend this collector' })).toBeVisible();
  const report = page.getByRole('link', { name: 'Report', exact: true });
  await expect(report).toBeVisible();
  await expect(report).toHaveAttribute('href', `/en/community/posts/${postId}?report=1`);
  await page.getByRole('button', { name: 'Not interested' }).click();
  await expect(page.getByText('Your recommendations have been adjusted.')).toBeVisible();
  await expect(page.getByText('An editorial collector observation.')).toHaveCount(0);
  expect(fixture.feedbackKinds()).toEqual(['not_interested']);

  await page.getByRole('button', { name: 'Undo' }).click();
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  expect(fixture.feedbackClears()).toBe(1);

  await actions.click();
  await page.getByRole('button', { name: 'Hide post' }).click();
  await expect(page.getByText('Post hidden from For You.')).toBeVisible();
  await expect(page.getByText('An editorial collector observation.')).toHaveCount(0);
  await page.getByRole('button', { name: 'Undo' }).click();
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();

  await actions.click();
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
  const comments: CommunityComment[] = [];
  let created: CommunityPost | undefined;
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
      const payload = route.request().postDataJSON() as Pick<CommunityPost, 'body' | 'audience'>;
      createdBodies.push(payload.body);
      createdAudiences.push(payload.audience);
      created = {
        ...post,
        id: createdPostId,
        body: payload.body,
        audience: payload.audience,
        is_owner: true,
        linked_objects: [],
      };
      return route.fulfill(json(created, 201));
    }
    if (created && path === `/api/v1/community/posts/${created.id}`) {
      return route.fulfill(json(created));
    }
    if (created && path === `/api/v1/community/posts/${created.id}/comments`) {
      return route.fulfill(json({ items: [], next_cursor: null }));
    }
    const method = route.request().method();
    if (
      path === `/api/v1/community/posts/${postId}/reaction` &&
      (method === 'PUT' || method === 'DELETE')
    ) {
      reactionMutations += 1;
      const state = { viewer_reacted: method === 'PUT', reaction_count: method === 'PUT' ? 1 : 0 };
      post = { ...post, ...state };
      return route.fulfill(json(state));
    }
    if (
      path === `/api/v1/community/posts/${postId}/save` &&
      (method === 'PUT' || method === 'DELETE')
    ) {
      saveMutations += 1;
      post = { ...post, viewer_saved: method === 'PUT' };
      return route.fulfill(
        json({ viewer_saved: post.viewer_saved, saved_id: post.viewer_saved ? savedPostId : null }),
      );
    }
    if (path === '/api/v1/saved/unified' && method === 'GET') {
      const kind = url.searchParams.get('kind') ?? 'all';
      const items: UnifiedSavedEntry[] =
        post.viewer_saved && (kind === 'all' || kind === 'posts')
          ? [
              {
                source: 'post',
                saved_id: savedPostId,
                saved_at: post.created_at,
                target_kind: 'community_post',
                available: true,
                can_remove: true,
                owner: null,
                collection: null,
                item: null,
                post,
              },
            ]
          : [];
      return route.fulfill(json({ items, next_cursor: null, total: items.length, kind }));
    }
    if (path === `/api/v1/saved/unified/post/${savedPostId}` && method === 'DELETE') {
      post = { ...post, viewer_saved: false };
      return route.fulfill({ status: 204 });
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
