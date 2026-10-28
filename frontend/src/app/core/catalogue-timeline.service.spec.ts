import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { CatalogueTimelineService } from './catalogue-timeline.service';

describe('CatalogueTimelineService', () => {
  let service: CatalogueTimelineService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(CatalogueTimelineService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

  it('uses the injected API base and repeats bounded family filters', () => {
    service
      .get('item/with reserved value', {
        limit: 50,
        cursor: 'opaque-cursor',
        families: ['media', 'publication'],
      })
      .subscribe();

    const request = http.expectOne(
      (candidate) =>
        candidate.url ===
          '/api/v1/catalogue/review/items/item%2Fwith%20reserved%20value/timeline' &&
        candidate.params.get('limit') === '50' &&
        candidate.params.get('cursor') === 'opaque-cursor' &&
        candidate.params.getAll('family')?.join(',') === 'media,publication',
    );
    expect(request.request.method).toBe('GET');
    request.flush({
      item: {
        id: 'item/with reserved value',
        name: 'Synthetic',
        editorial_state: 'published',
        is_tombstone: false,
        survivor_item_id: null,
        survivor_name: null,
      },
      items: [],
      next_cursor: null,
    });
  });
});
