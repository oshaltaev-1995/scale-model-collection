import { expect, test } from '@playwright/test';

import { englishOrigin } from './environment';
import { capturePhase4, expectPhase4Accessible } from './phase4-review';
import { captureR1CEvidence } from './r1c-evidence';

const survivorId = '80000000-0000-4000-8000-000000000035';
const duplicateId = '80000000-0000-4000-8000-000000000036';

test('reviewer previews while Owner Admin alone consolidates a duplicate Catalogue identity', async ({
  page,
}) => {
  let merged = false;
  let activeRole: 'reviewer' | 'owner' = 'reviewer';
  const personalItem = {
    catalogue_item_id: duplicateId,
    name: 'My boxed example',
    description: 'Personal description',
    private_notes: 'Private provenance',
    condition: 'excellent',
  };
  const item = (id: string) => ({
    id,
    manufacturer: 'Merge Maker',
    brand: null,
    series: 'Documented series',
    scale: '1:43',
    name: 'Documented model',
    article_number: 'SHARED-ARTICLE',
    issue_number: '11',
    prototype_model: 'Documented model',
    colour_name: null,
    release_date: null,
    aliases: id === duplicateId ? ['Alternate designation'] : [],
    merged_into_id: merged && id === duplicateId ? survivorId : null,
  });
  const preview = () => ({
    survivor: item(survivorId),
    duplicate: item(duplicateId),
    differences: [{ field: 'aliases', survivor: [], duplicate: ['Alternate designation'] }],
    conflicts: [],
    affected: {
      collection_items: 1,
      source_links: 2,
      aliases: 1,
      variants: 1,
      article_assignments: 1,
      price_evidence: 1,
      production_assignments: 1,
      dismissals: 0,
      contributions: 1,
      pending_contributions: 0,
      source_records: 2,
    },
    actions: { rewire_collection_items: 1 },
    media: {
      survivor: mediaSide('survivor-media', true),
      duplicate: mediaSide('duplicate-media', false),
      survivor_public_image_outcome: 'preserved',
      duplicate_public_image_outcome: 'not_transferred',
      moved_duplicate_media_count: 1,
      moved_media_requires_new_selection: true,
      moved_media_requires_new_suitability: true,
      moved_media_requires_new_publication: true,
      history_policy: 'retained_on_original_item_ids',
      active_quick_publish_count: 0,
      active_batch_publication_count: 0,
    },
    preview_sha256: 'a'.repeat(64),
    executable: true,
  });
  const json = (body: unknown, responseStatus = 200) => ({
    status: responseStatus,
    contentType: 'application/json',
    body: JSON.stringify(body),
  });

  await page.route('**/api/v1/**', (route) => route.fulfill(json({ detail: 'unmocked' }, 501)));
  await page.context().addCookies([{ name: 'XSRF-TOKEN', value: 'p3-5-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id:
          activeRole === 'owner'
            ? '10000000-0000-4000-8000-000000000037'
            : '10000000-0000-4000-8000-000000000036',
        email: `${activeRole}@example.test`,
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '20000000-0000-4000-8000-000000000036',
        default_collection_name: 'My Collection',
        is_catalogue_reviewer: activeRole === 'reviewer',
        is_owner_admin: activeRole === 'owner',
      }),
    ),
  );
  await page.route(`**/api/v1/catalogue-merge-reviews/candidates/${survivorId}`, (route) =>
    route.fulfill(
      json(
        merged
          ? []
          : [{ item: item(duplicateId), signals: ['same_normalized_name', 'same_scale'] }],
      ),
    ),
  );
  await page.route(`**/api/v1/catalogue-merge-reviews/items/${survivorId}`, (route) =>
    route.fulfill(json({ item: item(survivorId), signals: [] })),
  );
  await page.route('**/api/v1/catalogue-merge-reviews/preview', (route) =>
    route.fulfill(json(preview())),
  );
  await page.route('**/api/v1/catalogue-merge-reviews/execute', async (route) => {
    const request = route.request().postDataJSON() as Record<string, unknown>;
    expect(request).toMatchObject({
      survivor_item_id: survivorId,
      duplicate_item_id: duplicateId,
      preview_sha256: 'a'.repeat(64),
      confirmed: true,
    });
    merged = true;
    personalItem.catalogue_item_id = survivorId;
    await route.fulfill(
      json({
        ...preview(),
        merge_id: '90000000-0000-4000-8000-000000000036',
        reviewer_user_id: '10000000-0000-4000-8000-000000000036',
        merged_at: '2026-09-04T12:00:00Z',
        reason: request['reason'],
        canonical_survivor_id: survivorId,
        already_merged: false,
      }),
    );
  });

  await page.goto(`${englishOrigin}/catalogue/duplicates?catalogueItemId=${survivorId}`);
  await page.getByRole('button', { name: 'Find likely duplicates' }).click();
  await page.getByLabel('Possible duplicate').selectOption(duplicateId);
  await page.getByLabel('Keep Item A').check();
  await page.getByRole('button', { name: 'Preview merge' }).click();
  await expect(page.getByText('Historical source and contribution references')).toBeVisible();
  await expect(page.getByText('Blocking identity conflicts')).toHaveCount(0);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await expectPhase4Accessible(page);
  await capturePhase4(page, 'duplicate-review-desktop.png');
  await expect(
    page.getByText('An Owner Admin must make the final canonical merge decision.'),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: 'Review and merge' })).toHaveCount(0);
  await captureR1CEvidence(page, 'reviewer-duplicate-preview-en.png');
  expect(merged).toBe(false);

  activeRole = 'owner';
  await page.reload();
  await page.getByRole('button', { name: 'Find likely duplicates' }).click();
  await page.getByLabel('Possible duplicate').selectOption(duplicateId);
  await page.getByLabel('Keep Item A').check();
  await page.getByRole('button', { name: 'Preview merge' }).click();
  await page.getByLabel('Merge reason and evidence').fill('Original schedules confirm one model.');
  await page
    .getByLabel('I reviewed both records and confirm that they represent one canonical model.')
    .check();
  await page.getByRole('button', { name: 'Review and merge' }).click();
  await page.getByRole('button', { name: 'Merge records' }).click();
  await expect(page.getByText('The duplicate was consolidated')).toBeVisible();
  await captureR1CEvidence(page, 'owner-duplicate-executed-en.png');

  expect(personalItem).toEqual({
    catalogue_item_id: survivorId,
    name: 'My boxed example',
    description: 'Personal description',
    private_notes: 'Private provenance',
    condition: 'excellent',
  });
  await page.getByRole('button', { name: 'Find likely duplicates' }).click();
  await expect(page.getByText('No deterministic candidates found.')).toBeVisible();
});

function mediaSide(mediaId: string, published: boolean) {
  return {
    catalogue_media_count: 1,
    selection_history_count: 1,
    decision_history_count: 1,
    item_publication_history_count: published ? 1 : 0,
    cohort_publication_history_count: 0,
    quick_publish_history_count: 0,
    batch_publication_history_count: 0,
    active_selection_id: `selection-${mediaId}`,
    active_selection_media_id: mediaId,
    active_decision_id: `decision-${mediaId}`,
    latest_item_publication_id: published ? `publication-${mediaId}` : null,
    latest_item_publication_event: published ? 'published' : null,
    current_public_media_id: published ? mediaId : null,
    preview_media_id: mediaId,
    preview_thumbnail_url: null,
    public_image_available: published,
    active_quick_publish_count: 0,
    active_batch_publication_count: 0,
  };
}
