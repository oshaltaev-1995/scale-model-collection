import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

test.beforeEach(async ({ page }) => mockSharedAuthenticatedApis(page));

async function mockAnonymousSession(page: Page, origin: string): Promise<void> {
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'browser-csrf', url: origin }]);
  await page.route('**/api/v1/auth/csrf', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"code":"AUTH_CSRF_READY"}',
    });
  });
  await page.route('**/api/v1/auth/me', async (route) => {
    await route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: '{"detail":{"code":"AUTH_SESSION_EXPIRED"}}',
    });
  });
}

test(
  'an anonymous session probe does not redirect public legal routes to login',
  { tag: '@web-release' },
  async ({ page }) => {
    const unauthorizedResponses: string[] = [];
    page.on('response', (response) => {
      if (response.status() === 401) unauthorizedResponses.push(response.url());
    });
    await mockAnonymousSession(page, englishOrigin);
    await page.route('**/api/v1/legal/configuration', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          operator_name: 'Test Operator',
          terms_version: '2026-11-17',
          privacy_policy_version: '2026-11-17',
          public_profile_consent_version: '2026-10-17',
          privacy_contact_email: 'privacy@omaverstas.com',
          rkn_notification_status: 'registry_included',
        }),
      }),
    );

    const sessionProbe = page.waitForResponse('**/api/v1/auth/me');
    await page.goto(`${englishOrigin}/contacts`);
    await sessionProbe;

    expect(unauthorizedResponses).toEqual([`${new URL(englishOrigin).origin}/api/v1/auth/me`]);
    await expect(page).toHaveURL(`${englishOrigin}/contacts`);
    await expect(
      page.getByRole('heading', { level: 1, name: 'Contacts & privacy requests' }),
    ).toBeVisible();
    await expect(page.getByRole('link', { name: 'support@omaverstas.com' })).toHaveAttribute(
      'href',
      'mailto:support@omaverstas.com',
    );
    await expect(page.getByRole('link', { name: 'privacy@omaverstas.com' })).toHaveAttribute(
      'href',
      'mailto:privacy@omaverstas.com',
    );
    await expect(page.getByRole('link', { name: '10-26-011557' })).toHaveAttribute(
      'href',
      'https://pd.rkn.gov.ru/operators-registry/operators-list/?id=10-26-011557',
    );
  },
);

test(
  'root locale chooser prefers an authenticated account and otherwise remembers a guest',
  { tag: '@web-release' },
  async ({ page }) => {
    const gateway = new URL(englishOrigin).origin;
    const scriptErrors: string[] = [];
    let rootCsp = '';
    page.on('console', (message) => {
      if (
        message.type() === 'error' &&
        /content security policy|refused to execute/iu.test(message.text())
      ) {
        scriptErrors.push(message.text());
      }
    });
    page.on('pageerror', (error) => scriptErrors.push(error.message));
    page.on('response', (response) => {
      if (response.url() === `${gateway}/`) {
        rootCsp = response.headers()['content-security-policy'] ?? '';
      }
    });
    await page.context().addCookies([{ name: 'smc-locale', value: 'en', url: gateway }]);
    // Keep the bootstrap response consistent with the authenticated identity fixture.
    await page.route('**/api/v1/auth/csrf', (route) =>
      route.fulfill({ json: { code: 'AUTH_CSRF_READY' } }),
    );
    await page.route('**/api/v1/auth/me', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 'owner-root-locale',
          email: 'root-locale@example.test',
          preferred_locale: 'ru',
          preferred_currency: 'RUB',
          status: 'active',
          default_collection_id: 'collection-root-locale',
          default_collection_name: 'Моя коллекция',
        }),
      }),
    );
    await page.route('**/api/v1/collections', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([
          {
            id: 'collection-root-locale',
            name: 'Моя коллекция',
            description: null,
            is_default: true,
            slug: 'moya-kollektsiya',
            created_at: '2026-08-28T10:00:00Z',
            updated_at: '2026-08-28T10:00:00Z',
            archived_at: null,
            item_count: 1,
            duplicate_count: 0,
          },
        ]),
      }),
    );
    await page.route('**/api/v1/search/items**', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: '{"items":[],"page":1,"page_size":12,"total":0}',
      }),
    );
    await page.route('**/api/v1/catalogue/progress', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: '{"items":[]}' }),
    );
    await page.route('**/api/v1/catalogue/items**', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: '{"items":[],"page":1,"page_size":6,"total":0}',
      }),
    );
    await page.route('**/api/v1/feed**', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: '{"items":[],"next_cursor":null}',
      }),
    );

    await page.goto(gateway);
    await expect(page).toHaveURL(`${russianOrigin}/`, { timeout: 15_000 });
    await expect(page).toHaveTitle('OMA VERSTAS — Каталог масштабных моделей автомобилей');
    expect(rootCsp).toContain("script-src 'self'");
    expect(cspDirective(rootCsp, 'script-src')).not.toContain("'unsafe-inline'");

    await page.unroute('**/api/v1/auth/me');
    await page.context().clearCookies();
    await page.context().addCookies([{ name: 'smc-locale', value: 'ru', url: gateway }]);
    await page.route('**/api/v1/auth/me', (route) =>
      route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: '{"detail":{"code":"AUTH_SESSION_EXPIRED"}}',
      }),
    );

    await page.goto(gateway);
    await expect(page).toHaveURL(`${russianOrigin}/`);
    await expect(page).toHaveTitle('OMA VERSTAS — Каталог масштабных моделей автомобилей');
    expect(scriptErrors).toEqual([]);
  },
);

test(
  'a confirmed guest keeps the selected language without requesting a private identity',
  { tag: '@web-release' },
  async ({ page }) => {
    const gateway = new URL(englishOrigin).origin;
    const profileRequests: string[] = [];
    await page.context().addCookies([{ name: 'smc-locale', value: 'ru', url: gateway }]);
    await page.route('**/api/v1/auth/csrf', (route) =>
      route.fulfill({ json: { code: 'AUTH_CSRF_READY' }, headers: { 'X-OMA-Guest': '1' } }),
    );
    page.on('request', (request) => {
      if (request.url() === `${gateway}/api/v1/auth/me`) profileRequests.push(request.url());
    });
    await page.goto(gateway);
    await expect(page).toHaveURL(`${russianOrigin}/`);
    await expect(page).toHaveTitle('OMA VERSTAS — Каталог масштабных моделей автомобилей');
    await expect(page.locator('.mila-footer')).toBeVisible();
    expect(profileRequests).toEqual([]);
  },
);

test(
  'English and Russian entrypoints load under the production CSP without browser errors',
  { tag: '@web-release' },
  async ({ page }) => {
    const scriptErrors: string[] = [];
    page.on('console', (message) => {
      if (
        message.type() === 'error' &&
        /content security policy|refused to execute/iu.test(message.text())
      ) {
        scriptErrors.push(message.text());
      }
    });
    page.on('pageerror', (error) => scriptErrors.push(error.message));
    await page.setExtraHTTPHeaders({ 'x-smc-production-csp': '1' });
    await page.unroute('**/api/v1/auth/me');
    await mockAnonymousSession(page, new URL(englishOrigin).origin);

    for (const [origin, title] of [
      [englishOrigin, 'OMA VERSTAS — Scale Model Car Catalogue'],
      [russianOrigin, 'OMA VERSTAS — Каталог масштабных моделей автомобилей'],
    ] as const) {
      const response = await page.goto(`${origin}/login`);
      const csp = response?.headers()['content-security-policy'] ?? '';
      expect(csp).toContain("script-src 'self'");
      expect(cspDirective(csp, 'script-src')).not.toContain("'unsafe-inline'");
      await expect(page).toHaveTitle(title);
    }

    expect(scriptErrors).toEqual([]);
  },
);

function cspDirective(policy: string, name: string): string {
  return (
    policy
      .split(';')
      .map((directive) => directive.trim())
      .find((directive) => directive.startsWith(`${name} `)) ?? ''
  );
}

async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const rootDimensions = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }));
  expect(rootDimensions.scrollWidth).toBeLessThanOrEqual(rootDimensions.clientWidth + 1);
}

test(
  'English login is mobile-safe and sends the CSRF header',
  { tag: '@web-release' },
  async ({ page }) => {
    const origin = englishOrigin;
    await mockAnonymousSession(page, origin);
    let csrfHeader = '';
    await page.route('**/api/v1/auth/login', async (route) => {
      csrfHeader = route.request().headers()['x-xsrf-token'] ?? '';
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: '51b932bb-0068-45ce-bf85-df2fc8a0a367',
          email: 'collector@example.com',
          preferred_locale: 'en',
          preferred_currency: 'EUR',
          status: 'active',
          default_collection_id: 'ba30ef72-aa56-44d9-8573-6eb634ff9743',
          default_collection_name: 'My Collection',
        }),
      });
    });
    const deferredRequests: string[] = [];
    page.on('request', (request) => {
      const path = new URL(request.url()).pathname;
      if (/^\/api\/v1\/(?:collections|feed)(?:\/|$)/u.test(path)) deferredRequests.push(path);
    });
    await page.route('**/api/v1/catalogue/items**', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: '{"items":[],"page":1,"page_size":6,"total":0}',
      }),
    );

    const sessionCheck = page.waitForResponse('**/api/v1/auth/me');
    await page.goto(`${origin}/login`);
    await sessionCheck;
    await page.unroute('**/api/v1/auth/me');
    await page.route('**/api/v1/auth/me', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: '51b932bb-0068-45ce-bf85-df2fc8a0a367',
          email: 'collector@example.com',
          preferred_locale: 'en',
          preferred_currency: 'EUR',
          status: 'active',
          default_collection_id: 'ba30ef72-aa56-44d9-8573-6eb634ff9743',
          default_collection_name: 'My Collection',
        }),
      }),
    );
    await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible();
    const signIn = page.getByRole('button', { name: 'Sign in' });
    await expect(signIn).toBeDisabled();
    await page.getByLabel('Email').fill('collector@example.com');
    await expect(signIn).toBeDisabled();
    const password = page.getByLabel('Password', { exact: true });
    await password.fill('x');
    await expect(signIn).toBeEnabled();
    await password.fill('');
    await expect(signIn).toBeDisabled();
    await password.evaluate((input: HTMLInputElement) => {
      input.value = 'a secure password for browser tests';
    });
    await expect(signIn).toBeEnabled();
    await signIn.click();
    await expect.poll(() => csrfHeader).toBe('browser-csrf');
    await expect(page).toHaveURL(`${origin}/`);
    await expect(page.getByRole('heading', { level: 1, name: 'OMA VERSTAS' })).toBeVisible();
    const mobileMenu = page.getByRole('button', { name: 'Open navigation' });
    await expect(mobileMenu).toBeVisible();
    // WebKit does not focus a button on touch. Exercise keyboard focus restoration.
    await mobileMenu.press('Enter');
    const navigation = page.getByRole('dialog', { name: 'Navigate' });
    await expect(navigation.getByRole('link', { name: 'Favourites' })).toBeVisible();
    await expect(navigation.getByRole('link', { name: 'Account' })).toHaveCount(0);
    await expect(navigation.getByRole('link', { name: 'Collections' })).toHaveCount(0);
    await expect(navigation.getByRole('link', { name: 'Management' })).toHaveCount(0);
    expect(deferredRequests).toEqual([]);
    await page.keyboard.press('Escape');
    await expect(navigation).toBeHidden();
    await expect(mobileMenu).toBeFocused();
    await page.getByRole('button', { name: 'Account', exact: true }).click();
    const account = page.locator('.user-menu');
    await expect(account.getByRole('link', { name: 'Settings' })).toHaveAttribute(
      'href',
      '/en/account',
    );
    await expect(account.getByRole('button', { name: 'Sign out' })).toBeVisible();
    await expect(account.locator('a,button')).toHaveCount(2);
    await expectNoHorizontalOverflow(page);
    expect(
      await page.evaluate(() => ({
        localKeys: Object.keys(localStorage).sort(),
        sessionKeys: Object.keys(sessionStorage).sort(),
      })),
    ).toEqual({ localKeys: ['oma-verstas.locale', 'oma-verstas.theme'], sessionKeys: [] });
  },
);

test(
  'desktop login shows one language globe and preserves the current route',
  { tag: '@web-release' },
  async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    for (const [origin, label] of [
      [englishOrigin, 'Language'],
      [russianOrigin, 'Язык'],
    ]) {
      await mockAnonymousSession(page, origin);
      await page.goto(origin + '/login');
      const trigger = page.getByRole('button', { name: label, exact: true });
      await expect(trigger).toBeVisible();
      await expect(page.locator('.utility-account + .language-zone button')).toBeVisible();
      const choices = page.locator('#header-languages');
      await expect(choices).toBeHidden();
      await trigger.click();
      await expect(choices.locator('a')).toHaveText(['EN', 'RU']);
      await expect(choices.locator('a[lang="ru"]')).toHaveAttribute('href', '/ru/login');
      await page.keyboard.press('Escape');
      await expect(choices).toBeHidden();
      await expect(trigger).toBeFocused();
      await expectNoHorizontalOverflow(page);
    }
  },
);

test(
  'verification link hides the token and only posts after explicit confirmation',
  { tag: '@web-release' },
  async ({ page }) => {
    const origin = englishOrigin;
    const token = 'browser-token_+/=';
    await mockAnonymousSession(page, origin);
    let submittedToken = '';
    await page.route('**/api/v1/auth/verify-email', async (route) => {
      submittedToken = String((route.request().postDataJSON() as { token: string }).token);
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: '{"code":"AUTH_EMAIL_VERIFIED"}',
      });
    });

    await page.goto(`${origin}/verify-email?token=${encodeURIComponent(token)}`);
    const card = page.locator('.auth-card');
    const verify = card.getByRole('button', { name: 'Confirm email' });
    await expect(verify).toBeVisible();
    await expect(card.locator('input')).toHaveCount(0);
    expect(submittedToken).toBe('');
    await expect(verify).toBeEnabled();
    await verify.click();

    await expect.poll(() => submittedToken).toBe(token);
    await expect(page.getByText('Email verified. You can now sign in.')).toBeVisible();
    await expect(verify).toHaveCount(0);
    const login = card.getByRole('link', { name: 'Sign in', exact: true });
    await expect(login).toBeFocused();
    await login.click();
    await expect(page).toHaveURL(`${origin}/login`);
  },
);

test(
  'Russian local reset link resolves at its locale mount and preserves its token',
  { tag: '@web-release' },
  async ({ page }) => {
    const origin = russianOrigin;
    const token = 'reset-browser-token_+/=';
    await mockAnonymousSession(page, origin);
    let submitted: { token: string; password: string } | undefined;
    await page.route('**/api/v1/auth/reset-password', async (route) => {
      submitted = route.request().postDataJSON() as { token: string; password: string };
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: '{"code":"AUTH_PASSWORD_RESET"}',
      });
    });

    await page.goto(`${origin}/reset-password?token=${encodeURIComponent(token)}`);
    await expect(page.getByRole('heading', { name: 'Выберите новый пароль' })).toBeVisible();
    await expect(page.getByLabel('Защищённый токен')).toHaveValue(token);
    const reset = page.getByRole('button', { name: 'Обновить пароль' });
    await expect(reset).toBeDisabled();
    await page.getByLabel('Пароль', { exact: true }).fill('correct horse battery staple');
    await expect(reset).toBeEnabled();
    await reset.click();

    await expect
      .poll(() => submitted)
      .toEqual({
        token,
        password: 'correct horse battery staple',
      });
    await expect(page.getByText('Пароль обновлён. Войдите с новым паролем.')).toBeVisible();
  },
);

test('Quick Add is mobile-safe and switches between collection and duplicates', async ({
  page,
}) => {
  const origin = englishOrigin;
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'browser-csrf', url: origin }]);
  const collectionId = 'ba30ef72-aa56-44d9-8573-6eb634ff9743';
  await page.route('**/api/v1/auth/csrf', async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"code":"AUTH_CSRF_READY"}',
    }),
  );
  await page.route('**/api/v1/auth/me', async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: '51b932bb-0068-45ce-bf85-df2fc8a0a367',
        email: 'collector@example.com',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'My Collection',
      }),
    }),
  );
  await page.route('**/api/v1/collections', async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: collectionId,
          name: 'My Collection',
          description: null,
          is_default: true,
          slug: 'my-collection',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: 1,
          duplicate_count: 2,
        },
      ]),
    }),
  );
  await page.route('**/api/v1/collections/*/items**', async (route) => {
    const duplicate = route.request().url().includes('role=duplicate');
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: duplicate
          ? [
              {
                id: 'item-1',
                collection_id: collectionId,
                name: 'Reserve model',
                lifecycle_status: 'owned',
                holding_role: 'duplicate',
                model_manufacturer: null,
                scale: '1:43',
                condition: null,
                primary_media_id: 'media-card',
                primary_thumbnail_url:
                  'data:image/webp;base64,UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEAAUAmJaQAA3AA/v89WAAAAA==',
                primary_thumbnail_expires_at: '2026-08-23T12:01:00Z',
                display_image: {
                  source: 'personal',
                  media_id: 'media-card',
                  content_kind: 'personal_photo',
                  url: 'data:image/webp;base64,UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEAAUAmJaQAA3AA/v89WAAAAA==',
                  alt_text: 'Reserve model',
                  is_primary: true,
                },
                display_delivery_state: 'ready',
                personal_media_state: 'ready',
                personal_media_summary: { ready_count: 1, processing_count: 0, failed_count: 0 },
              },
              {
                id: 'item-2',
                collection_id: collectionId,
                name: 'Reserve model without photo',
                lifecycle_status: 'owned',
                holding_role: 'duplicate',
                model_manufacturer: null,
                scale: '1:43',
                condition: null,
                primary_media_id: null,
                primary_thumbnail_url: null,
                primary_thumbnail_expires_at: null,
                display_image: null,
                display_delivery_state: 'none',
                personal_media_state: 'none',
                personal_media_summary: { ready_count: 0, processing_count: 0, failed_count: 0 },
              },
            ]
          : [],
        page: 1,
        page_size: 24,
        total: duplicate ? 2 : 0,
      }),
    });
  });
  await page.route('**/api/v1/collections/*/categories', async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/collections/*/characteristics', async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.goto(`${origin}/collections`);
  await page.getByRole('button', { name: /^(Quick Add|Add manually)$/u }).click();
  await expect(page.getByRole('dialog', { name: 'Add an item' })).toBeVisible();
  await expect(page.getByLabel('Target collection')).toHaveValue(collectionId);
  await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click();
  await page.getByRole('tab', { name: /Duplicates/ }).click();
  await expect(
    page.getByRole('link', { name: 'Reserve model', exact: true }).first(),
  ).toBeVisible();
  const rowActions = page.getByLabel(/^More actions for /).first();
  await rowActions.click();
  await expect(page.getByRole('button', { name: 'Move to collection' })).toBeVisible();
  await rowActions.click();
  await page.getByRole('button', { name: 'Gallery' }).click();
  await expect(page.locator('.item-card')).toHaveCount(2);
  await expect(page.locator('.card-photo img')).toBeVisible();
  await expect(page.locator('.photo-placeholder')).toHaveCount(1);
  await expectNoHorizontalOverflow(page);
});

test(
  'Russian registration is localized and fits a representative phone viewport',
  { tag: '@web-release' },
  async ({ page }) => {
    const origin = russianOrigin;
    await mockAnonymousSession(page, origin);
    let registrationPayload: Record<string, unknown> = {};
    await page.route('**/api/v1/auth/register', async (route) => {
      registrationPayload = route.request().postDataJSON() as Record<string, unknown>;
      await route.fulfill({
        status: 202,
        contentType: 'application/json',
        body: '{"code":"AUTH_REGISTRATION_ACCEPTED"}',
      });
    });
    await page.goto(`${origin}/register`);

    await expect(page.getByRole('heading', { level: 1, name: 'Регистрация' })).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('lang', 'ru');
    await expect(page.locator('.auth-card select')).toHaveCount(0);
    await expect(page.getByLabel('Предпочитаемая валюта')).toHaveCount(0);
    const mailNote = page.getByText(
      'После регистрации мы отправим письмо для подтверждения адреса.',
    );
    const submitted = page.getByText(
      'Проверьте почту. Мы отправили письмо для подтверждения адреса.',
    );
    await expect(mailNote).toBeVisible();
    await expect(submitted).toHaveCount(0);
    const register = page.getByRole('button', { name: 'Создать аккаунт' });
    await expect(register).toBeDisabled();
    await page.getByLabel('Электронная почта').fill('new-collector@example.test');
    const password = page.getByLabel('Пароль', { exact: true });
    await password.fill('a secure password for registration');
    await expect(register).toBeDisabled();
    await page.locator('#accept-terms').check();
    await expect(register).toBeDisabled();
    await page.locator('#acknowledge-privacy').check();
    await expect(register).toBeEnabled();
    await password.fill('a'.repeat(13) + 'e\u0301');
    await expect(register).toBeDisabled();
    await password.fill('a secure password for registration');
    await register.click();
    await expect(submitted).toBeVisible();
    await expect(mailNote).toHaveCount(0);
    expect(registrationPayload).toEqual({
      email: 'new-collector@example.test',
      password: 'a secure password for registration',
      preferred_locale: 'ru',
      terms_version: '2026-11-17',
      accept_terms: true,
      privacy_policy_version: '2026-11-17',
      acknowledge_privacy_policy: true,
    });
    await expectNoHorizontalOverflow(page);
  },
);

test('Russian Phase 3 disposition and history labels are localized', async ({ page }) => {
  const origin = russianOrigin;
  const itemId = 'item-phase-3-ru';
  const collectionId = 'collection-phase-3-ru';
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'browser-csrf', url: origin }]);
  await page.route('**/api/v1/auth/csrf', async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{}' }),
  );
  await page.route('**/api/v1/auth/me', async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: 'owner-phase-3-ru',
        email: 'collector@example.com',
        preferred_locale: 'ru',
        preferred_currency: 'RUB',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'Моя коллекция',
      }),
    }),
  );
  for (const path of [
    `**/api/v1/items/${itemId}/characteristics`,
    `**/api/v1/items/${itemId}/valuations`,
    `**/api/v1/items/${itemId}/dispositions`,
    `**/api/v1/items/${itemId}/custom-events`,
    '**/api/v1/collections/*/categories',
    '**/api/v1/collections/*/characteristics',
  ]) {
    await page.route(path, async (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
    );
  }
  await page.route(`**/api/v1/items/${itemId}/acquisition`, async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: 'null' }),
  );
  await page.route(`**/api/v1/items/${itemId}/packaging`, async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route(`**/api/v1/items/${itemId}/timeline`, async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          kind: 'custom_event',
          source_id: 'voided-event-ru',
          event_type: 'other',
          date: { start: null, end: null, precision: 'unknown', display_text: null },
          status: 'voided',
          title: 'Архивная заметка',
          notes: null,
          amount: null,
          currency: null,
          created_at: '2026-08-28T10:00:00Z',
        },
      ]),
    }),
  );
  await page.route('**/api/v1/collections', async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: collectionId,
          name: 'Моя коллекция',
          description: null,
          is_default: true,
          slug: 'moya-kollektsiya',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: 1,
          duplicate_count: 0,
        },
      ]),
    }),
  );
  await page.route(`**/api/v1/items/${itemId}/media`, async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route(new RegExp(`/api/v1/items/${itemId}(?:\\?.*)?$`, 'u'), async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: itemId,
        collection_id: collectionId,
        name: 'Модель с историей',
        lifecycle_status: 'owned',
        holding_role: 'collection',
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
        category_id: null,
        description: null,
        private_notes: null,
        archived_at: null,
        deleted_at: null,
        purge_after: null,
      }),
    }),
  );

  await page.goto(`${origin}/items/${itemId}`);
  await expect(page.locator('html')).toHaveAttribute('lang', 'ru');
  await page.getByRole('button', { name: 'Дополнительные действия с моделью' }).click();
  await expect(page.getByRole('button', { name: 'Добавить событие' })).toBeVisible();
  await page.getByRole('button', { name: 'Убрать модель', exact: true }).click();
  const removal = page.getByRole('dialog', { name: 'Убрать модель' });
  await removal.getByRole('button', { name: 'Модель больше не у меня' }).click();
  await expect(removal.getByRole('button', { name: 'Продать' })).toBeVisible();
  await expect(removal.getByRole('button', { name: 'Обменять' })).toBeVisible();
  await expect(removal.getByRole('button', { name: 'Подарить' })).toBeVisible();
  await expect(removal.getByRole('button', { name: 'Отметить потерянной' })).toHaveCount(0);
  await expect(removal.getByRole('button', { name: 'Другое выбытие' })).toBeVisible();
  await removal.getByRole('button', { name: 'Закрыть' }).click();
  await expect(page.getByRole('link', { name: 'Моя коллекция' })).toBeVisible();
  const additional = page.locator('details.item-additional');
  await additional.locator('summary').click();
  await expect(additional.getByRole('heading', { name: 'Хронологическая история' })).toBeVisible();
  await expect(additional.getByText('Событие коллекционера')).toBeVisible();
  await expect(additional.getByText('Аннулировано')).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

test('locale switching preserves an item deep link, query state and user-entered data', async ({
  page,
}) => {
  const itemId = 'item-locale-preservation';
  const collectionId = 'collection-locale-preservation';
  const item = {
    id: itemId,
    collection_id: collectionId,
    name: 'Москвич 427',
    lifecycle_status: 'owned',
    holding_role: 'collection',
    vehicle_type: null,
    prototype_brand: null,
    prototype_model: null,
    model_manufacturer: 'Московский завод масштабных моделей',
    model_number: 'A2',
    article_number: 'АРТ-427',
    series: null,
    scale: '1:43',
    colour: 'Тёмно-зелёный',
    colour_hex: null,
    production_date: null,
    condition: 'excellent',
    category_id: null,
    description: 'Пользовательское описание остаётся без перевода.',
    private_notes: 'Личная заметка коллекционера.',
    archived_at: null,
    deleted_at: null,
    purge_after: null,
  };
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'browser-csrf', url: russianOrigin }]);
  await page.route('**/api/v1/auth/csrf', async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{}' }),
  );
  await page.route('**/api/v1/auth/me', async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: 'owner-locale',
        email: 'locale@example.com',
        preferred_locale: 'ru',
        preferred_currency: 'RUB',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'Моя коллекция',
      }),
    }),
  );
  let updatedLocale = '';
  await page.route('**/api/v1/auth/me/locale', async (route) => {
    updatedLocale = String(
      (route.request().postDataJSON() as { preferred_locale: string }).preferred_locale,
    );
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"code":"AUTH_LOCALE_UPDATED"}',
    });
  });
  await page.route(new RegExp(`/api/v1/items/${itemId}(?:\\?.*)?$`, 'u'), async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(item) }),
  );
  await page.route('**/api/v1/collections', async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: collectionId,
          name: 'Моя коллекция',
          description: null,
          is_default: true,
          slug: 'moya-kollektsiya',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: 1,
          duplicate_count: 0,
        },
      ]),
    }),
  );
  for (const path of [
    `**/api/v1/items/${itemId}/tags`,
    `**/api/v1/items/${itemId}/characteristics`,
    `**/api/v1/items/${itemId}/valuations`,
    `**/api/v1/items/${itemId}/dispositions`,
    `**/api/v1/items/${itemId}/custom-events`,
    `**/api/v1/items/${itemId}/timeline`,
    `**/api/v1/items/${itemId}/media`,
    '**/api/v1/collections/*/categories',
    '**/api/v1/collections/*/characteristics',
  ]) {
    await page.route(path, async (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
    );
  }
  await page.route(`**/api/v1/items/${itemId}/acquisition`, async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: 'null' }),
  );
  await page.route(`**/api/v1/items/${itemId}/packaging`, async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );

  await page.goto(`${russianOrigin}/items/${itemId}`);
  await expect(page).toHaveURL(new RegExp(`/ru/items/${itemId}$`));
  await expect(page.getByRole('heading', { name: item.name })).toBeVisible();
  await expect(page.getByText(item.description)).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Дополнительная информация' })).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole('heading', { name: item.name })).toBeVisible();

  await page.getByRole('button', { name: 'Меню' }).click();
  await page.getByRole('link', { name: 'EN', exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`/en/items/${itemId}$`));
  await expect.poll(() => updatedLocale).toBe('en');
  await expect(page.getByRole('heading', { name: item.name })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Additional information' })).toHaveCount(0);
  await expect(page.getByText(item.description)).toBeVisible();
  await page.getByRole('button', { name: 'Menu' }).click();
  await page.getByRole('link', { name: 'RU', exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`/ru/items/${itemId}$`));
  await expect(page.getByRole('heading', { name: item.name })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Сведения об этой модели' })).toHaveCount(0);
  await expect(page.getByText(item.description)).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

test('Phase 3 history and lifecycle remain explicit on a phone viewport', async ({ page }) => {
  const origin = englishOrigin;
  const collectionId = 'ba30ef72-aa56-44d9-8573-6eb634ff9743';
  const itemId = 'item-phase-3';
  const item = {
    id: itemId,
    collection_id: collectionId,
    name: 'Reserve history model',
    lifecycle_status: 'owned',
    holding_role: 'duplicate',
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
    category_id: null,
    description: null,
    private_notes: null,
    archived_at: null as string | null,
    deleted_at: null as string | null,
    purge_after: null as string | null,
  };
  const valuations: Record<string, unknown>[] = [];
  const customEvents: Record<string, unknown>[] = [];
  const dispositions: Record<string, unknown>[] = [];
  const browserErrors: string[] = [];

  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'browser-csrf', url: origin }]);
  page.on('dialog', (dialog) => void dialog.accept());
  page.on('console', (message) => {
    if (message.type() === 'error') {
      browserErrors.push(`${message.text()} (${message.location().url})`);
    }
  });
  page.on('pageerror', (error) => browserErrors.push(error.message));
  await page.route('**/api/v1/auth/csrf', async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{}' }),
  );
  await page.route('**/api/v1/auth/me', async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: 'owner-phase-3',
        email: 'collector@example.com',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'My Collection',
      }),
    }),
  );
  await page.route('**/api/v1/collections', async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: collectionId,
          name: 'My Collection',
          description: null,
          is_default: true,
          slug: 'my-collection',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: item.lifecycle_status === 'owned' && !item.archived_at ? 1 : 0,
          duplicate_count:
            item.lifecycle_status === 'owned' && item.holding_role === 'duplicate' ? 1 : 0,
        },
      ]),
    }),
  );
  await page.route('**/api/v1/collections/*/items**', async (route) => {
    const url = new URL(route.request().url());
    const view = url.searchParams.get('view');
    const role = url.searchParams.get('role');
    const included =
      (view === 'current' &&
        role === item.holding_role &&
        item.lifecycle_status === 'owned' &&
        !item.archived_at &&
        !item.deleted_at) ||
      (view === 'former' &&
        item.lifecycle_status !== 'owned' &&
        !item.archived_at &&
        !item.deleted_at) ||
      (view === 'archive' && Boolean(item.archived_at) && !item.deleted_at) ||
      (view === 'deleted' && Boolean(item.deleted_at));
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: included ? [item] : [],
        page: 1,
        page_size: 24,
        total: +included,
      }),
    });
  });
  await page.route('**/api/v1/collections/*/categories', async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/collections/*/characteristics', async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route(`**/api/v1/items/${itemId}/characteristics`, async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route(`**/api/v1/items/${itemId}/acquisition`, async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: 'null' }),
  );
  await page.route(`**/api/v1/items/${itemId}/packaging`, async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route(`**/api/v1/items/${itemId}/media`, async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route(`**/api/v1/items/${itemId}/valuations`, async (route) => {
    if (route.request().method() === 'POST') {
      const input = route.request().postDataJSON();
      for (const valuation of valuations) valuation['is_current'] = false;
      valuations.push({
        id: `valuation-phase-3-${valuations.length + 1}`,
        collection_item_id: itemId,
        ...input,
        supersedes_valuation_id: null,
        voided_at: null,
        void_reason: null,
        created_at: '2026-08-23T10:00:00Z',
        is_current: true,
      });
    }
    await route.fulfill({
      status: route.request().method() === 'POST' ? 201 : 200,
      contentType: 'application/json',
      body: JSON.stringify(route.request().method() === 'POST' ? valuations.at(-1) : valuations),
    });
  });
  await page.route(`**/api/v1/items/${itemId}/custom-events`, async (route) => {
    if (route.request().method() === 'POST') {
      const input = route.request().postDataJSON();
      customEvents.push({
        id: 'event-phase-3',
        collection_item_id: itemId,
        ...input,
        created_at: '2026-08-23T10:01:00Z',
        updated_at: '2026-08-23T10:01:00Z',
      });
    }
    await route.fulfill({
      status: route.request().method() === 'POST' ? 201 : 200,
      contentType: 'application/json',
      body: JSON.stringify(
        route.request().method() === 'POST' ? customEvents.at(-1) : customEvents,
      ),
    });
  });
  await page.route(`**/api/v1/items/${itemId}/dispositions`, async (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(dispositions),
    }),
  );
  await page.route(`**/api/v1/items/${itemId}/disposition`, async (route) => {
    const input = route.request().postDataJSON();
    item.lifecycle_status = 'sold';
    dispositions.push({
      id: 'disposition-phase-3',
      collection_item_id: itemId,
      ...input,
      prior_holding_role: 'duplicate',
      correction_of_id: null,
      voided_at: null,
      void_reason: null,
      created_at: '2026-08-23T10:02:00Z',
    });
    await route.fulfill({
      status: 201,
      contentType: 'application/json',
      body: JSON.stringify(dispositions[0]),
    });
  });
  await page.route(`**/api/v1/items/${itemId}/dispositions/*/void`, async (route) => {
    item.lifecycle_status = 'owned';
    item.archived_at = null;
    dispositions[0] = { ...dispositions[0], voided_at: '2026-08-23T10:03:00Z' };
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(dispositions[0]),
    });
  });
  await page.route(`**/api/v1/items/${itemId}/timeline`, async (route) => {
    const timeline = [
      ...valuations.map((valuation) => ({
        kind: 'valuation',
        source_id: valuation['id'],
        event_type: 'valuation',
        date: valuation['date'],
        status: 'active',
        title: null,
        notes: valuation['notes'],
        amount: valuation['amount'],
        currency: valuation['currency'],
        created_at: valuation['created_at'],
      })),
      ...customEvents.map((event) => ({
        kind: 'custom_event',
        source_id: event['id'],
        event_type: event['event_type'],
        date: event['date'],
        status: 'active',
        title: event['title'],
        notes: event['notes'],
        amount: null,
        currency: null,
        created_at: event['created_at'],
      })),
    ];
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(timeline),
    });
  });
  await page.route(`**/api/v1/items/${itemId}/archive`, async (route) => {
    item.archived_at = '2026-08-23T10:04:00Z';
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(item),
    });
  });
  await page.route(`**/api/v1/items/${itemId}/unarchive`, async (route) => {
    item.archived_at = null;
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(item),
    });
  });
  await page.route(`**/api/v1/items/${itemId}/soft-delete`, async (route) => {
    item.deleted_at = '2026-08-23T10:05:00Z';
    item.purge_after = '2099-09-22T10:05:00Z';
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(item),
    });
  });
  await page.route(`**/api/v1/items/${itemId}/restore`, async (route) => {
    item.deleted_at = null;
    item.purge_after = null;
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(item),
    });
  });
  await page.route(new RegExp(`/api/v1/items/${itemId}(?:\\?.*)?$`, 'u'), async (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(item) }),
  );

  await page.goto(`${origin}/items/${itemId}`);
  for (const amount of ['125.00', '150.00']) {
    await page.getByRole('button', { name: 'More item actions' }).click();
    await page.getByRole('button', { name: 'Add valuation' }).click();
    const valuationDialog = page.getByRole('dialog');
    await valuationDialog.getByLabel('Amount').fill(amount);
    await valuationDialog.getByLabel('Currency').fill('EUR');
    await valuationDialog.getByLabel('Start boundary').fill('2026-08-23');
    await valuationDialog.getByRole('button', { name: 'Add valuation' }).click();
    await expect(valuationDialog).toBeHidden();
  }
  const additional = page.locator('details.item-additional');
  await additional.locator('summary').click();
  await expect(additional.getByText('125 EUR', { exact: true })).toBeVisible();
  const newestValuation = additional.locator('.owner-timeline li').filter({ hasText: '150 EUR' });
  await expect(newestValuation.getByText('Current')).toBeVisible();

  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Add event', exact: true }).click();
  const eventDialog = page.getByRole('dialog');
  await eventDialog.getByLabel('Event type').selectOption('repair');
  await eventDialog.getByLabel('Start boundary').fill('2026-08-23');
  await eventDialog.getByLabel('Title (optional)').fill('Axle repaired');
  await eventDialog.getByRole('button', { name: 'Add history event' }).click();
  await expect(eventDialog).toBeHidden();
  await expect(additional.getByText('Axle repaired')).toBeVisible();

  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Remove model', exact: true }).click();
  await page.getByRole('button', { name: 'I no longer own this model' }).click();
  await page.getByRole('button', { name: 'Sell' }).click();
  const disposition = page.getByRole('dialog');
  await disposition.getByLabel('Start boundary').fill('2026-08-23');
  await disposition.getByRole('button', { name: 'Review and confirm disposition' }).click();
  await expect(page.getByText('Disposition recorded.')).toBeVisible({ timeout: 10_000 });
  await page.getByRole('link', { name: '← Collections', exact: true }).click();
  await page.getByRole('tab', { name: /Duplicates/ }).click();
  await expect(page.getByRole('link', { name: item.name })).toHaveCount(0);
  await page.getByRole('tab', { name: 'Former Items' }).click();
  await expect(page.getByRole('link', { name: item.name })).toBeVisible();
  await page.getByLabel(/^More actions for /).click();
  await page.getByRole('button', { name: 'Archive' }).click();
  await page.getByRole('tab', { name: 'Archive' }).click();
  await expect(page.getByRole('link', { name: item.name })).toBeVisible();
  await page.getByLabel(/^More actions for /).click();
  await page.getByRole('button', { name: 'Unarchive' }).click();
  await page.getByRole('tab', { name: 'Former Items' }).click();
  await page.getByRole('link', { name: item.name }).click();
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Void disposition' }).click();
  await page.getByLabel('Reason for correction').fill('Sale was cancelled');
  await page.getByRole('button', { name: 'Void disposition and restore ownership' }).click();
  await expect(page.getByText('Sold', { exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Remove model', exact: true }).click();
  const restoredRemoval = page.getByRole('dialog', { name: 'Remove model' });
  await restoredRemoval.getByRole('button', { name: 'I no longer own this model' }).click();
  await expect(restoredRemoval.getByRole('button', { name: 'Sell' })).toBeVisible();
  await restoredRemoval.getByRole('button', { name: 'Close' }).click();
  await page.getByRole('link', { name: '← Collections', exact: true }).click();
  await page.getByRole('tab', { name: /Duplicates/ }).click();
  await expect(page.getByRole('link', { name: item.name })).toBeVisible();

  item.lifecycle_status = 'sold';
  item.archived_at = '2026-08-23T10:06:00Z';
  await page.getByRole('tab', { name: 'Archive' }).click();
  await page.getByLabel(/^More actions for /).click();
  await page.getByRole('button', { name: 'Delete' }).click();
  await page.getByRole('tab', { name: 'Recently Deleted' }).click();
  await expect(page.getByRole('article').getByText(item.name)).toBeVisible({ timeout: 10_000 });
  await page.getByLabel(/^More actions for /).click();
  await page.getByRole('button', { name: 'Restore' }).click();
  await page.getByRole('tab', { name: 'Archive' }).click();
  await expect(page.getByRole('link', { name: item.name })).toBeVisible();
  await expectNoHorizontalOverflow(page);
  expect(browserErrors).toEqual([]);
});

test('private photo upload processes into a responsive item gallery', async ({ page }) => {
  const origin = englishOrigin;
  const itemId = 'item-phase-4';
  const collectionId = 'collection-phase-4';
  const mediaId = 'media-phase-4';
  let uploaded = false;
  let finalized = false;
  let mediaPolls = 0;
  let uploadedExactKey = false;
  let photoType: string | null = null;
  let primarySet = false;
  const runtimeErrors: string[] = [];

  page.on('pageerror', (error) => runtimeErrors.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error') {
      runtimeErrors.push(`${message.text()} (${message.location().url})`);
    }
  });
  await page.setViewportSize({ width: 360, height: 740 });

  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'browser-csrf', url: origin }]);
  page.on('dialog', (dialog) => void dialog.accept());
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: 'owner-phase-4',
        email: 'collector@example.com',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'My Collection',
      }),
    }),
  );
  for (const path of [
    `**/api/v1/items/${itemId}/characteristics`,
    `**/api/v1/items/${itemId}/valuations`,
    `**/api/v1/items/${itemId}/dispositions`,
    `**/api/v1/items/${itemId}/custom-events`,
    `**/api/v1/items/${itemId}/timeline`,
    '**/api/v1/collections/*/categories',
    '**/api/v1/collections/*/characteristics',
  ]) {
    await page.route(path, (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
    );
  }
  await page.route(`**/api/v1/items/${itemId}/acquisition`, (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: 'null' }),
  );
  await page.route(`**/api/v1/items/${itemId}/packaging`, (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  const collectionBody = [
    {
      id: collectionId,
      name: 'My Collection',
      description: null,
      is_default: true,
      slug: 'my-collection',
      created_at: '2026-08-23T10:00:00Z',
      updated_at: '2026-08-23T10:00:00Z',
      archived_at: null,
      item_count: 1,
      duplicate_count: 0,
    },
  ];
  for (const path of ['**/api/v1/collections', '**/api/v1/collections?**']) {
    await page.route(path, (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(collectionBody),
      }),
    );
  }
  await page.route(new RegExp(`/api/v1/items/${itemId}(?:\\?.*)?$`, 'u'), (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: itemId,
        collection_id: collectionId,
        name: 'Phone camera model',
        lifecycle_status: 'owned',
        holding_role: 'collection',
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
        category_id: null,
        description: null,
        private_notes: null,
        archived_at: null,
        deleted_at: null,
        purge_after: null,
        primary_media_id: null,
        primary_thumbnail_url: null,
        primary_thumbnail_expires_at: null,
      }),
    }),
  );
  await page.route(`**/api/v1/privacy/items/${itemId}/public-photos`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        collection_id: collectionId,
        image_mode: 'catalogue_only',
        effectively_public: false,
        selected_media_ids: [],
        cover_media_id: null,
        updated_at: '2026-08-23T10:00:00Z',
      }),
    }),
  );
  const mediaBody = () => ({
    id: mediaId,
    collection_item_id: itemId,
    original_filename: 'phone-photo.jpg',
    declared_media_type: 'image/jpeg',
    detected_media_type: finalized ? 'image/jpeg' : null,
    byte_size: 68,
    width: finalized ? 1 : null,
    height: finalized ? 1 : null,
    processing_status:
      finalized && mediaPolls > 1 ? 'ready' : finalized ? 'processing' : 'awaiting_upload',
    error_code: null,
    photo_type: photoType,
    sort_order: 0,
    is_primary: finalized && mediaPolls > 1 && primarySet,
    upload_expires_at: '2026-08-24T00:00:00Z',
    derivatives:
      finalized && mediaPolls > 1
        ? ['thumbnail', 'gallery', 'detail'].map((kind) => ({
            kind,
            media_type: 'image/webp',
            byte_size: 68,
            width: 1,
            height: 1,
            url: `${origin}/private-test-image.webp?grant=short-lived`,
            url_expires_at: '2026-08-23T12:01:00Z',
          }))
        : [],
  });
  await page.route(`**/api/v1/items/${itemId}/media`, async (route) => {
    if (finalized) mediaPolls += 1;
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(uploaded ? [mediaBody()] : []),
    });
  });
  await page.route(`**/api/v1/items/${itemId}/media/upload-intent`, (route) =>
    route.fulfill({
      status: 201,
      contentType: 'application/json',
      body: JSON.stringify({
        media: mediaBody(),
        upload: {
          url: 'https://storage.test/private-upload',
          fields: { key: `quarantine/owner-phase-4/${mediaId}/upload`, policy: 'signed' },
          expires_at: '2026-08-23T12:05:00Z',
          maximum_bytes: 20 * 1024 * 1024,
        },
      }),
    }),
  );
  await page.route('https://storage.test/private-upload', async (route) => {
    uploadedExactKey =
      route.request().method() === 'POST' &&
      (route.request().postData() ?? '').includes(`quarantine/owner-phase-4/${mediaId}/upload`);
    uploaded = true;
    await route.fulfill({
      status: 204,
      headers: { 'access-control-allow-origin': new URL(origin).origin },
      body: '',
    });
  });
  await page.route(`**/api/v1/media/${mediaId}/finalize`, (route) => {
    finalized = true;
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(mediaBody()),
    });
  });
  await page.route(`**/api/v1/media/${mediaId}/read-grant**`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        media_id: mediaId,
        kind: 'detail',
        url: `${origin}/private-test-image.webp?grant=refreshed`,
        expires_at: '2026-08-23T12:01:00Z',
      }),
    }),
  );
  await page.route(`**/api/v1/media/${mediaId}/type`, async (route) => {
    photoType = String((route.request().postDataJSON() as { photo_type: string }).photo_type);
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(mediaBody()),
    });
  });
  await page.route(`**/api/v1/media/${mediaId}/primary`, async (route) => {
    primarySet = true;
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(mediaBody()),
    });
  });
  await page.route(`**/api/v1/media/${mediaId}`, async (route) => {
    uploaded = false;
    await route.fulfill({ status: 204, body: '' });
  });
  await page.route('**/private-test-image.webp**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'image/webp',
      body: Buffer.from(
        'UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEAAUAmJaQAA3AA/v89WAAAAA==',
        'base64',
      ),
    }),
  );

  await page.goto(`${origin}/items/${itemId}`);
  await page.getByRole('button', { name: 'Add photo' }).click();
  await page.locator('input[type="file"]').setInputFiles({
    name: 'phone-photo.jpg',
    mimeType: 'image/jpeg',
    buffer: Buffer.from('/9j/2Q==', 'base64'),
  });
  await expect(
    page.locator('.manage-placeholder').getByText('Processing', { exact: true }),
  ).toBeVisible();
  await expect(page.locator('.media-hero img')).toBeVisible();
  expect(uploadedExactKey).toBe(true);
  await expect(page.locator('.hero-thumbnail[aria-pressed="true"]')).toHaveCount(1);
  await page.getByRole('button', { name: 'Make photo 1 primary' }).click();
  await expect(page.getByText('Primary', { exact: true })).toBeVisible();
  await page.getByLabel('Photo 1 type').selectOption('front');
  await expect(page.getByLabel('Photo 1 type')).toHaveValue('front');
  for (const action of await page.locator('.media-actions button').all()) {
    const box = await action.boundingBox();
    expect(box?.width ?? 0).toBeGreaterThanOrEqual(44);
    expect(box?.height ?? 0).toBeGreaterThanOrEqual(44);
  }
  await expectNoHorizontalOverflow(page);
  await page.setViewportSize({ width: 412, height: 839 });
  await expectNoHorizontalOverflow(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  await expectNoHorizontalOverflow(page);
  await page.setViewportSize({ width: 360, height: 740 });
  await page.getByRole('button', { name: 'Delete photo' }).click();
  await page
    .locator('.photo-management')
    .getByRole('button', { name: 'Close', exact: true })
    .click();
  await expect(page.getByRole('group', { name: 'No personal or Catalogue image' })).toBeVisible();
  await expectNoHorizontalOverflow(page);
  await page.goto(`${russianOrigin}/items/${itemId}`);
  await page.getByRole('button', { name: 'Добавить фото' }).click();
  await expect(page.getByText('Добавить фотографии', { exact: true })).toBeVisible();
  await expectNoHorizontalOverflow(page);
  expect(runtimeErrors).toEqual([]);
});
