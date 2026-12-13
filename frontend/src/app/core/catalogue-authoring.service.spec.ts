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

  it('filters archived models on the server while retaining default pagination semantics', () => {
    service
      .listItemsPage({ editorialState: 'archived', q: '  Moskvich  ', page: 2, pageSize: 24 })
      .subscribe();
    const archived = http.expectOne(
      (request) => request.url === '/api/v1/catalogue/authoring/items/page',
    );
    expect(archived.request.params.get('editorial_state')).toBe('archived');
    expect(archived.request.params.get('q')).toBe('Moskvich');
    expect(archived.request.params.get('page')).toBe('2');
    expect(archived.request.params.get('page_size')).toBe('24');
    archived.flush({ items: [], total: 0, page: 2, page_size: 24 });
    service.listItemsPage().subscribe();
    const ordinary = http.expectOne(
      (request) => request.url === '/api/v1/catalogue/authoring/items/page',
    );
    expect(ordinary.request.params.has('editorial_state')).toBe(false);
    ordinary.flush({ items: [], total: 0, page: 1, page_size: 24 });
  });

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

    service.action('items', record, 'delete').subscribe();
    const deletion = http.expectOne('/api/v1/catalogue/authoring/items/a9/delete');
    expect(deletion.request.body).toEqual({ expected_lock_version: 7 });
    deletion.flush({ ...record, editorial_state: 'deleted', lock_version: 8 });
  });

  it('persists placeholder settings and submits optional grouping with a new model', () => {
    service
      .create('manufacturers', { name: 'Technopark', is_catalogue_placeholder: true })
      .subscribe();
    const manufacturer = http.expectOne('/api/v1/catalogue/authoring/manufacturers');
    expect(manufacturer.request.body.is_catalogue_placeholder).toBe(true);
    manufacturer.flush({ ...record, name: 'Technopark', is_catalogue_placeholder: true });

    service
      .create('items', {
        name: 'GAZ-3221',
        manufacturer_id: 'maker-a',
        presentation_group_key: 'saratov-lineage',
      })
      .subscribe();
    const model = http.expectOne('/api/v1/catalogue/authoring/items');
    expect(model.request.body).toMatchObject({
      manufacturer_id: 'maker-a',
      series_id: null,
      presentation_group_key: 'saratov-lineage',
    });
    model.flush(record);
  });

  it('patches only the intended title change and keeps canonical identity on the server', () => {
    const existing = {
      ...record,
      display_name_ru: '  ВАЗ-2101  ',
      description_en: 'Kept on the server',
      article_number: '001',
    };
    service
      .update('items', existing, {
        name: existing.name,
        display_name_ru: 'ВАЗ-2101',
        display_name_en: 'Lada 1200',
        series_id: null,
        brand_id: null,
        article_number: '001',
        aliases: [],
      })
      .subscribe();
    const update = http.expectOne('/api/v1/catalogue/authoring/items/a9');
    expect(update.request.body).toEqual({ display_name_en: 'Lada 1200', expected_lock_version: 7 });
    update.flush(existing);
  });

  it('uses group revision for add, move and remove calls', () => {
    const group = {
      key: 'saratov-lineage',
      display_name_en: 'Saratov Line',
      display_name_ru: 'Саратовская линия',
      lock_version: 7,
      item_count: 52,
      member_position: 52,
    };
    const url = '/api/v1/catalogue/authoring/presentation-groups/saratov-lineage/items/a9';
    service.updatePresentationMembership(group, record.id).subscribe();
    const add = http.expectOne(url);
    expect(add.request.body).toEqual({ expected_lock_version: 7 });
    add.flush(group);

    service.updatePresentationMembership(group, record.id, 2).subscribe();
    const move = http.expectOne(url);
    expect(move.request.body).toEqual({ expected_lock_version: 7, position: 2 });
    move.flush({ ...group, lock_version: 8, member_position: 2 });

    service.removePresentationMembership(group, record.id).subscribe();
    const remove = http.expectOne(`${url}?expected_lock_version=7`);
    expect(remove.request.method).toBe('DELETE');
    expect(remove.request.body).toEqual({});
    expect(remove.request.detectContentTypeHeader()).toBe('application/json');
    remove.flush({ ...group, lock_version: 8, member_position: null });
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
