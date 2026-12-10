import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import type { SearchablePickerOption } from '../ui/searchable-picker';
import { API_BASE_URL } from './api-base-url';
import { CatalogueFilterOptionsService } from './catalogue-filter-options.service';

describe('CatalogueFilterOptionsService', () => {
  let service: CatalogueFilterOptionsService;
  let http: HttpTestingController;
  const url = '/api/v1/catalogue/brands';

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(CatalogueFilterOptionsService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('loads lazily, shares concurrent requests and caches only public text options', () => {
    const options = service.brands();
    http.expectNone(() => true);
    const results: SearchablePickerOption[][] = [];
    options.subscribe((rows) => results.push(rows));
    service.brands().subscribe((rows) => results.push(rows));
    const request = http.expectOne((candidate) => candidate.url === url);
    expect(request.request.params.get('page')).toBe('1');
    expect(request.request.params.get('page_size')).toBe('100');
    request.flush({
      items: [
        { id: 'a', name: 'GAZ', display_name: 'ГАЗ', logo_url: 'unused-private-image' },
        { id: 'b', name: 'UAZ', display_name: null },
      ],
      page: 1,
      page_size: 100,
      total: 2,
    });
    const expected = [
      { value: 'a', label: 'ГАЗ' },
      { value: 'b', label: 'UAZ' },
    ];
    expect(results).toEqual([expected, expected]);
    service.brands().subscribe((rows) => results.push(rows));
    expect(results).toEqual([expected, expected, expected]);
    http.expectNone(() => true);
  });

  it('follows all reported pages before emitting instead of dropping brands after 100', () => {
    const first = Array.from({ length: 100 }, (_, index) => ({
      id: `brand-${index}`,
      name: `Brand ${index}`,
    }));
    let result: SearchablePickerOption[] | undefined;
    service.brands().subscribe((rows) => (result = rows));
    http
      .expectOne((request) => request.url === url)
      .flush({
        items: first,
        page: 1,
        page_size: 100,
        total: 101,
      });
    expect(result).toBeUndefined();
    const next = http.expectOne((request) => request.url === url);
    expect(next.request.params.get('page')).toBe('2');
    expect(next.request.params.get('page_size')).toBe('100');
    next.flush({ items: [{ id: 'last', name: 'Last' }], page: 2, page_size: 100, total: 101 });
    expect(result?.length).toBe(101);
    expect(result?.at(-1)).toEqual({ value: 'last', label: 'Last' });
  });

  it('retries a failed load on the next subscription and then caches success', () => {
    let failure: unknown;
    service.brands().subscribe({ error: (error) => (failure = error) });
    http
      .expectOne((request) => request.url === url)
      .flush('unavailable', {
        status: 503,
        statusText: 'Unavailable',
      });
    expect(failure).toBeDefined();
    let result: SearchablePickerOption[] | undefined;
    service.brands().subscribe((rows) => (result = rows));
    http
      .expectOne((request) => request.url === url)
      .flush({
        items: [{ id: 'ready', name: 'Ready' }],
        page: 1,
        page_size: 100,
        total: 1,
      });
    expect(result).toEqual([{ value: 'ready', label: 'Ready' }]);
    service.brands().subscribe();
    http.expectNone(() => true);
  });

  it('cancels an unfinished request only after the last consumer leaves and restarts cleanly', () => {
    const first = service.brands().subscribe();
    const second = service.brands().subscribe();
    const pending = http.expectOne((request) => request.url === url);
    first.unsubscribe();
    expect(pending.cancelled).toBe(false);
    second.unsubscribe();
    expect(pending.cancelled).toBe(true);
    let result: SearchablePickerOption[] | undefined;
    service.brands().subscribe((rows) => (result = rows));
    http
      .expectOne((request) => request.url === url)
      .flush({
        items: [],
        page: 1,
        page_size: 100,
        total: 0,
      });
    expect(result).toEqual([]);
  });

  it('fails explicitly when a page is incomplete or exceeds the bounded text catalogue', () => {
    for (const total of [101, 10001]) {
      let failure: unknown;
      service.brands().subscribe({ error: (error) => (failure = error) });
      http
        .expectOne((request) => request.url === url)
        .flush({
          items:
            total > 10000
              ? Array.from({ length: 100 }, (_, index) => ({ id: `${index}`, name: `${index}` }))
              : [],
          page: 1,
          page_size: 100,
          total,
        });
      expect(failure).toEqual(new Error('CATALOGUE_BRAND_OPTIONS_INCOMPLETE'));
      http.expectNone(() => true);
    }
  });
});
