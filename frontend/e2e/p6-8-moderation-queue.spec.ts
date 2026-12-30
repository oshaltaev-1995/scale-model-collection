import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const reportId = '68000000-0000-4000-8000-000000000001';
const reportedAt = '2026-10-01T10:00:00Z';

test('site administrator reviews immutable evidence and records an explicit private decision', async ({
  page,
}) => {
  let resolved = false;
  let submitted: unknown = null;
  await mockModeration(page, () => resolved);
  await page.route(`**/api/v1/moderation/reports/${reportId}/resolve`, async (route) => {
    submitted = route.request().postDataJSON();
    resolved = true;
    await route.fulfill(json(report(true)));
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/moderation`);
  await expect(page.getByRole('heading', { name: 'Moderation' })).toBeVisible();
  await expect(page.getByText('Originally reported <script>plain text</script>')).toBeVisible();
  await expect(page.getByText('private-reporter@example.test')).toHaveCount(0);
  await page.getByRole('button', { name: 'Review report' }).click();
  await expect(page.getByRole('heading', { name: 'Reported content' })).toBeVisible();
  await expect(page.getByText('Current edited public text')).toBeVisible();
  await expect(page.locator('.evidence script')).toHaveCount(0);
  await page.getByLabel('Administrator note').fill('Private moderation context');
  await page.getByRole('button', { name: 'No action' }).click();

  await expect(page.getByText('The report decision was saved.')).toBeVisible();
  expect(submitted).toEqual({ outcome: 'no_action', note: 'Private moderation context' });
  await expect(page.getByText('Private moderation context')).toBeVisible();
  await expectNoOverflow(page);
  await expectNoSeriousAxeViolations(page);

  for (const viewport of [
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
  }
});

test('Russian moderation queue localizes unavailable evidence-only review', async ({ page }) => {
  await mockModeration(page, () => false, true);
  await page.goto(`${russianOrigin}/moderation`);
  await expect(page.getByRole('heading', { name: 'Модерация' })).toBeVisible();
  await expect(page.getByText('Текущее содержимое недоступно')).toBeVisible();
  await page.getByRole('button', { name: 'Рассмотреть жалобу' }).click();
  await expect(page.getByRole('button', { name: 'Удалить содержимое' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Без действий' })).toBeEnabled();
});

test('priority filters all pending reports server-side in both languages', async ({ page }) => {
  await mockModeration(page, () => false);
  for (const [locale, width, button, info] of [
    [russianOrigin, 320, 'Срочные', 'Какие жалобы считаются срочными'],
    [englishOrigin, 768, 'Priority', 'About priority reports'],
    [russianOrigin, 1280, 'Срочные', 'Какие жалобы считаются срочными'],
  ] as const) {
    await page.setViewportSize({ width, height: 850 });
    await page.goto(locale + '/moderation');
    await expect(page.locator('.report-card')).toBeVisible();
    const priority = page.getByRole('button', { name: button, exact: true });
    const request = page.waitForRequest((r) => {
      const url = new URL(r.url());
      return (
        url.pathname.endsWith('/moderation/reports') &&
        url.searchParams.get('status') === 'priority'
      );
    });
    await priority.click();
    await request;
    await expect(priority).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator('.report-card')).toBeVisible();
    const help = page.getByRole('button', { name: info });
    await help.click();
    await expect(page.locator('.queue-tabs [role=note]')).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);
    await page.keyboard.press('Escape');
    await expect(help).toHaveAttribute('aria-expanded', 'false');
  }
});

async function mockModeration(
  page: Page,
  resolved: () => boolean,
  unavailable = false,
): Promise<void> {
  await page.route('**/health/live', (route) => route.fulfill({ status: 200, body: '{}' }));
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p6-8-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '68000000-0000-4000-8000-000000000002',
        email: 'private-admin@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '68000000-0000-4000-8000-000000000003',
        default_collection_name: 'Private shelf',
        is_site_admin: true,
      }),
    ),
  );
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill(json({ unread_count: 0 })),
  );
  await page.route('**/api/v1/moderation/capabilities', (route) =>
    route.fulfill(json({ can_moderate_community: true })),
  );
  await page.route(
    (url) => url.pathname.endsWith('/api/v1/moderation/reports'),
    (route) =>
      route.fulfill(
        json({
          reports: resolved() ? [] : [report(false, unavailable)],
          page: 1,
          page_size: 25,
          total: resolved() ? 0 : 1,
        }),
      ),
  );
  await page.route(`**/api/v1/moderation/reports/${reportId}`, (route) =>
    route.fulfill(json(report(resolved(), unavailable))),
  );
}

function report(isResolved: boolean, unavailable = false) {
  return {
    id: reportId,
    reason: 'harassment_or_abuse',
    details: 'Private reporter context',
    reported_body_snapshot: 'Originally reported <script>plain text</script>',
    reported_at: reportedAt,
    reporter_present: true,
    current_target: unavailable
      ? {
          state: 'unavailable',
          kind: 'root',
          body: null,
          edited_at: null,
          author: null,
          item_name: null,
          item_route: null,
        }
      : {
          state: 'available',
          kind: 'root',
          body: 'Current edited public text',
          edited_at: '2026-10-01T10:30:00Z',
          author: { handle: 'public-author', display_name: 'Public Author' },
          item_name: 'Public model',
          item_route: '/u/public-owner/items/68000000-0000-4000-8000-000000000004',
        },
    resolution: isResolved
      ? {
          outcome: 'no_action',
          note: 'Private moderation context',
          created_at: '2026-10-01T11:00:00Z',
        }
      : null,
    can_remove_content: !unavailable,
    author_restriction: null,
    can_restrict_author: true,
  };
}

function json(body: unknown) {
  return { status: 200, contentType: 'application/json', body: JSON.stringify(body) };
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
