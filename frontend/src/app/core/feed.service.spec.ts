import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { FeedService } from './feed.service';

describe('FeedService', () => {
  let service: FeedService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(FeedService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

  it('requests a bounded first page and passes an opaque cursor only when present', () => {
    service.list().subscribe();
    const first = http.expectOne((request) => request.url === '/api/v1/feed');
    expect(first.request.params.get('limit')).toBe('20');
    expect(first.request.params.has('cursor')).toBe(false);
    first.flush({ items: [], next_cursor: 'opaque-next' });

    service.list('opaque-next').subscribe();
    const next = http.expectOne((request) => request.url === '/api/v1/feed');
    expect(next.request.params.get('cursor')).toBe('opaque-next');
    next.flush({ items: [], next_cursor: null });
  });

  it('uses narrow idempotent Like and Unlike endpoints', () => {
    service.like('activity-1').subscribe();
    const like = http.expectOne('/api/v1/social/activities/activity-1/like');
    expect(like.request.method).toBe('PUT');
    expect(like.request.body).toEqual({});
    like.flush({ activity_id: 'activity-1', like_count: 1, viewer_liked: true });

    service.unlike('activity-1').subscribe();
    const unlike = http.expectOne('/api/v1/social/activities/activity-1/like');
    expect(unlike.request.method).toBe('DELETE');
    expect(unlike.request.body).toEqual({});
    expect(unlike.request.headers.get('Content-Type')).toBe('application/json');
    unlike.flush({ activity_id: 'activity-1', like_count: 0, viewer_liked: false });
  });
});
