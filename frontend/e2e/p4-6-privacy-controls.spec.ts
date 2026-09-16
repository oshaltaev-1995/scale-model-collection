import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const timestamp = '2026-09-19T10:00:00Z';
const collectionId = '46000000-0000-4000-8000-000000000046';
const itemId = '46000000-0000-4000-8000-000000000047';
const token = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQ';

interface PrivacyState {
  collectionPublic: boolean;
  itemPublic: boolean;
  profileActive: boolean;
  linkActive: boolean;
}

test('owner sees both exposure dimensions and making an Item private preserves its link', async ({
  page,
}) => {
  const state: PrivacyState = {
    collectionPublic: false,
    itemPublic: true,
    profileActive: true,
    linkActive: true,
  };
  await mockPrivacyWorkspace(page, state);
  await page.goto(`${englishOrigin}/privacy`);

  await expect(page.getByRole('heading', { name: 'Privacy & sharing' })).toBeVisible();
  await expect(page.getByText('Standalone public model').first()).toBeVisible();
  await expect(page.getByText('(private Collection)')).toBeVisible();
  await expect(page.getByText('Active share link').first()).toBeVisible();
  await expect(page.getByText(/full link is shown only now/i)).toHaveCount(0);
  await expect(page.getByText(/original address is shown only/i)).toBeVisible();

  page.once('dialog', async (dialog) => {
    expect(dialog.message()).toContain('share link will keep working');
    await dialog.accept();
  });
  await page
    .locator('.content-group')
    .nth(1)
    .getByRole('listitem')
    .getByRole('button', { name: 'Make private' })
    .click();
  await expect(page.getByText('Item is now private.')).toBeVisible();
  expect(state.itemPublic).toBe(false);
  expect(await apiStatus(page, `/api/v1/public-profiles/privacy-owner/items/${itemId}`)).toBe(404);
  expect(await apiStatus(page, `/api/v1/shared/${token}`)).toBe(200);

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

test('Collection privacy, profile deactivation and revocation explain their independent effects', async ({
  page,
}) => {
  const state: PrivacyState = {
    collectionPublic: true,
    itemPublic: true,
    profileActive: true,
    linkActive: true,
  };
  await mockPrivacyWorkspace(page, state);
  await page.goto(`${englishOrigin}/privacy`);

  page.once('dialog', async (dialog) => {
    expect(dialog.message()).toContain('Public items inside it will remain public individually');
    await dialog.accept();
  });
  await page
    .locator('.content-group')
    .first()
    .getByRole('listitem')
    .getByRole('button', { name: 'Make private' })
    .click();
  expect(state.collectionPublic).toBe(false);
  expect(state.itemPublic).toBe(true);
  expect(
    await apiStatus(page, '/api/v1/public-profiles/privacy-owner/collections/public-cabinet'),
  ).toBe(404);
  expect(await apiStatus(page, `/api/v1/public-profiles/privacy-owner/items/${itemId}`)).toBe(200);

  state.profileActive = false;
  await page.reload();
  await expect(page.getByText(/active share links.*remain accessible/i)).toBeVisible();
  expect(await apiStatus(page, `/api/v1/public-profiles/privacy-owner/items/${itemId}`)).toBe(404);
  expect(await apiStatus(page, `/api/v1/shared/${token}`)).toBe(200);

  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Revoke link' }).click();
  await expect(page.getByText('Link revoked.')).toBeVisible();
  expect(state.linkActive).toBe(false);
  expect(await apiStatus(page, `/api/v1/shared/${token}`)).toBe(404);

  await page.goto(`${russianOrigin}/privacy`);
  await expect(page.getByRole('heading', { name: 'Приватность и доступ' })).toBeVisible();
});

async function mockPrivacyWorkspace(page: Page, state: PrivacyState): Promise<void> {
  await mockSharedAuthenticatedApis(page);
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p4-6-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '46000000-0000-4000-8000-000000000040',
        email: 'privacy-owner@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'Private shelf',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/privacy/overview**', (route) =>
    route.fulfill(json(overviewPayload(state))),
  );
  await page.route(`**/api/v1/privacy/collections/${collectionId}`, async (route) => {
    if (route.request().method() === 'PUT') state.collectionPublic = false;
    await route.fulfill(
      json({
        visibility: state.collectionPublic ? 'public' : 'private',
        effectively_public: state.collectionPublic && state.profileActive,
        reason: state.collectionPublic
          ? state.profileActive
            ? 'public_eligible'
            : 'profile_inactive'
          : 'resource_private',
        updated_at: timestamp,
      }),
    );
  });
  await page.route(`**/api/v1/privacy/items/${itemId}`, async (route) => {
    if (route.request().method() === 'PUT') state.itemPublic = false;
    await route.fulfill(
      json({
        visibility: state.itemPublic ? 'public' : 'private',
        effectively_public: state.itemPublic && state.profileActive,
        reason: state.itemPublic
          ? state.profileActive
            ? 'public_eligible'
            : 'profile_inactive'
          : 'resource_private',
        updated_at: timestamp,
      }),
    );
  });
  await page.route(`**/api/v1/share-links/items/${itemId}/revoke`, async (route) => {
    state.linkActive = false;
    await route.fulfill(
      json({
        target_type: 'item',
        active: false,
        token_hint: null,
        created_at: null,
        updated_at: null,
      }),
    );
  });
  await page.route(`**/api/v1/public-profiles/privacy-owner/collections/public-cabinet`, (route) =>
    route.fulfill(
      state.collectionPublic && state.profileActive
        ? json({ name: 'Public cabinet' })
        : {
            status: 404,
            contentType: 'application/json',
            body: error('PUBLIC_RESOURCE_NOT_FOUND'),
          },
    ),
  );
  await page.route(`**/api/v1/public-profiles/privacy-owner/items/${itemId}`, (route) =>
    route.fulfill(
      state.itemPublic && state.profileActive
        ? json({ name: 'Standalone public model' })
        : {
            status: 404,
            contentType: 'application/json',
            body: error('PUBLIC_RESOURCE_NOT_FOUND'),
          },
    ),
  );
  await page.route(`**/api/v1/shared/${token}`, (route) =>
    route.fulfill(
      state.linkActive
        ? json({ target_type: 'item', owner: null, collection: null, item: { name: 'Shared' } })
        : {
            status: 404,
            contentType: 'application/json',
            body: error('SHARED_RESOURCE_NOT_FOUND'),
          },
    ),
  );
}

function overviewPayload(state: PrivacyState) {
  const reason = state.profileActive ? 'public_eligible' : 'profile_inactive';
  return {
    profile: {
      exists: true,
      status: state.profileActive ? 'active' : 'inactive',
      handle: 'privacy-owner',
      display_name: 'Privacy Owner',
    },
    public_collection_count: state.collectionPublic ? 1 : 0,
    public_item_count: state.itemPublic ? 1 : 0,
    active_share_link_count: state.linkActive ? 1 : 0,
    wishlist: {
      visibility: 'private',
      effectively_public: false,
      reason: 'resource_private',
      updated_at: timestamp,
    },
    public_collections: state.collectionPublic
      ? [
          {
            id: collectionId,
            name: 'Public cabinet',
            slug: 'public-cabinet',
            visibility: 'public',
            effectively_public: state.profileActive,
            reason,
            updated_at: timestamp,
            archived_at: null,
            public_item_count: state.itemPublic ? 1 : 0,
            active_share_link: false,
          },
        ]
      : [],
    collections_page: 1,
    collections_page_size: 8,
    public_items: state.itemPublic
      ? [
          {
            id: itemId,
            name: 'Standalone public model',
            visibility: 'public',
            effectively_public: state.profileActive,
            reason,
            updated_at: timestamp,
            archived_at: null,
            collection_id: collectionId,
            collection_name: state.collectionPublic ? 'Public cabinet' : 'Private shelf',
            collection_visibility: state.collectionPublic ? 'public' : 'private',
            active_share_link: state.linkActive,
          },
        ]
      : [],
    items_page: 1,
    items_page_size: 12,
    active_share_links: state.linkActive
      ? [
          {
            target_type: 'item',
            target_id: itemId,
            target_name: 'Standalone public model',
            target_visibility: state.itemPublic ? 'public' : 'private',
            accessible: true,
            access_reason: 'available',
            token_hint: token.slice(-8),
            created_at: timestamp,
            updated_at: timestamp,
          },
        ]
      : [],
    share_links_page: 1,
    share_links_page_size: 12,
  };
}

async function apiStatus(page: Page, path: string): Promise<number> {
  return page.evaluate(async (url) => (await fetch(url)).status, path);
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
