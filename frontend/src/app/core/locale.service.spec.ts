import { DOCUMENT } from '@angular/common';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';

import { API_BASE_URL } from './api-base-url';
import { LocaleService } from './locale.service';

describe('LocaleService', () => {
  const assign = vi.fn();
  const documentStub = {
    documentElement: { lang: 'ru' },
    location: {
      protocol: 'http:',
      pathname: '/ru/items/item-a',
      search: '?tab=history',
      hash: '#record',
      href: 'http://localhost/ru/items/item-a?tab=history#record',
      assign,
    },
    cookie: '',
  };

  beforeEach(() => {
    assign.mockReset();
    documentStub.cookie = '';
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
        { provide: DOCUMENT, useValue: documentStub },
      ],
    });
  });

  afterEach(() => {
    delete (globalThis as typeof globalThis & { __TAURI_INTERNALS__?: object }).__TAURI_INTERNALS__;
  });

  it('preserves the logical route, parameters, query and fragment', () => {
    const locale = TestBed.inject(LocaleService);
    expect(locale.url('en')).toBe('/en/items/item-a?tab=history#record');
  });

  it('persists an authenticated explicit locale choice before navigating', () => {
    const locale = TestBed.inject(LocaleService);
    const http = TestBed.inject(HttpTestingController);
    const event = new Event('click');
    vi.spyOn(event, 'preventDefault');

    locale.switch(event, 'en', true);
    expect(assign).not.toHaveBeenCalled();
    const request = http.expectOne('/api/v1/auth/me/locale');
    expect(request.request.method).toBe('PATCH');
    expect(request.request.body).toEqual({ preferred_locale: 'en' });
    request.flush({ code: 'AUTH_LOCALE_UPDATED' });

    expect(event.preventDefault).toHaveBeenCalled();
    expect(documentStub.cookie).toContain('smc-locale=en');
    expect(assign).toHaveBeenCalledWith('/en/items/item-a?tab=history#record');
    http.verify();
  });

  it('loads the physical localized entry before restoring a native route', () => {
    (globalThis as typeof globalThis & { __TAURI_INTERNALS__?: object }).__TAURI_INTERNALS__ = {};
    const locale = TestBed.inject(LocaleService);

    locale.switch(new Event('click'), 'en', false);

    expect(assign).toHaveBeenCalledWith(
      '/en/index.html?nativeRoute=items%2Fitem-a#/items/item-a?tab=history#record',
    );
  });

  it('preserves a native hash route while switching localized entry documents', () => {
    (globalThis as typeof globalThis & { __TAURI_INTERNALS__?: object }).__TAURI_INTERNALS__ = {};
    documentStub.location.pathname = '/ru/index.html';
    documentStub.location.search = '?nativeRoute=collections%2Flocal';
    documentStub.location.hash = '#/collections/local?view=cards#photos';
    documentStub.location.href =
      'tauri://localhost/ru/index.html?nativeRoute=collections%2Flocal#/collections/local?view=cards#photos';
    const locale = TestBed.inject(LocaleService);

    locale.switch(new Event('click'), 'en', false);

    expect(assign).toHaveBeenCalledWith(
      '/en/index.html?nativeRoute=collections%2Flocal#/collections/local?view=cards#photos',
    );
  });
});
