import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { PrivacyOverviewService } from './privacy-overview.service';

describe('PrivacyOverviewService', () => {
  let service: PrivacyOverviewService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(PrivacyOverviewService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('requests bounded independent pages from the owner-only overview', () => {
    service.getOverview(2, 3, 4).subscribe();
    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/privacy/overview' &&
        candidate.params.get('collections_page') === '2' &&
        candidate.params.get('collections_page_size') === '8' &&
        candidate.params.get('items_page') === '3' &&
        candidate.params.get('items_page_size') === '12' &&
        candidate.params.get('share_links_page') === '4' &&
        candidate.params.get('share_links_page_size') === '12',
    );
    expect(request.request.method).toBe('GET');
    request.flush({});
  });
});
