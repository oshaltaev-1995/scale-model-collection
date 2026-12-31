import { DOCUMENT } from '@angular/common';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { NavigationEnd, Router } from '@angular/router';
import { Subject } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { startPageSeo } from './page-seo';

describe('public page metadata', () => {
  const item = '/catalogue/items/3aed2932-abcf-4024-9c92-7ea9457eac96';
  const base = 'https://omaverstas.com';
  const summary = {
    title: 'РАФ',
    description: 'РАФ · 1:43',
    image: base + '/api/v1/seo/images/' + item.split('/').pop() + '.webp',
  };
  const events = new Subject<NavigationEnd>();
  const go = (url: string) => events.next(new NavigationEnd(1, url, url));
  let doc: Document;
  let http: HttpTestingController;
  const canonical = () => doc.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.href;

  const start = (language: 'en' | 'ru') => {
    doc = document.implementation.createHTMLDocument();
    doc.documentElement.lang = language;
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
        { provide: Router, useValue: { events } },
        { provide: DOCUMENT, useValue: doc },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    TestBed.runInInjectionContext(startPageSeo);
  };
  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

  it('keeps a matching server head and never forwards query parameters or fragments', () => {
    start('ru');
    doc.title = 'Server title';
    const link = doc.createElement('link');
    link.rel = 'canonical';
    link.href = base + '/ru' + item;
    doc.head.appendChild(link);
    go(item + '?token=private');
    expect(doc.title).toBe('Server title');
    go(item + '/guide?colour=test#secret');
    http.expectOne('/api/v1/seo/page/ru' + item + '/guide').flush(summary);
    go(item + '/guide?colour=second');
    expect(doc.title).toBe('РАФ');
    expect(canonical()).toBe(base + '/ru' + item + '/guide');
    expect(doc.head.querySelectorAll('link[hreflang]')).toHaveLength(2);
    expect(doc.head.querySelector('meta[property="og:image"]')?.getAttribute('content')).toBe(
      summary.image,
    );
    expect(doc.head.innerHTML).not.toContain('secret');
  });
  it('cancels a slow preview, clears private routes and restores localized landing metadata', () => {
    start('en');
    go('/');
    expect(doc.head.querySelectorAll('link[hreflang]')).toHaveLength(3);
    go(item);
    const pending = http.expectOne('/api/v1/seo/page/en' + item);
    for (const url of [
      '/s/private',
      '/login',
      '/collections',
      '/catalogue/search?q=text',
      '/reset-password?token=private',
      '/catalogue/items/bad-id',
    ]) {
      go(url);
      expect(doc.title).toBe('OMA VERSTAS — Scale Model Car Catalogue');
      expect(canonical()).toBeUndefined();
      expect(doc.head.querySelector('meta[name="robots"]')?.getAttribute('content')).toContain(
        'noindex',
      );
      expect(doc.head.querySelector('meta[property^="og:"]')).toBeNull();
      expect(doc.head.innerHTML).not.toContain('private');
    }
    expect(pending.cancelled).toBe(true);
    go('/catalogue');
    expect(canonical()).toBe(base + '/en/catalogue');
    expect(doc.title).toContain('Catalogue');
    expect(doc.head.querySelector('meta[name="robots"]')).toBeNull();
  });
  it('ignores stale home metadata on a deep link and excludes missing pages', () => {
    start('ru');
    go(item);
    http
      .expectOne('/api/v1/seo/page/ru' + item)
      .flush(null, { status: 404, statusText: 'Not found' });
    expect(canonical()).toBeUndefined();
    expect(doc.head.querySelector('meta[name="robots"]')).not.toBeNull();
    go('/contacts');
    http
      .expectOne('/api/v1/seo/page/ru/contacts')
      .flush({ ...summary, image: 'https://example.test/secret' });
    expect(doc.head.innerHTML).not.toContain('example.test');
    expect(canonical()).toBe(base + '/ru/contacts');
  });
});
