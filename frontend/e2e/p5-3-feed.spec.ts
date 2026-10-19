import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import type { FeedItem } from '../src/app/core/feed.service';
import type { PublicCatalogueIdentity } from '../src/app/core/public-collection.service';
import { englishOrigin, russianOrigin } from './environment';

test('followed public Activities form a safe chronological Feed for an account without a profile', async ({
  page,
}) => {
  const fixture = await mockFeedFixture(page);
  await page.goto(`${englishOrigin}/feed`);
  await expect(page.getByRole('heading', { name: 'Your feed' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Published model' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Published collection' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Catalogue correction' })).toBeVisible();
  await expect(page.getByText('Share-only private model')).toHaveCount(0);
  await expect(page.locator('#main-content').getByText('private@example.test')).toHaveCount(0);
  expect(fixture.viewerProfileReads()).toBe(0);

  await page.getByRole('link', { name: 'View item' }).click();
  await expect(page.getByRole('heading', { name: 'Published model' })).toBeVisible();
  await expect(page.getByText('PRIVATE NOTE')).toHaveCount(0);
});

test('privacy withdrawal, re-publication, actor lifecycle, and unfollow affect the next Feed query', async ({
  page,
}) => {
  const fixture = await mockFeedFixture(page);
  await page.goto(`${englishOrigin}/feed`);
  await expect(page.getByRole('heading', { name: 'Published model' })).toBeVisible();

  fixture.makeItemPrivate();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Published model' })).toHaveCount(0);

  fixture.republishItem();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Republished model' })).toBeVisible();
  expect(fixture.returnedItemActivityIds().at(-1)).toBe('new-item-activity');

  fixture.deactivateActor();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Your feed is empty' })).toBeVisible();
  fixture.reactivateActor();
  fixture.unfollow();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Your feed is empty' })).toBeVisible();
  fixture.refollow();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Republished model' })).toBeVisible();
});

test('Feed is localized, responsive, and accessible without recommendations or future interactions', async ({
  page,
}) => {
  await mockFeedFixture(page);
  await page.goto(`${russianOrigin}/feed`);
  await expect(page.getByRole('heading', { name: 'Ваша лента' })).toBeVisible();
  await expect(page.getByText('Новая публичная модель от')).toBeVisible();
  await expect(page.getByRole('img', { name: 'Prototype illustration' })).toBeVisible();
  await expect(page.getByText(/рекоменд/u)).toHaveCount(0);
  await expect(page.getByRole('button', { name: /Нравится 0/u }).first()).toBeVisible();
  await expect(page.getByText(/заклад/u)).toHaveCount(0);
  const keyboardLike = page.getByRole('button', { name: /Нравится 0/u }).first();
  await keyboardLike.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: /Понравилось 1/u }).first()).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
  }
  const results = await new AxeBuilder({ page }).analyze();
  expect(
    results.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
});

test('Like is durable across reload and refollow but does not transfer to a republished Activity', async ({
  page,
}) => {
  const fixture = await mockFeedFixture(page);
  await page.goto(`${englishOrigin}/feed`);
  const itemCard = page
    .getByRole('heading', { name: 'Published model' })
    .locator('xpath=ancestor::article');
  const like = itemCard.getByRole('button', { name: /Like 0/u });
  await like.click();
  await expect(itemCard.getByRole('button', { name: /Liked 1/u })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await page.reload();
  await expect(page.getByRole('button', { name: /Liked 1/u }).first()).toBeVisible();

  fixture.unfollow();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Your feed is empty' })).toBeVisible();
  fixture.refollow();
  await page.reload();
  await expect(page.getByRole('button', { name: /Liked 1/u }).first()).toBeVisible();

  fixture.makeItemPrivate();
  await page.reload();
  fixture.republishItem();
  await page.reload();
  const republished = page
    .getByRole('heading', { name: 'Republished model' })
    .locator('xpath=ancestor::article');
  await expect(republished.getByRole('button', { name: /Like 0/u })).toHaveAttribute(
    'aria-pressed',
    'false',
  );
});

async function mockFeedFixture(page: Page): Promise<{
  makeItemPrivate: () => void;
  republishItem: () => void;
  deactivateActor: () => void;
  reactivateActor: () => void;
  unfollow: () => void;
  refollow: () => void;
  viewerProfileReads: () => number;
  returnedItemActivityIds: () => string[];
}> {
  let itemPublic = true;
  let republished = false;
  let actorActive = true;
  let followed = true;
  let profileReads = 0;
  const returnedItemIds: string[] = [];
  const liked = new Set<string>();
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'feed-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace(/^\/(?:en|ru)/u, '');
    if (path === '/api/v1/auth/csrf') return route.fulfill(json({ code: 'ready' }));
    if (path === '/api/v1/auth/me') return route.fulfill(json(authUser));
    if (path === '/api/v1/public-profile') {
      profileReads += 1;
      return route.fulfill(error('PUBLIC_PROFILE_NOT_FOUND', 404));
    }
    if (path === '/api/v1/feed') {
      const activities =
        actorActive && followed ? feedActivities(itemPublic, republished, liked) : [];
      const itemActivity = activities.find((entry) => entry.subject.kind === 'item');
      if (itemActivity) returnedItemIds.push(itemActivity.activity_id);
      return route.fulfill(json({ items: activities, next_cursor: null }));
    }
    const reaction = path.match(/^\/api\/v1\/social\/activities\/([^/]+)\/like$/u);
    if (reaction) {
      const activityId = reaction[1];
      const currentId = republished ? 'new-item-activity' : 'old-item-activity';
      if (!followed || !actorActive || !itemPublic || activityId !== currentId) {
        return route.fulfill(error('SOCIAL_ACTIVITY_UNAVAILABLE', 404));
      }
      if (route.request().method() === 'PUT') liked.add(activityId);
      if (route.request().method() === 'DELETE') liked.delete(activityId);
      return route.fulfill(
        json({
          activity_id: activityId,
          like_count: liked.has(activityId) ? 1 : 0,
          viewer_liked: liked.has(activityId),
        }),
      );
    }
    if (path === '/api/v1/public-profiles/feed-actor/items/item-public') {
      return route.fulfill(
        itemPublic
          ? json({
              ...publicItem,
              name: republished ? 'Republished model' : 'Published model',
              owner: { handle: 'feed-actor', display_name: 'Feed Actor' },
            })
          : error('PUBLIC_RESOURCE_NOT_FOUND', 404),
      );
    }
    return route.fulfill(error('UNMOCKED', 501));
  });
  return {
    makeItemPrivate: () => {
      itemPublic = false;
    },
    republishItem: () => {
      itemPublic = true;
      republished = true;
    },
    deactivateActor: () => {
      actorActive = false;
    },
    reactivateActor: () => {
      actorActive = true;
    },
    unfollow: () => {
      followed = false;
    },
    refollow: () => {
      followed = true;
    },
    viewerProfileReads: () => profileReads,
    returnedItemActivityIds: () => returnedItemIds,
  };
}

function feedActivities(
  itemPublic: boolean,
  republished: boolean,
  liked: ReadonlySet<string>,
): FeedItem[] {
  const actor = { handle: 'feed-actor', display_name: 'Feed Actor' };
  const activities = [
    {
      activity_id: 'contribution-activity',
      activity_type: 'catalogue_contribution_published',
      created_at: '2026-09-21T10:00:00Z',
      like_count: 0,
      viewer_liked: false,
      save_target: null,
      actor,
      subject: {
        kind: 'catalogue_contribution',
        title: 'Catalogue correction',
        route: null,
        context: 'correction',
        catalogue: { ...catalogueIdentity, primary_image: null },
      },
    },
    {
      activity_id: 'collection-activity',
      activity_type: 'collection_published',
      created_at: '2026-09-21T09:00:00Z',
      like_count: 0,
      viewer_liked: false,
      save_target: {
        kind: 'collection',
        collection_slug: 'published-collection',
        public_item_id: null,
        viewer_saved: false,
        saved_id: null,
      },
      actor,
      subject: {
        kind: 'collection',
        title: 'Published collection',
        route: '/u/feed-actor/collections/published-collection',
        context: null,
        catalogue: null,
      },
    },
  ];
  if (itemPublic) {
    const activityId = republished ? 'new-item-activity' : 'old-item-activity';
    activities.unshift({
      activity_id: activityId,
      activity_type: 'item_published',
      created_at: republished ? '2026-09-21T12:00:00Z' : '2026-09-21T11:00:00Z',
      like_count: liked.has(activityId) ? 1 : 0,
      viewer_liked: liked.has(activityId),
      save_target: {
        kind: 'item',
        collection_slug: null,
        public_item_id: 'item-public',
        viewer_saved: false,
        saved_id: null,
      },
      actor,
      subject: {
        kind: 'item',
        title: republished ? 'Republished model' : 'Published model',
        route: '/u/feed-actor/items/item-public',
        context: null,
        catalogue: catalogueIdentity,
      },
    });
  }
  return activities;
}

const catalogueIdentity: PublicCatalogueIdentity = {
  name: 'Catalogue model',
  manufacturer: 'Maker',
  brand: null,
  series: null,
  scale: '1:43',
  primary_image: {
    media_id: 'media-public',
    url: 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==',
    url_expires_at: '2026-09-21T13:00:00Z',
    media_type: 'image/webp',
    width: 320,
    height: 240,
    view_type: 'prototype',
    content_kind: 'prototype_illustration',
    prototype_granularity: 'base_vehicle',
    alt_text: 'Prototype illustration',
    attribution_required: false,
    public_attribution: null,
  },
};

const publicItem = {
  public_id: 'item-public',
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
  catalogue: catalogueIdentity,
  collection: null,
};

const authUser = {
  id: 'viewer-no-profile',
  email: 'private@example.test',
  preferred_locale: 'en',
  preferred_currency: 'EUR',
  status: 'active',
  default_collection_id: 'private-collection',
  default_collection_name: 'Private collection',
  is_catalogue_reviewer: false,
};

function json(body: unknown, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}

function error(code: string, status: number) {
  return json({ detail: { code } }, status);
}

async function expectNoOverflow(page: Page): Promise<void> {
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1))
    .toBe(true);
}
