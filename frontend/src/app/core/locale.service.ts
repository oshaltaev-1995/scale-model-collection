import { DOCUMENT } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { catchError, map, Observable, of, Subscription, timeout } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { PendingLocaleNavigationService } from './pending-locale-navigation.service';

export type AppLocale = 'en' | 'ru';

@Injectable({ providedIn: 'root' })
export class LocaleService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly document = inject(DOCUMENT);
  private readonly http = inject(HttpClient);
  private readonly navigation = inject(PendingLocaleNavigationService);
  private switchPending = false;
  private switchGeneration = 0;
  private preferenceRequest?: Subscription;
  readonly current: AppLocale = this.document.documentElement.lang === 'ru' ? 'ru' : 'en';

  constructor() {
    this.remember(this.current);
    this.navigation.cancelled$.pipe(takeUntilDestroyed()).subscribe(() => {
      this.switchGeneration += 1;
      this.switchPending = false;
      this.preferenceRequest?.unsubscribe();
    });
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
    event.preventDefault();
    if (locale === this.current || this.switchPending) return;
    this.switchPending = true;
    const generation = ++this.switchGeneration;
    const destination =
      '__TAURI_INTERNALS__' in globalThis ? this.nativeUrl(locale) : this.url(locale);
    const proceed = (allowed: boolean) => {
      if (generation !== this.switchGeneration) return;
      if (!allowed) {
        this.switchPending = false;
        return;
      }
      const navigate = () => {
        if (generation !== this.switchGeneration || !this.navigation.armUnload()) return;
        try {
          this.document.location.assign(destination);
        } catch {
          this.navigation.cancel();
          this.remember(this.current);
        }
      };
      if (!authenticated) {
        this.remember(locale);
        navigate();
        return;
      }
      this.preferenceRequest = this.updatePreference(locale)
        .pipe(
          timeout(2500),
          catchError(() => of(false)),
        )
        .subscribe({ next: navigate });
    };
    const decision = this.navigation.request();
    if (typeof decision === 'boolean') proceed(decision);
    else void decision.then(proceed);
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
