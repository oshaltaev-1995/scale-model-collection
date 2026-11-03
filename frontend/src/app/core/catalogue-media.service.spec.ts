import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import {
  CatalogueIllustrationReviewItem,
  CatalogueMediaService,
  CatalogueMediaSubmission,
} from './catalogue-media.service';

describe('CatalogueMediaService', () => {
  let service: CatalogueMediaService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(CatalogueMediaService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('keeps collector and reviewer actions on explicit endpoints', () => {
    service.createUploadIntent('item-a', 'photo.jpg', 'image/jpeg', null).subscribe();
    const intent = http.expectOne('/api/v1/catalogue/media/items/item-a/upload-intent');
    expect(intent.request.method).toBe('POST');
    expect(intent.request.body).toEqual({
      filename: 'photo.jpg',
      media_type: 'image/jpeg',
      view_type: null,
      content_kind: 'photograph',
      prototype_granularity: null,
      client_request_id: null,
    });
    intent.flush({});

    service.approve(row(), 'Useful image').subscribe();
    const approval = http.expectOne('/api/v1/catalogue/review/media/media-a/approve');
    expect(approval.request.body).toEqual({
      review_fingerprint: 'a'.repeat(64),
      reason: 'Useful image',
    });
    approval.flush({});

    service.selectCandidate('media-a').subscribe();
    const selection = http.expectOne('/api/v1/catalogue/review/media/media-a/select');
    expect(selection.request.method).toBe('POST');
    expect(selection.request.body).toEqual({});
    selection.flush({});

    service
      .listReviewQueue('review', 2, 50, {
        granularity: 'base_vehicle',
        hasQaWarning: true,
        retryUsed: true,
      })
      .subscribe();
    const queue = http.expectOne(
      (request) => request.url === '/api/v1/catalogue/review/media/queue',
    );
    expect(queue.request.params.get('view')).toBe('review');
    expect(queue.request.params.get('page')).toBe('2');
    expect(queue.request.params.get('page_size')).toBe('50');
    expect(queue.request.params.get('granularity')).toBe('base_vehicle');
    expect(queue.request.params.get('has_qa_warning')).toBe('true');
    expect(queue.request.params.get('retry_used')).toBe('true');
    queue.flush({ items: [], page: 1, page_size: 20, total: 0 });
  });

  it('keeps R7 recommendation separate from explicit Owner moderation', () => {
    service.listR7ReviewCandidates('decided', 'cursor-a', 12).subscribe();
    const queue = http.expectOne(
      (request) => request.url === '/api/v1/catalogue/review/r7-candidates',
    );
    expect(queue.request.method).toBe('GET');
    expect(queue.request.params.get('state')).toBe('decided');
    expect(queue.request.params.get('cursor')).toBe('cursor-a');
    expect(queue.request.params.get('page_size')).toBe('12');
    queue.flush({ items: [], next_cursor: null, page_size: 12, total: 0 });

    service
      .recommendR7Candidate(
        'registration/a',
        'b'.repeat(64),
        'needs_owner_review',
        'Owner should inspect the exact candidate.',
      )
      .subscribe();
    const recommendation = http.expectOne(
      '/api/v1/catalogue/review/r7-candidates/registration%2Fa/recommendations',
    );
    expect(recommendation.request.body).toEqual({
      review_fingerprint: 'b'.repeat(64),
      outcome: 'needs_owner_review',
      reason: 'Owner should inspect the exact candidate.',
    });
    recommendation.flush({});

    service.approveR7Candidate('media/a', 'b'.repeat(64), 'Explicit Owner decision.').subscribe();
    const approval = http.expectOne('/api/v1/catalogue/review/media/media%2Fa/approve');
    expect(approval.request.body).toEqual({
      review_fingerprint: 'b'.repeat(64),
      reason: 'Explicit Owner decision.',
    });
    approval.flush({});
  });

  it('sends a generated illustration with explicit scope and an idempotency key', () => {
    service
      .createUploadIntent('item-a', 'candidate.webp', 'image/webp', null, {
        contentKind: 'prototype_illustration',
        prototypeGranularity: 'exact_modification',
        clientRequestId: '11111111-1111-4111-8111-111111111111',
      })
      .subscribe();

    const intent = http.expectOne('/api/v1/catalogue/media/items/item-a/upload-intent');
    expect(intent.request.body).toEqual({
      filename: 'candidate.webp',
      media_type: 'image/webp',
      view_type: null,
      content_kind: 'prototype_illustration',
      prototype_granularity: 'exact_modification',
      client_request_id: '11111111-1111-4111-8111-111111111111',
    });
    intent.flush({});
  });

  it('explains exact duplicate and rights-evidence failures', () => {
    expect(
      service.errorMessage(
        new HttpErrorResponse({
          error: { detail: { code: 'CATALOGUE_MEDIA_EXACT_DUPLICATE' } },
          status: 409,
        }),
      ),
    ).toContain('exact image bytes');
    expect(
      service.errorMessage(
        new HttpErrorResponse({
          error: { detail: { code: 'CATALOGUE_MEDIA_LICENCE_EVIDENCE_REQUIRED' } },
          status: 422,
        }),
      ),
    ).toContain('licence name');
    expect(
      service.errorMessage(
        new HttpErrorResponse({
          error: { detail: { code: 'CATALOGUE_ILLUSTRATION_CANDIDATE_INACTIVE' } },
          status: 409,
        }),
      ),
    ).toContain('no longer attached');
  });

  it('routes a generated candidate to an explicit bounded follow-up state', () => {
    service.illustrationAction(row(), 'identity_review', 'Body identity is ambiguous').subscribe();

    const request = http.expectOne('/api/v1/catalogue/review/media/media-a/illustration-action');
    expect(request.request.body).toEqual({
      action: 'identity_review',
      reason: 'Body identity is ambiguous',
      review_fingerprint: 'a'.repeat(64),
    });
    request.flush(row());
  });

  it('uses item-centric illustration review endpoints and an exact immutable decision payload', () => {
    service
      .listIllustrationReviewItems({
        q: 'GAI',
        presentationGroup: 'saratov-historical-lineage-v1',
        reviewState: 'requires_review',
        queueState: 'needs_review',
        candidateSource: 'factory',
        page: 2,
      })
      .subscribe();
    const list = http.expectOne(
      (request) => request.url === '/api/v1/catalogue/review/illustrations/items',
    );
    expect(list.request.params.get('q')).toBe('GAI');
    expect(list.request.params.get('presentation_group')).toBe('saratov-historical-lineage-v1');
    expect(list.request.params.get('review_state')).toBe('requires_review');
    expect(list.request.params.get('queue_state')).toBe('needs_review');
    expect(list.request.params.get('candidate_source')).toBe('factory');
    expect(list.request.params.get('page')).toBe('2');
    expect(list.request.params.get('page_size')).toBe('24');
    list.flush({ items: [], page: 2, page_size: 24, total: 0, cohort: null });

    const illustration = reviewItem();
    service.decideIllustration(illustration, 'suitable', 'Matches source').subscribe();
    const decision = http.expectOne('/api/v1/catalogue/review/illustrations/items/item-a/decision');
    expect(decision.request.method).toBe('PUT');
    expect(decision.request.body).toEqual({
      expected_selection_fingerprint: 'a'.repeat(64),
      expected_item_lock_version: 7,
      decision: 'suitable',
      comment: 'Matches source',
    });
    decision.flush({});

    service.previewIllustrationBatch(['item-a', 'item-b']).subscribe();
    const preview = http.expectOne('/api/v1/catalogue/review/illustrations/items/batch-preview');
    expect(preview.request.method).toBe('POST');
    expect(preview.request.body).toEqual({ item_ids: ['item-a', 'item-b'] });
    preview.flush({ total: 2, ready: 1, blocked: 1, replacements: 0, unchanged: 0, items: [] });
  });

  it('keeps cohort publication and unpublication on explicit owner endpoints', () => {
    service.publishIllustrationCohort('series', 'series/a', 'a'.repeat(64)).subscribe();
    const publish = http.expectOne(
      '/api/v1/catalogue/review/illustrations/cohorts/series/series%2Fa/publish',
    );
    expect(publish.request.method).toBe('POST');
    expect(publish.request.body).toEqual({ expected_readiness_fingerprint: 'a'.repeat(64) });
    publish.flush({});

    service
      .unpublishIllustrationCohort('presentation_group', 'saratov-v1', 'Owner review')
      .subscribe();
    const unpublish = http.expectOne(
      '/api/v1/catalogue/review/illustrations/cohorts/presentation_group/saratov-v1/unpublish',
    );
    expect(unpublish.request.method).toBe('POST');
    expect(unpublish.request.body).toEqual({ reason: 'Owner review' });
    unpublish.flush({});
  });

  it('uses a durable exact command and read-only endpoints for selective batches', () => {
    const preview = {
      total: 1,
      ready: 1,
      blocked: 0,
      replacements: 0,
      unchanged: 0,
      items: [
        {
          item_id: 'item-a',
          name: 'Model A',
          manufacturer_name: 'Maker',
          ready: true,
          blockers: [],
          readiness_fingerprint: 'f'.repeat(64),
          selected_media_id: 'media-a',
          published_media_id: null,
          publication_state: 'unpublished' as const,
          public_projection_available: false,
          effect: 'new' as const,
        },
      ],
    };
    service.createIllustrationBatchPublication(preview, 'intent-a').subscribe();
    const create = http.expectOne(
      '/api/v1/catalogue/review/illustrations/items/batch-publications',
    );
    expect(create.request.method).toBe('POST');
    expect(create.request.body).toEqual({
      idempotency_key: 'intent-a',
      items: [
        {
          item_id: 'item-a',
          expected_publication_fingerprint: 'f'.repeat(64),
        },
      ],
    });
    create.flush({});

    service.getIllustrationBatchPublication('batch/a').subscribe();
    const statusRequest = http.expectOne(
      '/api/v1/catalogue/review/illustrations/items/batch-publications/batch%2Fa',
    );
    expect(statusRequest.request.method).toBe('GET');
    statusRequest.flush({});

    service.listIllustrationBatchPublications(2, 10).subscribe();
    const history = http.expectOne(
      (request) =>
        request.url === '/api/v1/catalogue/review/illustrations/items/batch-publications',
    );
    expect(history.request.method).toBe('GET');
    expect(history.request.params.get('page')).toBe('2');
    expect(history.request.params.get('page_size')).toBe('10');
    history.flush({ items: [], page: 2, page_size: 10, total: 0 });
  });

  it('keeps exact-item inspection, publication and revocation on explicit endpoints', () => {
    service.getItemPublication('item/a').subscribe();
    const readiness = http.expectOne(
      '/api/v1/catalogue/review/illustrations/items/item%2Fa/publication',
    );
    expect(readiness.request.method).toBe('GET');
    readiness.flush({});

    service.publishItem('item/a', 'f'.repeat(64)).subscribe();
    const publish = http.expectOne(
      '/api/v1/catalogue/review/illustrations/items/item%2Fa/publication/publish',
    );
    expect(publish.request.method).toBe('POST');
    expect(publish.request.body).toEqual({ expected_readiness_fingerprint: 'f'.repeat(64) });
    publish.flush({});

    service.revokeItem('item/a', 'Rights changed').subscribe();
    const revoke = http.expectOne(
      '/api/v1/catalogue/review/illustrations/items/item%2Fa/publication/revoke',
    );
    expect(revoke.request.method).toBe('POST');
    expect(revoke.request.body).toEqual({ reason: 'Rights changed' });
    revoke.flush({});
  });

  it('uses the exact submission endpoints for bounded polling and owner/reviewer inspection', () => {
    service.getSubmission('media/a').subscribe();
    const submission = http.expectOne('/api/v1/catalogue/media/submissions/media%2Fa');
    expect(submission.request.method).toBe('GET');
    submission.flush({});

    service.getForReview('media/a').subscribe();
    const review = http.expectOne('/api/v1/catalogue/review/media/media%2Fa');
    expect(review.request.method).toBe('GET');
    review.flush({});
  });
});

function reviewItem(): CatalogueIllustrationReviewItem {
  return {
    id: 'item-a',
    item_lock_version: 7,
    name: 'Model',
    display_name_ru: null,
    editorial_state: 'published',
    manufacturer_id: 'maker-a',
    manufacturer_name: 'Maker',
    series_id: 'series-a',
    series_name: 'Series',
    presentation_group: null,
    issue_number: null,
    article_number: null,
    selection: {
      media_id: 'media-a',
      attempt_id: null,
      content_sha256: 'b'.repeat(64),
      selection_fingerprint: 'a'.repeat(64),
      processing_status: 'approved',
      thumbnail_url: null,
      detail_url: null,
    },
    review_state: 'requires_review',
    decision: null,
    public_state: 'withheld',
    public_reason: 'no_matching_complete_cohort_publication',
    image_state: 'needs_review',
    owner_action_required: true,
    candidate_media_id: 'media-a',
    candidate_status: 'approved',
    candidate_thumbnail_url: null,
    candidate_source: 'manual_upload',
    candidate_count: 1,
    publication_ready: false,
    publication_blockers: ['suitability_missing'],
    publication_state: 'unpublished',
  };
}

function row(): CatalogueMediaSubmission {
  return {
    id: 'media-a',
    target: { id: 'item-a', manufacturer: 'Maker', name: 'Model', merged_from_id: null },
    original_target_catalogue_item_id: 'item-a',
    status: 'pending_review',
    error_code: null,
    view_type: null,
    content_kind: 'photograph',
    prototype_granularity: null,
    caption: null,
    detected_media_type: 'image/jpeg',
    byte_size: 100,
    width: 10,
    height: 10,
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
    duplicate_of_id: null,
    is_primary: false,
    upload_expires_at: '2026-09-03T00:00:00Z',
    created_at: '2026-09-02T00:00:00Z',
    derivatives: [],
    submitter_email: null,
    illustration_evidence: null,
  };
}
