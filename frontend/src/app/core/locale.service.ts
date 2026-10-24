import { DOCUMENT } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { catchError, map, Observable, of } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type AppLocale = 'en' | 'ru';

@Injectable({ providedIn: 'root' })
export class LocaleService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly document = inject(DOCUMENT);
  private readonly http = inject(HttpClient);
  readonly current: AppLocale = this.document.documentElement.lang === 'ru' ? 'ru' : 'en';

  constructor() {
    this.remember(this.current);
  }

  url(locale: AppLocale): string {
    const location = this.document.location;
    const activePrefix = `/${this.current}`;
    const logicalPath =
      location.pathname === activePrefix
        ? '/'
        : location.pathname.startsWith(`${activePrefix}/`)
          ? location.pathname.slice(activePrefix.length)
          : location.pathname;
    return `/${locale}${logicalPath || '/'}${location.search}${location.hash}`;
  }

  switch(event: Event, locale: AppLocale, authenticated: boolean): void {
    if (locale === this.current) {
      event.preventDefault();
      return;
    }
    event.preventDefault();
    this.remember(locale);
    const navigate = () =>
      this.document.location.assign(
        '__TAURI_INTERNALS__' in globalThis ? this.nativeUrl(locale) : this.url(locale),
      );
    if (!authenticated) {
      navigate();
      return;
    }
    this.updatePreference(locale).subscribe({ next: navigate });
  }

  updatePreference(locale: AppLocale): Observable<boolean> {
    this.remember(locale);
    return this.http.patch(`${this.apiBase}/auth/me/locale`, { preferred_locale: locale }).pipe(
      map(() => true),
      catchError(() => of(false)),
    );
  }

  private remember(locale: AppLocale): void {
    const secure = this.document.location.protocol === 'https:' ? '; Secure' : '';
    try {
      this.document.cookie = `smc-locale=${locale}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
      globalThis.localStorage.setItem('oma-verstas.locale', locale);
    } catch {
      // Native custom protocols or blocked storage must not break locale switching.
    }
  }

  private nativeUrl(locale: AppLocale): string {
    const target = new URL(this.url(locale), this.document.location.href);
    const nativeHash = this.document.location.hash.startsWith('#/')
      ? this.document.location.hash
      : '';
    const hashRoute = nativeHash.slice(2).split(/[?#]/u, 1)[0];
    const requestedRoute = new URL(this.document.location.href).searchParams.get('nativeRoute');
    const route =
      hashRoute ||
      requestedRoute ||
      target.pathname.replace(/^\/(?:en|ru)\/?/u, '') ||
      'collections/local';
    const destinationHash = nativeHash || `#/${route}${target.search}${target.hash}`;
    return `/${locale}/index.html?nativeRoute=${encodeURIComponent(route)}${destinationHash}`;
  }
}
