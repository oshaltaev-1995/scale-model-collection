import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { AnalyticsService } from './analytics.service';
import { API_BASE_URL } from './api-base-url';

describe('AnalyticsService', () => {
  let service: AnalyticsService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(AnalyticsService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('sends only allowlisted analytics filters', () => {
    service
      .summary({
        scope: 'collection',
        collectionId: 'collection-a',
        period: 'month',
        valuationScope: 'duplicates',
      })
      .subscribe();

    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/analytics/summary' &&
        candidate.params.get('scope') === 'collection' &&
        candidate.params.get('collection_id') === 'collection-a' &&
        candidate.params.get('period') === 'month' &&
        candidate.params.get('valuation_scope') === 'duplicates',
    );
    expect(request.request.method).toBe('GET');
    request.flush({});
  });

  it('does not send a collection identifier for all-collection scope', () => {
    service
      .summary({
        scope: 'all',
        collectionId: 'ignored',
        period: 'year',
        valuationScope: 'curated',
      })
      .subscribe();

    const request = http.expectOne(
      '/api/v1/analytics/summary?scope=all&period=year&valuation_scope=curated',
    );
    expect(request.request.params.has('collection_id')).toBe(false);
    request.flush({});
  });

  it('normalizes and repeats selected Collection identifiers without multiplying duplicates', () => {
    service
      .summary({
        scope: 'selected',
        collectionIds: ['collection-b', 'collection-a', 'collection-a'],
        period: 'year',
        valuationScope: 'owned',
      })
      .subscribe();

    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/analytics/summary' &&
        candidate.params.get('scope') === 'selected' &&
        candidate.params.getAll('collection_id')?.join(',') === 'collection-a,collection-b' &&
        candidate.params.get('period') === 'year' &&
        candidate.params.get('valuation_scope') === 'owned',
    );
    expect(request.request.method).toBe('GET');
    request.flush({});
  });
});
