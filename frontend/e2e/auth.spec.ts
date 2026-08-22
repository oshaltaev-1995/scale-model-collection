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
  await expect(page).toHaveURL(/\/account$/);
  await expect(page.getByRole('heading', { name: 'You are securely signed in' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth),
  );
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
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
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth),
  );
});
