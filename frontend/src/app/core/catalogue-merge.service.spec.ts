import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { CatalogueMergePreview, CatalogueMergeService } from './catalogue-merge.service';

describe('CatalogueMergeService', () => {
  let service: CatalogueMergeService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(CatalogueMergeService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('uses separate candidate, preview, and confirmed execution endpoints', () => {
    service.candidates('item-a').subscribe();
    const candidates = http.expectOne('/api/v1/catalogue-merge-reviews/candidates/item-a');
    expect(candidates.request.method).toBe('GET');
    candidates.flush([]);

    service.preview('item-a', 'item-b').subscribe();
    const previewRequest = http.expectOne('/api/v1/catalogue-merge-reviews/preview');
    expect(previewRequest.request.body).toEqual({
      survivor_item_id: 'item-a',
      duplicate_item_id: 'item-b',
    });
    previewRequest.flush({});

    service.execute(preview(), 'Reviewed source evidence').subscribe();
    const execution = http.expectOne('/api/v1/catalogue-merge-reviews/execute');
    expect(execution.request.method).toBe('POST');
    expect(execution.request.body).toEqual({
      survivor_item_id: 'item-a',
      duplicate_item_id: 'item-b',
      preview_sha256: 'a'.repeat(64),
      reason: 'Reviewed source evidence',
      confirmed: true,
    });
    execution.flush({});
  });

  it('localizes stale-plan and permission errors', () => {
    expect(
      service.errorMessage(
        new HttpErrorResponse({
          error: { detail: { code: 'CATALOGUE_MERGE_PREVIEW_STALE' } },
          status: 409,
        }),
      ),
    ).toContain('changed after this preview');
    expect(
      service.errorMessage(
        new HttpErrorResponse({
          error: { detail: { code: 'CATALOGUE_REVIEW_FORBIDDEN' } },
          status: 403,
        }),
      ),
    ).toContain('do not have permission');
  });
});

function preview(): CatalogueMergePreview {
  return {
    survivor: item('item-a'),
    duplicate: item('item-b'),
    differences: [],
    conflicts: [],
    affected: {},
    actions: {},
    media: mergeMedia(),
    preview_sha256: 'a'.repeat(64),
    executable: true,
  };
}

function mergeMedia(): CatalogueMergePreview['media'] {
  const emptySide = {
    catalogue_media_count: 0,
    selection_history_count: 0,
    decision_history_count: 0,
    item_publication_history_count: 0,
    cohort_publication_history_count: 0,
    quick_publish_history_count: 0,
    batch_publication_history_count: 0,
    active_selection_id: null,
    active_selection_media_id: null,
    active_decision_id: null,
    latest_item_publication_id: null,
    latest_item_publication_event: null,
    current_public_media_id: null,
    preview_media_id: null,
    preview_thumbnail_url: null,
    public_image_available: false,
    active_quick_publish_count: 0,
    active_batch_publication_count: 0,
  };
  return {
    survivor: emptySide,
    duplicate: { ...emptySide },
    survivor_public_image_outcome: 'remains_unpublished',
    duplicate_public_image_outcome: 'none',
    moved_duplicate_media_count: 0,
    moved_media_requires_new_selection: false,
    moved_media_requires_new_suitability: false,
    moved_media_requires_new_publication: false,
    history_policy: 'retained_on_original_item_ids',
    active_quick_publish_count: 0,
    active_batch_publication_count: 0,
  };
}

function item(id: string) {
  return {
    id,
    manufacturer: 'Maker',
    brand: null,
    series: null,
    scale: '1:43',
    name: 'Model',
    article_number: null,
    issue_number: null,
    prototype_model: 'Model',
    colour_name: null,
    release_date: null,
    aliases: [],
    merged_into_id: null,
  };
}
