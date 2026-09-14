import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { CatalogueMediaService, CatalogueMediaSubmission } from './catalogue-media.service';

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
    });
    intent.flush({});

    service.approve(row(), 'Useful image').subscribe();
    const approval = http.expectOne('/api/v1/catalogue/review/media/media-a/approve');
    expect(approval.request.body).toEqual({
      review_fingerprint: 'a'.repeat(64),
      reason: 'Useful image',
    });
    approval.flush({});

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
});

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
