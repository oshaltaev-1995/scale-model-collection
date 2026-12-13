import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { CatalogueLogoService, CatalogueLogoUploadCommand } from './catalogue-logo.service';

describe('CatalogueLogoService language slots', () => {
  let api: CatalogueLogoService;
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    api = TestBed.inject(CatalogueLogoService);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());

  it('defaults old callers to the common slot and scopes explicit language history requests', () => {
    api.getTarget('manufacturer', 'maker').subscribe();
    const common = http.expectOne((request) => request.url.endsWith('/manufacturer/maker'));
    expect(common.request.params.get('locale_scope')).toBe('default');
    common.flush({});
    api.getTarget('series', 'series-id', 'english-cursor', 'en').subscribe();
    const english = http.expectOne((request) => request.url.endsWith('/series/series-id'));
    expect(english.request.params.get('locale_scope')).toBe('en');
    expect(english.request.params.get('history_cursor')).toBe('english-cursor');
    english.flush({});
  });

  it('sends an explicit English upload command and disables only an exact observed logo ID', () => {
    const command: CatalogueLogoUploadCommand = {
      target_kind: 'manufacturer',
      target_key: 'maker',
      locale_scope: 'en',
      filename: 'english.png',
      media_type: 'image/png',
      rights_basis: 'generated',
      source_url: null,
      rights_holder: null,
      author: null,
      usage_context: 'English navigation logo',
      legal_note: 'OMA VERSTAS generated artwork',
      public_attribution: null,
      rights_confirmed: true,
      idempotency_key: 'command-id',
      expected_active_logo_id: 'english-active-id',
      expected_content_sha256: 'a'.repeat(64),
    };
    api.createUploadIntent(command).subscribe();
    const upload = http.expectOne('/api/v1/catalogue/logos/upload-intent');
    expect(upload.request.body).toEqual(command);
    upload.flush({});
    api.disable('english-active-id', 'disable-id').subscribe();
    const disable = http.expectOne('/api/v1/catalogue/logos/english-active-id/disable');
    expect(disable.request.body).toEqual({
      idempotency_key: 'disable-id',
      expected_active_logo_id: 'english-active-id',
    });
    disable.flush({});
  });
  it('clears only a reviewed target and locale, including a fallback-only slot', () => {
    const command = {
      locale_scope: 'ru' as const,
      expected_active_logo_id: null,
      idempotency_key: 'clear-command',
    };
    api.clearTarget('manufacturer_group', 'nash-avtoprom', command).subscribe();
    const clear = http.expectOne(
      '/api/v1/catalogue/logos/targets/manufacturer_group/nash-avtoprom/clear',
    );
    expect(clear.request.method).toBe('POST');
    expect(clear.request.body).toEqual(command);
    clear.flush({
      operation_kind: 'clear',
      logo_id: null,
      locale_scope: 'ru',
      status: 'succeeded',
    });
  });
});
