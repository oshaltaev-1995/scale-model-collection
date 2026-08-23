import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { CollectionService } from './collection.service';

describe('CollectionService', () => {
  let service: CollectionService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(CollectionService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('uses the selected holding role and collection for list requests', () => {
    service.listItems('collection-a', { role: 'duplicate', q: 'roadster', page: 2 }).subscribe();
    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/collections/collection-a/items' &&
        candidate.params.get('role') === 'duplicate' &&
        candidate.params.get('q') === 'roadster' &&
        candidate.params.get('page') === '2',
    );
    expect(request.request.method).toBe('GET');
    request.flush({ items: [], page: 2, page_size: 24, total: 0 });
  });

  it('never sends lifecycle or holding role through the overview update endpoint', () => {
    service
      .updateItem('item-a', {
        name: 'A model',
        lifecycle_status: 'sold',
        holding_role: 'duplicate',
      })
      .subscribe();
    const request = http.expectOne('/api/v1/items/item-a');
    expect(request.request.body).toEqual({ name: 'A model' });
    request.flush({});
  });
});
