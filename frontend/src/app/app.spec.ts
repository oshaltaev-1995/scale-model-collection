import { afterNextRender, Component, ElementRef, signal, viewChild } from '@angular/core';
import {
  Event as RouterEvent,
  NavigationEnd,
  NavigationStart,
  provideRouter,
  Router,
} from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { of, Subject } from 'rxjs';
import { vi } from 'vitest';

import { App } from './app';
import { AuthService, AuthUser } from './core/auth.service';
import { LocaleService } from './core/locale.service';
import { MessagingService } from './core/messaging.service';
import { ModerationService } from './core/moderation.service';
import { NavigationScrollService } from './core/navigation-scroll.service';
import { NativeRuntimeService } from './core/native-runtime.service';
import { NotificationService } from './core/notification.service';
import { PwaStatusService } from './core/pwa-status.service';
import { RuntimeCapabilityService } from './core/runtime-capability.service';

@Component({ selector: 'app-home-test', template: '<h1>Home test page</h1>' })
class HomeTestPage {}

@Component({ selector: 'app-collections-test', template: '<h1>Collections test page</h1>' })
class CollectionsTestPage {}

@Component({
  selector: 'app-focused-search-test',
  template: '<input #search id="explicit-route-search" aria-label="Search Catalogue" />',
})
class FocusedSearchTestPage {
  private readonly search = viewChild<ElementRef<HTMLInputElement>>('search');

  constructor() {
    afterNextRender(() => this.search()?.nativeElement.focus());
  }
}

describe('App', () => {
  const user = signal<AuthUser | null>(null);
  const unreadConversations = signal(0);
  const extensionEnabled = signal(true);
  const communityEnabled = signal(true);
  const online = signal(true);
  const updateAvailable = signal(false);
  const updateError = signal(false);
  const activateUpdate = vi.fn();
  const nativeRuntime = { isNative: false, openExternal: vi.fn().mockResolvedValue(true) };
  const navigationScroll = { start: vi.fn(), stop: vi.fn() };

  beforeEach(async () => {
    user.set(null);
    unreadConversations.set(0);
    extensionEnabled.set(true);
    communityEnabled.set(true);
    online.set(true);
    updateAvailable.set(false);
    updateError.set(false);
    activateUpdate.mockClear();
    nativeRuntime.isNative = false;
    nativeRuntime.openExternal.mockClear();
    navigationScroll.start.mockClear();
    navigationScroll.stop.mockClear();
    const auth = {
      initialize: vi.fn(),
      logout: () => of({ code: 'AUTH_LOGGED_OUT' }),
      user,
    };
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [
        provideRouter([
          { path: 'home', component: HomeTestPage },
          ...[
            'login',
            'register',
            'verify-email',
            'forgot-password',
            'reset-password',
            'account',
            'admin',
            'moderation',
            'catalogue/logos',
            'catalogue/duplicates',
            'account/confirm-email',
            'account/recover',
            'wishlist',
            'terms',
            'privacy-policy',
            'contacts',
            'community-guidelines',
            'support-project',
          ].map((path) => ({ path, component: HomeTestPage })),
          { path: 'collections', component: CollectionsTestPage },
          { path: 'catalogue', component: FocusedSearchTestPage },
          { path: 'catalogue/manage', component: HomeTestPage },
          { path: 'admin/catalogue-archive', component: HomeTestPage },
          { path: 'catalogue/items/:catalogueItemId', component: HomeTestPage },
          { path: 'catalogue/manage/items/:catalogueItemId', component: HomeTestPage },
          { path: 'catalogue/media', component: HomeTestPage },
          { path: 'catalogue/media-review', component: HomeTestPage },
        ]),
        { provide: AuthService, useValue: auth },
        {
          provide: LocaleService,
          useValue: { current: 'en', url: () => '/en/', switch: vi.fn() },
        },
        {
          provide: NotificationService,
          useValue: { unreadCount: signal(0), loadUnreadCount: vi.fn(), reset: vi.fn() },
        },
        {
          provide: MessagingService,
          useValue: {
            unreadConversationCount: unreadConversations,
            loadUnreadCount: vi.fn(),
            reset: vi.fn(),
          },
        },
        {
          provide: ModerationService,
          useValue: { canModerate: signal(false), refreshCapabilities: vi.fn(), reset: vi.fn() },
        },
        {
          provide: RuntimeCapabilityService,
          useValue: {
            messagingExchangeEnabled: extensionEnabled,
            communityNetworkEnabled: communityEnabled,
            load: () => of(extensionEnabled()),
          },
        },
        { provide: NavigationScrollService, useValue: navigationScroll },
        { provide: NativeRuntimeService, useValue: nativeRuntime },
        {
          provide: PwaStatusService,
          useValue: { online, updateAvailable, updateError, activateUpdate },
        },
      ],
    }).compileComponents();
  });

  afterEach(() => vi.restoreAllMocks());

  it('shows the designed public navigation without replacing the private dashboard route', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.project-logo')?.getAttribute('routerlink')).toBe('/');
    expect(root.querySelector('.main-navigation a[routerlink="/catalogue"]')).not.toBeNull();
    expect(
      root
        .querySelector('.utility-navigation a[routerlink="/wishlist"]')
        ?.getAttribute('aria-label'),
    ).toBe('Favourites');
    expect(
      root.querySelector('.utility-navigation a[aria-label="Account"]')?.getAttribute('href'),
    ).toBe('/login');
    expect(root.querySelector('app-theme-selector')).toBeNull();
    expect(root.querySelector('footer a[routerlink="/support-project"]')?.textContent).toContain(
      'Support project',
    );
    expect(root.querySelector('.skip-link')?.textContent).toContain('Skip to main content');
  });

  it.each([
    'login',
    'register',
    'verify-email',
    'forgot-password',
    'reset-password',
    'account',
    'account/confirm-email',
    'account/recover',
    'wishlist',
    'terms',
    'privacy-policy',
    'contacts',
    'community-guidelines',
    'support-project',
  ])('uses the designed web shell on /%s without changing account APIs', async (path) => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    await TestBed.inject(Router).navigateByUrl(`/${path}`);
    fixture.detectChanges();
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('app-public-shell .mila-header')).not.toBeNull();
    expect(root.querySelector('app-public-shell .mila-footer')).not.toBeNull();
    expect(root.querySelectorAll('#main-content')).toHaveLength(1);
    expect(root.querySelector('.public-desktop-nav')).toBeNull();
  });

  it('keeps native account routing outside the web auth shell', async () => {
    nativeRuntime.isNative = true;
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    await TestBed.inject(Router).navigateByUrl('/login');
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-public-shell')).toBeNull();
    expect(fixture.nativeElement.querySelector('.native-site-header')).not.toBeNull();
  });

  it.each([false, true])(
    'keeps model details and management in the public design (signed in: %s)',
    async (signedIn) => {
      if (signedIn) {
        user.set({
          id: 'owner-a',
          email: 'collector@example.test',
          preferred_locale: 'en',
          preferred_currency: 'EUR',
          status: 'active',
          default_collection_id: 'collection-a',
          default_collection_name: 'My Collection',
          is_catalogue_reviewer: false,
        });
      }
      const fixture = TestBed.createComponent(App);
      fixture.detectChanges();
      await TestBed.inject(Router).navigateByUrl('/catalogue/items/model-a');
      fixture.detectChanges();
      await fixture.whenStable();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelector('app-public-shell .mila-header')).not.toBeNull();
      expect(root.querySelector('app-public-shell .mila-footer')).not.toBeNull();
      expect(root.querySelector('.app-sidebar')).toBeNull();
      for (const path of [
        '/admin',
        '/admin/catalogue-archive',
        '/moderation',
        '/catalogue/manage',
        '/catalogue/manage/items/model-a',
      ]) {
        await TestBed.inject(Router).navigateByUrl(path);
        fixture.detectChanges();
        await fixture.whenStable();
        expect(root.querySelector('app-public-shell .mila-header')).not.toBeNull();
        expect(root.querySelector('app-public-shell .mila-footer')).not.toBeNull();
        expect(root.querySelector('.app-sidebar')).toBeNull();
        expect(root.querySelectorAll('#main-content')).toHaveLength(1);
      }
    },
  );

  it('opens catalogue search in the header without routing and restores the trigger on Escape', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const router = TestBed.inject(Router);
    const originalUrl = router.url;
    const root = fixture.nativeElement as HTMLElement;
    const trigger = root.querySelector<HTMLButtonElement>('.utility-search')!;
    trigger.focus();
    trigger.click();
    fixture.detectChanges();
    await fixture.whenStable();
    const dialog = root.querySelector<HTMLElement>('#catalogue-header-search')!;
    expect(dialog).not.toBeNull();
    expect(trigger.getAttribute('aria-expanded')).toBe('true');
    expect(root.querySelector('.mila-header')?.hasAttribute('inert')).toBe(true);
    expect(root.querySelector('.mila-content')?.hasAttribute('inert')).toBe(true);
    expect(dialog.querySelector('input[type="search"]')).toBe(document.activeElement);
    expect(router.url).toBe(originalUrl);
    dialog.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('#catalogue-header-search')).toBeNull();
    expect(root.querySelector('.mila-header')?.hasAttribute('inert')).toBe(false);
    expect(document.activeElement).toBe(trigger);
  });

  it('announces bounded offline and update states without changing shell destinations', () => {
    online.set(false);
    updateAvailable.set(true);
    updateError.set(true);
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();

    const statuses = fixture.nativeElement.querySelectorAll('.network-status');
    expect(statuses).toHaveLength(3);
    expect([...statuses].every((status: Element) => status.getAttribute('role') === 'status')).toBe(
      true,
    );
    expect(statuses[0].querySelector('a')?.getAttribute('routerlink')).toBe('/collections/local');
    const update = statuses[1].querySelector('button') as HTMLButtonElement;
    update.click();
    expect(activateUpdate).toHaveBeenCalledOnce();
  });

  it('opens the public mobile navigation, traps focus and restores it on Escape', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const menu = fixture.nativeElement.querySelector('.menu-toggle') as HTMLButtonElement;
    menu.focus();
    menu.click();
    fixture.detectChanges();
    await fixture.whenStable();
    const dialog = fixture.nativeElement.querySelector('#mila-public-navigation') as HTMLElement;
    expect(menu.getAttribute('aria-controls')).toBe('mila-public-navigation');
    expect(dialog.querySelector('.mobile-catalogue-trigger')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.mila-header')?.hasAttribute('inert')).toBe(true);
    expect(fixture.nativeElement.querySelector('.mila-content')?.hasAttribute('inert')).toBe(true);
    dialog.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector('#mila-public-navigation')).toBeNull();
    expect(menu.getAttribute('aria-controls')).toBeNull();
    expect(document.activeElement).toBe(menu);
  });

  it('uses a compact native mode switch and opens account mode in the system browser', async () => {
    nativeRuntime.isNative = true;
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.native-site-header')).not.toBeNull();
    expect(root.querySelector('.native-language-switch')?.getAttribute('role')).toBe('group');
    expect(root.querySelector('.native-mode-switch a')?.textContent).toContain('On this device');
    const accountButton = root.querySelector('.native-account-link') as HTMLButtonElement;
    expect(accountButton.textContent).toContain('OMA account');
    expect(
      [...root.querySelectorAll('.site-footer nav a')].map((link) =>
        link.getAttribute('routerlink'),
      ),
    ).toEqual(['/apps', '/terms', '/privacy-policy', '/contacts']);
    accountButton.click();
    await fixture.whenStable();
    expect(nativeRuntime.openExternal).toHaveBeenCalledWith('https://omaverstas.com/en/login');
  });

  it('moves skip-link and meaningful route navigation focus without moving the viewport', async () => {
    const fixture = TestBed.createComponent(App);
    const router = TestBed.inject(Router);
    fixture.detectChanges();

    const main = fixture.nativeElement.querySelector('#main-content') as HTMLElement;
    const focus = vi.spyOn(HTMLElement.prototype, 'focus');
    const skip = fixture.nativeElement.querySelector('.skip-link') as HTMLAnchorElement;
    skip.click();
    expect(document.activeElement).toBe(main);
    expect(focus).toHaveBeenCalledWith();

    await router.navigateByUrl('/home');
    await router.navigateByUrl('/collections');
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));
    expect(document.activeElement).toBe(fixture.nativeElement.querySelector('#main-content'));
    expect(focus).toHaveBeenLastCalledWith({ preventScroll: true });

    focus.mockClear();
    await router.navigateByUrl('/collections?section=duplicate');
    await new Promise((resolve) => setTimeout(resolve));
    expect(focus).not.toHaveBeenCalled();
  });

  it('preserves a routed page input explicitly focused after render when the deferred main-focus task runs', async () => {
    const fixture = TestBed.createComponent(App);
    const router = TestBed.inject(Router);
    fixture.detectChanges();
    await router.navigateByUrl('/home');
    fixture.detectChanges();
    await router.navigateByUrl('/catalogue?focusSearch=true');
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const main = root.querySelector<HTMLElement>('#main-content')!;
    const input = main.querySelector<HTMLInputElement>('#explicit-route-search')!;
    expect(input).not.toBeNull();
    expect(document.activeElement).toBe(input);
    const mainFocus = vi.spyOn(main, 'focus');
    await new Promise((resolve) => setTimeout(resolve));
    expect(mainFocus).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(input);
  });

  it('starts and stops the root navigation scroll coordinator with the app shell', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    expect(navigationScroll.start).toHaveBeenCalledOnce();

    fixture.destroy();
    expect(navigationScroll.stop).toHaveBeenCalledOnce();
  });

  it('does not move route focus while browser history restores the previous page', async () => {
    const fixture = TestBed.createComponent(App);
    const router = TestBed.inject(Router);
    fixture.detectChanges();
    await router.navigateByUrl('/home');
    await router.navigateByUrl('/collections');
    await new Promise((resolve) => setTimeout(resolve));

    const main = fixture.nativeElement.querySelector('#main-content') as HTMLElement;
    const focus = vi.spyOn(main, 'focus');
    const events = router.events as Subject<RouterEvent>;
    events.next(new NavigationStart(100, '/home', 'popstate'));
    events.next(new NavigationEnd(100, '/home', '/home'));
    await new Promise((resolve) => setTimeout(resolve));

    expect(focus).not.toHaveBeenCalled();
  });

  it('provides a deliberate short product label for the authenticated mobile header', async () => {
    user.set({
      id: 'owner-a',
      email: 'collector@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: false,
    });
    await TestBed.inject(Router).navigateByUrl('/home');
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('.mobile-header .app-brand')?.textContent).toContain(
      'OMA VERSTAS',
    );
    expect(fixture.nativeElement.querySelector('.mobile-brand-wordmark')?.getAttribute('src')).toBe(
      'brand/oma-verstas-wordmark-light.svg',
    );
    expect(
      Array.from(fixture.nativeElement.querySelectorAll('.app-sidebar .nav-group-label')).map(
        (label) => (label as HTMLElement).textContent?.trim(),
      ),
    ).toEqual(['Collection', 'Catalogue', 'Community', 'Manage']);
    expect(
      fixture.nativeElement.querySelector('.app-sidebar .account-summary')?.textContent,
    ).toContain('collector@example.test');
    expect(
      fixture.nativeElement.querySelector('.app-sidebar a[routerlink="/support-project"]')
        ?.textContent,
    ).toContain('Support OMA VERSTAS');
    expect(
      fixture.nativeElement.querySelector('.app-sidebar a[routerlink="/apps"]')?.textContent,
    ).toContain('Apps');
    expect(
      [...fixture.nativeElement.querySelectorAll('.app-sidebar .nav-group:last-child a')].map(
        (link: Element) => link.getAttribute('routerlink'),
      ),
    ).toEqual(['/transfers', '/profile', '/privacy', '/apps']);
    expect(
      [...fixture.nativeElement.querySelectorAll('.workspace-footer nav a')].map((link: Element) =>
        link.getAttribute('routerlink'),
      ),
    ).toEqual([
      '/apps',
      '/terms',
      '/privacy-policy',
      '/community-guidelines',
      '/contacts',
      '/support-project',
    ]);
  });

  it('places Messages before Notifications and caps its unread badge visibly at 99+', async () => {
    user.set({
      id: 'owner-a',
      email: 'collector@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: false,
    });
    unreadConversations.set(127);
    await TestBed.inject(Router).navigateByUrl('/home');
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const community = [...fixture.nativeElement.querySelectorAll('.app-sidebar .nav-group')].at(2);
    const communityLinks = [...(community?.querySelectorAll('a') ?? [])].map((link: Element) =>
      link.textContent?.replace(/\s+/gu, ' ').trim(),
    );
    expect(communityLinks).toEqual([
      'Community',
      'Following',
      'Find collectors',
      'Saved',
      'Messages99+',
      'Notifications',
    ]);
  });

  it('omits Messages navigation and unread work when the capability is off', async () => {
    extensionEnabled.set(false);
    user.set({
      id: 'owner-a',
      email: 'collector@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: false,
    });
    await TestBed.inject(Router).navigateByUrl('/home');
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('a[routerlink="/messages"]')).toBeNull();
  });

  it('keeps only the public Catalogue direction in the sidebar for every role', async () => {
    user.set({
      id: 'collector-a',
      email: 'collector@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: false,
      is_owner_admin: false,
    });
    await TestBed.inject(Router).navigateByUrl('/home');
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const catalogueLinks = () =>
      [...fixture.nativeElement.querySelectorAll('.app-sidebar a[routerlink^="/catalogue"]')].map(
        (link: Element) => ({
          path: link.getAttribute('routerlink'),
          text: link.textContent?.replace(/\s+/gu, ' ').trim(),
        }),
      );

    expect(catalogueLinks()).toEqual([{ path: '/catalogue', text: 'Catalogue' }]);

    user.set({ ...user()!, is_catalogue_reviewer: true });
    fixture.detectChanges();
    expect(catalogueLinks()).toEqual([{ path: '/catalogue', text: 'Catalogue' }]);

    user.set({ ...user()!, is_catalogue_reviewer: false, is_owner_admin: true });
    fixture.detectChanges();
    expect(catalogueLinks()).toEqual([{ path: '/catalogue', text: 'Catalogue' }]);
    expect(
      fixture.nativeElement.querySelector('a[routerlink="/catalogue/contributions"]'),
    ).toBeNull();
  });

  it('keeps legacy image routes reachable without adding technical navigation for owner or reviewer', async () => {
    user.set({
      id: 'owner-a',
      email: 'collector@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: false,
      is_owner_admin: true,
    });
    const fixture = TestBed.createComponent(App);
    const router = TestBed.inject(Router);
    fixture.detectChanges();
    const checkLegacyRoute = async (url: string) => {
      await router.navigateByUrl(url);
      fixture.detectChanges();
      await fixture.whenStable();
      expect(router.url).toBe(url);
      expect(fixture.nativeElement.querySelector('app-home-test')).not.toBeNull();
      expect(
        fixture.nativeElement.querySelectorAll(
          '.app-sidebar :is([data-nav-icon="images"], [data-nav-icon="review"], [data-nav-icon="duplicates"], [data-nav-icon="logos"], a[routerlink="/catalogue/manage"])',
        ),
      ).toHaveLength(0);
      expect(fixture.nativeElement.querySelector('.app-sidebar')).toBeNull();
      expect(fixture.nativeElement.querySelector('app-public-shell .mila-header')).not.toBeNull();
    };
    await checkLegacyRoute('/catalogue/media-review');
    await checkLegacyRoute('/catalogue/media-review?view=images&q=Volga');
    await checkLegacyRoute('/catalogue/media?return=%2Fcatalogue%2Fmedia-review');
    await checkLegacyRoute('/catalogue/media-review?view=attention');
    user.set({ ...user()!, is_owner_admin: false, is_catalogue_reviewer: true });
    await checkLegacyRoute('/catalogue/media-review?view=images');
  });

  it('exposes the current page in authenticated mobile navigation', async () => {
    user.set({
      id: 'owner-a',
      email: 'collector@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: false,
    });
    const fixture = TestBed.createComponent(App);
    const router = TestBed.inject(Router);
    fixture.detectChanges();
    await router.navigateByUrl('/collections');
    fixture.detectChanges();
    await fixture.whenStable();
    const menu = fixture.nativeElement.querySelector('.mobile-menu-button') as HTMLButtonElement;
    menu.click();
    fixture.detectChanges();
    await fixture.whenStable();

    expect(fixture.nativeElement.querySelector('.mobile-header')?.hasAttribute('inert')).toBe(true);
    expect(fixture.nativeElement.querySelector('.workspace-stage')?.hasAttribute('inert')).toBe(
      true,
    );

    const current = fixture.nativeElement.querySelector(
      '.mobile-drawer a[aria-current="page"]',
    ) as HTMLAnchorElement;
    expect(current?.textContent).toContain('Collections');
    expect(
      fixture.nativeElement.querySelector('.mobile-drawer a[routerlink="/support-project"]')
        ?.textContent,
    ).toContain('Support OMA VERSTAS');

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    await new Promise((resolve) => setTimeout(resolve));
    expect(fixture.nativeElement.querySelector('#mobile-navigation')).toBeNull();
    expect(menu.getAttribute('aria-expanded')).toBe('false');
    expect(document.activeElement).toBe(menu);
  });
});
