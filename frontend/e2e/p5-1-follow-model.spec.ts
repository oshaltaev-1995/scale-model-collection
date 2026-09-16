import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

test('account without a profile follows and unfollows an active collector', async ({ page }) => {
  const fixture = await mockFollowFixture(page);
  await page.goto(`${englishOrigin}/u/target-profile`);
  await expect(page.getByRole('heading', { name: 'Target Collector' })).toBeVisible();
  await page.getByRole('button', { name: 'Follow' }).click();
  await expect(page.getByText('You are following this collector')).toBeVisible();
  expect(fixture.following()).toBe(true);
  expect(fixture.publicProfileMutationCount()).toBe(0);

  await page.goto(`${englishOrigin}/following`);
  await expect(page.getByRole('heading', { name: 'Following' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Target Collector' })).toBeVisible();
  await page.getByRole('button', { name: 'Unfollow' }).click();
  await expect(
    page.getByRole('heading', { name: 'You are not following anyone yet' }),
  ).toBeVisible();
  expect(fixture.following()).toBe(false);
  await expectNoOverflow(page);
  await expectNoSeriousAxeViolations(page);
});

test('inactive followed profile becomes a private placeholder that can be removed', async ({
  page,
}) => {
  const fixture = await mockFollowFixture(page, { following: true });
  fixture.deactivateTarget();
  await page.goto(`${englishOrigin}/u/target-profile`);
  await expect(
    page.getByRole('heading', { name: 'This public profile is not visible' }),
  ).toBeVisible();

  await page.goto(`${englishOrigin}/following`);
  await expect(page.getByRole('heading', { name: 'Profile unavailable' })).toBeVisible();
  await expect(page.getByText('@target-profile')).toHaveCount(0);
  await expect(page.getByText('target@example.test')).toHaveCount(0);
  await page.getByRole('button', { name: 'Unfollow' }).click();
  await expect(
    page.getByRole('heading', { name: 'You are not following anyone yet' }),
  ).toBeVisible();
});

test('follow remains social preference only, is responsive, and is localized', async ({ page }) => {
  await mockFollowFixture(page);
  await page.goto(`${russianOrigin}/u/target-profile`);
  await expect(page.getByRole('button', { name: 'Подписаться' })).toBeVisible();
  const privateItemResponse = await page.evaluate(async () => {
    const response = await fetch(
      '/api/v1/public-profiles/target-profile/items/30000000-0000-4000-8000-000000000051',
    );
    return response.status;
  });
  expect(privateItemResponse).toBe(404);

  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
  }
  await expectNoSeriousAxeViolations(page);
});

async function mockFollowFixture(
  page: Page,
  initial: { following?: boolean } = {},
): Promise<{
  following: () => boolean;
  deactivateTarget: () => void;
  publicProfileMutationCount: () => number;
}> {
  let following = initial.following ?? false;
  let targetActive = true;
  let publicProfileMutations = 0;
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'follow-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname.replace(/^\/(?:en|ru)/u, '');
    const method = request.method();
    if (path === '/api/v1/auth/csrf') return route.fulfill(json({ code: 'ready' }));
    if (path === '/api/v1/auth/me') {
      return route.fulfill(
        json({
          id: '10000000-0000-4000-8000-000000000051',
          email: 'follower@example.test',
          preferred_locale: 'en',
          preferred_currency: 'EUR',
          status: 'active',
          default_collection_id: '20000000-0000-4000-8000-000000000051',
          default_collection_name: 'Private collection',
          is_catalogue_reviewer: false,
        }),
      );
    }
    if (path === '/api/v1/public-profile') {
      if (method !== 'GET') publicProfileMutations += 1;
      return route.fulfill(error('PUBLIC_PROFILE_NOT_FOUND', 404));
    }
    if (path === '/api/v1/public-profiles/target-profile/content') {
      return route.fulfill(
        json({
          collections: [],
          collections_page: 1,
          collections_page_size: 6,
          collections_total: 0,
          items: [],
          items_page: 1,
          items_page_size: 12,
          items_total: 0,
        }),
      );
    }
    if (path === '/api/v1/public-profiles/target-profile') {
      return route.fulfill(
        targetActive
          ? json({
              handle: 'target-profile',
              display_name: 'Target Collector',
              bio: 'Public identity only',
              location: null,
              interests: [],
              links: [],
              joined_at: '2026-09-20T10:00:00Z',
            })
          : error('PUBLIC_PROFILE_NOT_FOUND', 404),
      );
    }
    if (path === '/api/v1/follows/profiles/target-profile/state') {
      return route.fulfill(
        targetActive
          ? json({ is_following: following, may_follow: true, reason: 'available' })
          : error('FOLLOW_TARGET_NOT_FOUND', 404),
      );
    }
    if (path === '/api/v1/follows/profiles/target-profile' && method === 'POST') {
      following = true;
      return route.fulfill(json({ is_following: true, may_follow: true, reason: 'available' }));
    }
    if (path === '/api/v1/follows/profiles/target-profile' && method === 'DELETE') {
      following = false;
      return route.fulfill(json({ is_following: false, may_follow: true, reason: 'available' }));
    }
    if (path === '/api/v1/follows' && method === 'GET') {
      return route.fulfill(
        json({
          items: following
            ? [
                {
                  relationship_id: '40000000-0000-4000-8000-000000000051',
                  followed_at: '2026-09-20T10:00:00Z',
                  available: targetActive,
                  profile: targetActive
                    ? {
                        handle: 'target-profile',
                        display_name: 'Target Collector',
                        bio: 'Public identity only',
                        location: null,
                      }
                    : null,
                },
              ]
            : [],
          page: 1,
          page_size: 24,
          total: following ? 1 : 0,
        }),
      );
    }
    if (path === '/api/v1/follows/40000000-0000-4000-8000-000000000051' && method === 'DELETE') {
      following = false;
      return route.fulfill({ status: 204, body: '' });
    }
    if (path.includes('/items/30000000-0000-4000-8000-000000000051')) {
      return route.fulfill(error('PUBLIC_RESOURCE_NOT_FOUND', 404));
    }
    return route.fulfill(error('UNMOCKED', 501));
  });
  return {
    following: () => following,
    deactivateTarget: () => {
      targetActive = false;
    },
    publicProfileMutationCount: () => publicProfileMutations,
  };
}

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

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  const results = await new AxeBuilder({ page }).analyze();
  const blocking = results.violations.filter((violation) =>
    ['serious', 'critical'].includes(violation.impact ?? ''),
  );
  expect(blocking).toEqual([]);
}
