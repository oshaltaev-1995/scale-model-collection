import { expect, Page, test } from '@playwright/test';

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

async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const viewportWidth = await page.evaluate(() => document.documentElement.clientWidth);
  const overflowing = await page.locator('body *').evaluateAll(
    (elements, width) =>
      elements
        .map((element) => ({
          element: `${element.tagName.toLowerCase()}.${element.className}`,
          left: Math.round(element.getBoundingClientRect().left),
          right: Math.round(element.getBoundingClientRect().right),
        }))
        .filter((box) => box.left < 0 || box.right > width + 1),
    viewportWidth,
  );
  expect(overflowing).toEqual([]);
}

test('English login is mobile-safe and sends the CSRF header', async ({ page }) => {
  const origin = 'http://127.0.0.1:4200';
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
  await page.route('**/api/v1/collections', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: 'ba30ef72-aa56-44d9-8573-6eb634ff9743',
          name: 'My Collection',
          description: null,
          is_default: true,
          item_count: 0,
          duplicate_count: 0,
        },
      ]),
    });
  });
  await page.route('**/api/v1/collections/*/items**', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{"items":[],"page":1,"page_size":24,"total":0}',
    });
  });
  await page.route('**/api/v1/collections/*/categories', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
  });
  await page.route('**/api/v1/collections/*/characteristics', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
  });

  const sessionCheck = page.waitForResponse('**/api/v1/auth/me');
  await page.goto(`${origin}/login`);
  await sessionCheck;
  await expect(page.getByRole('heading', { name: 'Sign in to your collection' })).toBeVisible();
  await page.getByLabel('Email').fill('collector@example.com');
  await page.getByLabel('Password').fill('a secure password for browser tests');
  const signIn = page.getByRole('button', { name: 'Sign in' });
  await expect(signIn).toBeEnabled();
  await signIn.click();
  await expect.poll(() => csrfHeader).toBe('browser-csrf');
  await expect(page).toHaveURL(/\/collections$/);
  await expect(page.getByRole('heading', { name: 'My Collection' })).toBeVisible();
  await expectNoHorizontalOverflow(page);
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
});

test('Quick Add is mobile-safe and switches between collection and duplicates', async ({
  page,
}) => {
  const origin = 'http://127.0.0.1:4200';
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
              },
            ]
          : [],
        page: 1,
        page_size: 24,
        total: duplicate ? 1 : 0,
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
  await page.getByRole('button', { name: 'Quick Add' }).click();
  await expect(page.getByRole('dialog', { name: 'Add an item' })).toBeVisible();
  await expect(page.getByLabel('Target collection')).toHaveValue(collectionId);
  await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click();
  await page.getByRole('tab', { name: /Duplicates/ }).click();
  await expect(page.getByRole('link', { name: 'Reserve model' })).toBeVisible();
  await page.getByRole('button', { name: 'Gallery' }).click();
  await expect(page.locator('.item-card')).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

test('Russian registration is localized and fits a representative phone viewport', async ({
  page,
}) => {
  const origin = 'http://127.0.0.1:4201';
  await mockAnonymousSession(page, origin);
  await page.goto(`${origin}/register`);

  await expect(
    page.getByRole('heading', { name: 'Начните вести свою личную коллекцию' }),
  ).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('lang', 'ru');
  await expect(page.getByRole('button', { name: 'Создать аккаунт' })).toBeVisible();
  await expectNoHorizontalOverflow(page);
});
