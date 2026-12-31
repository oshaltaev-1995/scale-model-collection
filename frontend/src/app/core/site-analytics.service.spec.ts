import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { NavigationEnd, NavigationStart, provideRouter, Router } from '@angular/router';
import { of, Subject } from 'rxjs';
import { vi } from 'vitest';

import { CookieNotice } from '../ui/cookie-notice';
import { AuthService } from './auth.service';
import { ga4Config as production } from './ga4-config.production';
import { NativeRuntimeService } from './native-runtime.service';
import {
  publicAnalyticsPage,
  SITE_ANALYTICS_CONFIG,
  SiteAnalyticsService,
} from './site-analytics.service';

const id = '3aed2932-abcf-4024-9c92-7ea9457eac96';
const preference = 'oma-verstas.analytics.v1';
const exclusion = 'oma-verstas.analytics.excluded.v1';
const disable = 'ga-disable-' + production.measurementId;
const selector = 'script[src^="https://www.googletagmanager.com/"]';

describe('public site analytics', () => {
  const anonymous = () => ({
    initialized: signal(true),
    initializationFailed: signal(false),
    user: signal<{ analytics_excluded?: boolean; id: string; email: string } | null>(null),
    signedInElsewhere: new Subject<void>(),
    mayMeasureCurrentSession: vi.fn(() => of(true)),
  });
  let auth: ReturnType<typeof anonymous>;
  const owner = { id: 'private-id', email: 'owner@example.invalid', analytics_excluded: true };
  const events = new Subject<NavigationEnd | NavigationStart>();
  function start(
    initial?: string,
    native = false,
    config: typeof production | null = {
      ...production,
      origin: location.origin,
    },
  ) {
    TestBed.configureTestingModule({
      providers: [
        { provide: Router, useValue: { events, navigated: initial !== undefined, url: initial } },
        { provide: NativeRuntimeService, useValue: { isNative: native } },
        { provide: SITE_ANALYTICS_CONFIG, useValue: config },
        { provide: AuthService, useValue: auth },
      ],
    });
    return TestBed.inject(SiteAnalyticsService);
  }
  let sequence = 0;
  const navigate = (url: string) => events.next(new NavigationEnd(++sequence, url, url));
  const commands = () =>
    ((window as Window & { dataLayer?: IArguments[] }).dataLayer ?? []).map((command) =>
      Array.from(command),
    );
  const views = () =>
    commands()
      .filter(([type, name]) => type === 'event' && name === 'page_view')
      .map(([, , args]) => args);
  const original = document.documentElement.lang;
  beforeEach(() => {
    auth = anonymous();
    document.documentElement.lang = 'en';
  });
  afterEach(() => {
    TestBed.resetTestingModule();
    document
      .querySelectorAll(selector + ',meta[data-analytics-revoked]')
      .forEach((node) => node.remove());
    document.documentElement.lang = original;
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    localStorage.removeItem(preference);
    localStorage.removeItem(exclusion);
    for (const key of [disable, 'gtag', 'dataLayer']) Reflect.deleteProperty(window, key);
  });

  it('separates the policy link from the message and offers both choices', () => {
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
    const fixture = TestBed.createComponent(CookieNotice);
    fixture.detectChanges();
    const notice = fixture.nativeElement as HTMLElement;
    expect(notice.querySelector('input[type=checkbox]')).toBeNull();
    expect(notice.querySelector('p')?.textContent).toMatch(/footer\.\s+Learn more/u);
    expect(notice.querySelector('a')?.getAttribute('href')).toContain(
      'privacy-policy#analytics-cookies',
    );
    expect(Array.from(notice.querySelectorAll('button'), (btn) => btn.textContent.trim())).toEqual([
      'Decline',
      'Allow',
    ]);
  });

  it('only offers browser exclusion in settings and preserves consent across changes', async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: '**', component: CookieNotice }]),
        { provide: SITE_ANALYTICS_CONFIG, useValue: { ...production, origin: location.origin } },
        { provide: NativeRuntimeService, useValue: { isNative: false } },
        { provide: AuthService, useValue: auth },
      ],
    });
    const analytics = TestBed.inject(SiteAnalyticsService);
    const router = TestBed.inject(Router);
    await router.navigateByUrl('/');
    const fixture = TestBed.createComponent(CookieNotice);
    const notice = fixture.nativeElement as HTMLElement;
    analytics.openSettings();
    fixture.detectChanges();
    const checkbox = notice.querySelector<HTMLInputElement>('input[type=checkbox]')!;
    expect(checkbox.checked).toBe(false);
    checkbox.click();
    expect(analytics.browserExcluded()).toBe(true);
    expect(localStorage.getItem(exclusion)).toBe('1');
    expect(localStorage.getItem(preference)).toBeNull();
    analytics.choose('granted');
    expect(analytics.visible()).toBe(false);
    expect(document.querySelector(selector)).toBeNull();
    await router.navigateByUrl('/terms');
    analytics.excludeBrowser(false);
    expect(views()).toHaveLength(1);
    expect(views()[0].page_location).toBe(location.origin + '/en/terms');
    analytics.excludeBrowser(true);
    expect(Reflect.get(window, disable)).toBe(true);
    expect(localStorage.getItem(preference)).toBe('granted');
    analytics.excludeBrowser(false);
    await router.navigateByUrl('/contacts');
    expect(analytics.pausedUntilReload()).toBe(true);
    expect(views()).toHaveLength(1);
  });

  it('never sends the first view for excluded accounts, missing flags or an unavailable session', () => {
    localStorage.setItem(preference, 'granted');
    auth.initialized.set(false);
    const analytics = start('/');
    navigate('/contacts');
    expect(analytics.visible()).toBe(false);
    expect(document.querySelector(selector)).toBeNull();
    auth.initializationFailed.set(true);
    auth.initialized.set(true);
    TestBed.tick();
    navigate('/terms');
    auth.user.set({ id: owner.id, email: owner.email });
    auth.initializationFailed.set(false);
    TestBed.tick();
    navigate('/catalogue');
    auth.user.set(owner);
    TestBed.tick();
    analytics.choose('granted');
    navigate('/support-project');
    expect(analytics.accountExcluded()).toBe(true);
    expect(commands()).toEqual([]);
    expect(document.querySelector(selector)).toBeNull();
  });

  it('does not count the previous internal page when signing out', () => {
    localStorage.setItem(preference, 'granted');
    auth.initialized.set(false);
    const analytics = start('/catalogue');
    auth.user.set(owner);
    auth.initialized.set(true);
    TestBed.tick();
    navigate('/terms');
    auth.user.set(null);
    TestBed.tick();
    expect(analytics.preference()).toBe('granted');
    expect(commands()).toEqual([]);
    navigate('/login');
    navigate('/contacts');
    expect(views()).toHaveLength(1);
    expect(views()[0]).toMatchObject({
      page_location: location.origin + '/en/contacts',
      page_referrer: '',
    });
  });

  it('reconciles delayed auth, consent, worker activation and the last public route once', () => {
    auth.initialized.set(false);
    const { activate } = startWithLegacyWorker();
    activate();
    navigate('/catalogue');
    navigate('/terms');
    expect(commands()).toEqual([]);
    auth.user.set({ ...owner, analytics_excluded: false });
    auth.initialized.set(true);
    TestBed.tick();
    expect(views()).toHaveLength(1);
    expect(views()[0]).toMatchObject({
      page_location: location.origin + '/en/terms',
      page_referrer: '',
    });
    expect(JSON.stringify(commands())).not.toMatch(/private-id|owner@|analytics_excluded/);
    auth.user.set(owner);
    navigate('/contacts');
    TestBed.tick();
    expect(views()).toHaveLength(1);
    expect(Reflect.get(window, disable)).toBe(true);
    expect(document.querySelector('meta[data-analytics-revoked]')).not.toBeNull();
    expect(localStorage.getItem(preference)).toBe('granted');
  });

  it('keeps restored pages and other tabs silent until the latest session check succeeds', () => {
    const before = new Subject<boolean>(),
      after = new Subject<boolean>();
    auth.mayMeasureCurrentSession.mockReturnValueOnce(before).mockReturnValueOnce(after);
    const analytics = start('/catalogue');
    window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }));
    auth.signedInElsewhere.next();
    analytics.choose('granted');
    before.next(true);
    navigate('/terms');
    expect(commands()).toEqual([]);
    after.next(false);
    navigate('/contacts');
    expect(document.querySelector(selector)).toBeNull();
    expect(localStorage.getItem(preference)).toBe('granted');
  });

  it('applies browser exclusions on startup and immediately in other tabs', () => {
    localStorage.setItem(exclusion, '1');
    localStorage.setItem(preference, 'granted');
    const analytics = start('/');
    expect(commands()).toEqual([]);
    localStorage.removeItem(exclusion);
    window.dispatchEvent(new StorageEvent('storage', { key: exclusion, newValue: null }));
    expect(views()).toHaveLength(1);
    localStorage.setItem(exclusion, '1');
    navigate('/terms');
    window.dispatchEvent(new StorageEvent('storage', { key: exclusion, newValue: '1' }));
    expect(analytics.browserExcluded()).toBe(true);
    expect(analytics.preference()).toBe('granted');
    expect(Reflect.get(window, disable)).toBe(true);
    expect(views()).toHaveLength(1);
  });

  it('only enables production on the exact HTTPS origin', () => {
    expect(production).toEqual({ origin: 'https://omaverstas.com', measurementId: 'G-W6SQT8VT11' });
    const analytics = start('/', false, production);
    analytics.choose('granted');
    expect(analytics.enabled).toBe(false);
    expect(document.querySelector(selector)).toBeNull();
    expect(commands()).toEqual([]);
  });

  it('does not run in native mode even if origin matches', () => {
    localStorage.setItem(preference, 'granted');
    expect(start('/', true).enabled).toBe(false);
    expect(document.querySelector(selector)).toBeNull();
  });

  it('is off for a build without config', () => {
    expect(start('/catalogue', false, null).visible()).toBe(false);
    expect(localStorage.getItem(preference)).toBeNull();
  });

  function startWithLegacyWorker() {
    const workers = Object.assign(new EventTarget(), {
      controller: { scriptURL: location.origin + '/en/ngsw-worker.js' },
    });
    vi.stubGlobal('navigator', { serviceWorker: workers });
    localStorage.setItem(preference, 'granted');
    const analytics = start('/contacts');
    expect(document.querySelector(selector)).toBeNull();
    expect(commands()).toEqual([]);
    return { analytics, activate: () => workers.dispatchEvent(new Event('controllerchange')) };
  }

  it('waits for the worker policy refresh on return visits and counts the page once', () => {
    const { activate } = startWithLegacyWorker();
    activate();
    activate();
    expect(views()).toHaveLength(1);
    expect(views()[0]).toMatchObject({ page_location: location.origin + '/en/contacts' });
  });

  it('respects withdrawal before the worker takes control', () => {
    const { analytics, activate } = startWithLegacyWorker();
    analytics.choose('denied');
    activate();
    expect(commands()).toEqual([]);
  });

  it('skips the pending view when navigating to a private page during an update', () => {
    const { activate } = startWithLegacyWorker();
    navigate('/account');
    activate();
    expect(commands()).toEqual([]);
  });

  it('loads nothing until allowed and only counts completed page changes once', () => {
    const analytics = start();
    expect(TestBed.inject(SiteAnalyticsService)).toBe(analytics);
    expect(analytics.visible()).toBe(false);
    navigate('/catalogue');
    expect(analytics.visible()).toBe(true);
    expect(document.querySelector(selector)).toBeNull();
    expect(commands()).toEqual([]);
    analytics.choose('granted');
    analytics.choose('granted');
    navigate('/catalogue?ref=email#token');
    events.next(new NavigationStart(++sequence, '/account'));
    expect(views()).toHaveLength(1);
    expect(analytics.visible()).toBe(false);
    expect(localStorage.getItem(preference)).toBe('granted');
    const script = document.querySelector<HTMLScriptElement>(selector);
    expect(script?.src).toBe(
      `https://www.googletagmanager.com/gtag/js?id=${production.measurementId}&ngsw-bypass=1`,
    );
    expect(script?.referrerPolicy).toBe('no-referrer');
    expect(commands().filter(([type]) => type === 'consent')).toEqual(
      ['default', 'update'].map((state, index) => [
        'consent',
        state,
        {
          ad_storage: 'denied',
          ad_personalization: 'denied',
          ad_user_data: 'denied',
          analytics_storage: index ? 'granted' : 'denied',
        },
      ]),
    );
    expect(commands().filter(([type]) => type === 'config')).toEqual([
      [
        'config',
        production.measurementId,
        expect.objectContaining({
          send_page_view: false,
          allow_google_signals: false,
          allow_ad_personalization_signals: false,
        }),
      ],
    ]);
    navigate('/contacts');
    expect(views()).toHaveLength(2);
  });

  it('skips private routes even with saved consent and drops search, hash, identity and raw referrer', () => {
    document.documentElement.lang = 'ru';
    localStorage.setItem(preference, 'granted');
    const analytics = start('/verify-email?token=hidden');
    for (const path of [
      '/s/private',
      '/u/id',
      '/register',
      '/login',
      '/reset-password',
      '/account',
      '/account/recover',
      '/account/confirm-email',
      '/collections/local',
      '/collections/models/' + id,
      '/admin',
      '/wishlist',
      '/analytics',
      '/profile',
      '/messages',
      '/catalogue/items/me@host.org',
      '/catalogue/sections/secret',
      '/unavailable',
      '/unknown',
      '/catalogue;token=hidden',
    ])
      navigate(path);
    expect(document.querySelector(selector)).toBeNull();
    expect(analytics.visible()).toBe(false);
    navigate('/catalogue/search?q=me@host.org&token=hidden#secret');
    navigate('/catalogue/search?q=other');
    navigate('/catalogue/items/' + id + '?generation=secret');
    navigate('/catalogue/items/' + id.replace('3aed', 'baba'));
    expect(views()).toHaveLength(3);
    expect(views()[0]).toEqual({
      page_location: location.origin + '/ru/catalogue/search',
      page_referrer: '',
      page_title: 'OMA VERSTAS — Поиск по каталогу',
      send_to: production.measurementId,
    });
    expect(views()[1].page_referrer).toBe(location.origin + '/ru/catalogue/search');
    navigate('/collections');
    expect(Reflect.get(window, disable)).toBe(true);
    navigate('/catalogue');
    expect(Reflect.get(window, disable)).toBe(false);
    expect(views()[3].page_referrer).toBe('');
    expect(JSON.stringify(commands())).not.toMatch(
      /hidden|secret|other|me@|generation|collections|3aed|baba/,
    );
  });

  it('respects rejection, cross-tab withdrawal, repeated consent on one screen and re-entry', () => {
    const analytics = start('/');
    analytics.choose('denied');
    expect(localStorage.getItem(preference)).toBe('denied');
    expect(analytics.visible()).toBe(false);
    navigate('/catalogue');
    expect(document.querySelector(selector)).toBeNull();
    analytics.openSettings();
    expect(analytics.visible()).toBe(true);
    analytics.choose('granted');
    expect(views()).toHaveLength(1);
    analytics.choose('denied');
    expect(Reflect.get(window, disable)).toBe(true);
    analytics.choose('granted');
    expect(views()).toHaveLength(1);
    window.dispatchEvent(new StorageEvent('storage', { key: preference, newValue: 'denied' }));
    expect(Reflect.get(window, disable)).toBe(true);
    navigate('/terms');
    expect(views()).toHaveLength(1);
    analytics.choose('granted');
    expect(localStorage.getItem(preference)).toBe('granted');
    expect(analytics.pausedUntilReload()).toBe(true);
    expect(views()).toHaveLength(1);
    expect(Reflect.get(window, disable)).toBe(true);
    expect(document.querySelectorAll(selector)).toHaveLength(1);
    const policies = document.querySelectorAll<HTMLMetaElement>('meta[data-analytics-revoked]');
    expect(policies).toHaveLength(1);
    expect(policies[0].content).toBe("connect-src 'self' https://storage.yandexcloud.net");
  });

  it('resumes when granted on a new document and respects a withdrawal in bfcache', () => {
    localStorage.setItem(preference, 'granted');
    const analytics = start('/contacts');
    navigate('/contacts');
    expect(views()).toHaveLength(1);
    localStorage.setItem(preference, 'denied');
    window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }));
    navigate('/');
    expect(analytics.preference()).toBe('denied');
    expect(views()).toHaveLength(1);
  });

  it('fails closed when storage is blocked and still honours in-memory choices', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    const analytics = start('/');
    expect(views()).toHaveLength(0);
    analytics.choose('granted');
    analytics.choose('denied');
    navigate('/contacts');
    expect(views()).toHaveLength(1);
  });

  it('counts public sections, series, manufacturers and guides using constant labels', () => {
    expect(publicAnalyticsPage('/catalogue/sections/saratov-lineage', 'ru')?.title).toBe(
      'Раздел каталога',
    );
    expect(publicAnalyticsPage('/catalogue/series/' + id, 'en')?.title).toBe('Series');
    expect(publicAnalyticsPage('/catalogue/manufacturers/' + id, 'en')?.title).toBe('Manufacturer');
    expect(publicAnalyticsPage('/catalogue/items/' + id + '/guide', 'en')?.title).toBe(
      'Model information',
    );
    expect(publicAnalyticsPage('/catalogue/manufacturers/' + id + '/guide', 'en')).toBeNull();
  });
});
