import AxeBuilder from '@axe-core/playwright';
import { Browser, expect, Page, test, TestInfo } from '@playwright/test';

const origin = process.env['SMC_E2E_ORIGIN'] ?? 'http://127.0.0.1:14300/en';
const russianOrigin = process.env['SMC_E2E_RU_ORIGIN'] ?? 'http://127.0.0.1:14300/ru';
const userId = '10000000-0000-4000-8000-0000000000f1';
const collectionId = '20000000-0000-4000-8000-0000000000f1';

function json(body: unknown, status = 200) {
  return { status, contentType: 'application/json', body: JSON.stringify(body) };
}

async function mockFirstRun(
  page: Page,
  options: { items?: number; community?: boolean; exchange?: boolean } = {},
): Promise<void> {
  const items = options.items ?? 0;
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname;
    if (path.endsWith('/auth/csrf')) return route.fulfill(json({ code: 'ready' }));
    if (path.endsWith('/auth/me')) {
      return route.fulfill(
        json({
          id: userId,
          email: 'new-collector@example.test',
          preferred_locale: 'en',
          preferred_currency: 'EUR',
          status: 'active',
          default_collection_id: collectionId,
          default_collection_name: 'My Collection',
          is_catalogue_reviewer: false,
        }),
      );
    }
    if (path.endsWith('/runtime-capabilities')) {
      return route.fulfill(
        json({
          community_network_enabled: options.community ?? false,
          messaging_exchange_enabled: options.exchange ?? false,
        }),
      );
    }
    if (path.endsWith('/notifications/unread-count'))
      return route.fulfill(json({ unread_count: 0 }));
    if (path.endsWith('/direct-conversations/unread-count'))
      return route.fulfill(json({ unread_conversation_count: 0 }));
    if (path.endsWith('/moderation/capabilities'))
      return route.fulfill(json({ can_moderate_community: false }));
    if (path.endsWith('/collections')) {
      return route.fulfill(
        json([
          {
            id: collectionId,
            name: 'My Collection',
            description: null,
            is_default: true,
            slug: 'my-collection',
            archived_at: null,
            item_count: items,
            duplicate_count: 0,
            created_at: '2026-10-10T10:00:00Z',
            updated_at: '2026-10-10T10:00:00Z',
          },
        ]),
      );
    }
    if (path.endsWith('/tags')) return route.fulfill(json([]));
    if (path.endsWith('/search/items'))
      return route.fulfill(json({ items: [], page: 1, page_size: 12, total: items }));
    if (path.endsWith('/imports') || path.endsWith('/exports')) return route.fulfill(json([]));
    if (path.includes('/categories') || path.includes('/characteristics'))
      return route.fulfill(json([]));
    if (path.includes('/collections/') && path.endsWith('/items'))
      return route.fulfill(json({ items: [], page: 1, page_size: 24, total: 0 }));
    return route.fulfill(json({ detail: 'unmocked first-run fixture' }, 501));
  });
}

async function advanceToStart(page: Page): Promise<void> {
  const start = page.getByRole('button', { name: 'Start your collection' });
  const onboarding = page.locator('.onboarding');
  for (let step = 0; step < 8; step += 1) {
    if (await start.isVisible()) return;
    const continueButton = page.getByRole('button', { name: 'Continue' });
    await expect(continueButton).toBeVisible();
    const previousProgress = await onboarding.getAttribute('aria-label');
    await continueButton.dispatchEvent('click');
    await expect.poll(() => onboarding.getAttribute('aria-label')).not.toBe(previousProgress);
  }
  await expect(start).toBeVisible();
}

test.describe('first-run experience', () => {
  test('empty collector is welcomed, can skip, reload normally and reopen from Account', async ({
    page,
  }) => {
    await mockFirstRun(page);
    await page.goto(`${origin}/home`);
    await expect(page).toHaveURL(/\/home$/u);
    await expect(page.getByRole('heading', { name: 'New to OMA VERSTAS?' })).toBeVisible();

    const axe = await new AxeBuilder({ page }).analyze();
    expect(
      axe.violations.filter((violation) =>
        ['serious', 'critical'].includes(violation.impact ?? ''),
      ),
    ).toEqual([]);

    await page.getByRole('button', { name: 'Skip for now' }).click();
    await expect(page).toHaveURL(/\/home$/u);
    await page.reload();
    await expect(page).toHaveURL(/\/home$/u);

    await page.goto(`${origin}/account`);
    await page.getByRole('link', { name: 'Open introduction' }).click();
    await expect(page).toHaveURL(/\/getting-started$/u);
  });

  test('populated collector is never forced into onboarding', async ({ page }) => {
    await mockFirstRun(page, { items: 7 });
    await page.goto(`${origin}/home`);
    await expect(page).toHaveURL(/\/home$/u);
    await expect(page.getByRole('heading', { name: 'Home' })).toBeVisible();
  });

  test('capability-aware steps and both working start paths stay honest', async ({ page }) => {
    await mockFirstRun(page, { community: true, exchange: false });
    await page.goto(`${origin}/getting-started`);
    const onboarding = page.locator('.onboarding');
    await expect(onboarding.getByText('Community', { exact: true })).toBeAttached();
    await expect(onboarding.getByText('Exchange', { exact: true })).toHaveCount(0);

    await advanceToStart(page);
    await page.getByRole('button', { name: 'Start your collection' }).click();
    await expect(page.getByRole('link', { name: /Upload an existing collection/u })).toBeVisible();
    await page.getByRole('link', { name: /Upload an existing collection/u }).click();
    await expect(page).toHaveURL(/\/transfers\?gettingStarted=1$/u);
    await expect(page.getByRole('heading', { name: 'Import a model list' })).toBeVisible();
    await expect(
      page.getByText(
        'Excel (.xlsx), UTF-8 CSV (.csv), or a simple Word table (.docx). Maximum file size 20 MiB.',
      ),
    ).toBeVisible();

    await page.goto(`${origin}/getting-started`);
    await advanceToStart(page);
    await page.getByRole('button', { name: 'Start your collection' }).click();
    await page.getByRole('link', { name: /Create a collection from scratch/u }).click();
    await expect(page).toHaveURL((url) => {
      return (
        url.pathname.endsWith('/collections') && url.searchParams.get('collection') === collectionId
      );
    });
    await expect(page.getByRole('dialog', { name: 'Add an item' })).toBeVisible();
  });

  test('320 px dark onboarding keeps actions visible and has no horizontal overflow', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 320, height: 700 });
    await page.emulateMedia({ colorScheme: 'dark', reducedMotion: 'reduce' });
    await mockFirstRun(page);
    await page.goto(`${origin}/getting-started`);
    await expect(page.getByRole('button', { name: 'Continue' })).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);
  });

  test('reviewed media onboarding stays polished across locale, theme and viewport', async ({
    browser,
  }, testInfo) => {
    const variants = [
      { name: 'en-desktop-light', base: origin, width: 1440, height: 960, color: 'light' },
      { name: 'ru-tablet-light', base: russianOrigin, width: 820, height: 980, color: 'light' },
      { name: 'ru-mobile-dark', base: russianOrigin, width: 390, height: 844, color: 'dark' },
    ] as const;

    for (const variant of variants) {
      await verifyOnboardingVariant(browser, testInfo, variant);
    }
  });
});

async function verifyOnboardingVariant(
  browser: Browser,
  testInfo: TestInfo,
  variant: {
    name: string;
    base: string;
    width: number;
    height: number;
    color: 'light' | 'dark';
  },
): Promise<void> {
  const context = await browser.newContext({
    viewport: { width: variant.width, height: variant.height },
    colorScheme: variant.color,
    reducedMotion: 'reduce',
  });
  const page = await context.newPage();
  const consoleErrors: string[] = [];
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text());
  });
  await mockFirstRun(page, { community: true, exchange: true });
  await page.goto(`${variant.base}/getting-started`);
  await page.addStyleTag({
    content: '.skip-link:not(:focus-visible) { visibility: hidden !important; }',
  });

  for (let step = 1; step <= 6; step += 1) {
    await expect(page.locator('h1').first()).toBeVisible();
    if (step < 6) {
      await expect(page.getByRole('button', { name: /Continue|Продолжить/u })).toBeVisible();
    }
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);
    await page.screenshot({
      path: testInfo.outputPath(`${variant.name}-step-${step}.png`),
      fullPage: true,
    });
    if (step < 6) await page.getByRole('button', { name: /Continue|Продолжить/u }).click();
  }

  await page.getByRole('button', { name: /Start your collection|Начать свою коллекцию/u }).click();
  await expect(page.locator('.path-grid')).toBeVisible();
  await page.screenshot({
    path: testInfo.outputPath(`${variant.name}-path-choice.png`),
    fullPage: true,
  });
  expect(consoleErrors).toEqual([]);
  await context.close();
}
