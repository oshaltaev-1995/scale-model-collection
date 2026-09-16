import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { FollowService } from './follow.service';

describe('FollowService', () => {
  let service: FollowService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(FollowService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('keeps viewer state separate from the anonymous profile API', () => {
    service.state('collector-43').subscribe();
    const request = http.expectOne('/api/v1/follows/profiles/collector-43/state');
    expect(request.request.method).toBe('GET');
    request.flush({ is_following: false, may_follow: true, reason: 'available' });
  });

  it('uses one-target mutations and a bounded owner list', () => {
    service.follow('collector-43').subscribe();
    let request = http.expectOne('/api/v1/follows/profiles/collector-43');
    expect(request.request.method).toBe('POST');
    request.flush({ is_following: true, may_follow: true, reason: 'available' });

    service.unfollow('collector-43').subscribe();
    request = http.expectOne('/api/v1/follows/profiles/collector-43');
    expect(request.request.method).toBe('DELETE');
    request.flush({ is_following: false, may_follow: true, reason: 'available' });

    service.list(2, 24).subscribe();
    request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/follows' &&
        candidate.params.get('page') === '2' &&
        candidate.params.get('page_size') === '24',
    );
    expect(request.request.method).toBe('GET');
    request.flush({ items: [], page: 2, page_size: 24, total: 0 });
  });
});
