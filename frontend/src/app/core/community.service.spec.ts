import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { CommunityService } from './community.service';

describe('CommunityService', () => {
  let service: CommunityService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(CommunityService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('sends a domain-neutral typed link when creating a Post', () => {
    service
      .create({
        body: 'Collector note',
        audience: 'followers',
        links: [{ kind: 'catalogue_item', target_id: 'catalogue-a', role: 'subject' }],
      })
      .subscribe();
    const request = http.expectOne('/api/v1/community/posts');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({
      body: 'Collector note',
      audience: 'followers',
      links: [{ kind: 'catalogue_item', target_id: 'catalogue-a', role: 'subject' }],
    });
    request.flush({});
  });

  it('uses opaque keyset cursors for author listing', () => {
    service.listAuthor('collector-name', 'opaque-cursor').subscribe();
    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/public-profiles/collector-name/posts' &&
        candidate.params.get('cursor') === 'opaque-cursor' &&
        candidate.params.get('limit') === '12',
    );
    expect(request.request.method).toBe('GET');
    request.flush({ items: [], next_cursor: null });
  });

  it('keeps Post media behind the mediated upload-intent/finalize workflow', () => {
    service.createMediaIntent('post-a', 'image.jpg', 'image/jpeg').subscribe();
    const intent = http.expectOne('/api/v1/community/posts/post-a/media/upload-intent');
    expect(intent.request.body).toEqual({ filename: 'image.jpg', media_type: 'image/jpeg' });
    intent.flush({ media_id: 'media-a', upload: {} });

    service.finalizeMedia('media-a').subscribe();
    const finalize = http.expectOne('/api/v1/community/posts/media/media-a/finalize');
    expect(finalize.request.method).toBe('POST');
    finalize.flush({});
  });
});
