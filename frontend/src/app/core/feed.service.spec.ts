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
});
