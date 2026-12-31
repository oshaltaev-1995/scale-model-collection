import { DOCUMENT } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router } from '@angular/router';
import { EMPTY, catchError, distinctUntilChanged, filter, map, of, switchMap } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { nativeRuntimeAvailable } from './native-runtime.service';
import metadata from './site-metadata.json';

const origin = 'https://omaverstas.com';
const publicDetail =
  /^\/(?:contacts|terms|privacy-policy|support-project|catalogue\/(?:sections\/(?:saratov-lineage|soviet-factory-models|nash-avtoprom)|items\/[a-f0-9-]{36}(?:\/guide)?|(?:manufacturers|series)\/[a-f0-9-]{36}))$/u;

interface Page {
  title: string;
  description: string;
  image: string;
  imageAlt?: string;
}

function applyHead(
  doc: Document,
  lang: 'ru' | 'en',
  path: string,
  page: Page | null,
  loading = false,
) {
  doc.head
    .querySelectorAll(
      'meta[name="description"], meta[name="robots"], meta[property^="og:"], meta[name^="twitter:"], link[rel="canonical"], link[hreflang]',
    )
    .forEach((tag) => tag.remove());
  doc.title = page?.title || metadata.publicSiteMetadata[lang].site.title;
  const meta = (key: string, content: string) => {
    const tag = doc.createElement('meta');
    tag.setAttribute(key.startsWith('og:') ? 'property' : 'name', key);
    tag.content = content;
    doc.head.appendChild(tag);
  };
  if (!page) {
    if (!loading) meta('robots', 'noindex, nofollow, noarchive');
    return;
  }
  const link = (href: string, hreflang?: string) => {
    const tag = doc.createElement('link');
    tag.rel = hreflang ? 'alternate' : 'canonical';
    if (hreflang) tag.hreflang = hreflang;
    tag.href = href;
    doc.head.appendChild(tag);
  };
  const url = origin + '/' + lang + path;
  link(url);
  for (const locale of ['ru', 'en']) link(origin + '/' + locale + path, locale);
  if (path === '/') link(origin + '/', 'x-default');
  meta('description', page.description);
  meta('og:url', url);
  meta('og:locale', metadata.publicSiteMetadata[lang].site.locale);
  meta('og:locale:alternate', metadata.publicSiteMetadata[lang === 'ru' ? 'en' : 'ru'].site.locale);
  meta('og:site_name', 'OMA VERSTAS');
  meta('og:type', 'website');
  const preview = metadata.socialImageUrl;
  const image = /^https:\/\/omaverstas\.com\/api\/v1\/seo\/images\/[0-9a-f-]{36}\.webp$/u.test(
    page.image,
  )
    ? page.image
    : preview;
  meta('og:image:secure_url', image);
  meta('og:image:type', image === preview ? 'image/png' : 'image/webp');
  if (image === preview) {
    meta('og:image:width', '1672');
    meta('og:image:height', '941');
  }
  meta('twitter:card', 'summary_large_image');
  for (const prefix of ['og:', 'twitter:']) {
    meta(prefix + 'title', page.title);
    meta(prefix + 'description', page.description);
    meta(prefix + 'image', image);
    meta(prefix + 'image:alt', page.imageAlt ?? page.title);
  }
}

// On a direct visit nginx has already rendered the head. SPA transitions and
// offline shells need to update the same tags without forwarding search terms.
export function startPageSeo(): void {
  if (nativeRuntimeAvailable()) return;
  const doc = inject(DOCUMENT);
  const lang = doc.documentElement.lang === 'ru' ? 'ru' : 'en';
  const http = inject(HttpClient);
  const api = inject(API_BASE_URL);
  const copy = metadata.publicSiteMetadata[lang];
  inject(Router)
    .events.pipe(
      filter((event) => event instanceof NavigationEnd),
      map((event) => event.urlAfterRedirects.split(/[?#]/u, 1)[0].replace(/\/$/u, '') || '/'),
      distinctUntilChanged(),
      switchMap((path, index) => {
        const local = path === '/' ? copy.site : path === '/catalogue' ? copy.catalogue : null;
        if (!local && !publicDetail.test(path)) return of({ path, page: null });
        if (
          index === 0 &&
          doc.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.href ===
            origin + '/' + lang + path
        )
          return EMPTY;
        if (local) return of({ path, page: { ...local, image: metadata.socialImageUrl } });
        applyHead(doc, lang, path, null, true);
        return http.get<Page>(api + '/seo/page/' + lang + path).pipe(
          map((page) => ({ path, page })),
          catchError(() => of({ path, page: null })),
        );
      }),
      takeUntilDestroyed(),
    )
    .subscribe(({ path, page }) => applyHead(doc, lang, path, page));
}
