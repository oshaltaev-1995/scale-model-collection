import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const profile = {
  handle: 'collector-43',
  display_name: 'Коллекционер 43',
  bio: 'Scale models, carefully documented.',
  location: 'Helsinki, Finland',
  interests: ['Soviet models', 'Автобусы'],
  links: [{ label: 'Reference', url: 'https://example.com/collector' }],
  joined_at: '2026-09-16T10:00:00Z',
  status: 'active',
  updated_at: '2026-09-16T10:00:00Z',
};

test('owner explicitly creates and edits a stable public identity', async ({ page }) => {
  await mockAuthenticatedSession(page);
  let stored: typeof profile | null = null;
  let mutations = 0;
  await page.route('**/api/v1/public-profile', async (route) => {
    const method = route.request().method();
    if (method === 'GET') {
      await route.fulfill(
        stored
          ? json(stored)
          : {
              status: 404,
              contentType: 'application/json',
              body: error('PUBLIC_PROFILE_NOT_FOUND'),
            },
      );
      return;
    }
    mutations += 1;
    const body = route.request().postDataJSON() as Record<string, unknown>;
    const publicationConsent = body['publication_consent'] as
      { fields: string[]; version: string } | undefined;
    stored = {
      ...profile,
      ...body,
      publication_consent_version: publicationConsent?.version ?? null,
      publication_consent_fields: publicationConsent?.fields ?? [],
      status: body['active'] === false ? 'inactive' : 'active',
      updated_at: `2026-09-16T10:0${mutations}:00Z`,
    };
    await route.fulfill(json(stored, method === 'POST' ? 201 : 200));
  });

  await page.goto(`${englishOrigin}/profile`);
  await expect(page.getByText(/A public profile is optional/u)).toBeVisible();
  await expect(page.locator('app-account-nav a')).toHaveCount(3);
  await expect(page.locator('.utility-navigation a[href$="/community"]')).toHaveCount(0);
  await page.getByRole('textbox', { name: 'Public handle' }).fill('collector-43');
  await page.getByRole('textbox', { name: 'Display name' }).fill('Коллекционер 43');
  await page.getByRole('textbox', { name: 'Short bio' }).fill(profile.bio);
  await page.getByRole('textbox', { name: 'Location' }).fill(profile.location);
  await page.getByRole('textbox', { name: 'Collecting interests' }).fill('Soviet models\nАвтобусы');
  await expect(page.getByRole('textbox', { name: 'Public links' })).toHaveCount(0);
  for (const field of ['Public handle', 'Display name', 'Biography', 'Location', 'Interests']) {
    await page.getByRole('checkbox', { name: field, exact: true }).check();
  }
  await page.getByRole('checkbox', { name: /I voluntarily consent to publication/u }).check();
  await page.getByRole('button', { name: 'Create public profile' }).click();
  await expect(page.getByText('Your public profile was saved.')).toBeVisible();
  await expect(page.locator('app-account-nav a')).toHaveCount(4);
  await expect(page.locator('.utility-navigation a[href$="/community"]')).toHaveCount(1);
  await expect(page.getByRole('textbox', { name: 'Public handle' })).toHaveAttribute(
    'readonly',
    '',
  );
  await page.getByRole('textbox', { name: 'Short bio' }).fill('An edited public biography.');
  await page.getByRole('checkbox', { name: /I voluntarily consent to publication/u }).check();
  await page.getByRole('button', { name: 'Save profile' }).click();
  await expect.poll(() => mutations).toBe(2);
  for (const viewport of [
    { width: 360, height: 800 },
    { width: 768, height: 900 },
    { width: 1280, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
  }
  await expectNoSeriousAxeViolations(page);
});

for (const [origin, locale] of [
  [englishOrigin, 'en'],
  [russianOrigin, 'ru'],
] as const) {
  test('optional setup after verification can be postponed in ' + locale, async ({ page }) => {
    await mockSharedAuthenticatedApis(page);
    await mockAnonymousSession(page);
    let writes = 0;
    await page.route('**/api/v1/auth/verify-email', (route) =>
      route.fulfill(json({ code: 'AUTH_EMAIL_VERIFIED' })),
    );
    await page.route('**/api/v1/auth/login', (route) =>
      route.fulfill(
        json({
          id: 'new-owner',
          email: 'new-owner@example.test',
          preferred_locale: locale,
          status: 'active',
          default_collection_id: 'synthetic-collection',
        }),
      ),
    );
    await page.route('**/api/v1/public-profile', async (route) => {
      if (route.request().method() !== 'GET') writes += 1;
      await route.fulfill(json({ detail: { code: 'PUBLIC_PROFILE_NOT_FOUND' } }, 404));
    });
    await page.route('**/api/v1/account/profile', (route) =>
      route.fulfill(json({ email: 'new-owner@example.test', account_name: null })),
    );
    await page.route('**/api/v1/wishlist*', (route) => route.fulfill(json({ total: 0 })));
    await page.goto(origin + '/verify-email?token=synthetic-link-from-email&returnUrl=%2Faccount');
    await page.locator('.auth-card button[type=submit]').click();
    await page.locator('.verification-result a').click();
    await page.locator('#email').fill('new-owner@example.test');
    await page.locator('#password').fill('synthetic-password');
    await page.locator('.auth-card button[type=submit]').click();
    const dialog = page.locator('app-confirm-action dialog');
    await expect(dialog).toContainText(
      locale === 'ru' ? 'Публичный профиль необязателен' : 'A public profile is optional',
    );
    await expectNoOverflow(page);
    await dialog.locator('.cancel').click();
    await expect(dialog).toContainText(
      locale === 'ru' ? 'Продолжить без публичного профиля?' : 'Continue without a public profile?',
    );
    await dialog.locator('.confirm').click();
    await expect(page).toHaveURL(origin + '/account');
    await expect(page.locator('.profile-reminder')).toContainText(
      locale === 'ru'
        ? '«Настройки» → «Создать публичный профиль»'
        : 'Settings → Create public profile',
    );
    await expect(page.locator('app-account-nav a')).toHaveCount(3);
    await page.locator('.user-zone > button').click();
    await expect(page.locator('.user-menu a, .user-menu button')).toHaveCount(2);
    await expectNoOverflow(page);
    expect(writes).toBe(0);
  });
}

test('anonymous RU route requests sign-in before loading a collector profile', async ({ page }) => {
  await mockAnonymousSession(page);
  let profileRequests = 0;
  await page.route('**/api/v1/public-profiles/**', async (route) => {
    profileRequests += 1;
    await route.abort();
  });
  await page.goto(russianOrigin + '/u/collector-43');
  await expect(page).toHaveURL(russianOrigin + '/login?returnUrl=%2Fu%2Fcollector-43');
  expect(profileRequests).toBe(0);
});

test('active collector sees only the public RU identity and shared collections', async ({
  page,
}) => {
  await mockAuthenticatedSession(page);
  await page.route('**/api/v1/public-profiles/collector-43/content*', (route) =>
    route.fulfill(json(publicContent)),
  );
  await page.route('**/api/v1/public-profiles/collector-43/exchange-offers*', (route) =>
    route.fulfill(json({ items: [], total: 0, next_cursor: null })),
  );
  await page.route('**/api/v1/public-profiles/collector-43/posts*', (route) =>
    route.fulfill(json({ items: [publicProfilePost], next_cursor: null })),
  );
  await page.route('**/api/v1/public-profiles/collector-43', (route) =>
    route.fulfill(
      json({
        handle: profile.handle,
        display_name: profile.display_name,
        bio: profile.bio,
        location: profile.location,
        interests: profile.interests,
        links: profile.links,
        joined_at: profile.joined_at,
      }),
    ),
  );
  await page.route(
    '**/api/v1/public-profiles/collector-43/collections/public-numbered-models**',
    (route) =>
      route.fulfill(
        json({
          slug: 'public-numbered-models',
          name: 'Public Numbered Models',
          description: 'Only explicitly public models.',
          owner: { handle: profile.handle, display_name: profile.display_name },
          items: [publicItem],
          page: 1,
          page_size: 24,
          total: 1,
        }),
      ),
  );
  await page.route(
    `**/api/v1/public-profiles/collector-43/items/${publicItem.public_id}`,
    (route) =>
      route.fulfill(
        json({
          ...publicItem,
          owner: { handle: profile.handle, display_name: profile.display_name },
        }),
      ),
  );
  await page.route(
    `**/api/v1/public-profiles/collector-43/items/${publicItem.public_id}/exchange-offer`,
    (route) => route.fulfill({ status: 404, contentType: 'application/json', body: '{}' }),
  );

  await page.goto(`${russianOrigin}/u/collector-43`);
  await expect(page.getByRole('heading', { name: profile.display_name })).toBeVisible();
  await expect(page.locator('.profile-identity .ui-eyebrow')).toBeHidden();
  await expect(page.getByText('@collector-43').first()).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Интересы в коллекционировании' })).toBeVisible();
  await expect(page.locator('a[href="https://example.com/collector"]')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Публикации' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await expect(page.getByText('A public collector journal entry.')).toBeVisible();
  await page.getByRole('button', { name: 'Коллекция', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Публичные коллекции' })).toBeVisible();
  await expect(page.getByText('Public Numbered Models')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Публичные модели' })).toBeVisible();
  await expect(page.getByText('Standalone public model')).toBeVisible();
  await expect(page.getByText('private-owner@example.com')).toHaveCount(0);
  await expect(page.getByText('Secret model')).toHaveCount(0);
  await expect(page.getByText('Share-only private shelf')).toHaveCount(0);
  await expectNoOverflow(page);
  await expectNoSeriousAxeViolations(page);
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
  }

  await page.getByRole('link', { name: /Public Numbered Models/u }).click();
  await expect(page.getByRole('heading', { name: 'Public Numbered Models' })).toBeVisible();
  await page.goto(`${russianOrigin}/u/collector-43`);
  await page.getByRole('button', { name: 'Коллекция', exact: true }).click();
  await page.getByRole('link', { name: /Standalone public model/u }).click();
  await expect(page.getByRole('heading', { name: 'Standalone public model' })).toBeVisible();
  await expect(page.getByText('Private parent shelf')).toHaveCount(0);
});

const publicItem = {
  public_id: '30000000-0000-4000-8000-000000000041',
  name: 'Standalone public model',
  description: null,
  vehicle_type: null,
  prototype_brand: 'Москвич',
  prototype_model: '408',
  model_manufacturer: 'Тантал',
  model_number: 'A1',
  article_number: null,
  series: 'Numbered',
  scale: '1:43',
  colour: null,
  colour_hex: null,
  production_date: null,
  condition: null,
  catalogue: null,
  collection: null,
};

const publicProfilePost = {
  id: '97000000-0000-4000-8000-000000000041',
  author: { state: 'active', handle: profile.handle, display_name: profile.display_name },
  body: 'A public collector journal entry.',
  audience: 'public',
  created_at: '2026-10-10T08:00:00Z',
  updated_at: '2026-10-10T08:00:00Z',
  edited_at: null,
  linked_objects: [],
  media: [],
  reaction_count: 1,
  comment_count: 0,
  viewer_reacted: false,
  viewer_saved: false,
  is_owner: false,
};

const publicContent = {
  collections: [
    {
      slug: 'public-numbered-models',
      name: 'Public Numbered Models',
      description: 'Only explicitly public models.',
      public_item_count: 1,
      hero_image: null,
    },
  ],
  collections_page: 1,
  collections_page_size: 6,
  collections_total: 1,
  items: [publicItem],
  items_page: 1,
  items_page_size: 12,
  items_total: 1,
};

async function mockAuthenticatedSession(page: Page): Promise<void> {
  await mockSharedAuthenticatedApis(page);
  await page.route('**/api/v1/runtime-capabilities', (route) =>
    route.fulfill(json({ messaging_exchange_enabled: false, community_network_enabled: true })),
  );
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'profile-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '10000000-0000-4000-8000-000000000041',
        email: 'private-owner@example.com',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '20000000-0000-4000-8000-000000000041',
        default_collection_name: 'Private collection',
        is_catalogue_reviewer: false,
      }),
    ),
  );
}

async function mockAnonymousSession(page: Page): Promise<void> {
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: error('AUTH_SESSION_EXPIRED'),
    }),
  );
  await page.route('**/api/v1/runtime-capabilities', (route) =>
    route.fulfill(json({ messaging_exchange_enabled: false, community_network_enabled: true })),
  );
}

function json(body: unknown, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}

function error(code: string): string {
  return JSON.stringify({ detail: { code } });
}

async function expectNoOverflow(page: Page): Promise<void> {
  const dimensions = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
    offenders: [...document.querySelectorAll<HTMLElement>('*')]
      .filter(
        (element) =>
          element.getBoundingClientRect().right > document.documentElement.clientWidth + 1,
      )
      .slice(0, 5)
      .map((element) => ({
        className: element.className,
        right: element.getBoundingClientRect().right,
        tag: element.tagName,
        text: element.textContent?.trim().slice(0, 80),
      })),
  }));
  expect(dimensions.scrollWidth, JSON.stringify(dimensions.offenders)).toBeLessThanOrEqual(
    dimensions.clientWidth + 1,
  );
}

async function expectNoSeriousAxeViolations(page: Page): Promise<void> {
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    result.violations
      .filter((violation) => violation.impact === 'serious' || violation.impact === 'critical')
      .map((violation) => ({
        id: violation.id,
        targets: violation.nodes.map((node) => node.target),
      })),
  ).toEqual([]);
}
