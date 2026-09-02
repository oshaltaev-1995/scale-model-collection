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
    preview_sha256: 'a'.repeat(64),
    executable: true,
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
