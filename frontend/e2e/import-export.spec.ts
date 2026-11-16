import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';
import { capturePhase4, expectPhase4Accessible } from './phase4-review';

const origin = englishOrigin;
const userId = '11111111-1111-4111-8111-111111111111';
const collectionId = '22222222-2222-4222-8222-222222222222';
const importId = '33333333-3333-4333-8333-333333333333';
const exportId = '44444444-4444-4444-8444-444444444444';
const previewHash = 'a'.repeat(64);

function importJob(status: string, summary: Record<string, unknown> = {}) {
  const hasPersistedMapping = !['awaiting_upload', 'parsing', 'mapping_required'].includes(status);
  return {
    id: importId,
    target_collection_id: collectionId,
    filename: 'collection.xlsx',
    status,
    source_byte_size: 2048,
    source_format: 'xlsx',
    encoding: null,
    delimiter_mode: null,
    delimiter: null,
    sheets: [
      {
        source_format: 'xlsx',
        name: 'Models',
        visibility: 'visible',
        type: 'worksheet',
        rows: 4,
        columns: 3,
        formula_cells: 0,
        suggested_header_row: 2,
        context: [
          [
            { value: 'Collector inventory', formula: false },
            { value: null, formula: false },
            { value: null, formula: false },
          ],
          [
            { value: 'Name', formula: false },
            { value: 'Scale', formula: false },
            { value: 'Notes', formula: false },
          ],
        ],
      },
    ],
    selected_sheet: status === 'mapping_required' ? null : 'Models',
    header_row: status === 'mapping_required' ? null : 2,
    mapping: hasPersistedMapping
      ? {
          columns: [
            { column: 1, target: 'item.name' },
            { column: 2, target: 'item.scale' },
            { column: 3, target: 'custom-new:column-3' },
          ],
          category_values: {},
          new_characteristics: [
            {
              key: 'column-3',
              name: 'Collector note code',
              value_type: 'text',
              options: null,
            },
          ],
          default_currency: null,
          default_acquisition_type: 'purchase',
          default_packaging_status: null,
          skip_invalid_rows: false,
          catalogue_decisions: [],
        }
      : null,
    mapping_revision: hasPersistedMapping ? 1 : 0,
    approved_at: null,
    applied_at: status === 'completed' ? '2026-08-23T12:05:00Z' : null,
    summary,
    error_code: null,
    source_expires_at: '2026-08-30T12:00:00Z',
    created_at: '2026-08-23T12:00:00Z',
    updated_at: '2026-08-23T12:00:00Z',
  };
}

function csvImportJob(
  status: string,
  summary: Record<string, unknown> = {},
  errorCode: string | null = null,
) {
  const job = importJob(status, summary);
  return {
    ...job,
    filename: 'collection.csv',
    source_format: 'csv',
    encoding: 'utf-8-bom',
    delimiter_mode: 'auto',
    delimiter: 'semicolon',
    error_code: errorCode,
    sheets: [
      {
        source_format: 'csv',
        encoding: 'utf-8-bom',
        delimiter_mode: 'auto',
        delimiter: 'semicolon',
        name: 'CSV',
        visibility: 'visible',
        type: 'csv',
        rows: 121,
        columns: 2,
        formula_cells: 0,
        suggested_header_row: 1,
        context: [
          [
            { value: 'Name', formula: false },
            { value: 'Unknown long source heading that must be decided', formula: false },
          ],
        ],
      },
    ],
    selected_sheet: status === 'mapping_required' ? null : 'CSV',
    header_row: status === 'mapping_required' ? null : 1,
    mapping:
      job.mapping === null
        ? null
        : {
            ...job.mapping,
            columns: [
              { column: 1, target: 'item.name' },
              { column: 2, target: 'unresolved' },
            ],
            new_characteristics: [],
          },
  };
}

function tagImportJob(sourceFormat: 'xlsx' | 'csv', status: string) {
  const summary = {
    source_rows: 1,
    ready: 0,
    warning: 1,
    error: 0,
    skipped: 0,
    preview_hash: previewHash,
    tag_decisions: {
      existing: [
        {
          display_name: 'СССР',
          normalized_name: 'ссср',
          tag_id: '77777777-7777-4777-8777-777777777777',
          source_rows: [2],
        },
      ],
      planned_new: [
        { display_name: 'Restoration', normalized_name: 'restoration', source_rows: [2] },
      ],
      invalid: [],
      normalized_duplicates: [{ display_name: 'ссср', normalized_name: 'ссср', source_rows: [2] }],
      existing_count: 1,
      planned_new_count: 1,
      invalid_count: 0,
      normalized_duplicate_count: 1,
    },
    ...(status === 'completed'
      ? { applied: 1, tags_created: 1, tags_reused: 1, tag_assignments_created: 2 }
      : {}),
  };
  const job = sourceFormat === 'csv' ? csvImportJob(status, summary) : importJob(status, summary);
  return {
    ...job,
    filename: `tag-import.${sourceFormat}`,
    sheets: [
      {
        ...job.sheets[0],
        name: sourceFormat === 'csv' ? 'CSV' : 'Tags',
        rows: 2,
        columns: 2,
        suggested_header_row: 1,
        context: [
          [
            { value: 'Name', formula: false },
            { value: 'Tags', formula: false },
          ],
        ],
      },
    ],
    selected_sheet: sourceFormat === 'csv' ? 'CSV' : 'Tags',
    header_row: 1,
    mapping: {
      ...(job.mapping ?? {}),
      columns: [
        { column: 1, target: 'item.name' },
        { column: 2, target: 'tags' },
      ],
      category_values: {},
      new_characteristics: [],
      catalogue_decisions: [],
    },
    mapping_revision: 1,
  };
}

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

test('phone import maps a non-first header, previews normalized rows, and applies once', async ({
  page,
}) => {
  await mockSession(page);
  let mappedPayload: Record<string, unknown> | null = null;
  let approvedHash = '';
  let appliedHash = '';
  let importState = 'none';

  await page.route('https://storage.test/private-upload', (route) =>
    route.fulfill({ status: 204, body: '' }),
  );
  await page.route('**/api/v1/imports**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.pathname.endsWith('/preview')) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          rows: [
            {
              source_row_number: 3,
              status: 'ready',
              source: {
                cells: [
                  {
                    column: 1,
                    header: 'Name',
                    value: 'Physical model A',
                    formula: false,
                    target: 'item.name',
                  },
                  { column: 2, header: 'Scale', value: '43', formula: false, target: 'item.scale' },
                ],
              },
              normalized: { item: { name: 'Physical model A', scale: '1:43' } },
              issues: [],
            },
            {
              source_row_number: 4,
              status: 'ready',
              source: {
                cells: [
                  {
                    column: 1,
                    header: 'Name',
                    value: 'Physical model A',
                    formula: false,
                    target: 'item.name',
                  },
                  { column: 2, header: 'Scale', value: '43', formula: false, target: 'item.scale' },
                ],
              },
              normalized: { item: { name: 'Physical model A', scale: '1:43' } },
              issues: [],
            },
          ],
          page: 1,
          page_size: 25,
          total: 2,
          counts: {
            all: 2,
            attention: 0,
            errors: 0,
            warnings: 0,
            ready: 2,
            unlinked: 0,
            excluded: 0,
          },
        }),
      });
      return;
    }
    if (url.pathname.endsWith('/mapping')) {
      mappedPayload = request.postDataJSON() as Record<string, unknown>;
      importState = 'previewing';
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(importJob('previewing')),
      });
      return;
    }
    if (url.pathname.endsWith('/approve')) {
      approvedHash = (request.postDataJSON() as { preview_hash: string }).preview_hash;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          importJob('ready_to_apply', { source_rows: 2, ready: 2, preview_hash: previewHash }),
        ),
      });
      return;
    }
    if (url.pathname.endsWith('/apply')) {
      appliedHash = (request.postDataJSON() as { preview_hash: string }).preview_hash;
      importState = 'applying';
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          importJob('applying', { source_rows: 2, ready: 2, preview_hash: previewHash }),
        ),
      });
      return;
    }
    if (url.pathname.endsWith('/finalize')) {
      importState = 'parsing';
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(importJob('parsing')),
      });
      return;
    }
    if (request.method() === 'POST' && url.pathname.endsWith('/imports')) {
      importState = 'awaiting_upload';
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          job: importJob('awaiting_upload'),
          upload: {
            url: 'https://storage.test/private-upload',
            fields: { key: 'private' },
            expires_at: '2026-08-23T12:10:00Z',
            maximum_bytes: 20 * 1024 * 1024,
          },
        }),
      });
      return;
    }
    if (request.method() === 'GET' && url.pathname === `/api/v1/imports/${importId}`) {
      const response =
        importState === 'parsing'
          ? importJob('mapping_required')
          : importState === 'previewing'
            ? importJob('ready_to_apply', {
                source_rows: 2,
                ready: 2,
                warning: 0,
                error: 0,
                skipped: 0,
                preview_hash: previewHash,
              })
            : importJob('completed', {
                source_rows: 2,
                ready: 2,
                warning: 0,
                error: 0,
                skipped: 0,
                preview_hash: previewHash,
                applied: 2,
              });
      if (importState === 'parsing') importState = 'mapping_required';
      if (importState === 'previewing') importState = 'ready_to_apply';
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(response),
      });
      return;
    }
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
  });
  await page.route('**/api/v1/exports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );

  await page.goto(`${origin}/transfers`);
  await page.getByLabel('Choose a file').setInputFiles({
    name: 'collection.xlsx',
    mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    buffer: Buffer.from('mocked xlsx upload'),
  });
  await page.getByRole('button', { name: 'Read file', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Choose sheet and header' })).toBeVisible();
  await page.getByLabel('Header row').fill('2');
  await page.getByLabel('Header row').press('Tab');
  await expect(page.getByText('Name', { exact: true }).first()).toBeVisible();
  await page.setViewportSize({ width: 360, height: 780 });
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
    .toBe(true);
  await page.getByLabel('Target field').nth(2).selectOption('custom-new:column-3');
  await page.getByLabel('Characteristic name').fill('Collector note code');
  await page.getByLabel('Characteristic type').selectOption('text');
  await page.getByRole('button', { name: 'Review columns and rows', exact: true }).click();
  await expect(page.getByText('Ready to add').first()).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Review the rows' })).toBeVisible();
  await expect(page.getByText('Physical model A').first()).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 1000 });
  await expectPhase4Accessible(page);
  await capturePhase4(page, 'import-export-desktop.png');
  await page.setViewportSize({ width: 390, height: 844 });
  await capturePhase4(page, 'import-export-mobile.png');
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.locator('app-theme-selector [data-theme-choice="dark"]:visible').first().click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await capturePhase4(page, 'import-export-desktop-dark.png');
  await page.setViewportSize({ width: 390, height: 844 });
  await capturePhase4(page, 'import-export-mobile-dark.png');
  await page.getByLabel('I’ve checked these rows and want to add the models.').check();
  await page.getByRole('button', { name: 'Add models', exact: true }).click();
  await expect(page.getByRole('heading', { name: /^Added [0-9]+ models to /u })).toBeVisible();
  expect(mappedPayload).toMatchObject({
    sheet_name: 'Models',
    header_row: 2,
    columns: [
      { column: 1, target: 'item.name' },
      { column: 2, target: 'item.scale' },
      { column: 3, target: 'custom-new:column-3' },
    ],
    new_characteristics: [
      {
        key: 'column-3',
        name: 'Collector note code',
        value_type: 'text',
        options: null,
      },
    ],
  });
  expect(approvedHash).toBe(previewHash);
  expect(appliedHash).toBe(previewHash);
});

test('CSV selection freezes delimiter metadata and renders a localized terminal error', async ({
  page,
}) => {
  await mockSession(page);
  let intentPayload: Record<string, unknown> | null = null;
  const failed = csvImportJob('failed', {}, 'IMPORT_CSV_ENCODING');
  await page.route('https://storage.test/private-csv-upload', (route) =>
    route.fulfill({ status: 204, body: '' }),
  );
  await page.route('**/api/v1/imports**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (request.method() === 'POST' && url.pathname === '/api/v1/imports') {
      intentPayload = request.postDataJSON() as Record<string, unknown>;
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          job: csvImportJob('awaiting_upload'),
          upload: {
            url: 'https://storage.test/private-csv-upload',
            fields: { key: 'private-csv' },
            expires_at: '2026-08-23T12:10:00Z',
            maximum_bytes: 20 * 1024 * 1024,
          },
        }),
      });
      return;
    }
    if (url.pathname.endsWith('/finalize') || url.pathname.endsWith(`/${importId}`)) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(failed),
      });
      return;
    }
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
  });
  await page.route('**/api/v1/exports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );

  await page.goto(`${origin}/transfers`);
  await page.getByLabel('Choose a file').setInputFiles({
    name: 'collection.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from('Name;Scale\nМодель;1:43\n'),
  });
  await page.getByLabel('CSV delimiter').selectOption('semicolon');
  await page.getByRole('button', { name: 'Read file', exact: true }).click();

  await expect(page.getByText('CSV must use UTF-8 or UTF-8 with BOM.')).toBeVisible();
  await expect(page.getByText(/Encoding: utf-8-bom/)).toBeHidden();
  await page.getByText('Import details', { exact: true }).click();
  await expect(page.getByText(/Encoding: utf-8-bom/)).toBeVisible();
  expect(intentPayload).toEqual({
    target_collection_id: collectionId,
    filename: 'collection.csv',
    delimiter_mode: 'semicolon',
  });
});

test('CSV history exposes explicit unresolved decisions and preview pagination', async ({
  page,
}) => {
  await mockSession(page);
  let ready = csvImportJob('ready_to_apply', {
    source_rows: 120,
    ready: 118,
    warning: 2,
    error: 0,
    skipped: 0,
    duplicate_rows: 2,
    preview_hash: previewHash,
  });
  await page.route('**/api/v1/imports**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.pathname.endsWith('/preview')) {
      const requestedPage = Number(url.searchParams.get('page') ?? '1');
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          rows: [
            {
              source_row_number: requestedPage === 1 ? 2 : 52,
              status: requestedPage === 1 ? 'warning' : 'ready',
              source: { cells: [] },
              normalized: { item: { name: `Page ${requestedPage}` } },
              issues:
                requestedPage === 1
                  ? [{ code: 'DUPLICATE_NORMALIZED_ROW', blocking: false, source_rows: [2, 3] }]
                  : [],
            },
          ],
          page: requestedPage,
          page_size: 25,
          total: 120,
          counts: {
            all: 120,
            attention: 2,
            errors: 0,
            warnings: 2,
            ready: 118,
            unlinked: 0,
            excluded: 0,
          },
        }),
      });
      return;
    }
    if (request.method() === 'PUT' && url.pathname.endsWith('/mapping')) {
      ready = {
        ...ready,
        mapping: {
          ...ready.mapping,
          columns: [
            { column: 1, target: 'item.name' },
            { column: 2, target: 'ignore' },
          ],
        },
        mapping_revision: 2,
      };
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(ready),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(url.pathname.endsWith(`/${importId}`) ? ready : [ready]),
    });
  });
  await page.route('**/api/v1/exports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );

  await page.goto(`${origin}/transfers`);
  await page.getByRole('button', { name: /collection\.csv/ }).click();
  const unresolved = page.getByLabel('Target field').nth(1);
  await expect(unresolved).toHaveValue('unresolved');
  const targetValues = await unresolved
    .locator('option')
    .evaluateAll((options) => options.map((option) => (option as HTMLOptionElement).value));
  expect(targetValues).toEqual(
    expect.arrayContaining([
      'item.prototype_brand',
      'item.prototype_model',
      'item.series',
      'item.condition',
      'acquisition.type',
    ]),
  );
  await page.getByRole('button', { name: 'Review columns and rows', exact: true }).click();
  await expect(
    page.getByText('Choose a target or explicitly Ignore every source column.'),
  ).toBeVisible();
  await unresolved.selectOption('ignore');
  await expect(unresolved).toHaveValue('ignore');
  await expect(page.getByText('Page 1 of 5 · 120 rows')).toHaveCount(0);
  await page.getByRole('button', { name: 'Review columns and rows', exact: true }).click();
  await expect(page.getByText('Exact normalized duplicate rows are marked below.')).toBeVisible();
  await expect(page.getByText('Page 1 of 5 · 120 rows')).toBeVisible();
  await page.getByRole('button', { name: 'Next' }).click();
  await expect(page.getByText('Page 2 of 5 · 120 rows')).toBeVisible();
});

test('compact preview exposes whole-job filters and submits an explicit row correction on phone', async ({
  page,
}) => {
  await mockSession(page);
  const ready = importJob('ready_to_apply', {
    source_rows: 1,
    ready: 0,
    warning: 0,
    error: 1,
    skipped: 0,
    preview_hash: previewHash,
  });
  let mappingPayload: Record<string, unknown> | null = null;
  await page.route('**/api/v1/imports**', async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.pathname.endsWith('/preview')) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          rows: [
            {
              source_row_number: 3,
              status: 'error',
              source: {
                cells: [
                  {
                    column: 1,
                    header: 'Name',
                    value: 'Physical model A',
                    formula: false,
                    target: 'item.name',
                  },
                  {
                    column: 2,
                    header: 'Scale',
                    value: '43',
                    formula: false,
                    target: 'item.scale',
                  },
                  {
                    column: 3,
                    header: 'Collector note code',
                    value: 'bad value',
                    formula: false,
                    target: 'custom-new:column-3',
                  },
                ],
              },
              normalized: {
                item: { name: 'Physical model A', scale: '1:43' },
                catalogue_match: { state: 'unlinked', selection: 'automatic_none' },
              },
              issues: [{ code: 'PRICE_INVALID', field: 'custom-new:column-3', blocking: true }],
            },
          ],
          page: 1,
          page_size: 25,
          total: 1,
          counts: {
            all: 1,
            attention: 1,
            errors: 1,
            warnings: 0,
            ready: 0,
            unlinked: 1,
            excluded: 0,
          },
        }),
      });
      return;
    }
    if (request.method() === 'PUT' && url.pathname.endsWith('/mapping')) {
      mappingPayload = request.postDataJSON() as Record<string, unknown>;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ ...ready, status: 'previewing', summary: {} }),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(url.pathname.endsWith(`/${importId}`) ? ready : [ready]),
    });
  });
  await page.route('**/api/v1/exports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${origin}/transfers`);
  await page.getByRole('button', { name: /collection\.xlsx/ }).click();
  await expect(page.getByRole('button', { name: /All rows 1/ })).toBeVisible();
  await expect(page.getByRole('button', { name: /Errors 1/ })).toBeVisible();
  await expect(page.getByText('Physical model A', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Details' }).click();
  await page.getByText('Correct a source value for this import').click();
  await page.getByLabel('Collector note code').fill('corrected value');
  await page.getByRole('button', { name: 'Save correction' }).nth(2).click();

  await expect.poll(() => mappingPayload).not.toBeNull();
  expect(mappingPayload).toEqual(
    expect.objectContaining({
      row_overrides: [
        {
          source_row_number: 3,
          target: 'custom-new:column-3',
          value: 'corrected value',
        },
      ],
    }),
  );
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
    .toBe(true);
});

for (const sourceFormat of ['xlsx', 'csv'] as const) {
  test(`${sourceFormat.toUpperCase()} Tag import reviews frozen decisions and applies once on phone`, async ({
    page,
  }) => {
    await mockSession(page);
    let applying = false;
    const ready = tagImportJob(sourceFormat, 'ready_to_apply');
    const completed = tagImportJob(sourceFormat, 'completed');
    await page.route('**/api/v1/imports**', async (route) => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.pathname.endsWith('/preview')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            rows: [
              {
                source_row_number: 2,
                status: 'warning',
                source: {
                  cells: [
                    {
                      column: 1,
                      header: 'Name',
                      value: 'Tagged model',
                      formula: false,
                      target: 'item.name',
                    },
                    {
                      column: 2,
                      header: 'Tags',
                      value: 'СССР\nRestoration\nссср',
                      formula: false,
                      target: 'tags',
                    },
                  ],
                },
                normalized: {
                  item: { name: 'Tagged model' },
                  tags: [
                    {
                      state: 'existing',
                      display_name: 'СССР',
                      normalized_name: 'ссср',
                      tag_id: '77777777-7777-4777-8777-777777777777',
                    },
                    {
                      state: 'planned_new',
                      display_name: 'Restoration',
                      normalized_name: 'restoration',
                    },
                  ],
                },
                issues: [
                  {
                    code: 'TAG_NORMALIZED_DUPLICATE',
                    field: 'tags',
                    blocking: false,
                    display_name: 'ссср',
                    normalized_name: 'ссср',
                  },
                ],
              },
            ],
            page: 1,
            page_size: 25,
            total: 1,
            counts: {
              all: 1,
              attention: 1,
              errors: 0,
              warnings: 1,
              ready: 0,
              unlinked: 0,
              excluded: 0,
            },
          }),
        });
        return;
      }
      if (url.pathname.endsWith('/approve')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(ready),
        });
        return;
      }
      if (url.pathname.endsWith('/apply')) {
        applying = true;
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ ...ready, status: 'applying' }),
        });
        return;
      }
      if (request.method() === 'GET' && url.pathname === `/api/v1/imports/${importId}`) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(applying ? completed : ready),
        });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([ready]),
      });
    });
    await page.route('**/api/v1/exports**', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
    );

    await page.setViewportSize({ width: 360, height: 780 });
    await page.goto(`${origin}/transfers`);
    await page.getByRole('button', { name: new RegExp(`tag-import\\.${sourceFormat}`) }).click();
    await expect(page.getByLabel('Target field').nth(1)).toHaveValue('tags');
    await expect(
      page.getByRole('heading', { name: 'Tag decisions for this complete preview' }),
    ).toBeVisible();
    await expect(page.getByText('Will reuse')).toBeVisible();
    await expect(page.getByText('Will create')).toBeVisible();
    await page.getByRole('button', { name: 'Details' }).click();
    await expect(page.getByText('СССР\nRestoration\nссср')).toBeVisible();
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
      .toBe(true);
    await page.getByLabel('I’ve checked these rows and want to add the models.').check();
    await page.getByRole('button', { name: 'Add models', exact: true }).click();
    await expect(page.getByRole('heading', { name: /^Added [0-9]+ models to /u })).toBeVisible();
    await page.getByText('Import details', { exact: true }).click();
    await expect(page.getByText('Tag definitions created').locator('..')).toContainText('1');
    await expect(page.getByText('Tag definitions reused').locator('..')).toContainText('1');
    await expect(page.getByText('Tag assignments created').locator('..')).toContainText('2');
  });
}

test('phone portable export supports all-data scope and a fresh private download grant', async ({
  page,
}) => {
  await mockSession(page);
  let exportState: 'queued' | 'ready' = 'queued';
  let exportPayload: Record<string, unknown> | null = null;
  let grantRequests = 0;
  await page.route('**/api/v1/imports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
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
  await page.route('**/api/v1/imports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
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
  await page.route('**/api/v1/imports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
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
  await page.route('**/api/v1/imports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );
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

test('Russian phone transfer workspace localizes import and export states', async ({ page }) => {
  const ruOrigin = russianOrigin;
  await mockSession(page, ruOrigin, 'ru');
  await page.route('**/api/v1/imports**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([importJob('mapping_required')]),
    }),
  );
  await page.route('**/api/v1/exports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );

  await page.goto(`${ruOrigin}/transfers`);
  await expect(page.getByRole('heading', { name: 'Импорт и экспорт' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Импорт моделей', exact: true })).toHaveAttribute(
    'aria-current',
    'true',
  );
  await expect(page.getByRole('button', { name: 'Прочитать файл', exact: true })).toBeVisible();
  await expect(page.getByText(/CSV или TXT в UTF-8/)).toBeVisible();
  await expect(page.getByLabel('Выберите файл')).toHaveAttribute('accept', /\.txt/);
  await expect(page.getByText('Проверьте столбцы и строки')).toBeVisible();
  await page.getByRole('button', { name: /collection\.xlsx/ }).click();
  await expect(page.locator('option[value="tags"]').first()).toHaveText('Теги');
  await page.getByRole('button', { name: 'Экспорт данных' }).click();
  await expect(page.getByRole('heading', { name: 'Экспорт данных' })).toBeVisible();
  await expect(page.getByText('Читаемая таблица XLSX', { exact: true })).toBeVisible();
  await expect(
    page.getByText('Полная / переносимая резервная копия ZIP', { exact: true }),
  ).toBeVisible();
  await expect(page.getByText('ZIP-архив данных аккаунта', { exact: true })).toBeVisible();
});

test('reopened workbook restores exact mapping and switches source sheets reactively', async ({
  page,
}) => {
  await mockSession(page);
  const consoleErrors: string[] = [];
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text());
  });
  const reopened = {
    ...importJob('ready_to_apply'),
    filename: '143.xlsx',
    selected_sheet: 'Коллекция',
    header_row: 1,
    mapping_revision: 4,
    mapping: {
      columns: [
        { column: 1, target: 'item.name' },
        { column: 2, target: 'ignore' },
      ],
      category_values: {},
      new_characteristics: [],
      default_currency: 'RUB',
      default_acquisition_type: 'purchase',
      default_packaging_status: null,
      skip_invalid_rows: false,
      catalogue_decisions: [],
    },
    sheets: [
      {
        ...importJob('ready_to_apply').sheets[0],
        name: 'Коллекция',
        rows: 171,
        columns: 2,
        suggested_header_row: 1,
        context: [
          [
            { value: 'Модель', formula: false },
            { value: 'Не импортировать', formula: false },
          ],
        ],
      },
      {
        ...importJob('ready_to_apply').sheets[0],
        name: 'Бывшие',
        rows: 7,
        columns: 2,
        suggested_header_row: 1,
        context: [
          [
            { value: 'Бывшая модель', formula: false },
            { value: 'Архивная заметка', formula: false },
          ],
        ],
      },
    ],
    summary: {},
  };
  await page.route('**/api/v1/imports', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([reopened]),
    }),
  );
  await page.route('**/api/v1/exports**', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
  );

  await page.goto(`${origin}/transfers`);
  const jobCard = page.getByRole('button', { name: /143\.xlsx/ });
  await expect(jobCard).not.toContainText('2026-08-23T12:00:00Z');
  await jobCard.click();
  await expect(page.getByLabel('Target field').nth(0)).toHaveValue('item.name');
  await expect(page.getByLabel('Target field').nth(1)).toHaveValue('ignore');

  await page.getByLabel('Worksheet').selectOption('Бывшие');
  await expect(page.getByText('Бывшая модель', { exact: true }).first()).toBeVisible();
  await page.getByLabel('Worksheet').selectOption('Коллекция');
  await expect(page.getByText('Модель', { exact: true }).first()).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
    .toBe(true);
  expect(consoleErrors).toEqual([]);
});
