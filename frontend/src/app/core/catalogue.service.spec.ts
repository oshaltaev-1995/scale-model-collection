import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { CatalogueService } from './catalogue.service';

describe('CatalogueService', () => {
  let service: CatalogueService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(CatalogueService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('sends browse filters and server pagination without empty parameters', () => {
    service
      .listItems({
        q: '  Moskvich  ',
        manufacturerId: 'maker-a',
        manufacturerGroup: 'saratov-lineage',
        brandId: 'brand-a',
        seriesId: '',
        scaleId: 'scale-43',
        presentationGroup: 'saratov-historical-lineage-v1',
        sort: 'article',
        page: 3,
        pageSize: 24,
      })
      .subscribe();

    const request = http.expectOne((candidate) => candidate.url === '/api/v1/catalogue/items');
    expect(request.request.params.get('q')).toBe('Moskvich');
    expect(request.request.params.get('manufacturer_id')).toBe('maker-a');
    expect(request.request.params.get('manufacturer_group')).toBe('saratov-lineage');
    expect(request.request.params.get('brand_id')).toBe('brand-a');
    expect(request.request.params.has('series_id')).toBe(false);
    expect(request.request.params.get('scale_id')).toBe('scale-43');
    expect(request.request.params.get('presentation_group')).toBe('saratov-historical-lineage-v1');
    expect(request.request.params.get('sort')).toBe('article');
    expect(request.request.params.get('page')).toBe('3');
    expect(request.request.params.get('page_size')).toBe('24');
    request.flush({ items: [], page: 3, page_size: 24, total: 0 });
  });

  it('uses the dedicated detail and provenance endpoints', () => {
    service.getItem('catalogue-a').subscribe();
    const detail = http.expectOne('/api/v1/catalogue/items/catalogue-a');
    expect(detail.request.method).toBe('GET');
    detail.flush({});

    service.getProvenance('catalogue-a').subscribe();
    const provenance = http.expectOne('/api/v1/catalogue/items/catalogue-a/provenance');
    expect(provenance.request.method).toBe('GET');
    provenance.flush({});
  });

  it('loads one bounded execution page with exact detail images without writing personal selections', () => {
    service.getExecutions('catalogue/a').subscribe();
    const first = http.expectOne(
      (candidate) => candidate.url === '/api/v1/catalogue/items/catalogue%2Fa/executions',
    );
    expect(first.request.method).toBe('GET');
    expect(first.request.params.get('page')).toBe('1');
    expect(first.request.params.get('page_size')).toBe('100');
    expect(first.request.params.get('image_size')).toBe('detail');
    first.flush({
      catalogue_item_id: 'catalogue/a',
      page: 1,
      page_size: 100,
      has_more: true,
      items: [],
    });

    service.getExecutions('catalogue-a', 2, 20).subscribe();
    const next = http.expectOne(
      (candidate) => candidate.url === '/api/v1/catalogue/items/catalogue-a/executions',
    );
    expect(next.request.params.get('page')).toBe('2');
    expect(next.request.params.get('page_size')).toBe('20');
    next.flush({
      catalogue_item_id: 'catalogue-a',
      page: 2,
      page_size: 20,
      has_more: false,
      items: [],
    });

    service.getExecutions('catalogue-a', -1, 200).subscribe();
    const bounded = http.expectOne((candidate) =>
      candidate.url.endsWith('/catalogue-a/executions'),
    );
    expect(bounded.request.params.get('page')).toBe('1');
    expect(bounded.request.params.get('page_size')).toBe('100');
    bounded.flush({
      catalogue_item_id: 'catalogue-a',
      page: 1,
      page_size: 100,
      has_more: false,
      items: [],
    });
  });

  it('loads bounded filter reference pages and scopes Series by public maker group', () => {
    service.listBrands().subscribe();
    service.listManufacturers().subscribe();
    service.listManufacturerGroups().subscribe();
    service.listSeries(undefined, 'saratov-lineage').subscribe();
    service.listScales().subscribe();

    const brands = http.expectOne((candidate) => candidate.url === '/api/v1/catalogue/brands');
    expect(brands.request.params.get('page_size')).toBe('100');
    brands.flush({ items: [], page: 1, page_size: 100, total: 0 });

    const manufacturers = http.expectOne(
      (candidate) => candidate.url === '/api/v1/catalogue/manufacturers',
    );
    expect(manufacturers.request.params.get('page_size')).toBe('100');
    manufacturers.flush({ items: [], page: 1, page_size: 100, total: 0 });

    const groups = http.expectOne('/api/v1/catalogue/manufacturer-groups');
    groups.flush({ items: [], total: 0 });

    const series = http.expectOne((candidate) => candidate.url === '/api/v1/catalogue/series');
    expect(series.request.params.has('manufacturer_id')).toBe(false);
    expect(series.request.params.get('manufacturer_group')).toBe('saratov-lineage');
    series.flush({ items: [], page: 1, page_size: 100, total: 0 });

    const scales = http.expectOne((candidate) => candidate.url === '/api/v1/catalogue/scales');
    expect(scales.request.params.get('page_size')).toBe('100');
    scales.flush({ items: [], page: 1, page_size: 100, total: 0 });
  });

  it('requests an explicit public logo language without changing ordinary reads', () => {
    service.getManufacturer('maker', 'ru').subscribe();
    const maker = http.expectOne('/api/v1/catalogue/manufacturers/maker');
    expect(maker.request.headers.get('X-OMA-Locale')).toBe('ru');
    maker.flush({});
    service.getSeries('series', 'en').subscribe();
    const series = http.expectOne('/api/v1/catalogue/series/series');
    expect(series.request.headers.get('X-OMA-Locale')).toBe('en');
    series.flush({});
    service.listManufacturerGroups('ru').subscribe();
    const group = http.expectOne('/api/v1/catalogue/manufacturer-groups');
    expect(group.request.headers.get('X-OMA-Locale')).toBe('ru');
    group.flush({});
    service.getManufacturer('ordinary').subscribe();
    const ordinary = http.expectOne('/api/v1/catalogue/manufacturers/ordinary');
    expect(ordinary.request.headers.has('X-OMA-Locale')).toBe(false);
    ordinary.flush({});
  });

  it('maps not-found and general failures to collector-safe messages', () => {
    expect(service.isNotFound(new HttpErrorResponse({ status: 404 }))).toBe(true);
    expect(service.errorMessage(new HttpErrorResponse({ status: 404 }))).toContain('unavailable');
    expect(service.errorMessage(new Error('network'))).toContain('could not load');
  });

  it('supports bounded brand pagination while retaining the default reference page size', () => {
    service.listBrands(2, 20).subscribe();
    const page = http.expectOne((request) => request.url === '/api/v1/catalogue/brands');
    expect(page.request.params.get('page')).toBe('2');
    expect(page.request.params.get('page_size')).toBe('20');
    page.flush({ items: [], page: 2, page_size: 20, total: 0 });

    service.listBrands(-1, 200).subscribe();
    const bounded = http.expectOne((request) => request.url === '/api/v1/catalogue/brands');
    expect(bounded.request.params.get('page')).toBe('1');
    expect(bounded.request.params.get('page_size')).toBe('100');
    bounded.flush({ items: [], page: 1, page_size: 100, total: 0 });
  });

  it('loads one bounded page of real group manufacturers through the dedicated endpoint', () => {
    service.listGroupManufacturers('soviet-factory-models').subscribe();
    const first = http.expectOne(
      (candidate) =>
        candidate.url ===
        '/api/v1/catalogue/manufacturer-groups/soviet-factory-models/manufacturers',
    );
    expect(first.request.params.get('page')).toBe('1');
    expect(first.request.params.get('page_size')).toBe('12');
    first.flush({ items: [], page: 1, page_size: 12, total: 0 });

    service.listGroupManufacturers('soviet-factory-models', 2, 24).subscribe();
    const next = http.expectOne((candidate) =>
      candidate.url.endsWith('/soviet-factory-models/manufacturers'),
    );
    expect(next.request.params.get('page')).toBe('2');
    expect(next.request.params.get('page_size')).toBe('24');
    next.flush({ items: [], page: 2, page_size: 24, total: 0 });
  });

  it('encodes the group key and bounds invalid pagination before sending public requests', () => {
    service.listGroupManufacturers('factory/group', -2, 200).subscribe();
    const bounded = http.expectOne((candidate) =>
      candidate.url.endsWith('/factory%2Fgroup/manufacturers'),
    );
    expect(bounded.request.params.get('page')).toBe('1');
    expect(bounded.request.params.get('page_size')).toBe('100');
    bounded.flush({ items: [], page: 1, page_size: 100, total: 0 });

    service.listGroupManufacturers('factories', Number.NaN, Number.NaN).subscribe();
    const fallback = http.expectOne((candidate) =>
      candidate.url.endsWith('/factories/manufacturers'),
    );
    expect(fallback.request.params.get('page')).toBe('1');
    expect(fallback.request.params.get('page_size')).toBe('12');
    fallback.flush({ items: [], page: 1, page_size: 12, total: 0 });
  });
});
