import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from '../core/api-base-url';
import { CatalogueNavigationService } from './catalogue-navigation.service';

function manufacturer(index: number) {
  return {
    id: `m-${index}`,
    name: `Maker ${index}`,
    navigation_label: `Short maker ${index}`,
    item_count: 2,
    series_count: 1,
    logo_url: 'https://private-storage.test/expiring-signed-logo',
    created_at: '',
    updated_at: '',
  };
}
function series(index: number) {
  return {
    id: `s-${index}`,
    manufacturer_id: 'm-1',
    name: `Series ${index}`,
    logo_url: 'https://private-storage.test/expiring-signed-logo',
    created_at: '',
    updated_at: '',
  };
}

describe('CatalogueNavigationService', () => {
  let api: CatalogueNavigationService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    api = TestBed.inject(CatalogueNavigationService);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => {
    http.verify();
    vi.restoreAllMocks();
  });

  it('loads all manufacturer pages and groups once without eagerly requesting any series', () => {
    const received = vi.fn();
    api.menu().subscribe(received);
    const first = http.expectOne(
      (request) => request.url.endsWith('/manufacturers') && request.params.get('page') === '1',
    );
    expect(first.request.params.get('page_size')).toBe('100');
    http.expectOne('/api/v1/catalogue/manufacturer-groups').flush({
      items: [
        {
          key: 'deagostini',
          item_count: 10,
          navigation_kind: 'item_cohort',
          series_count: 4,
          manufacturer_count: 1,
          logo_url: 'expiring',
        },
      ],
      total: 1,
    });
    first.flush({
      items: Array.from({ length: 100 }, (_, index) => manufacturer(index)),
      total: 102,
      page: 1,
      page_size: 100,
    });
    http
      .expectOne(
        (request) => request.url.endsWith('/manufacturers') && request.params.get('page') === '2',
      )
      .flush({
        items: [manufacturer(100), manufacturer(101)],
        total: 102,
        page: 2,
        page_size: 100,
      });
    expect(received).toHaveBeenCalledOnce();
    expect(received.mock.calls[0][0].manufacturers).toHaveLength(102);
    expect(received.mock.calls[0][0].manufacturers[0]).not.toHaveProperty('logo_url');
    expect(received.mock.calls[0][0].manufacturers[0].navigation_label).toBe('Short maker 0');
    expect(received.mock.calls[0][0].groups[0]).not.toHaveProperty('logo_url');
    expect(received.mock.calls[0][0].groups[0]).toMatchObject({
      navigation_kind: 'item_cohort',
      series_count: 4,
      manufacturer_count: 1,
    });
    const reopened = vi.fn();
    api.menu().subscribe(reopened);
    expect(reopened).toHaveBeenCalledExactlyOnceWith(received.mock.calls[0][0]);
    http.expectNone(() => true);
  });

  it('shares an in-flight selected request and caches only its text metadata across scope aliases', () => {
    const first = api.series({ kind: 'manufacturer', id: 'm-1' }).subscribe();
    const received = vi.fn();
    api
      .series({ kind: 'group', key: 'deagostini', landingManufacturerId: 'm-1' })
      .subscribe(received);
    const request = http.expectOne('/api/v1/catalogue/manufacturers/m-1');
    first.unsubscribe();
    expect(request.cancelled).toBe(false);
    request.flush({ manufacturer: manufacturer(1), series: [series(1)], item_count: 2 });
    expect(received.mock.calls[0][0][0]).not.toHaveProperty('logo_url');
    api.series({ kind: 'manufacturer', id: 'm-1' }).subscribe(received);
    expect(received).toHaveBeenCalledTimes(2);
    http.expectNone(() => true);
  });

  it('evicts failed requests so a manual retry reaches the API', () => {
    const errors = vi.fn();
    api.series({ kind: 'manufacturer', id: 'm-1' }).subscribe({ error: errors });
    http
      .expectOne('/api/v1/catalogue/manufacturers/m-1')
      .flush({}, { status: 503, statusText: 'Unavailable' });
    expect(errors).toHaveBeenCalledOnce();
    const received = vi.fn();
    api.series({ kind: 'manufacturer', id: 'm-1' }).subscribe(received);
    http
      .expectOne('/api/v1/catalogue/manufacturers/m-1')
      .flush({ manufacturer: manufacturer(1), series: [], item_count: 2 });
    expect(received).toHaveBeenCalledExactlyOnceWith([]);
  });

  it('cancels abandoned selected scopes and does not cache a cancelled request', () => {
    const subscription = api.series({ kind: 'manufacturer', id: 'm-1' }).subscribe();
    const abandoned = http.expectOne('/api/v1/catalogue/manufacturers/m-1');
    subscription.unsubscribe();
    expect(abandoned.cancelled).toBe(true);
    api.series({ kind: 'manufacturer', id: 'm-1' }).subscribe();
    http
      .expectOne('/api/v1/catalogue/manufacturers/m-1')
      .flush({ manufacturer: manufacturer(1), series: [], item_count: 2 });
  });

  it('loads only the selected non-landing group and follows its series pagination', () => {
    const received = vi.fn();
    api.series({ kind: 'group', key: 'saratov-lineage' }).subscribe(received);
    const first = http.expectOne(
      (request) => request.url.endsWith('/series') && request.params.get('page') === '1',
    );
    expect(first.request.params.get('manufacturer_group')).toBe('saratov-lineage');
    first.flush({
      items: Array.from({ length: 100 }, (_, index) => series(index)),
      total: 101,
      page: 1,
      page_size: 100,
    });
    http
      .expectOne((request) => request.url.endsWith('/series') && request.params.get('page') === '2')
      .flush({ items: [series(100)], total: 101, page: 2, page_size: 100 });
    expect(received.mock.calls[0][0]).toHaveLength(101);
  });

  it('lazily loads every group manufacturer page, preserves API order and caches only public navigation text', () => {
    const received = vi.fn();
    api.manufacturers('soviet-factory-models').subscribe(received);
    const first = http.expectOne(
      (request) =>
        request.url ===
          '/api/v1/catalogue/manufacturer-groups/soviet-factory-models/manufacturers' &&
        request.params.get('page') === '1',
    );
    expect(first.request.params.get('page_size')).toBe('100');
    first.flush({
      items: Array.from({ length: 100 }, (_, index) => manufacturer(index)),
      total: 101,
      page: 1,
      page_size: 100,
    });
    http
      .expectOne(
        (request) =>
          request.url.endsWith('/soviet-factory-models/manufacturers') &&
          request.params.get('page') === '2',
      )
      .flush({ items: [manufacturer(100)], total: 101, page: 2, page_size: 100 });
    const rows = received.mock.calls[0][0];
    expect(rows).toHaveLength(101);
    expect(rows[0].id).toBe('m-0');
    expect(rows[100].id).toBe('m-100');
    expect(rows[100].navigation_label).toBe('Short maker 100');
    expect(rows.every((row: object) => !('logo_url' in row))).toBe(true);
    api.manufacturers('soviet-factory-models').subscribe(received);
    expect(received).toHaveBeenCalledTimes(2);
    http.expectNone(() => true);
  });

  it('cancels abandoned group manufacturer requests and retries without sharing different group caches', () => {
    const cancelled = api.manufacturers('factories').subscribe();
    const first = http.expectOne((request) =>
      request.url.endsWith('/manufacturer-groups/factories/manufacturers'),
    );
    cancelled.unsubscribe();
    expect(first.cancelled).toBe(true);
    const factoryRows = vi.fn();
    const otherRows = vi.fn();
    api.manufacturers('factories').subscribe(factoryRows);
    api.manufacturers('other-group').subscribe(otherRows);
    http
      .expectOne((request) => request.url.endsWith('/manufacturer-groups/factories/manufacturers'))
      .flush({ items: [manufacturer(1)], total: 1, page: 1, page_size: 100 });
    http
      .expectOne((request) =>
        request.url.endsWith('/manufacturer-groups/other-group/manufacturers'),
      )
      .flush({ items: [manufacturer(2)], total: 1, page: 1, page_size: 100 });
    expect(factoryRows.mock.calls[0][0][0].id).toBe('m-1');
    expect(otherRows.mock.calls[0][0][0].id).toBe('m-2');
  });

  it('refreshes successful metadata after the bounded in-memory TTL', () => {
    const clock = vi.spyOn(Date, 'now').mockReturnValue(1_000);
    api.series({ kind: 'manufacturer', id: 'm-1' }).subscribe();
    http
      .expectOne('/api/v1/catalogue/manufacturers/m-1')
      .flush({ manufacturer: manufacturer(1), series: [], item_count: 2 });
    clock.mockReturnValue(1_001);
    api.series({ kind: 'manufacturer', id: 'm-1' }).subscribe();
    http.expectNone(() => true);
    clock.mockReturnValue(1_000 + 5 * 60_000);
    api.series({ kind: 'manufacturer', id: 'm-1' }).subscribe();
    http
      .expectOne('/api/v1/catalogue/manufacturers/m-1')
      .flush({ manufacturer: manufacturer(1), series: [series(2)], item_count: 2 });
  });
});
