import { expect, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';
import { expectPhase4Accessible } from './phase4-review';
import { captureR1CEvidence } from './r1c-evidence';

const ordinaryId = '10000000-0000-4000-8000-000000000034';
const reviewerId = '10000000-0000-4000-8000-000000000035';
const ownerId = '10000000-0000-4000-8000-000000000036';
const contributionId = '70000000-0000-4000-8000-000000000034';

test('R1C keeps historical contributions but removes collector authoring and reviewer approval', async ({
  page,
}) => {
  let activeRole: 'ordinary' | 'reviewer' | 'owner' = 'ordinary';
  let approvalCalls = 0;
  let createCalls = 0;
  const contribution = {
    id: contributionId,
    contributor_user_id: ordinaryId,
    contribution_type: 'correction',
    target_catalogue_item_id: '80000000-0000-4000-8000-000000000034',
    proposed: { name: 'Москвич-2141 documented edition' },
    target_snapshot: { name: 'Москвич-2141' },
    explanation: 'Retained historical evidence.',
    evidence_url: null,
    evidence_reference: 'Original packaging reference',
    status: 'pending',
    reviewer_user_id: null,
    reviewed_at: null,
    review_note: null,
    resulting_catalogue_item_id: null,
    resulting_catalogue_series_id: null,
    created_at: '2026-09-01T10:00:00Z',
    updated_at: '2026-09-01T10:00:00Z',
    likely_matches: [],
  };
  const pageResult = (items: unknown[]) => ({ items, page: 1, page_size: 24, total: items.length });
  const json = (body: unknown, responseStatus = 200) => ({
    status: responseStatus,
    contentType: 'application/json',
    body: JSON.stringify(body),
  });

  await page.route('**/api/v1/**', (route) => route.fulfill(json({ detail: 'unmocked' }, 501)));
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'r1c-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: activeRole === 'owner' ? ownerId : activeRole === 'reviewer' ? reviewerId : ordinaryId,
        email: `${activeRole}@example.test`,
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '20000000-0000-4000-8000-000000000034',
        default_collection_name: 'My Collection',
        is_catalogue_reviewer: activeRole === 'reviewer',
        is_owner_admin: activeRole === 'owner',
      }),
    ),
  );
  await page.route('**/api/v1/catalogue-contributions', async (route) => {
    if (route.request().method() === 'POST') {
      createCalls += 1;
      await route.fulfill(json({ detail: { code: 'ADMIN_FORBIDDEN' } }, 403));
      return;
    }
    await route.fulfill(json(pageResult(activeRole === 'ordinary' ? [contribution] : [])));
  });
  await page.route('**/api/v1/catalogue-contribution-reviews', (route) =>
    route.fulfill(json(pageResult(activeRole === 'ordinary' ? [] : [contribution]))),
  );
  await page.route(
    `**/api/v1/catalogue-contribution-reviews/${contributionId}/approve`,
    async (route) => {
      approvalCalls += 1;
      await route.fulfill(json({ ...contribution, status: 'approved' }));
    },
  );

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${englishOrigin}/catalogue/contributions`);
  await expect(
    page.getByRole('heading', { name: 'Historical Catalogue contributions' }),
  ).toBeVisible();
  await expect(page.getByText('Catalogue records are maintained by Owner Admins')).toBeVisible();
  await expect(page.locator('form')).toHaveCount(0);
  await expect(page.getByText('Москвич-2141 documented edition')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Approve' })).toHaveCount(0);
  await expect(
    page.locator('.app-sidebar .shell-navigation a[href*="catalogue/contributions"]'),
  ).toHaveCount(0);
  await expectPhase4Accessible(page);
  await captureR1CEvidence(page, 'ordinary-history-en-390.png');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );

  activeRole = 'reviewer';
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Review queue' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Reject' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Approve' })).toHaveCount(0);
  await captureR1CEvidence(page, 'reviewer-queue-en-390.png');
  expect(approvalCalls).toBe(0);

  activeRole = 'owner';
  await page.reload();
  await expect(page.getByRole('button', { name: 'Approve' })).toBeVisible();
  await page.getByRole('button', { name: 'Approve' }).click();
  expect(approvalCalls).toBe(1);
  expect(createCalls).toBe(0);

  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(`${russianOrigin}/catalogue/contributions`);
  await expect(page.locator('form')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Одобрить' })).toBeVisible();
  await captureR1CEvidence(page, 'owner-history-ru-320.png');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
});
