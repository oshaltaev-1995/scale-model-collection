import { DOCUMENT } from '@angular/common';
import { computed, DestroyRef, inject, Injectable, InjectionToken, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router } from '@angular/router';

import { catalogueSectionKey } from './catalogue.service';
import { ga4Config } from './ga4-config';
import { NativeRuntimeService } from './native-runtime.service';

export const SITE_ANALYTICS_CONFIG = new InjectionToken<typeof ga4Config>('Site analytics', {
  factory: () => ga4Config,
});

type Consent = 'granted' | 'denied';
type Language = 'en' | 'ru';
type TagWindow = Window & {
  dataLayer?: IArguments[];
  gtag?: (...args: unknown[]) => void;
  [key: `ga-disable-${string}`]: boolean;
};

const preferenceKey = 'oma-verstas.analytics.v1';
const noAds = {
  ad_storage: 'denied',
  ad_user_data: 'denied',
  ad_personalization: 'denied',
} as const;

// Reconstruct analytics fields from a closed list. Never use document.title,
// document.referrer, raw URL, search text, hash, router state or user data.
const publicTitles = new Map<string, [string, string]>([
  ['/', ['Home', 'Главная']],
  ['/catalogue', ['Catalogue', 'Каталог']],
  ['/catalogue/search', ['Catalogue search', 'Поиск по каталогу']],
  ['/terms', ['Terms of Use', 'Пользовательское соглашение']],
  ['/privacy-policy', ['Privacy policy', 'Политика обработки персональных данных']],
  ['/contacts', ['Contacts', 'Контакты']],
  ['/support-project', ['Support project', 'Поддержать проект']],
]);

interface PublicPage {
  path: string;
  title: string;
}

export function publicAnalyticsPage(path: string, language: Language): PublicPage | null {
  const title = publicTitles.get(path);
  const local = language === 'ru' ? 1 : 0;
  if (title) return { path, title: title[local] };

  const section = /^\/catalogue\/sections\/([a-z-]+)$/u.exec(path);
  if (section && catalogueSectionKey(section[1]))
    return { path, title: ['Catalogue section', 'Раздел каталога'][local] };

  // Catalogue identities distinguish transitions locally. Do not send even
  // public UUIDs, as an arbitrary ID might have been pasted into a URL.
  const detail =
    /^\/catalogue\/(items|series|manufacturers)\/[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}(\/guide)?$/iu.exec(
      path,
    );
  if (!detail) return null;
  if (detail[2]) {
    return detail[1] === 'items'
      ? {
          path: '/catalogue/items/guide',
          title: ['Model information', 'Информация о модели'][local],
        }
      : null;
  }
  switch (detail[1]) {
    case 'items':
      return { path: '/catalogue/items', title: ['Model', 'Модель'][local] };
    case 'manufacturers':
      return { path: '/catalogue/manufacturers', title: ['Manufacturer', 'Производитель'][local] };
    case 'series':
      return { path: '/catalogue/series', title: ['Series', 'Серия'][local] };
    default:
      return null;
  }
}

function choice(value: string | null): Consent | null {
  return value === 'granted' || value === 'denied' ? value : null;
}

@Injectable({ providedIn: 'root' })
export class SiteAnalyticsService {
  private readonly config = inject(SITE_ANALYTICS_CONFIG);
  private readonly doc = inject(DOCUMENT);
  private readonly view = this.doc.defaultView as TagWindow | null;
  private readonly lang: Language = this.doc.documentElement.lang === 'ru' ? 'ru' : 'en';
  readonly enabled =
    !!this.config &&
    !!this.view &&
    this.view.location.origin === this.config.origin &&
    !inject(NativeRuntimeService).isNative;
  private readonly consent = signal<Consent | null>(null);
  readonly preference = this.consent.asReadonly();
  private readonly settingsOpen = signal(false);
  readonly pausedUntilReload = signal(false);
  private readonly prompt = signal(false);
  readonly visible = computed(
    () => this.enabled && (this.settingsOpen() || (this.prompt() && !this.consent())),
  );
  private page: PublicPage | null = null;
  private lastPath?: string;
  private previous = '';
  private counted = false;
  private installed = false;
  private waitingForWorker = false;
  private readonly disableKey = `ga-disable-${this.config?.measurementId}` as const;

  constructor() {
    if (!this.enabled || !this.view) return;
    const browser = this.view;
    const router = inject(Router);
    const destroy = inject(DestroyRef);
    try {
      this.consent.set(choice(browser.localStorage.getItem(preferenceKey)));
    } catch {
      // Storage is optional. No persisted choice means no automatic opt-in.
    }
    const sync = (event: StorageEvent) => {
      if (event.key !== preferenceKey && event.key !== null) return;
      if (event.storageArea && event.storageArea !== browser.localStorage) return;
      this.apply(choice(event.newValue));
    };
    const restore = (event: PageTransitionEvent) => {
      if (!event.persisted) return;
      // Other tabs may have withdrawn consent while this document was frozen.
      try {
        this.apply(choice(browser.localStorage.getItem(preferenceKey)));
      } catch {
        this.apply(null);
      }
    };
    browser.addEventListener('storage', sync);
    browser.addEventListener('pageshow', restore);
    // The unversioned worker can still block collect until its replacement takes control.
    // Re-check the current page and consent then, without replaying earlier navigation.
    const workers = browser.navigator.serviceWorker;
    if (workers?.controller?.scriptURL.endsWith('/ngsw-worker.js')) {
      this.waitingForWorker = true;
      const resume = () => {
        this.waitingForWorker = false;
        this.measure();
      };
      workers.addEventListener('controllerchange', resume, { once: true });
      destroy.onDestroy(() => workers.removeEventListener('controllerchange', resume));
    }
    destroy.onDestroy(() => {
      browser.removeEventListener('storage', sync);
      browser.removeEventListener('pageshow', restore);
      if (this.installed) browser[this.disableKey] = true;
    });
    router.events.pipe(takeUntilDestroyed(destroy)).subscribe((event) => {
      if (event instanceof NavigationEnd) this.navigate(event.urlAfterRedirects);
    });
    // Bootstrap may occur before or after the initial NavigationEnd.
    if (router.navigated) this.navigate(router.url);
  }

  openSettings(): void {
    this.settingsOpen.set(true);
  }

  closeSettings(): void {
    this.settingsOpen.set(false);
  }

  choose(consent: Consent): void {
    if (!this.enabled) return;
    try {
      this.view?.localStorage.setItem(preferenceKey, consent);
    } catch {
      // Respect the current choice for this document if storage is blocked.
    }
    this.apply(consent);
  }

  private apply(consent: Consent | null): void {
    this.settingsOpen.set(false);
    if (this.consent() === consent) return;
    this.consent.set(consent);
    if (consent !== 'granted') {
      this.previous = '';
      if (this.installed && this.view) {
        this.view[this.disableKey] = true;
        // ga-disable prevents new measurements. The Google tag can still
        // flush a previously queued batch several seconds after withdrawal.
        // Tighten this document's policy without disturbing the API or images.
        if (!this.pausedUntilReload()) {
          const policy = this.doc.createElement('meta');
          policy.httpEquiv = 'Content-Security-Policy';
          policy.content = "connect-src 'self' https://storage.yandexcloud.net";
          policy.dataset['analyticsRevoked'] = '';
          this.doc.head.append(policy);
          this.pausedUntilReload.set(true);
        }
        this.view.gtag?.('consent', 'update', { ...noAds, analytics_storage: 'denied' });
      }
      this.expireCookies();
      return;
    }
    this.measure();
  }

  private navigate(url: string): void {
    const path = url.split(/[?#]/u, 1)[0].replace(/\/$/u, '') || '/';
    if (this.lastPath === path) return;
    this.lastPath = path;
    this.page = publicAnalyticsPage(path, this.lang);
    this.prompt.set(!!this.page && path !== '/privacy-policy');
    this.counted = false;
    if (!this.page) {
      this.previous = '';
      if (this.installed && this.view) this.view[this.disableKey] = true;
      return;
    }
    this.measure();
  }

  private measure(): void {
    const w = this.view;
    if (
      !this.page ||
      !this.config ||
      !w ||
      this.waitingForWorker ||
      this.consent() !== 'granted' ||
      this.pausedUntilReload()
    )
      return;
    const { measurementId, origin } = this.config;
    const fields = {
      page_location: origin + '/' + this.lang + this.page.path,
      page_referrer: this.previous,
      page_title: 'OMA VERSTAS — ' + this.page.title,
    };
    w[this.disableKey] = false;
    if (!this.installed) {
      this.installed = true;
      w.dataLayer ??= [];
      // The Google tag consumes Arguments objects, not arbitrary event objects.
      w.gtag = function () {
        w.dataLayer!.push(arguments); // eslint-disable-line prefer-rest-params
      };
      w.gtag('consent', 'default', { ...noAds, analytics_storage: 'denied' });
      w.gtag('consent', 'update', { ...noAds, analytics_storage: 'granted' });
      w.gtag('set', { ...fields, send_page_view: false, ads_data_redaction: true });
      w.gtag('js', new Date());
      w.gtag('config', measurementId, {
        send_page_view: false,
        allow_google_signals: false,
        allow_ad_personalization_signals: false,
        cookie_domain: 'none',
        cookie_flags: 'SameSite=Lax;Secure',
      });
      const script = this.doc.createElement('script');
      script.async = true;
      script.referrerPolicy = 'no-referrer';
      // Let the browser use script-src. The worker's fetch would need a wider connect-src.
      script.src = `https://www.googletagmanager.com/gtag/js?id=${measurementId}&ngsw-bypass=1`;
      this.doc.head.append(script);
    } else {
      w.gtag?.('set', fields);
    }
    if (this.counted) return;
    this.counted = true;
    this.previous = fields.page_location;
    w.gtag?.('event', 'page_view', { ...fields, send_to: measurementId });
  }

  private expireCookies(): void {
    const suffix = this.config?.measurementId.slice(2);
    for (const name of ['_ga', '_ga_' + suffix]) {
      const expired = name + '=; Path=/; Max-Age=0; SameSite=Lax; Secure';
      // Some tag versions write a Domain cookie even with cookie_domain=none.
      this.doc.cookie = expired;
      this.doc.cookie = expired + '; Domain=' + this.doc.location.hostname;
    }
  }
}
