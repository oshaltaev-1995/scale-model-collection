import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { CatalogueContributionService } from './catalogue-contribution.service';

describe('CatalogueContributionService', () => {
  let service: CatalogueContributionService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(CatalogueContributionService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('uses separate contributor and reviewer endpoints', () => {
    service.listMine().subscribe();
    http
      .expectOne('/api/v1/catalogue-contributions')
      .flush({ items: [], page: 1, page_size: 24, total: 0 });

    service.listPending().subscribe();
    http
      .expectOne('/api/v1/catalogue-contribution-reviews')
      .flush({ items: [], page: 1, page_size: 24, total: 0 });

    service.approve('proposal-a', 'Reviewed').subscribe();
    const approval = http.expectOne('/api/v1/catalogue-contribution-reviews/proposal-a/approve');
    expect(approval.request.method).toBe('POST');
    expect(approval.request.body).toEqual({ review_note: 'Reviewed' });
    approval.flush({});
  });

  it('localizes stale-review conflicts', () => {
    expect(
      service.errorMessage(
        new HttpErrorResponse({
          error: { detail: { code: 'CATALOGUE_CONTRIBUTION_STALE' } },
          status: 409,
        }),
      ),
    ).toContain('changed after this proposal');
  });
});
