import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { englishOrigin } from './environment';

const reviewDirectory = resolve('..', 'artifacts', 'ui-review', 'redesign-phase5-final');
const timestamp = '2026-09-26T10:00:00Z';

test('Phase 5 auth surfaces are branded, responsive, and accessible', async ({ page }) => {
  await mockPhase5(page);

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/login`);
  await expect(page.getByRole('heading', { name: 'Return to your collection' })).toBeVisible();
  await expect(page.locator('.site-brand-full .site-brand-wordmark')).toBeVisible();
  await capture(page, 'login-desktop-wordmark.png');
  await capture(page, 'login-desktop-regression.png');
  await expectAccessible(page);

  await page.goto(`${englishOrigin}/register`);
  await expect(page.getByRole('heading', { name: 'Manage your collection' })).toBeVisible();
  await capture(page, 'registration-desktop-wordmark.png');
  await capture(page, 'registration-desktop-regression.png');

  await page.setViewportSize({ width: 412, height: 915 });
  await page.goto(`${englishOrigin}/login`);
  await expect(page.locator('.site-brand-short .site-brand-wordmark')).toBeVisible();
  await capture(page, 'login-mobile-wordmark.png', true);
  await capture(page, 'login-mobile-masthead-final.png', true);
  await expectNoOverflow(page);

  await page.goto(`${englishOrigin}/register`);
  await capture(page, 'registration-mobile-wordmark.png', true);
  await capture(page, 'registration-mobile-masthead-final.png', true);
  await expectNoOverflow(page);

  await page.goto(`${englishOrigin}/login`);
  await page.getByLabel('Email').fill('collector@example.test');
  await page.getByLabel('Password').fill('not-the-right-password');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await capture(page, 'auth-error-mobile.png', true);
});

test('Phase 5 community, public identity, and account surfaces stay coherent', async ({ page }) => {
  const fixture = await mockPhase5(page);
  fixture.setAnonymous(false);
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.goto(`${englishOrigin}/feed`);
  await expect(page.getByRole('heading', { name: 'Your feed' })).toBeVisible();
  await expect(page.locator('.app-sidebar .app-brand-wordmark')).toBeVisible();
  await capture(page, 'authenticated-shell-desktop-wordmark.png', true);
  await capture(page, 'feed-desktop.png');
  await capture(page, 'navigation-icons-desktop.png', true);
  await expectAccessible(page);

  await page.goto(`${englishOrigin}/notifications`);
  await expect(page.getByRole('heading', { name: 'Notifications' })).toBeVisible();
  await capture(page, 'notifications-desktop.png');

  await page.goto(`${englishOrigin}/account`);
  await expect(page.getByRole('heading', { name: 'Account', exact: true })).toBeVisible();
  await capture(page, 'account-desktop.png');

  await page.goto(`${englishOrigin}/privacy`);
  await expect(page.getByRole('heading', { name: 'Privacy & sharing' })).toBeVisible();
  await capture(page, 'privacy-sharing-desktop.png');

  fixture.setAnonymous(true);
  await page.goto(`${englishOrigin}/u/collector-43`);
  await expect(page.getByRole('heading', { name: 'Collector 43' })).toBeVisible();
  await capture(page, 'public-profile-desktop.png');
  await expectAccessible(page);

  await page.setViewportSize({ width: 412, height: 915 });
  await capture(page, 'public-profile-mobile.png');
  await expectNoOverflow(page);

  fixture.setAnonymous(false);
  await page.goto(`${englishOrigin}/feed`);
  await capture(page, 'feed-mobile.png');
  await expect(page.locator('.mobile-brand-wordmark')).toBeVisible();
  await capture(page, 'mobile-navigation-wordmark.png', true);
  await page.getByRole('button', { name: 'Menu' }).click();
  await expect(page.getByRole('dialog', { name: 'Workspace navigation' })).toBeVisible();
  await capture(page, 'mobile-navigation-icons.png', true);
  await expectAccessible(page);

  fixture.setFeedEmpty(true);
  await page
    .getByRole('dialog', { name: 'Workspace navigation' })
    .getByRole('button', { name: 'Close navigation' })
    .click();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Your feed is empty' })).toBeVisible();
  await capture(page, 'community-empty-mobile.png', true);
});

async function mockPhase5(
  page: Page,
): Promise<{ setAnonymous: (value: boolean) => void; setFeedEmpty: (value: boolean) => void }> {
  let anonymous = true;
  let feedEmpty = false;
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'phase5-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace(/^\/(?:en|ru)/u, '');
    if (path === '/api/v1/auth/csrf') return route.fulfill(json({ code: 'ready' }));
    if (path === '/api/v1/auth/me') {
      return route.fulfill(
        anonymous
          ? json({ detail: { code: 'AUTH_SESSION_EXPIRED' } }, 401)
          : json({
              id: 'phase5-viewer',
              email: 'collector@example.test',
              preferred_locale: 'en',
              preferred_currency: 'EUR',
              status: 'active',
              default_collection_id: 'private-collection',
              default_collection_name: 'European Classics',
              is_catalogue_reviewer: false,
            }),
      );
    }
    if (path === '/api/v1/auth/login') {
      return route.fulfill(json({ detail: { code: 'AUTH_INVALID_CREDENTIALS' } }, 401));
    }
    if (path === '/api/v1/notifications/unread-count') {
      return route.fulfill(json({ unread_count: 1 }));
    }
    if (path === '/api/v1/moderation/capabilities') {
      return route.fulfill(json({ can_moderate_community: false }));
    }
    if (path === '/api/v1/feed') {
      return route.fulfill(json({ items: feedEmpty ? [] : [feedItem], next_cursor: null }));
    }
    if (path === '/api/v1/notifications') {
      return route.fulfill(json(notificationPage));
    }
    if (path === '/api/v1/privacy/overview') {
      return route.fulfill(json(privacyOverview));
    }
    if (path === '/api/v1/public-profiles/collector-43/content') {
      return route.fulfill(json(publicContent));
    }
    if (path === '/api/v1/public-profiles/collector-43') {
      return route.fulfill(json(publicProfile));
    }
    return route.fulfill(json([]));
  });
  return {
    setAnonymous: (value) => (anonymous = value),
    setFeedEmpty: (value) => (feedEmpty = value),
  };
}

const catalogue = {
  name: 'Moskvich 426',
  manufacturer: 'DeAgostini',
  brand: 'Moskvich',
  series: 'Autolegends USSR',
  scale: '1:43',
  primary_image: null,
};

const feedItem = {
  activity_id: 'phase5-activity',
  activity_type: 'item_published',
  created_at: timestamp,
  like_count: 12,
  viewer_liked: false,
  save_target: {
    kind: 'item',
    collection_slug: null,
    public_item_id: 'public-model',
    viewer_saved: false,
    saved_id: null,
  },
  actor: { handle: 'collector-43', display_name: 'Collector 43' },
  subject: {
    kind: 'item',
    title: 'Moskvich 426 — workshop edition',
    route: '/u/collector-43/items/public-model',
    context: null,
    catalogue,
  },
};

const publicProfile = {
  handle: 'collector-43',
  display_name: 'Collector 43',
  bio: 'Documenting 1:43 classics, their makers and the stories behind each find.',
  location: 'Helsinki, Finland',
  interests: ['Soviet classics', 'Estate cars', '1:43'],
  links: [{ label: 'Reference archive', url: 'https://example.com/archive' }],
  joined_at: '2026-03-12T10:00:00Z',
};

const publicContent = {
  collections: [
    {
      slug: 'european-classics',
      name: 'European Classics',
      description: 'A focused shelf of everyday cars with uncommon stories.',
      public_item_count: 24,
      hero_image: null,
    },
  ],
  collections_page: 1,
  collections_page_size: 6,
  collections_total: 1,
  items: [
    {
      public_id: 'public-model',
      name: 'Moskvich 426 — workshop edition',
      catalogue,
      collection: { slug: 'european-classics', name: 'European Classics' },
    },
  ],
  items_page: 1,
  items_page_size: 12,
  items_total: 1,
};

const notificationPage = {
  notifications: [
    {
      kind: 'notification',
      id: 'notification-1',
      notification_type: 'item_comment_created',
      actor: { handle: 'collector-43', display_name: 'Collector 43' },
      source: {
        item_name: 'Moskvich 426 — workshop edition',
        route: '/u/collector-43/items/public-model',
      },
      created_at: timestamp,
      read_at: null,
      is_read: false,
    },
    {
      kind: 'unavailable',
      id: 'notification-2',
      created_at: '2026-09-25T10:00:00Z',
      read_at: timestamp,
      is_read: true,
    },
  ],
  page: 1,
  page_size: 20,
  total: 2,
};

const privacyOverview = {
  profile: { exists: true, status: 'active', handle: 'collector-43', display_name: 'Collector 43' },
  public_collection_count: 1,
  public_item_count: 1,
  active_share_link_count: 0,
  wishlist: {
    visibility: 'private',
    effectively_public: false,
    reason: 'resource_private',
    updated_at: timestamp,
  },
  public_collections: [],
  collections_page: 1,
  collections_page_size: 8,
  public_items: [],
  items_page: 1,
  items_page_size: 12,
  active_share_links: [],
  share_links_page: 1,
  share_links_page_size: 12,
};

async function capture(page: Page, name: string, viewportOnly = false): Promise<void> {
  if (process.env['SMC_CAPTURE_PHASE5'] !== '1') return;
  await mkdir(reviewDirectory, { recursive: true });
  await page.evaluate(() => {
    (document.activeElement as HTMLElement | null)?.blur();
    window.scrollTo(0, 0);
  });
  await page.screenshot({
    path: resolve(reviewDirectory, name),
    fullPage: !viewportOnly,
    style:
      '.mobile-header { position: relative !important; left: 0; right: 0; } ' +
      '.skip-link:not(:focus-visible) { visibility: hidden !important; }',
  });
}

async function expectNoOverflow(page: Page): Promise<void> {
  const widths = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(widths.scroll).toBeLessThanOrEqual(widths.client + 1);
}

async function expectAccessible(page: Page): Promise<void> {
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    result.violations
      .filter(({ impact }) => impact === 'serious' || impact === 'critical')
      .map(({ id, nodes }) => ({ id, targets: nodes.map((node) => node.target) })),
  ).toEqual([]);
}

function json(body: unknown, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}
