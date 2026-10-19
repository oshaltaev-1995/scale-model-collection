import { DOCUMENT } from '@angular/common';
import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideHttpClientTesting, HttpTestingController } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { appLocaleInterceptor } from './app-locale.interceptor';

describe('appLocaleInterceptor', () => {
  afterEach(() => TestBed.resetTestingModule());

  it.each(['en', 'ru'] as const)(
    'sends the active %s bundle locale to same-origin APIs',
    (locale) => {
      const testDocument = window.document.implementation.createHTMLDocument();
      testDocument.documentElement.lang = locale;
      TestBed.configureTestingModule({
        providers: [
          provideHttpClient(withInterceptors([appLocaleInterceptor])),
          provideHttpClientTesting(),
          { provide: DOCUMENT, useValue: testDocument },
        ],
      });
      const http = TestBed.inject(HttpClient);
      const controller = TestBed.inject(HttpTestingController);

      http.get('/api/v1/catalogue/items').subscribe();
      const request = controller.expectOne('/api/v1/catalogue/items');
      expect(request.request.headers.get('X-OMA-Locale')).toBe(locale);
      request.flush({});
      controller.verify();
    },
  );

  it('does not attach application headers to an external request', () => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([appLocaleInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    const http = TestBed.inject(HttpClient);
    const controller = TestBed.inject(HttpTestingController);

    http.get('https://example.test/reference').subscribe();
    const request = controller.expectOne('https://example.test/reference');
    expect(request.request.headers.has('X-OMA-Locale')).toBe(false);
    request.flush({});
    controller.verify();
  });
});
