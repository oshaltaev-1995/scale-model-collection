import { DOCUMENT } from '@angular/common';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';

import { API_BASE_URL } from './api-base-url';
import { LocaleService } from './locale.service';
import { PendingLocaleNavigationService } from './pending-locale-navigation.service';
import { EditorLeaveState } from '../ui/editor-unsaved-changes';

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
    Object.assign(documentStub.location, {
      protocol: 'http:',
      pathname: '/ru/items/item-a',
      search: '?tab=history',
      hash: '#record',
      href: 'http://localhost/ru/items/item-a?tab=history#record',
    });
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
    try {
      TestBed.inject(HttpTestingController).verify();
    } finally {
      vi.useRealTimers();
      vi.restoreAllMocks();
      delete (globalThis as typeof globalThis & { __TAURI_INTERNALS__?: object })
        .__TAURI_INTERNALS__;
      TestBed.resetTestingModule();
    }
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

  it.each(['ru', 'en'] as const)(
    'preserves the exact Saratov execution/colour link when changing from %s',
    (from) => {
      const to = from === 'ru' ? 'en' : 'ru';
      const route =
        '/catalogue/items/model-a?execution=execution-a&colour=colour-a&return=%2Fcatalogue%3Fq%3Dtaxi#catalogue-facts-title';
      const parsed = new URL(`/${from}${route}`, 'http://localhost');
      Object.assign(documentStub.location, {
        pathname: parsed.pathname,
        search: parsed.search,
        hash: parsed.hash,
        href: parsed.href,
      });
      documentStub.documentElement.lang = from;
      const locale = TestBed.inject(LocaleService);
      expect(locale.url(to)).toBe(`/${to}${route}`);
      locale.switch(new Event('click'), to, false);
      expect(assign).toHaveBeenCalledExactlyOnceWith(`/${to}${route}`);
      documentStub.documentElement.lang = 'ru';
    },
  );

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
  it('keeps locale preferences untouched on Stay and ignores repeated clicks during a decision', async () => {
    const locale = TestBed.inject(LocaleService);
    const http = TestBed.inject(HttpTestingController);
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const state = new EditorLeaveState();
    const blocker = vi.fn(() => state.request(true));
    navigation.register(blocker);
    const remember = vi.spyOn(Storage.prototype, 'setItem');
    const cookie = documentStub.cookie;
    locale.switch(new Event('click'), 'en', true);
    locale.switch(new Event('click'), 'en', true);
    expect(state.open()).toBe(true);
    expect(blocker).toHaveBeenCalledOnce();
    expect(documentStub.cookie).toBe(cookie);
    expect(remember).not.toHaveBeenCalled();
    http.expectNone('/api/v1/auth/me/locale');
    state.stay();
    await Promise.resolve();
    expect(assign).not.toHaveBeenCalled();
    expect(documentStub.cookie).toBe(cookie);
    expect(navigation.leaving()).toBe(false);
  });

  it.each([
    '/account?tab=details#account-name',
    '/catalogue/manage?kind=manufacturers&edit=maker-a&returnTo=%2Fcatalogue%3Fpage%3D2#logo',
    '/catalogue/manage?kind=series&edit=series-a&manufacturer=maker-a#description',
    '/catalogue/manage/items/model-a?edit=1&candidate=image-a#image',
  ])('moves only after Leave and preserves the exact localized path context: %s', async (path) => {
    const parsed = new URL('/ru' + path, 'http://localhost');
    Object.assign(documentStub.location, {
      pathname: parsed.pathname,
      search: parsed.search,
      hash: parsed.hash,
      href: parsed.href,
    });
    const locale = TestBed.inject(LocaleService);
    const http = TestBed.inject(HttpTestingController);
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const state = new EditorLeaveState();
    const guard = navigation.register(() => state.request(true));
    locale.switch(new Event('click'), 'en', true);
    http.expectNone('/api/v1/auth/me/locale');
    state.leave();
    await Promise.resolve();
    await Promise.resolve();
    expect(navigation.leaving()).toBe(true);
    expect(guard.consumeApprovedUnload()).toBe(false);
    const request = http.expectOne('/api/v1/auth/me/locale');
    locale.switch(new Event('click'), 'en', true);
    request.flush({ code: 'AUTH_LOCALE_UPDATED' });
    expect(assign).toHaveBeenCalledExactlyOnceWith('/en' + path);
    expect(guard.consumeApprovedUnload()).toBe(true);
    expect(guard.consumeApprovedUnload()).toBe(false);
    expect(documentStub.cookie).toContain('smc-locale=en');
  });

  it('cancels a pending preference request when its form disappears and permits the next page to switch', () => {
    const locale = TestBed.inject(LocaleService);
    const http = TestBed.inject(HttpTestingController);
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const guard = navigation.register(() => true);
    locale.switch(new Event('click'), 'en', true);
    const old = http.expectOne('/api/v1/auth/me/locale');
    guard.destroy();
    expect(old.cancelled).toBe(true);
    expect(navigation.leaving()).toBe(false);
    documentStub.location.pathname = '/ru/wishlist';
    locale.switch(new Event('click'), 'en', false);
    expect(assign).toHaveBeenCalledExactlyOnceWith('/en/wishlist?tab=history#record');
  });

  it('uses the existing navigation fallback when the preference request fails or stalls', async () => {
    vi.useFakeTimers();
    const locale = TestBed.inject(LocaleService);
    const http = TestBed.inject(HttpTestingController);
    locale.switch(new Event('click'), 'en', true);
    const request = http.expectOne('/api/v1/auth/me/locale');
    await vi.advanceTimersByTimeAsync(2501);
    expect(request.cancelled).toBe(true);
    expect(assign).toHaveBeenCalledOnce();
  });

  it('releases the form and unload approval if assign throws, without consuming its draft', () => {
    const locale = TestBed.inject(LocaleService);
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const blocker = vi.fn(() => true);
    const guard = navigation.register(blocker);
    assign.mockImplementationOnce(() => {
      throw new Error('Navigation unavailable');
    });
    locale.switch(new Event('click'), 'en', false);
    expect(navigation.leaving()).toBe(false);
    expect(guard.consumeApprovedUnload()).toBe(false);
    expect(documentStub.cookie).toContain('smc-locale=ru');
    locale.switch(new Event('click'), 'en', false);
    expect(assign).toHaveBeenCalledTimes(2);
    expect(blocker).toHaveBeenCalledTimes(2);
  });

  it('does not warn or write for an already active locale', () => {
    const locale = TestBed.inject(LocaleService);
    const blocker = vi.fn(() => false);
    TestBed.inject(PendingLocaleNavigationService).register(blocker);
    const remember = vi.spyOn(Storage.prototype, 'setItem');
    locale.switch(new Event('click'), 'ru', true);
    expect(blocker).not.toHaveBeenCalled();
    expect(remember).not.toHaveBeenCalled();
    expect(assign).not.toHaveBeenCalled();
    TestBed.inject(HttpTestingController).expectNone('/api/v1/auth/me/locale');
  });
  it('unfreezes a still-mounted form that becomes inactive while preference saving is pending', () => {
    const locale = TestBed.inject(LocaleService);
    const http = TestBed.inject(HttpTestingController);
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    let active = true;
    navigation.register(
      () => true,
      () => active,
    );
    locale.switch(new Event('click'), 'en', true);
    const old = http.expectOne('/api/v1/auth/me/locale');
    active = false;
    old.flush({ code: 'AUTH_LOCALE_UPDATED' });
    expect(assign).not.toHaveBeenCalled();
    expect(navigation.leaving()).toBe(false);
    locale.switch(new Event('click'), 'en', false);
    expect(assign).toHaveBeenCalledOnce();
  });
});
