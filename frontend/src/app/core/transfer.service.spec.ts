import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { ImportMappingRequest, TransferService } from './transfer.service';

describe('TransferService', () => {
  let service: TransferService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(TransferService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('creates XLSX and CSV imports with an explicit delimiter mode', () => {
    service.createImport('collection-a', 'items.xlsx').subscribe();
    const xlsx = http.expectOne('/api/v1/imports');
    expect(xlsx.request.body).toEqual({
      target_collection_id: 'collection-a',
      filename: 'items.xlsx',
      delimiter_mode: 'auto',
    });
    xlsx.flush({});

    service.createImport('collection-a', 'items.csv', 'semicolon').subscribe();
    const csv = http.expectOne('/api/v1/imports');
    expect(csv.request.body).toEqual({
      target_collection_id: 'collection-a',
      filename: 'items.csv',
      delimiter_mode: 'semicolon',
    });
    csv.flush({});

    service.createImport('collection-a', 'automatic.csv').subscribe();
    const automatic = http.expectOne('/api/v1/imports');
    expect(automatic.request.body).toEqual({
      target_collection_id: 'collection-a',
      filename: 'automatic.csv',
      delimiter_mode: 'auto',
    });
    automatic.flush({});
  });

  it('uses the typed complete mapping and preview paging contracts', () => {
    const mapping: ImportMappingRequest = {
      sheet_name: 'CSV',
      header_row: 1,
      columns: [
        { column: 1, target: 'item.name' },
        { column: 2, target: 'tags' },
      ],
      category_values: {},
      new_characteristics: [],
      default_currency: 'EUR',
      default_acquisition_type: 'purchase',
      default_packaging_status: null,
      catalogue_decisions: [],
      skip_invalid_rows: false,
    };
    service.mapImport('import-a', mapping).subscribe();
    const mapped = http.expectOne('/api/v1/imports/import-a/mapping');
    expect(mapped.request.method).toBe('PUT');
    expect(mapped.request.body).toEqual(mapping);
    mapped.flush({});

    service.previewImport('import-a', 3, 50).subscribe();
    const preview = http.expectOne(
      (request) =>
        request.url === '/api/v1/imports/import-a/preview' &&
        request.params.get('page') === '3' &&
        request.params.get('page_size') === '50',
    );
    expect(preview.request.method).toBe('GET');
    preview.flush({ rows: [], page: 3, page_size: 50, total: 0 });
  });

  it('requests the bounded account-data archive through the existing export API', () => {
    service.createExport('all', null, 'account_data', 'ru').subscribe();
    const request = http.expectOne('/api/v1/exports');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({
      scope: 'all',
      collection_id: null,
      output_kind: 'account_data',
      locale: 'ru',
    });
    request.flush({});
  });
});
