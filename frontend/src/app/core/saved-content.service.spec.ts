import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { SavedContentService } from './saved-content.service';

describe('SavedContentService', () => {
  let service: SavedContentService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(SavedContentService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

  it('uses canonical public identities for save and an owner relationship id for remove', () => {
    service.saveCollection('collector name', 'public shelf').subscribe();
    const collection = http.expectOne('/api/v1/saved/collections/collector%20name/public%20shelf');
    expect(collection.request.method).toBe('PUT');
    collection.flush({ saved_id: 'saved-c', target_kind: 'collection', viewer_saved: true });

    service.saveItem('collector name', 'item-id').subscribe();
    const item = http.expectOne('/api/v1/saved/items/collector%20name/item-id');
    expect(item.request.method).toBe('PUT');
    item.flush({ saved_id: 'saved-i', target_kind: 'item', viewer_saved: true });

    service.remove('saved-i').subscribe();
    const remove = http.expectOne('/api/v1/saved/saved-i');
    expect(remove.request.method).toBe('DELETE');
    expect(remove.request.body).toEqual({});
    expect(remove.request.headers.get('Content-Type')).toBe('application/json');
    remove.flush(null);
  });

  it('requests only the current owner list with bounded pagination and target state separately', () => {
    service.list('item', 2).subscribe();
    const list = http.expectOne((request) => request.url === '/api/v1/saved');
    expect(list.request.params.get('kind')).toBe('item');
    expect(list.request.params.get('page')).toBe('2');
    expect(list.request.params.get('page_size')).toBe('24');
    list.flush({ items: [], page: 2, page_size: 24, total: 0 });

    service.itemState('collector', 'item-id').subscribe();
    const state = http.expectOne('/api/v1/saved/items/collector/item-id/state');
    expect(state.request.method).toBe('GET');
    state.flush({ can_save: true, viewer_saved: false, saved_id: null, reason: 'available' });
  });

  it('uses a filter-bound cursor and typed relationship identity for Unified Saved', () => {
    service.listUnified('posts', 'opaque-cursor').subscribe();
    const list = http.expectOne((request) => request.url === '/api/v1/saved/unified');
    expect(list.request.params.get('kind')).toBe('posts');
    expect(list.request.params.get('cursor')).toBe('opaque-cursor');
    expect(list.request.params.get('limit')).toBe('24');
    list.flush({ items: [], next_cursor: null, total: 0, kind: 'posts' });

    service.removeUnified('post', 'saved-post').subscribe();
    const remove = http.expectOne('/api/v1/saved/unified/post/saved-post');
    expect(remove.request.method).toBe('DELETE');
    expect(remove.request.body).toEqual({});
    remove.flush(null);
  });

  it('recognizes the neutral unavailable response used to evict stale social content', () => {
    const unavailable = new HttpErrorResponse({
      status: 404,
      error: { detail: { code: 'SAVED_TARGET_UNAVAILABLE' } },
    });
    expect(service.targetUnavailable(unavailable)).toBe(true);
    expect(service.targetUnavailable(new Error('offline'))).toBe(false);
  });
});
