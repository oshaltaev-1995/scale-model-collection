import { ProfileAccessService } from './core/profile-onboarding.service';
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
import { ReleaseFeatures } from './core/release-features';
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
            'unavailable',
            'missing-page',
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
        {
          provide: ProfileAccessService,
          useValue: {
            active: signal(true),
            postponed: () => false,
            missing: () => false,
            ensureLoaded: () => of(true),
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

  it('shows the designed Catalogue navigation without legacy workspace entries', () => {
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

  it('announces offline and update states without promoting deferred collections', () => {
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
    expect(statuses[0].querySelector('a')).toBeNull();
    expect(statuses[0].textContent).toContain('Reconnect to continue');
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

  it('keeps authenticated users in the designed Catalogue shell on old and unknown paths', async () => {
    user.set({
      id: 'collector-a',
      email: 'collector@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: false,
    });
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    for (const path of ['/home', '/collections', '/unavailable', '/missing-page']) {
      await TestBed.inject(Router).navigateByUrl(path);
      await fixture.whenStable();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelector('app-public-shell .mila-header')).not.toBeNull();
      expect(root.querySelector('.app-sidebar')).toBeNull();
      expect(root.querySelector('.mobile-header')).toBeNull();
      for (const legacy of [
        '/collections/local',
        '/transfers',
        '/analytics',
        '/profile',
        '/privacy',
        '/messages',
        '/feed',
      ])
        expect(root.querySelector(`a[routerlink="${legacy}"]`)).toBeNull();
      const account = root.querySelector<HTMLButtonElement>('.user-zone > button')!;
      if (account.getAttribute('aria-expanded') !== 'true') account.click();
      fixture.detectChanges();
      expect(root.querySelector('.user-menu a[href="/account"]')).not.toBeNull();
    }
  });

  it('does not start social or messaging background calls even when the server capabilities are true', async () => {
    user.set({
      id: 'owner-a',
      email: 'owner@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: false,
      is_owner_admin: true,
    });
    unreadConversations.set(127);
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(TestBed.inject(NotificationService).loadUnreadCount).not.toHaveBeenCalled();
    expect(TestBed.inject(MessagingService).loadUnreadCount).not.toHaveBeenCalled();
    expect(TestBed.inject(ModerationService).refreshCapabilities).not.toHaveBeenCalled();
    expect(fixture.nativeElement.querySelector('a[routerlink="/messages"]')).toBeNull();
    expect(fixture.nativeElement.querySelector('a[routerlink="/notifications"]')).toBeNull();
    expect(
      fixture.nativeElement.querySelector('.management-link')?.getAttribute('routerlink'),
    ).toBe('/admin');
  });

  it('waits for community access before loading the account badge and clears it when disabled', () => {
    TestBed.overrideProvider(ReleaseFeatures, {
      useValue: { socialEnabled: true, exchangeEnabled: false },
    });
    communityEnabled.set(false);
    user.set({
      id: 'collector-a',
      email: 'collector@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: false,
    });
    const fixture = TestBed.createComponent(App);
    const notifications = TestBed.inject(NotificationService);
    fixture.detectChanges();
    expect(notifications.loadUnreadCount).not.toHaveBeenCalled();
    communityEnabled.set(true);
    fixture.detectChanges();
    expect(notifications.loadUnreadCount).toHaveBeenCalledTimes(1);
    communityEnabled.set(false);
    fixture.detectChanges();
    expect(notifications.reset).toHaveBeenCalledTimes(1);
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

  it('only routes site administrators and owners to Management', async () => {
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
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    for (const role of [
      { is_catalogue_reviewer: false, is_owner_admin: false },
      { is_catalogue_reviewer: true, is_owner_admin: false },
      { is_catalogue_reviewer: false, is_owner_admin: true },
      { is_catalogue_reviewer: false, is_owner_admin: false, is_site_admin: true },
    ]) {
      user.set({ ...user()!, ...role });
      fixture.detectChanges();
      expect(root.querySelector('.main-navigation a[routerlink="/catalogue"]')).not.toBeNull();
      expect(root.querySelector('.app-sidebar')).toBeNull();
      expect(Boolean(root.querySelector('.management-link[routerlink="/admin"]'))).toBe(
        Boolean(role.is_owner_admin || role.is_site_admin),
      );
      expect(Boolean(root.querySelector('.management-link[routerlink="/catalogue/review"]'))).toBe(
        false,
      );
      expect(root.querySelector('a[routerlink="/catalogue/contributions"]')).toBeNull();
    }
  });

  it('never adds a legacy sidebar when a compatibility component is mounted in isolation', async () => {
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

  it('uses the designed mobile menu for an authenticated Catalogue visitor', async () => {
    user.set({
      id: 'collector-a',
      email: 'collector@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: false,
    });
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    await TestBed.inject(Router).navigateByUrl('/account');
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    const menu = root.querySelector<HTMLButtonElement>('.menu-toggle')!;
    menu.focus();
    menu.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('#mila-public-navigation')).not.toBeNull();
    expect(root.querySelector('#mobile-navigation')).toBeNull();
    expect(root.querySelector('.mila-header')?.hasAttribute('inert')).toBe(true);
    expect(
      root.querySelector('#mila-public-navigation a[routerlink="/collections"]'),
    ).not.toBeNull();
    root
      .querySelector<HTMLElement>('#mila-public-navigation')!
      .dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    await fixture.whenStable();
    expect(root.querySelector('#mila-public-navigation')).toBeNull();
    expect(document.activeElement).toBe(menu);
  });
});
