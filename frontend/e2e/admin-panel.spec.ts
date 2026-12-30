import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const ownerId = '99000000-0000-4000-8000-000000000001';
const userId = '99000000-0000-4000-8000-000000000002';

for (const locale of [
  { origin: englishOrigin, heading: 'Management' },
  { origin: russianOrigin, heading: 'Управление' },
]) {
  test(
    `${locale.origin} owner can use responsive Management`,
    { tag: '@web-release' },
    async ({ page }) => {
      await mockAdmin(page, true);
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(`${locale.origin}/admin`);
      await expect(page.getByRole('heading', { name: locale.heading })).toBeVisible();
      const prefix = new URL(locale.origin).pathname;
      const links = page.locator('.management-actions');
      for (const path of [
        '/catalogue/manage?kind=manufacturers&create=1&return=%2Fadmin',
        '/catalogue/manage?kind=series&create=1&return=%2Fadmin',
        '/catalogue/manage/items/new?return=%2Fadmin',
        '/admin/catalogue-groupings',
        '/admin/catalogue-archive',
      ]) {
        await expect(links.locator(`a[href="${prefix}${path}"]`)).toBeVisible();
      }
      const accounts = page.locator('.community-actions');
      await expect(accounts.locator(`a[href="${prefix}/admin/audit"]`)).toBeVisible();
      await expect(accounts.locator('a')).toHaveCount(2);
      await expect(
        page.locator(
          'a[href$="/catalogue/media-review"], a[href$="/moderation"], a[href$="/admin/invitations"]',
        ),
      ).toHaveCount(0);
      await expectNoOverflow(page);
      await accounts.locator(`a[href="${prefix}/admin/users"]`).click();
      await expect(page).toHaveURL(locale.origin + '/admin/users');
      await expect(page.locator('.management-back')).toHaveAttribute('href', prefix + '/admin');
      const primary = page.locator('.user-card.owner');
      const ownerSummary = primary.locator('summary');
      await expect(ownerSummary).toContainText('owner@example.com');
      await expect(
        page.locator('.user-card summary').filter({ hasText: 'participant@example.com' }),
      ).toBeVisible();
      await expect(primary).not.toHaveAttribute('open');
      await ownerSummary.focus();
      await page.keyboard.press('Enter');
      await expect(primary).toHaveAttribute('open', '');
      await expect(primary.locator('fieldset')).toHaveAttribute('disabled', '');
      for (const control of await primary.locator('fieldset input, .card-actions button').all()) {
        await expect(control).toBeDisabled();
      }
      await page.keyboard.press('Space');
      await expect(primary).not.toHaveAttribute('open');
      await expect(ownerSummary).toBeFocused();
      const participant = page.locator('.user-card:not(.owner)');
      await participant.locator('summary').click();
      await expect(participant.locator('input[name=site-admin]')).toBeVisible();
      await expect(participant.locator('input[type=checkbox]')).toHaveCount(2);
      await expect(participant).not.toContainText(/moderator|модератор|ревьюер/i);
      await expectNoOverflow(page);

      await page.setViewportSize({ width: 1440, height: 900 });
      await expectNoOverflow(page);
    },
  );
}

for (const { role, destination } of [
  { role: 'ordinary user', destination: '/' },
  { role: 'guest', destination: '/login' },
]) {
  test(
    `${role} cannot load Management or its private data`,
    { tag: '@web-release' },
    async ({ page }) => {
      await mockAdmin(page, false);
      if (role === 'guest') {
        await page.route('**/api/v1/auth/me', (route) =>
          route.fulfill({ ...json({ detail: { code: 'AUTH_SESSION_EXPIRED' } }), status: 401 }),
        );
      }
      const adminRequests: string[] = [];
      page.on('request', (request) => {
        const path = new URL(request.url()).pathname;
        if (path.startsWith('/api/v1/admin/')) adminRequests.push(path);
      });
      for (const suffix of ['/admin', '/admin/users', '/admin/audit']) {
        await page.goto(englishOrigin + suffix);
        await expect(page).toHaveURL(`${englishOrigin}${destination}`);
        await expect(page.getByRole('heading', { name: 'Management' })).toHaveCount(0);
        await expect(page.locator('.user-card')).toHaveCount(0);
      }
      expect(adminRequests).toEqual([]);
    },
  );
}

test(
  'a stale reviewer session cannot load either administrative workspace',
  { tag: '@web-release' },
  async ({ page }) => {
    await mockAdmin(page, false);
    await page.route('**/api/v1/auth/me', (route) =>
      route.fulfill(
        json({
          id: userId,
          email: 'retired@example.com',
          status: 'active',
          preferred_locale: 'en',
          preferred_currency: 'EUR',
          is_catalogue_reviewer: true,
          is_site_admin: false,
          is_owner_admin: false,
        }),
      ),
    );
    const reads: string[] = [];
    page.on('request', (request) => {
      const path = new URL(request.url()).pathname;
      if (/^\/api\/v1\/(admin|catalogue\/(review|authoring))\//.test(path)) reads.push(path);
    });
    for (const suffix of [
      '/admin',
      '/admin/users',
      '/admin/audit',
      '/catalogue/review',
      '/catalogue/manage/items/new',
    ]) {
      await page.goto(englishOrigin + suffix);
      await expect(page).toHaveURL(englishOrigin + '/');
      await expect(page.locator('a[href$="/admin"]')).toHaveCount(0);
      await page.getByRole('button', { name: 'Language', exact: true }).click();
      await expect(page.getByRole('link', { name: 'RU', exact: true })).toHaveAttribute(
        'href',
        '/ru/',
      );
    }
    expect(reads).toEqual([]);
  },
);

async function mockAdmin(page: Page, owner: boolean): Promise<void> {
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'admin-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: ownerId,
        email: 'owner@example.com',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '99000000-0000-4000-8000-000000000003',
        default_collection_name: 'Owner collection',
        is_site_admin: false,
        is_owner_admin: owner,
        closed_alpha_participant: true,
      }),
    ),
  );
  await page.route('**/api/v1/legal/configuration', (route) =>
    route.fulfill(json({ registration_invite_only: false, closed_alpha_enforced: true })),
  );
  await page.route('**/api/v1/runtime-capabilities', (route) =>
    route.fulfill(json({ community_network_enabled: false, messaging_exchange_enabled: false })),
  );
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill(json({ unread_count: 0 })),
  );
  await page.route('**/api/v1/moderation/capabilities', (route) =>
    route.fulfill(json({ can_moderate_community: owner })),
  );
  await page.route(
    (url) => url.pathname.endsWith('/api/v1/admin/users'),
    (route) =>
      route.fulfill(
        json({
          users: [
            adminUser(ownerId, 'owner@example.com', true),
            adminUser(userId, 'participant@example.com', false),
          ],
          page: 1,
          page_size: 25,
          total: 2,
        }),
      ),
  );
  await page.route('**/api/v1/admin/invitations**', (route) =>
    route.fulfill(json({ invitations: [], page: 1, page_size: 25, total: 0 })),
  );
  await page.route('**/api/v1/admin/audit**', (route) =>
    route.fulfill(json({ events: [], page: 1, page_size: 25, total: 0 })),
  );
}

function adminUser(id: string, email: string, owner: boolean) {
  return {
    id,
    email,
    status: 'active',
    email_verified_at: '2026-10-18T10:00:00Z',
    is_owner_admin: owner,
    closed_alpha_participant: owner,
    is_site_admin: false,
    created_at: '2026-10-18T09:00:00Z',
    deleted_at: null,
  };
}

async function expectNoOverflow(page: Page): Promise<void> {
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
  ).toBe(true);
}

function json(body: unknown) {
  return { status: 200, contentType: 'application/json', body: JSON.stringify(body) };
}
