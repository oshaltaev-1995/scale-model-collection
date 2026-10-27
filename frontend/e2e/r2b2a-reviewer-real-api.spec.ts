import { BrowserContext, expect, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const reviewerEmail = 'r2b2a-reviewer@example.com';
const password = 'bounded R2B2A browser passphrase';
const makerId = '72b2a000-0000-4000-8000-000000000003';
const seriesId = '72b2a000-0000-4000-8000-000000000004';
const itemId = '72b2a000-0000-4000-8000-000000000006';
const itemName = 'R2B2A Browser Fixture Model';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R2B2A_REAL_REVIEWER'] !== '1',
  'requires the guarded R2B.2A isolated real-API fixture',
);

test('real Reviewer session can inspect Catalogue media but server and UI deny mutations', async ({
  browser,
}) => {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
  try {
    await login(context);
    const me = await context.request.get(`${gatewayOrigin}/api/v1/auth/me`);
    expect(me.status()).toBe(200);
    expect(await me.json()).toMatchObject({
      is_catalogue_reviewer: true,
      is_owner_admin: false,
    });

    const decision = await unsafeJson(
      context,
      'PUT',
      `/api/v1/catalogue/review/illustrations/items/${itemId}/decision`,
      {
        expected_selection_fingerprint: '0'.repeat(64),
        decision: 'suitable',
        expected_item_lock_version: 1,
      },
    );
    expect(decision.status()).toBe(403);

    const publication = await unsafeJson(
      context,
      'POST',
      `/api/v1/catalogue/review/illustrations/items/${itemId}/publication/publish`,
      { expected_readiness_fingerprint: '0'.repeat(64) },
    );
    expect(publication.status()).toBe(403);

    const page = await context.newPage();
    await page.goto(
      `${englishOrigin}/catalogue/media-review?maker=${makerId}&series=${seriesId}&item=${itemId}`,
    );
    await expect(
      page.getByRole('heading', { level: 1, name: 'Illustration review' }),
    ).toBeVisible();
    await expect(page.getByRole('heading', { level: 2, name: itemName })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Upload a candidate image' })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Mark suitable' })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Require replacement' })).toHaveCount(0);
    await expect(page.getByRole('button', { name: /Publish complete cohort/u })).toHaveCount(0);
    await expectNoOverflow(page);

    await page.goto(
      `${russianOrigin}/catalogue/media-review?maker=${makerId}&series=${seriesId}&item=${itemId}`,
    );
    await expect(page.getByRole('heading', { level: 2, name: itemName })).toBeVisible();
    await expect(page.getByRole('button', { name: /Отметить как подходящую/u })).toHaveCount(0);
    await expectNoOverflow(page);
  } finally {
    await context.close();
  }
});

async function login(context: BrowserContext): Promise<void> {
  const csrf = await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`);
  expect(csrf.status()).toBe(200);
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === 'XSRF-TOKEN',
  )?.value;
  expect(token).toBeTruthy();
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: { Origin: gatewayOrigin, 'X-XSRF-TOKEN': token ?? '' },
    data: { email: reviewerEmail, password },
  });
  expect(response.status()).toBe(200);
}

async function unsafeJson(
  context: BrowserContext,
  method: 'POST' | 'PUT',
  path: string,
  data: unknown,
) {
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === 'XSRF-TOKEN',
  )?.value;
  expect(token).toBeTruthy();
  return context.request.fetch(`${gatewayOrigin}${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      Origin: gatewayOrigin,
      'X-XSRF-TOKEN': token ?? '',
    },
    data,
  });
}

async function expectNoOverflow(page: import('@playwright/test').Page): Promise<void> {
  const widths = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(widths.scroll).toBeLessThanOrEqual(widths.client + 1);
}
