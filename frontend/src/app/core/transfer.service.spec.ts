import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { TransferService } from './transfer.service';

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
