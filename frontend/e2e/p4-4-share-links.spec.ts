import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const collectionId = '44000000-0000-4000-8000-000000000044';
const timestamp = '2026-09-19T10:00:00Z';
const token = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQ';
const item = {
  name: 'Shared VAZ-2101',
  description: 'Safe shared description',
  vehicle_type: 'Passenger car',
  prototype_brand: 'VAZ',
  prototype_model: '2101',
  model_manufacturer: 'Tantal',
  model_number: 'A9',
  article_number: null,
  series: null,
  scale: '1:43',
  colour: 'Red',
  colour_hex: null,
  production_date: null,
  condition: 'good',
  catalogue: null,
};

test('owner creates and revokes an unlisted live Collection link without publishing it', async ({
  page,
}) => {
  await mockSharedAuthenticatedApis(page);
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p4-4-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '40000000-0000-4000-8000-000000000044',
        email: 'share-owner@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'Private cabinet',
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill(
      json([
        {
          id: collectionId,
          name: 'Private cabinet',
          description: null,
          is_default: true,
          slug: 'private-cabinet',
          created_at: timestamp,
          updated_at: timestamp,
          archived_at: null,
          visibility: 'private',
          item_count: 1,
          duplicate_count: 0,
        },
      ]),
    ),
  );
  await page.route('**/api/v1/collections/*/items**', (route) =>
    route.fulfill(json({ items: [], page: 1, page_size: 24, total: 0 })),
  );
  await page.route('**/api/v1/collections/*/categories', (route) => route.fulfill(json([])));
  await page.route('**/api/v1/collections/*/characteristics', (route) => route.fulfill(json([])));

  let active = false;
  await page.route(`**/api/v1/share-links/collections/${collectionId}**`, async (route) => {
    const url = route.request().url();
    if (route.request().method() === 'POST' && url.endsWith('/revoke')) active = false;
    else if (route.request().method() === 'POST') active = true;
    await route.fulfill(
      json(
        {
          target_type: 'collection',
          active,
          token_hint: active ? token.slice(-8) : null,
          created_at: active ? timestamp : null,
          updated_at: active ? timestamp : null,
          ...(active && route.request().method() === 'POST' ? { share_path: `/s/${token}` } : {}),
        },
        active && route.request().method() === 'POST' ? 201 : 200,
      ),
    );
  });

  await page.goto(`${englishOrigin}/collections`);
  await page.getByText('Manage collections', { exact: true }).click();
  await page.getByRole('button', { name: 'Settings' }).click();
  const linkWarning = page.getByText(/the link also shows active items you add later/i);
  await expect(linkWarning).toBeVisible();
  await expect(linkWarning).toContainText(
    'Turning off the link does not hide content you have made public separately.',
  );
  await page.getByRole('button', { name: 'Create share link' }).click();
  await expect(page.getByLabel('Share URL')).toHaveValue(new RegExp(`/en/s/${token}$`));
  await expect(page.getByLabel('Visibility', { exact: true })).toHaveValue('private');
  for (const viewport of [
    { width: 390, height: 844 },
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
  }

  page.once('dialog', (dialog) => dialog.accept());
  await page.getByRole('button', { name: 'Revoke link' }).click();
  await expect(page.getByText('Link revoked.')).toBeVisible();
});

test('anonymous Collection and Item capability pages are safe, neutral, responsive, and accessible', async ({
  page,
}) => {
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({ status: 401, contentType: 'application/json', body: error('AUTH_REQUIRED') }),
  );
  let privateMediaRequests = 0;
  await page.route('**/api/v1/items/*/media**', async (route) => {
    privateMediaRequests += 1;
    await route.fulfill({
      status: 401,
      contentType: 'application/json',
      body: error('AUTH_REQUIRED'),
    });
  });
  await page.route(`**/api/v1/shared/${token}**`, (route) =>
    route.fulfill(
      json({
        target_type: 'collection',
        owner: null,
        collection: {
          name: 'Unlisted cabinet',
          description: null,
          items: [item],
          page: 1,
          page_size: 24,
          total: 1,
        },
        item: null,
      }),
    ),
  );

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/s/${token}`);
  await expect(page.getByText('Коллекция по ссылке')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Unlisted cabinet' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Сохранить', exact: true })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'В закладки', exact: true })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Убрать из закладок', exact: true })).toHaveCount(
    0,
  );
  await expect(page.getByText('PRIVATE NOTE')).toHaveCount(0);
  expect(privateMediaRequests).toBe(0);
  await expectNoOverflow(page);
  await expectNoSeriousAxeViolations(page);
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', /noindex/);
  await expect(page.locator('meta[name="referrer"]')).toHaveAttribute('content', 'no-referrer');
  for (const viewport of [
    { width: 768, height: 1024 },
    { width: 1440, height: 900 },
  ]) {
    await page.setViewportSize(viewport);
    await expectNoOverflow(page);
  }

  const itemToken = 'ZYXWVUTSRQPONMLKJIHGFEDCBA9876543210abcdefg';
  await page.route(`**/api/v1/shared/${itemToken}**`, (route) =>
    route.fulfill(
      json({
        target_type: 'item',
        owner: null,
        collection: null,
        item: { ...item, collection: null },
      }),
    ),
  );
  await page.goto(`${englishOrigin}/s/${itemToken}`);
  await expect(page.getByText('Shared item')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Save', exact: true })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Add to bookmarks', exact: true })).toHaveCount(0);
  await expect(
    page.getByRole('button', { name: 'Remove from bookmarks', exact: true }),
  ).toHaveCount(0);
  await expect(page.getByText('Private parent collection')).toHaveCount(0);

  const invalidToken = '0000000000000000000000000000000000000000000';
  await page.route(`**/api/v1/shared/${invalidToken}**`, (route) =>
    route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: error('SHARED_RESOURCE_NOT_FOUND'),
    }),
  );
  await page.goto(`${englishOrigin}/s/${invalidToken}`);
  await expect(
    page.getByRole('heading', { name: 'This link is no longer available' }),
  ).toBeVisible();
});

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
