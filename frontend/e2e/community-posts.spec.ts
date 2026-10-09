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
  const fixture = await mockCommunity(page);
  await page.goto(`${englishOrigin}/community`);
  await expect(page.getByRole('heading', { level: 1, name: 'Community' })).toBeVisible();
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Neutral catalogue model' })).toBeVisible();

  await page.getByLabel('Post text').fill('A newly shared plain-text note.');
  await page.getByLabel('Audience').selectOption('followers');
  await page.getByRole('button', { name: 'Publish' }).click();
  await expect(page.getByText('Your post was shared.')).toBeVisible();
  expect(fixture.createdBodies()).toEqual(['A newly shared plain-text note.']);
  expect(fixture.createdAudiences()).toEqual(['followers']);

  await page.getByRole('link', { name: 'Open post' }).first().click();
  await expect(page).toHaveURL(`${englishOrigin}/community/posts/${postId}`);
  await expect(page.getByText('An editorial collector observation.')).toBeVisible();
  await expect(page.getByText('owner_user_id')).toHaveCount(0);
  await expectNoSeriousAxeViolations(page);
});

test('Community is localized, responsive, accessible, and fails closed while OFF', async ({
  page,
}) => {
  const fixture = await mockCommunity(page);
  for (const width of [320, 390, 768, 1440, 1920]) {
    await page.setViewportSize({ width, height: width < 768 ? 844 : 1000 });
    await page.goto(`${russianOrigin}/community`);
    await expect(page.getByRole('heading', { level: 1, name: 'Сообщество' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Опубликовать' })).toBeVisible();
    await expectNoOverflow(page);
  }
  await expectNoSeriousAxeViolations(page);

  fixture.disable();
  await page.goto(`${englishOrigin}/community`);
  await expect(page).toHaveURL(`${englishOrigin}/home`);
  await expect(page.getByRole('link', { name: 'Community posts' })).toHaveCount(0);
});

async function mockCommunity(page: Page): Promise<{
  createdBodies: () => string[];
  createdAudiences: () => string[];
  disable: () => void;
}> {
  let enabled = true;
  const createdBodies: string[] = [];
  const createdAudiences: string[] = [];
  const post: CommunityPost = {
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
    is_owner: true,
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
    if (path === '/api/v1/public-profiles/editorial-collector/posts') {
      return route.fulfill(json({ items: [post], next_cursor: null }));
    }
    if (path === '/api/v1/community/posts' && route.request().method() === 'POST') {
      const payload = route.request().postDataJSON() as { body: string; audience: string };
      createdBodies.push(payload.body);
      createdAudiences.push(payload.audience);
      return route.fulfill(json({ ...post, body: payload.body, audience: payload.audience }, 201));
    }
    if (path === `/api/v1/community/posts/${postId}`) return route.fulfill(json(post));
    return route.fulfill(json({ detail: { code: 'UNMOCKED' } }, 501));
  });
  return {
    createdBodies: () => createdBodies,
    createdAudiences: () => createdAudiences,
    disable: () => {
      enabled = false;
    },
  };
}

async function expectNoOverflow(page: Page): Promise<void> {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
}

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  const results = await new AxeBuilder({ page }).analyze();
  expect(
    results.violations.filter((violation) =>
      ['serious', 'critical'].includes(violation.impact ?? ''),
    ),
  ).toEqual([]);
}
