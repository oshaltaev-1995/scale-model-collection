import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { AuthoringRecord, CatalogueAuthoringService } from './catalogue-authoring.service';

describe('CatalogueAuthoringService', () => {
  let service: CatalogueAuthoringService;
  let http: HttpTestingController;
  const record: AuthoringRecord = {
    id: 'a9',
    name: 'VAZ-2101',
    editorial_state: 'draft',
    lock_version: 7,
  };

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(CatalogueAuthoringService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('carries the lock version through updates and publication actions', () => {
    service.update('items', record, { name: record.name }).subscribe();
    const update = http.expectOne('/api/v1/catalogue/authoring/items/a9');
    expect(update.request.method).toBe('PATCH');
    expect(update.request.body.expected_lock_version).toBe(7);
    update.flush(record);

    service.action('items', record, 'publish').subscribe();
    const publish = http.expectOne('/api/v1/catalogue/authoring/items/a9/publish');
    expect(publish.request.body).toEqual({ expected_lock_version: 7 });
    publish.flush({ ...record, editorial_state: 'published', lock_version: 8 });
  });

  it('distinguishes a stale lock from other authoring conflicts', () => {
    const stale = new HttpErrorResponse({
      status: 409,
      error: { detail: { code: 'CATALOGUE_AUTHORING_VERSION_CONFLICT' } },
    });
    const duplicate = new HttpErrorResponse({
      status: 409,
      error: { detail: { code: 'CATALOGUE_ITEM_ISSUE_EXISTS' } },
    });
    const precondition = new HttpErrorResponse({ status: 412 });

    expect(service.isConflict(stale)).toBe(true);
    expect(service.isConflict(precondition)).toBe(true);
    expect(service.isConflict(duplicate)).toBe(false);
    expect(service.errorMessage(stale)).toContain('changed in another session');
    expect(service.errorMessage(duplicate)).toContain('Could not save');
  });
});
