import { expect, test } from '@playwright/test';

import { englishOrigin } from './environment';
import { capturePhase4, expectPhase4Accessible } from './phase4-review';

const collectorId = '10000000-0000-4000-8000-000000000034';
const reviewerId = '10000000-0000-4000-8000-000000000035';
const contributionId = '70000000-0000-4000-8000-000000000034';
const resultingItemId = '80000000-0000-4000-8000-000000000034';

test('collector proposal stays pending until a distinct reviewer approves it', async ({ page }) => {
  let activeRole: 'collector' | 'reviewer' = 'collector';
  let status: 'pending' | 'approved' = 'pending';
  let submitted = false;
  const collectionItemCatalogueId: string | null = null;

  const contribution = () => ({
    id: contributionId,
    contributor_user_id: collectorId,
    contribution_type: 'missing_item',
    target_catalogue_item_id: null,
    proposed: {
      manufacturer_name: 'Радон',
      name: 'Москвич-2141',
      scale_denominator: 43,
    },
    target_snapshot: null,
    explanation: 'The documented factory model is missing.',
    evidence_url: null,
    evidence_reference: 'Original packaging reference',
    status,
    reviewer_user_id: status === 'approved' ? reviewerId : null,
    reviewed_at: status === 'approved' ? '2026-09-01T12:00:00Z' : null,
    review_note: status === 'approved' ? 'Evidence reviewed.' : null,
    resulting_catalogue_item_id: status === 'approved' ? resultingItemId : null,
    created_at: '2026-09-01T10:00:00Z',
    updated_at: '2026-09-01T10:00:00Z',
    likely_matches: [],
  });
  const pageResult = (items: unknown[]) => ({ items, page: 1, page_size: 24, total: items.length });
  const json = (body: unknown, responseStatus = 200) => ({
    status: responseStatus,
    contentType: 'application/json',
    body: JSON.stringify(body),
  });

  await page.route('**/api/v1/**', (route) => route.fulfill(json({ detail: 'unmocked' }, 501)));
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p3-4-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: activeRole === 'reviewer' ? reviewerId : collectorId,
        email: `${activeRole}@example.test`,
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '20000000-0000-4000-8000-000000000034',
        default_collection_name: 'My Collection',
        is_catalogue_reviewer: activeRole === 'reviewer',
      }),
    ),
  );
  await page.route('**/api/v1/catalogue-contributions', async (route) => {
    if (route.request().method() === 'POST') {
      submitted = true;
      await route.fulfill(json(contribution(), 201));
      return;
    }
    await route.fulfill(
      json(pageResult(activeRole === 'collector' && submitted ? [contribution()] : [])),
    );
  });
  await page.route('**/api/v1/catalogue-contribution-reviews', (route) =>
    route.fulfill(
      json(
        pageResult(
          activeRole === 'reviewer' && submitted && status === 'pending' ? [contribution()] : [],
        ),
      ),
    ),
  );
  await page.route(
    `**/api/v1/catalogue-contribution-reviews/${contributionId}/approve`,
    (route) => {
      status = 'approved';
      return route.fulfill(json(contribution()));
    },
  );

  await page.goto(`${englishOrigin}/catalogue/contributions`);
  await page.getByLabel('Manufacturer').fill('Радон');
  await page.getByLabel('Model name').fill('Москвич-2141');
  await page
    .getByLabel('Why is this change needed?')
    .fill('The documented factory model is missing.');
  await page
    .getByLabel('Publication, packaging, or source reference')
    .fill('Original packaging reference');
  await page.getByRole('button', { name: 'Submit for review' }).click();
  await expect(page.getByText('Pending')).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 1000 });
  await expectPhase4Accessible(page);
  await capturePhase4(page, 'catalogue-contributions-desktop-final.png');
  expect(status).toBe('pending');
  expect(collectionItemCatalogueId).toBeNull();

  activeRole = 'reviewer';
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Review queue' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Москвич-2141' })).toBeVisible();
  await page.getByRole('button', { name: 'Approve' }).click();
  expect(status).toBe('approved');
  expect(collectionItemCatalogueId).toBeNull();

  activeRole = 'collector';
  await page.reload();
  await expect(page.getByText('Approved')).toBeVisible();
  await expect(page.getByText('Evidence reviewed.')).toBeVisible();
  expect(collectionItemCatalogueId).toBeNull();
});
