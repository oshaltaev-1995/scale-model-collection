import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';
import { expectPhase4Accessible } from './phase4-review';

const origin = englishOrigin;
const userId = '11111111-1111-4111-8111-111111111111';
const collectionId = '22222222-2222-4222-8222-222222222222';
const exportId = '44444444-4444-4444-8444-444444444444';

function exportJob(status: 'queued' | 'running' | 'ready' | 'failed' | 'expired', id = exportId) {
  return {
    id,
    scope: 'all',
    output_kind: 'readable_xlsx',
    locale: 'en',
    collection_id: null,
    status,
    snapshot_at: status === 'ready' ? '2026-08-23T12:00:00Z' : null,
    byte_size: status === 'ready' ? 8192 : null,
    sha256: status === 'ready' ? 'b'.repeat(64) : null,
    manifest: status === 'ready' ? { format_version: '1.0' } : {},
    warnings: [],
    error_code: status === 'failed' ? 'EXPORT_ORIGINAL_MISSING' : null,
    expires_at: status === 'ready' ? '2026-08-24T12:05:00Z' : null,
    created_at: '2026-08-23T12:00:00Z',
    updated_at: '2026-08-23T12:00:00Z',
  };
}

async function mockSession(page: Page, base = origin, locale = 'en'): Promise<void> {
  await mockSharedAuthenticatedApis(page);
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'phase6-csrf', url: base }]);
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"code":"ready"}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: userId,
        email: 'phase6@example.com',
        preferred_locale: locale,
        preferred_currency: locale === 'ru' ? 'RUB' : 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: locale === 'ru' ? 'Моя коллекция' : 'My Collection',
      }),
    }),
  );
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          id: collectionId,
          name: locale === 'ru' ? 'Моя коллекция' : 'My Collection',
          description: null,
          is_default: true,
          slug: locale === 'ru' ? 'моя-коллекция' : 'my-collection',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          archived_at: null,
          item_count: 0,
          duplicate_count: 0,
        },
      ]),
    }),
  );
  await page.route(`**/api/v1/collections/${collectionId}/categories`, (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route(`**/api/v1/collections/${collectionId}/characteristics`, (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
  await page.route('**/api/v1/restores**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
}

test('phone portable export supports all-data scope and a fresh private download grant', async ({
  page,
}) => {
  await mockSession(page);
  let exportState: 'queued' | 'ready' = 'queued';
  let exportPayload: Record<string, unknown> | null = null;
  let grantRequests = 0;
  await page.route('**/api/v1/exports**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.pathname.endsWith('/download-grant')) {
      grantRequests += 1;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          url: `${origin}/mock-private-export.zip`,
          expires_at: '2026-08-23T12:10:00Z',
          filename: 'collection-export.zip',
        }),
      });
      return;
    }
    if (request.method() === 'POST' && url.pathname.endsWith('/exports')) {
      exportPayload = request.postDataJSON() as Record<string, unknown>;
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify(exportJob('queued')),
      });
      return;
    }
    if (request.method() === 'GET' && url.pathname === `/api/v1/exports/${exportId}`) {
      exportState = 'ready';
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(exportJob('ready')),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(exportState === 'ready' ? [exportJob('ready')] : []),
    });
  });
  await page.route(`${origin}/mock-private-export.zip`, (route) =>
    route.fulfill({ status: 200, contentType: 'application/zip', body: 'private archive' }),
  );

  await page.goto(`${origin}/transfers`);
  await page.getByRole('button', { name: 'Export data' }).click();
  await page.getByRole('button', { name: 'Start background export' }).click();
  await expect(page.getByRole('button', { name: 'Download XLSX' })).toBeVisible();
  expect(exportPayload).toEqual({
    scope: 'all',
    collection_id: null,
    output_kind: 'readable_xlsx',
    locale: 'en',
  });
  await page.getByRole('button', { name: 'Download XLSX' }).click();
  await expect.poll(() => grantRequests).toBe(1);
});

test('account data export stays private, all-scope and accessible on mobile', async ({ page }) => {
  await mockSession(page);
  let payload: Record<string, unknown> | null = null;
  let ready = false;
  const accountJob = (status: 'queued' | 'ready') => ({
    ...exportJob(status),
    output_kind: 'account_data',
    manifest: status === 'ready' ? { format: 'account-data-export', version: '1.0' } : {},
  });
  await page.route('**/api/v1/exports**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (request.method() === 'POST' && url.pathname.endsWith('/exports')) {
      payload = request.postDataJSON() as Record<string, unknown>;
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify(accountJob('queued')),
      });
      return;
    }
    if (request.method() === 'GET' && url.pathname === `/api/v1/exports/${exportId}`) {
      ready = true;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(accountJob('ready')),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(ready ? [accountJob('ready')] : []),
    });
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${origin}/transfers`);
  await page.getByRole('button', { name: 'Export data' }).click();
  await page.getByRole('radio', { name: /One collection/ }).check();
  await page.getByRole('radio', { name: /Account data ZIP/ }).check();
  await expect(page.getByRole('radio', { name: /One collection/ })).toBeDisabled();
  await page.getByRole('button', { name: 'Start background export' }).click();
  await expect(page.getByRole('button', { name: 'Download account data' })).toBeVisible();
  expect(payload).toEqual({
    scope: 'all',
    collection_id: null,
    output_kind: 'account_data',
    locale: 'en',
  });
  await expectPhase4Accessible(page);
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
    .toBe(true);
});

test('phone portable export supports a selected collection and safe failed/expired states', async ({
  page,
}) => {
  await mockSession(page);
  let selectedPayload: Record<string, unknown> | null = null;
  const failedId = '55555555-5555-4555-8555-555555555555';
  const expiredId = '66666666-6666-4666-8666-666666666666';
  await page.route('**/api/v1/exports**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (request.method() === 'POST' && url.pathname.endsWith('/exports')) {
      selectedPayload = request.postDataJSON() as Record<string, unknown>;
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify(exportJob('failed')),
      });
      return;
    }
    if (request.method() === 'GET' && url.pathname === `/api/v1/exports/${exportId}`) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(exportJob('failed')),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([exportJob('failed', failedId), exportJob('expired', expiredId)]),
    });
  });

  await page.goto(`${origin}/transfers`);
  await page.getByRole('button', { name: 'Export data' }).click();
  await expect(page.getByText('Failed').first()).toBeVisible();
  await expect(page.getByText('Expired')).toBeVisible();
  await page.getByLabel('One collection (Wishlist excluded)').check();
  await page.getByRole('button', { name: 'Start background export' }).click();
  await expect
    .poll(() => selectedPayload)
    .toEqual({
      scope: 'collection',
      collection_id: collectionId,
      output_kind: 'readable_xlsx',
      locale: 'en',
    });
});

test('phone export history distinguishes load failure and resumes an active job', async ({
  page,
}) => {
  await mockSession(page);
  let detailRequests = 0;
  interface ExportListResponse {
    status: number;
    body: string;
  }
  const controlledResponse = () => {
    let markRequested!: () => void;
    let respond!: (value: ExportListResponse) => void;
    return {
      requested: new Promise<void>((resolve) => {
        markRequested = resolve;
      }),
      response: new Promise<ExportListResponse>((resolve) => {
        respond = resolve;
      }),
      markRequested,
      respond,
    };
  };
  const initialHistory = controlledResponse();
  const retryHistory = controlledResponse();
  let activeHistory = initialHistory;
  await page.route('**/api/v1/exports**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (request.method() === 'GET' && url.pathname === `/api/v1/exports/${exportId}`) {
      detailRequests += 1;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(exportJob('ready')),
      });
      return;
    }
    if (request.method() === 'GET' && url.pathname.endsWith('/exports')) {
      const history = activeHistory;
      history.markRequested();
      const response = await history.response;
      await route.fulfill({
        ...response,
        contentType: 'application/json',
      });
      return;
    }
    await route.fallback();
  });

  await page.goto(`${origin}/transfers`);
  await initialHistory.requested;
  await page.getByRole('button', { name: 'Export data' }).click();
  await expect(page.getByText('Loading export history…')).toBeVisible();
  initialHistory.respond({ status: 503, body: '{}' });
  await expect(page.getByText('Export history could not be loaded.')).toBeVisible();
  await expect(page.getByText('No export jobs yet.')).toHaveCount(0);
  activeHistory = retryHistory;
  await page.getByRole('button', { name: 'Retry' }).click();
  await retryHistory.requested;
  retryHistory.respond({ status: 200, body: JSON.stringify([exportJob('running')]) });
  await expect(page.getByRole('button', { name: 'Download XLSX' })).toBeVisible();
  await expect(page.getByText('Export history could not be loaded.')).toHaveCount(0);
  await expect.poll(() => detailRequests).toBeGreaterThan(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
  await page.setViewportSize({ width: 360, height: 800 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
  await page.setViewportSize({ width: 1280, height: 900 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
});

test('Russian phone transfer workspace offers export and recovery without an import tab', async ({
  page,
}) => {
  const ruOrigin = russianOrigin;
  await mockSession(page, ruOrigin, 'ru');
  await page.route('**/api/v1/exports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );

  await page.goto(ruOrigin + '/transfers');
  await expect(page.getByRole('heading', { name: 'Экспорт и резервные копии' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Импорт моделей' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Экспорт данных' }).click();
  await expect(page.getByRole('heading', { name: 'Экспорт данных' })).toBeVisible();
  await expect(page.getByText('Читаемая таблица XLSX', { exact: true })).toBeVisible();
  await expect(
    page.getByText('Полная / переносимая резервная копия ZIP', { exact: true }),
  ).toBeVisible();
  await expect(page.getByText('ZIP-архив данных аккаунта', { exact: true })).toBeVisible();
});
