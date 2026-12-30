import { DOCUMENT } from '@angular/common';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { appLocaleInterceptor } from './app-locale.interceptor';
import {
  CollectionItem,
  CollectionService,
  CollectionSummary,
  activeCollectionChoices,
  actualDefaultCollection,
} from './collection.service';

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

  it('can select only copies without a manufacturer on a paged shelf', () => {
    service
      .shelf(
        2,
        48,
        'duplicates',
        { q: '426', sort: 'catalogue', manufacturer: '', missingManufacturer: true },
        true,
      )
      .subscribe();
    const req = http.expectOne((request) => request.url === '/api/v1/search/shelf');
    expect(req.request.params.get('missing_manufacturer')).toBe('true');
    expect(req.request.params.has('manufacturer')).toBe(false);
    expect(req.request.params.get('page')).toBe('2');
    expect(req.request.params.get('section')).toBe('duplicates');
    expect(req.request.params.get('q')).toBe('426');
    req.flush({ items: [], total: 0 });
  });

  it('checks the original version when saving a collection card', () => {
    const version = '2026-12-22T12:15:00.123456Z';
    service.updateItem('item-a', { name: '426' }, version).subscribe();
    const req = http.expectOne('/api/v1/items/item-a');
    expect(req.request.body).toEqual({ name: '426', expected_updated_at: version });
    req.flush({});
  });

  it('uses the selected holding role and collection for list requests', () => {
    service
      .listItems('collection-a', {
        role: 'duplicate',
        view: 'current',
        lifecycle: 'owned',
        disposition_type: 'sale',
        has_valuation: true,
        q: 'roadster',
        brand: 'Prototype brand',
        series: 'Collector series',
        tag_ids: ['tag-a', 'tag-b'],
        sort_by: 'name',
        sort_direction: 'asc',
        page: 2,
      })
      .subscribe();
    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/collections/collection-a/items' &&
        candidate.params.get('role') === 'duplicate' &&
        candidate.params.get('view') === 'current' &&
        candidate.params.get('lifecycle') === 'owned' &&
        candidate.params.get('disposition_type') === 'sale' &&
        candidate.params.get('has_valuation') === 'true' &&
        candidate.params.get('q') === 'roadster' &&
        candidate.params.get('brand') === 'Prototype brand' &&
        candidate.params.get('series') === 'Collector series' &&
        candidate.params.getAll('tag_ids')?.join(',') === 'tag-a,tag-b' &&
        candidate.params.get('sort_by') === 'name' &&
        candidate.params.get('sort_direction') === 'asc' &&
        candidate.params.get('page') === '2',
    );
    expect(request.request.method).toBe('GET');
    request.flush({ items: [], page: 2, page_size: 24, total: 0 });
  });

  it('uses one bounded search request for a canonical selected Collection scope', () => {
    service
      .listScopedItems('selected', ['collection-b', 'collection-a', 'collection-b'], {
        role: 'collection',
        view: 'current',
        q: 'A20',
        tag_ids: ['tag-a', 'tag-b'],
        sort_by: 'model_number',
        sort_direction: 'asc',
        page_size: 24,
      })
      .subscribe();
    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/search/items' &&
        candidate.params.get('scope') === 'selected' &&
        (candidate.params.getAll('collection_id') ?? []).join(',') ===
          'collection-a,collection-b' &&
        (candidate.params.getAll('tag_ids') ?? []).join(',') === 'tag-a,tag-b' &&
        candidate.params.get('sort_by') === 'model_number',
    );
    expect(request.request.method).toBe('GET');
    request.flush({ items: [], page: 1, page_size: 24, total: 0 });

    service.listScopeCategories('all', []).subscribe();
    const categories = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/collection-categories' &&
        candidate.params.get('scope') === 'all' &&
        !candidate.params.has('collection_id'),
    );
    expect(categories.request.method).toBe('GET');
    categories.flush([]);
  });

  it('sends collection descriptions through create and update and uses the default command', () => {
    service.createCollection('Railway models', 'Electric and steam models').subscribe();
    const create = http.expectOne('/api/v1/collections');
    expect(create.request.method).toBe('POST');
    expect(create.request.body).toEqual({
      name: 'Railway models',
      description: 'Electric and steam models',
    });
    create.flush({});

    service
      .updateCollection('collection-a', { name: 'Rail transport', description: null })
      .subscribe();
    const update = http.expectOne('/api/v1/collections/collection-a');
    expect(update.request.method).toBe('PATCH');
    expect(update.request.body).toEqual({ name: 'Rail transport', description: null });
    update.flush({});

    service.setDefault('collection-a').subscribe();
    const makeDefault = http.expectOne('/api/v1/collections/collection-a/default');
    expect(makeDefault.request.method).toBe('POST');
    expect(makeDefault.request.body).toEqual({});
    makeDefault.flush({});
  });

  it('uses the dedicated collection deletion endpoint without an item cascade payload', () => {
    service.deleteCollection('collection-a').subscribe();
    const request = http.expectOne('/api/v1/collections/collection-a');
    expect(request.request.method).toBe('DELETE');
    expect(request.request.body).toEqual({});
    expect(request.request.headers.get('Content-Type')).toBe('application/json');
    request.flush(null);
  });

  it('sends explicit empty JSON for the remaining owner-scoped DELETE commands', () => {
    service.deleteTag('tag-a').subscribe();
    const tag = http.expectOne('/api/v1/tags/tag-a');
    expectEmptyJsonDelete(tag.request);
    tag.flush(null);

    service.deleteCustomEvent('item-a', 'event-a').subscribe();
    const event = http.expectOne('/api/v1/items/item-a/custom-events/event-a');
    expectEmptyJsonDelete(event.request);
    event.flush(null);

    service.deleteWishlist('wish-a').subscribe();
    const wishlist = http.expectOne('/api/v1/wishlist/wish-a');
    expectEmptyJsonDelete(wishlist.request);
    wishlist.flush(null);
  });

  it('uses explicit owner share-link state and stale-safe lifecycle commands', () => {
    service.getShareLinkState('collections', 'collection-a').subscribe();
    const state = http.expectOne('/api/v1/share-links/collections/collection-a');
    expect(state.request.method).toBe('GET');
    state.flush({ active: false });

    service.createShareLink('items', 'item-a').subscribe();
    const create = http.expectOne('/api/v1/share-links/items/item-a');
    expect(create.request.method).toBe('POST');
    expect(create.request.body).toEqual({});
    create.flush({});

    service.revokeShareLink('items', 'item-a', '2026-09-19T10:00:00Z').subscribe();
    const revoke = http.expectOne('/api/v1/share-links/items/item-a/revoke');
    expect(revoke.request.body).toEqual({ expected_updated_at: '2026-09-19T10:00:00Z' });
    revoke.flush({});

    service.regenerateShareLink('items', 'item-a', '2026-09-19T11:00:00Z').subscribe();
    const regenerate = http.expectOne('/api/v1/share-links/items/item-a/regenerate');
    expect(regenerate.request.body).toEqual({ expected_updated_at: '2026-09-19T11:00:00Z' });
    regenerate.flush({});
  });

  it('uses explicit collection archive and restore commands', () => {
    service.archiveCollection('collection-a').subscribe();
    const archive = http.expectOne('/api/v1/collections/collection-a/archive');
    expect(archive.request.method).toBe('POST');
    expect(archive.request.body).toEqual({});
    archive.flush({});

    service.restoreCollection('collection-a').subscribe();
    const restore = http.expectOne('/api/v1/collections/collection-a/restore');
    expect(restore.request.method).toBe('POST');
    expect(restore.request.body).toEqual({});
    restore.flush({});
  });

  it('filters archived targets and never invents a default from the first row', () => {
    const base = {
      description: null,
      slug: 'collection',
      created_at: '2026-08-28T00:00:00Z',
      updated_at: '2026-08-28T00:00:00Z',
      item_count: 0,
      duplicate_count: 0,
    };
    const rows: CollectionSummary[] = [
      { ...base, id: 'archived', name: 'Archived', is_default: false, archived_at: '2026-08-28' },
      { ...base, id: 'active', name: 'Active', is_default: false, archived_at: null },
    ];
    expect(activeCollectionChoices(rows).map((row) => row.id)).toEqual(['active']);
    expect(actualDefaultCollection(rows)).toBeUndefined();
    expect(actualDefaultCollection([{ ...rows[1], is_default: true }])?.id).toBe('active');
  });

  it('never sends lifecycle or holding role through the overview update endpoint', () => {
    service
      .updateItem('item-a', {
        name: 'A model',
        lifecycle_status: 'sold',
        holding_role: 'duplicate',
        archived_at: '2026-08-23T10:00:00Z',
        deleted_at: '2026-08-23T11:00:00Z',
        purge_after: '2026-09-22T11:00:00Z',
        primary_media_id: 'media-a',
        primary_thumbnail_url: 'https://storage.test/signed',
        primary_thumbnail_expires_at: '2026-08-23T11:01:00Z',
      })
      .subscribe();
    const request = http.expectOne('/api/v1/items/item-a');
    expect(request.request.body).toEqual({ name: 'A model' });
    request.flush({});
  });

  it('uses explicit Catalogue link endpoints for physical items', () => {
    service.setCatalogueLink('item-a', 'catalogue-a').subscribe();
    const linked = http.expectOne('/api/v1/items/item-a/catalogue-link');
    expect(linked.request.method).toBe('PUT');
    expect(linked.request.body).toEqual({ catalogue_item_id: 'catalogue-a' });
    linked.flush({});

    service.setCatalogueLink('item-a', null).subscribe();
    const unlinked = http.expectOne('/api/v1/items/item-a/catalogue-link');
    expect(unlinked.request.body).toEqual({ catalogue_item_id: null });
    unlinked.flush({});

    service.getCatalogueSuggestions('item-a').subscribe();
    const suggestions = http.expectOne('/api/v1/items/item-a/catalogue-suggestions');
    expect(suggestions.request.method).toBe('GET');
    suggestions.flush({ state: 'unlinked', suggestions: [] });

    service.dismissCatalogueSuggestion('item-a', 'catalogue-a').subscribe();
    const dismissed = http.expectOne(
      '/api/v1/items/item-a/catalogue-suggestions/catalogue-a/dismiss',
    );
    expect(dismissed.request.method).toBe('PUT');
    dismissed.flush(null);
  });

  it('requests the authoritative owner image size needed by each consumer', () => {
    service.getItem('item-a').subscribe();
    const detail = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/items/item-a' && candidate.params.get('image_kind') === 'detail',
    );
    detail.flush({});

    service.getItem('item-a', 'thumbnail').subscribe();
    const thumbnail = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/items/item-a' &&
        candidate.params.get('image_kind') === 'thumbnail',
    );
    thumbnail.flush({});
  });

  it('uses append, correction, and explicit void endpoints for valuations', () => {
    service.addValuation('item-a', { amount: '100.00', currency: 'EUR' }).subscribe();
    const add = http.expectOne('/api/v1/items/item-a/valuations');
    expect(add.request.method).toBe('POST');
    add.flush({});

    service
      .correctValuation('item-a', 'valuation-a', { amount: '125.00', reason: 'Updated' })
      .subscribe();
    const correction = http.expectOne('/api/v1/items/item-a/valuations/valuation-a/correct');
    expect(correction.request.method).toBe('POST');
    correction.flush({});

    service.voidValuation('item-a', 'valuation-b', 'Entered in error').subscribe();
    const voided = http.expectOne('/api/v1/items/item-a/valuations/valuation-b/void');
    expect(voided.request.body).toEqual({ reason: 'Entered in error', confirmed: true });
    voided.flush({});
  });

  it('uses append, in-place correction, and history-preserving void endpoints for packaging', () => {
    const packaging = {
      presence: 'present' as const,
      kind: 'original' as const,
      condition: 'normal' as const,
      description: null,
      acquired_date: null,
      seller_name: null,
      source: null,
      acquisition_price: null,
      currency: null,
      notes: null,
    };
    service.createPackaging('item-a', packaging).subscribe();
    const add = http.expectOne('/api/v1/items/item-a/packaging');
    expect(add.request.method).toBe('POST');
    add.flush({});

    service.listPackaging('item-a').subscribe();
    const list = http.expectOne('/api/v1/items/item-a/packaging');
    expect(list.request.method).toBe('GET');
    list.flush([]);

    service
      .correctPackaging('item-a', 'packaging-a', {
        ...packaging,
        presence: 'none',
        kind: 'unknown',
        condition: 'unknown',
      })
      .subscribe();
    const correction = http.expectOne('/api/v1/items/item-a/packaging/packaging-a');
    expect(correction.request.method).toBe('PATCH');
    correction.flush({});

    service.voidPackaging('item-a', 'packaging-a', 'Entered in error').subscribe();
    const voided = http.expectOne('/api/v1/items/item-a/packaging/packaging-a/void');
    expect(voided.request.body).toEqual({ reason: 'Entered in error', confirmed: true });
    voided.flush({});
  });

  it('uses the typed acquisition mutation contract without changing the API shape', () => {
    service
      .putAcquisition('item-a', {
        acquisition_type: 'purchase',
        date: null,
        seller_name: 'Collector fair',
        source: 'Stand 12',
        price: '12.3400',
        currency: 'EUR',
        notes: null,
      })
      .subscribe();
    const request = http.expectOne('/api/v1/items/item-a/acquisition');
    expect(request.request.method).toBe('PUT');
    expect(request.request.body).toEqual({
      acquisition_type: 'purchase',
      date: null,
      seller_name: 'Collector fair',
      source: 'Stand 12',
      price: '12.3400',
      currency: 'EUR',
      notes: null,
    });
    request.flush({});
  });

  it('keeps disposition, archive, and delete as separate explicit operations', () => {
    service.disposeItem('item-a', { kind: 'sale' }).subscribe();
    const disposition = http.expectOne('/api/v1/items/item-a/disposition');
    expect(disposition.request.body).toEqual({ kind: 'sale', confirmed: true });
    disposition.flush({});

    service.archiveItem('item-a').subscribe();
    const archive = http.expectOne('/api/v1/items/item-a/archive');
    expect(archive.request.body).toEqual({ confirmed: true });
    archive.flush({});

    const item = {
      id: 'item-a',
      deletion_generation_id: null,
      updated_at: '2026-10-30T10:00:00Z',
      deleted_at: null,
    } as CollectionItem;
    service.softDeleteItem(item, 'mistaken_entry').subscribe();
    const deletion = http.expectOne('/api/v1/items/item-a/soft-delete');
    expect(deletion.request.body).toEqual({
      confirmed: true,
      purpose: 'mistaken_entry',
      deletion_generation_id: expect.any(String),
      expected_previous_deletion_generation_id: null,
      expected_item_updated_at: '2026-10-30T10:00:00Z',
    });
    deletion.flush({});

    const deletedItem = {
      ...item,
      deletion_generation_id: '11111111-1111-4111-8111-111111111111',
      deleted_at: '2026-10-30T10:05:00Z',
    } as CollectionItem;
    service.restoreItem(deletedItem).subscribe();
    const restore = http.expectOne('/api/v1/items/item-a/restore');
    expect(restore.request.method).toBe('POST');
    expect(restore.request.body).toEqual({
      confirmed: true,
      deletion_generation_id: '11111111-1111-4111-8111-111111111111',
      expected_deleted_at: '2026-10-30T10:05:00Z',
    });
    restore.flush({});
  });

  it('uses the dedicated custom-event and assembled timeline endpoints', () => {
    service.createCustomEvent('item-a', { event_type: 'repair', notes: 'Fixed axle' }).subscribe();
    const create = http.expectOne('/api/v1/items/item-a/custom-events');
    expect(create.request.method).toBe('POST');
    create.flush({});

    service.getTimeline('item-a').subscribe();
    const timeline = http.expectOne('/api/v1/items/item-a/timeline');
    expect(timeline.request.method).toBe('GET');
    timeline.flush([]);
  });

  it('keeps media upload, finalization, ordering, and deletion as explicit operations', () => {
    service.createUploadIntent('item-a', 'phone.heic', 'image/heic', 'front').subscribe();
    const intent = http.expectOne('/api/v1/items/item-a/media/upload-intent');
    expect(intent.request.method).toBe('POST');
    expect(intent.request.body).toEqual({
      filename: 'phone.heic',
      media_type: 'image/heic',
      photo_type: 'front',
    });
    intent.flush({});

    service.finalizeUpload('media-a').subscribe();
    const finalize = http.expectOne('/api/v1/media/media-a/finalize');
    expect(finalize.request.method).toBe('POST');
    finalize.flush({});

    service.reorderMedia('item-a', ['media-b', 'media-a']).subscribe();
    const reorder = http.expectOne('/api/v1/items/item-a/media/reorder');
    expect(reorder.request.body).toEqual({ media_ids: ['media-b', 'media-a'] });
    reorder.flush([]);

    service.setPrimaryMedia('media-b').subscribe();
    const primary = http.expectOne('/api/v1/media/media-b/primary');
    expect(primary.request.method).toBe('POST');
    primary.flush({});

    service.setMediaFrame('media-b', { x: 0, y: 100 }).subscribe();
    const frame = http.expectOne('/api/v1/media/media-b/frame');
    expect(frame.request.method).toBe('PATCH');
    expect(frame.request.body).toEqual({ x: 0, y: 100 });
    frame.flush({});

    service.updateMediaType('media-b', null).subscribe();
    const untyped = http.expectOne('/api/v1/media/media-b/type');
    expect(untyped.request.body).toEqual({ photo_type: null });
    untyped.flush({});

    service.getMediaReadGrant('media-a', 'detail').subscribe();
    const grant = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/media/media-a/read-grant' &&
        candidate.params.get('kind') === 'detail',
    );
    expect(grant.request.method).toBe('GET');
    grant.flush({});

    service.deleteMedia('media-a').subscribe();
    const deletion = http.expectOne('/api/v1/media/media-a');
    expect(deletion.request.method).toBe('DELETE');
    expect(deletion.request.body).toEqual({});
    expect(deletion.request.headers.get('Content-Type')).toBe('application/json');
    deletion.flush(null);
  });

  it('uses separate Wishlist state and transactional conversion endpoints', () => {
    service
      .listWishlist({ state: 'active', priority: 'high', q: 'tram', page: 2, page_size: 12 })
      .subscribe();
    const list = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/wishlist' &&
        candidate.params.get('state') === 'active' &&
        candidate.params.get('priority') === 'high' &&
        candidate.params.get('q') === 'tram',
    );
    expect(list.request.method).toBe('GET');
    expect(list.request.params.get('page')).toBe('2');
    expect(list.request.params.get('page_size')).toBe('12');
    expect(list.request.params.has('catalogue_only')).toBe(false);
    list.flush({ items: [], page: 1, page_size: 24, total: 0 });

    service
      .convertWishlist('wish-a', {
        target_collection_id: 'collection-a',
        holding_role: 'duplicate',
        acquisition: null,
      })
      .subscribe();
    const conversion = http.expectOne('/api/v1/wishlist/wish-a/convert');
    expect(conversion.request.body).toEqual({
      target_collection_id: 'collection-a',
      holding_role: 'duplicate',
      acquisition: null,
    });
    conversion.flush({});

    service.dismissWishlist('wish-a').subscribe();
    const dismiss = http.expectOne('/api/v1/wishlist/wish-a/dismiss');
    expect(dismiss.request.method).toBe('POST');
    dismiss.flush({});
  });

  it.each([true, false])('sends an explicit catalogue-only Wishlist filter of %s', (value) => {
    service
      .listWishlist({ state: 'active', catalogue_only: value, page: 2, page_size: 12 })
      .subscribe();
    const request = http.expectOne((candidate) => candidate.url === '/api/v1/wishlist');
    expect(request.request.params.get('catalogue_only')).toBe(String(value));
    expect(request.request.params.get('state')).toBe('active');
    expect(request.request.params.get('page')).toBe('2');
    expect(request.request.params.get('page_size')).toBe('12');
    request.flush({ items: [], page: 2, page_size: 12, total: 0 });
  });

  it('uses bounded tenant personal search with collection context', () => {
    service
      .personalSearch({ q: 'bus', view: 'current', tag_ids: ['tag-a', 'tag-b'], page_size: 12 })
      .subscribe();
    const search = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/search/items' &&
        candidate.params.get('q') === 'bus' &&
        candidate.params.get('view') === 'current' &&
        candidate.params.getAll('tag_ids')?.join(',') === 'tag-a,tag-b' &&
        candidate.params.get('page_size') === '12',
    );
    expect(search.request.method).toBe('GET');
    search.flush({ items: [], page: 1, page_size: 12, total: 0 });
  });

  it('uses typed private Tag CRUD and authoritative Item replacement contracts', () => {
    service.listTags().subscribe();
    http.expectOne('/api/v1/tags').flush([]);

    service.createTag('Favourite').subscribe();
    const create = http.expectOne('/api/v1/tags');
    expect(create.request.method).toBe('POST');
    expect(create.request.body).toEqual({ name: 'Favourite' });
    create.flush({});

    service.renameTag('tag-a', 'Favorite').subscribe();
    const rename = http.expectOne('/api/v1/tags/tag-a');
    expect(rename.request.method).toBe('PATCH');
    expect(rename.request.body).toEqual({ name: 'Favorite' });
    rename.flush({});

    service.replaceItemTags('item-a', { tag_ids: ['tag-a', 'tag-b'] }).subscribe();
    const replace = http.expectOne('/api/v1/items/item-a/tags');
    expect(replace.request.method).toBe('PUT');
    expect(replace.request.body).toEqual({ tag_ids: ['tag-a', 'tag-b'] });
    replace.flush([]);
  });
});

function expectEmptyJsonDelete(request: {
  method: string;
  body: unknown;
  headers: { get(name: string): string | null };
}): void {
  expect(request.method).toBe('DELETE');
  expect(request.body).toEqual({});
  expect(request.headers.get('Content-Type')).toBe('application/json');
}

describe('Wishlist active-locale transport', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('uses the current RU/EN bundle language for both reads and adds without translating private fields', () => {
    const activeDocument = window.document.implementation.createHTMLDocument();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([appLocaleInterceptor])),
        provideHttpClientTesting(),
        { provide: DOCUMENT, useValue: activeDocument },
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    const service = TestBed.inject(CollectionService);
    const http = TestBed.inject(HttpTestingController);
    const saved = {
      id: 'wish-a',
      catalogue_item_id: 'catalogue-a',
      name: 'Private saved name',
      manufacturer: 'Private saved maker',
      notes: 'My private note',
    };
    for (const locale of ['ru', 'en', 'ru']) {
      activeDocument.documentElement.lang = locale;
      const projection = {
        catalogue_display_name: locale === 'ru' ? 'ГАЗ-24-12 «Волга»' : 'GAZ-24-12 “Volga”',
        catalogue_manufacturer: locale === 'ru' ? 'Радон' : 'Radon',
        catalogue_series: locale === 'ru' ? 'Саратовская линия' : 'Saratov line',
      };
      service.listWishlist({ state: 'active', catalogue_only: true }).subscribe(({ items }) => {
        expect(items[0].name).toBe(saved.name);
        expect(items[0].manufacturer).toBe(saved.manufacturer);
        expect(items[0].catalogue_display_name).toBe(projection.catalogue_display_name);
        expect(items[0].catalogue_manufacturer).toBe(projection.catalogue_manufacturer);
      });
      const list = http.expectOne((request) => request.url === '/api/v1/wishlist');
      expect(list.request.headers.get('X-OMA-Locale')).toBe(locale);
      list.flush({ items: [{ ...saved, ...projection }], page: 1, page_size: 12, total: 1 });
      const input = { notes: saved.notes };
      service.addCatalogueWishlist('catalogue-a', input).subscribe((item) => {
        expect(item.name).toBe(saved.name);
        expect(item.notes).toBe(saved.notes);
        expect(item.catalogue_display_name).toBe(projection.catalogue_display_name);
      });
      const add = http.expectOne('/api/v1/wishlist/catalogue/catalogue-a');
      expect(add.request.headers.get('X-OMA-Locale')).toBe(locale);
      expect(add.request.body).toEqual(input);
      add.flush({ ...saved, ...projection });
    }
    http.verify();
  });
});
