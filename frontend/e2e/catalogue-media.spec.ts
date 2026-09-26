import { expect, test } from '@playwright/test';

import { mockP213Workspace, p213ItemId } from './api-fixtures';
import { englishOrigin } from './environment';
import { capturePhase4, expectPhase4Accessible } from './phase4-review';

const catalogueItemId = '80000000-0000-4000-8000-000000000036';
const collectorId = '10000000-0000-4000-8000-000000000036';
const reviewerId = '10000000-0000-4000-8000-000000000037';

test('collector submits owned media, reviewer publishes it, and exact repeat stays unpublished', async ({
  page,
}) => {
  const dataUrl = await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 2;
    canvas.height = 2;
    const context = canvas.getContext('2d');
    if (!context) throw new Error('Canvas unavailable');
    context.fillStyle = '#d97706';
    context.fillRect(0, 0, 2, 2);
    return canvas.toDataURL('image/png');
  });
  const png = Buffer.from(dataUrl.split(',')[1] ?? '', 'base64');
  let role: 'collector' | 'reviewer' = 'collector';
  let nextId = 1;
  let primaryMediaId: string | null = null;
  const privateMedia = [{ id: 'private-media-a', processing_status: 'ready' }];
  const submissions: Array<Record<string, unknown>> = [];
  const json = (body: unknown, responseStatus = 200) => ({
    status: responseStatus,
    contentType: 'application/json',
    body: JSON.stringify(body),
  });
  const target = () => ({
    id: catalogueItemId,
    manufacturer: { id: 'maker-a', name: 'Fixture Maker', created_at: '', updated_at: '' },
    brand: null,
    series: null,
    scale: null,
    name: 'Fixture Catalogue model',
    article_number: null,
    issue_number: null,
    prototype_model: null,
    colour_name: null,
    release_date: null,
    created_at: '2026-09-02T00:00:00Z',
    updated_at: '2026-09-02T00:00:00Z',
    aliases: [],
    merged_into_id: null,
    merged_at: null,
    primary_image: primaryMediaId
      ? {
          media_id: primaryMediaId,
          url: dataUrl,
          url_expires_at: '2026-09-02T01:00:00Z',
          media_type: 'image/webp',
          width: 2,
          height: 2,
          view_type: null,
          alt_text: 'Fixture Maker Fixture Catalogue model',
          attribution_required: false,
          public_attribution: null,
        }
      : null,
  });
  const submission = (id: string, status: string, duplicateOf: string | null = null) => ({
    id,
    target: {
      id: catalogueItemId,
      manufacturer: 'Fixture Maker',
      name: 'Fixture Catalogue model',
      merged_from_id: null,
    },
    original_target_catalogue_item_id: catalogueItemId,
    status,
    error_code: null,
    view_type: null,
    caption: null,
    detected_media_type: 'image/png',
    byte_size: png.length,
    width: 2,
    height: 2,
    checksum_sha256: 'b'.repeat(64),
    rights_basis: 'own_work',
    rights_declaration_version: 'catalogue-media-rights-v1',
    rights_declared_at: '2026-09-02T00:00:00Z',
    source_url: null,
    licence_name: null,
    licence_url: null,
    permission_reference: null,
    evidence_note: null,
    attribution_required: false,
    public_attribution: null,
    review_fingerprint: 'a'.repeat(64),
    review_reason: null,
    reviewed_at: null,
    duplicate_of_id: duplicateOf,
    is_primary: id === primaryMediaId,
    upload_expires_at: '2026-09-03T00:00:00Z',
    created_at: '2026-09-02T00:00:00Z',
    derivatives:
      status === 'awaiting_upload'
        ? []
        : [
            {
              kind: 'detail',
              media_type: 'image/webp',
              byte_size: png.length,
              width: 2,
              height: 2,
              url: dataUrl,
              url_expires_at: '2026-09-02T01:00:00Z',
            },
          ],
    submitter_email: role === 'reviewer' ? 'collector@example.test' : null,
  });

  await mockP213Workspace(page);
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: role === 'reviewer' ? reviewerId : collectorId,
        email: `${role}@example.test`,
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '20000000-0000-4000-8000-000000000013',
        default_collection_name: 'My Collection',
        is_catalogue_reviewer: role === 'reviewer',
      }),
    ),
  );
  await page.route(`**/api/v1/catalogue/items/${catalogueItemId}`, (route) =>
    route.fulfill(json(target())),
  );
  await page.route('**/api/v1/catalogue/media/submissions', (route) =>
    route.fulfill(json({ items: submissions, page: 1, page_size: 20, total: submissions.length })),
  );
  await page.route('**/api/v1/catalogue/media/items/*/upload-intent', async (route) => {
    const id = `90000000-0000-4000-8000-${String(nextId++).padStart(12, '0')}`;
    const row = submission(id, 'awaiting_upload');
    submissions.unshift(row);
    await route.fulfill(
      json(
        {
          submission: row,
          upload: {
            url: `${englishOrigin}/test-catalogue-upload`,
            fields: { key: `catalogue-media/quarantine/${id}` },
            expires_at: '2026-09-02T01:00:00Z',
            maximum_bytes: 20 * 1024 * 1024,
          },
        },
        201,
      ),
    );
  });
  await page.route('**/test-catalogue-upload', (route) => route.fulfill({ status: 204, body: '' }));
  await page.route('**/api/v1/catalogue/media/*/finalize', async (route) => {
    const id = route.request().url().split('/').at(-2) ?? '';
    const request = route.request().postDataJSON() as Record<string, unknown>;
    expect(request).toMatchObject({ rights_basis: 'own_work', rights_confirmed: true });
    const index = submissions.findIndex((row) => row['id'] === id);
    const exactDuplicate = primaryMediaId !== null;
    submissions[index] = submission(
      id,
      exactDuplicate ? 'duplicate' : 'pending_review',
      exactDuplicate ? primaryMediaId : null,
    );
    await route.fulfill(json(submissions[index]));
  });
  await page.route('**/api/v1/catalogue/review/media/queue**', (route) => {
    const view = new URL(route.request().url()).searchParams.get('view') ?? 'review';
    const visibleStatuses =
      view === 'approved'
        ? ['approved']
        : view === 'hidden'
          ? ['hidden']
          : ['pending_review', 'duplicate'];
    const items = submissions
      .filter((row) => visibleStatuses.includes(String(row['status'])))
      .map((row) => ({ ...row, submitter_email: 'collector@example.test' }));
    return route.fulfill(json({ items, page: 1, page_size: 20, total: items.length }));
  });
  await page.route('**/api/v1/catalogue/review/media/*/approve', async (route) => {
    const id = route.request().url().split('/').at(-2) ?? '';
    const index = submissions.findIndex((row) => row['id'] === id);
    submissions[index] = submission(id, 'approved');
    await route.fulfill(json(submissions[index]));
  });
  await page.route('**/api/v1/catalogue/review/media/*/primary', async (route) => {
    const id = route.request().url().split('/').at(-2) ?? '';
    primaryMediaId = id;
    const index = submissions.findIndex((row) => row['id'] === id);
    submissions[index] = submission(id, 'approved');
    submissions[index]['is_primary'] = true;
    await route.fulfill(json(submissions[index]));
  });
  await page.route(`**/api/v1/items/${p213ItemId}/media`, (route) =>
    route.fulfill(json(privateMedia)),
  );
  await page.route(`**/api/v1/items/${p213ItemId}/catalogue-suggestions`, (route) =>
    route.fulfill(
      json({
        state: 'unlinked',
        suggestions: [
          {
            catalogue_item: {
              id: catalogueItemId,
              manufacturer: 'Fixture Maker',
              brand: null,
              series: null,
              scale: null,
              name: 'Fixture Catalogue model',
              article_number: null,
              issue_number: null,
              prototype_model: null,
              colour_name: null,
              release_date: null,
              primary_image: target().primary_image,
            },
            strength: 'possible',
            ambiguous: false,
            reasons: ['exact_model_name'],
          },
        ],
      }),
    ),
  );

  await page.goto(`${englishOrigin}/catalogue/media?catalogueItemId=${catalogueItemId}`);
  await page.getByLabel('Image file').setInputFiles({
    name: 'fixture-owned.png',
    mimeType: 'image/png',
    buffer: png,
  });
  await expect(page.getByLabel(/I confirm that I have the right/)).not.toBeChecked();
  await page.getByLabel(/I confirm that I have the right/).check();
  await page.getByRole('button', { name: 'Submit for review' }).click();
  await expect(page.getByText('Pending review')).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 1000 });
  await expectPhase4Accessible(page);
  await capturePhase4(page, 'catalogue-images-desktop-final.png');
  expect(primaryMediaId).toBeNull();

  role = 'reviewer';
  await page.goto(`${englishOrigin}/catalogue/media-review`);
  await expect(page.getByText('collector@example.test')).toBeVisible();
  await page.getByLabel('Decision reason').fill('Clear owned reference photograph');
  await page.getByRole('button', { name: 'Approve' }).click();
  await page.getByRole('combobox', { name: 'View' }).selectOption('approved');
  await page.getByRole('button', { name: 'Set primary' }).click();
  expect(primaryMediaId).not.toBeNull();

  role = 'collector';
  await page.goto(`${englishOrigin}/items/${p213ItemId}`);
  await expect(page.getByAltText('Fixture Maker Fixture Catalogue model')).toBeVisible();
  expect(privateMedia).toEqual([{ id: 'private-media-a', processing_status: 'ready' }]);

  await page.goto(`${englishOrigin}/catalogue/media?catalogueItemId=${catalogueItemId}`);
  await page.getByLabel('Image file').setInputFiles({
    name: 'fixture-owned-again.png',
    mimeType: 'image/png',
    buffer: png,
  });
  await page.getByLabel(/I confirm that I have the right/).check();
  await page.getByRole('button', { name: 'Submit for review' }).click();
  await expect(page.getByText('Exact duplicate')).toBeVisible();
  expect(submissions.filter((row) => row['status'] === 'approved')).toHaveLength(1);
});

test('reviewer sees the actionable prototype summary and can narrow the queue', async ({
  page,
}) => {
  const requests: URL[] = [];
  const candidate = {
    id: '90000000-0000-4000-8000-000000000099',
    target: {
      id: catalogueItemId,
      manufacturer: 'Fixture Maker',
      name: 'Fixture release',
      merged_from_id: null,
    },
    original_target_catalogue_item_id: catalogueItemId,
    status: 'pending_review',
    error_code: null,
    view_type: 'general',
    content_kind: 'prototype_illustration',
    prototype_granularity: 'base_vehicle',
    caption: null,
    detected_media_type: 'image/webp',
    byte_size: 4096,
    width: 1280,
    height: 853,
    checksum_sha256: 'b'.repeat(64),
    rights_basis: 'generated',
    rights_declaration_version: 'catalogue-prototype-illustration-v1',
    rights_declared_at: '2026-09-14T00:00:00Z',
    source_url: null,
    licence_name: null,
    licence_url: null,
    permission_reference: null,
    evidence_note: 'Versioned generated candidate',
    attribution_required: false,
    public_attribution: null,
    review_fingerprint: 'a'.repeat(64),
    review_reason: null,
    reviewed_at: null,
    duplicate_of_id: null,
    is_primary: false,
    upload_expires_at: '2026-09-15T00:00:00Z',
    created_at: '2026-09-14T00:00:00Z',
    derivatives: [
      {
        kind: 'detail',
        media_type: 'image/webp',
        byte_size: 4096,
        width: 1280,
        height: 853,
        url: 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==',
        url_expires_at: '2026-09-14T01:00:00Z',
      },
    ],
    submitter_email: 'factory@example.test',
    illustration_evidence: {
      prototype_key: 'fixture:base',
      canonical_name: 'Fixture base vehicle',
      identity_confidence: 'high',
      granularity: 'base_vehicle',
      workflow_status: 'needs_human_review',
      catalogue_item_count: 2,
      catalogue_items: [
        { id: catalogueItemId, manufacturer: 'Fixture Maker', name: 'Fixture release' },
        {
          id: `${catalogueItemId.slice(0, -1)}7`,
          manufacturer: 'Other Maker',
          name: 'Second release',
        },
      ],
      selected_attempt_number: 2,
      retry_count: 1,
      template_version: 'COLLECTOR_CATALOGUE_ILLUSTRATION_V2',
      final_qa_result: 'pass',
      final_qa_score: 94,
      qa_warnings: ['Inspect the grille'],
      selected_references: [
        {
          source_system: 'wikimedia_commons',
          source_page_url: 'https://commons.wikimedia.org/wiki/File:Fixture.jpg',
          creator: 'Reference creator',
          licence_identifier: 'cc-by',
          licence_name: 'CC BY 4.0',
          licence_url: 'https://creativecommons.org/licenses/by/4.0/',
          attribution_text: 'Reference creator / CC BY 4.0',
          visual_qa: { recommendation: 'pass' },
        },
      ],
      attempts: [],
      warnings: [],
    },
  };
  await mockP213Workspace(page);
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: reviewerId,
        email: 'reviewer@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '20000000-0000-4000-8000-000000000013',
        default_collection_name: 'My Collection',
        is_catalogue_reviewer: true,
      }),
    }),
  );
  await page.route('**/api/v1/catalogue/review/media/queue**', (route) => {
    requests.push(new URL(route.request().url()));
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: [candidate], page: 1, page_size: 50, total: 181 }),
    });
  });

  await page.goto(`${englishOrigin}/catalogue/media-review`);
  await expect(page.getByRole('heading', { name: 'Fixture base vehicle' })).toBeVisible();
  await expect(page.getByText('94/100')).toBeVisible();
  await expect(page.getByText('Inspect the grille')).toBeVisible();
  await expect(page.getByText('Other Maker · Second release')).toBeVisible();
  await expect(page.getByText(/Reference creator · CC BY 4.0/)).toBeVisible();
  expect(requests[0]?.searchParams.get('page_size')).toBe('50');
  await page.setViewportSize({ width: 1440, height: 1000 });
  await expectPhase4Accessible(page);
  await capturePhase4(page, 'image-review-desktop.png');
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth + 1),
  );
  await capturePhase4(page, 'image-review-mobile.png');

  await page.getByRole('combobox', { name: 'Prototype scope' }).selectOption('base_vehicle');
  await page.getByLabel('Has QA warning').check();
  await page.getByLabel('Retry used').check();
  await expect
    .poll(() =>
      requests.some(
        (request) =>
          request.searchParams.get('granularity') === 'base_vehicle' &&
          request.searchParams.get('has_qa_warning') === 'true' &&
          request.searchParams.get('retry_used') === 'true',
      ),
    )
    .toBe(true);
});
