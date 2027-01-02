import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { AuthService, AuthUser } from '../core/auth.service';
import { CatalogueReportContext } from '../core/catalogue-report';
import { LocaleService } from '../core/locale.service';
import { MessagingService } from '../core/messaging.service';
import { ModerationService } from '../core/moderation.service';
import { NotificationService } from '../core/notification.service';
import { ProfileAccessService } from '../core/profile-onboarding.service';
import { ReleaseFeatures } from '../core/release-features';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { SiteAnalyticsService } from '../core/site-analytics.service';
import { CatalogueNavigationService } from './catalogue-navigation.service';
import { PublicShell } from './public-shell';

@Component({ template: '<h1>Page</h1>' })
class NavigationTestPage {}

describe('PublicShell catalogue navigation', () => {
  let fixture: ComponentFixture<PublicShell>;
  let root: HTMLElement;
  let router: Router;
  const analyticsEnabled = signal(false);
  const openCookies = vi.fn();
  const menu = vi.fn();
  const series = vi.fn();
  const communityEnabled = signal(false);
  const active = signal(true);
  const postponed = signal(false);
  const messagesEnabled = signal(false);
  const unreadNotifications = signal(5);
  const viewer = signal<Pick<
    AuthUser,
    'is_owner_admin' | 'is_site_admin' | 'is_catalogue_reviewer'
  > | null>(null);

  beforeEach(async () => {
    menu.mockReset().mockReturnValue(of({ manufacturers: [], groups: [] }));
    series.mockReset().mockReturnValue(of([]));
    viewer.set(null);
    analyticsEnabled.set(false);
    openCookies.mockClear();
    communityEnabled.set(false);
    active.set(true);
    postponed.set(false);
    messagesEnabled.set(false);
    unreadNotifications.set(5);
    vi.stubGlobal(
      'matchMedia',
      vi.fn(() => ({ matches: true })),
    );
    await TestBed.configureTestingModule({
      imports: [PublicShell],
      providers: [
        provideRouter([{ path: '**', component: NavigationTestPage }]),
        { provide: AuthService, useValue: { user: viewer } },
        {
          provide: SiteAnalyticsService,
          useValue: {
            get enabled() {
              return analyticsEnabled();
            },
            visible: () => false,
            openSettings: openCookies,
          },
        },
        {
          provide: ProfileAccessService,
          useValue: { active, postponed, dismissReminder: () => postponed.set(false) },
        },
        {
          provide: ReleaseFeatures,
          useValue: {
            get socialEnabled() {
              return communityEnabled();
            },
          },
        },
        {
          provide: RuntimeCapabilityService,
          useValue: {
            communityNetworkEnabled: communityEnabled,
            messagingExchangeEnabled: messagesEnabled,
          },
        },
        { provide: MessagingService, useValue: { unreadConversationCount: () => 3 } },
        { provide: NotificationService, useValue: { unreadCount: unreadNotifications } },
        { provide: ModerationService, useValue: { canModerate: () => !!viewer()?.is_owner_admin } },
        { provide: CatalogueNavigationService, useValue: { menu, series } },
        {
          provide: LocaleService,
          useValue: {
            current: 'en',
            url: (locale: string) => `/${locale}${TestBed.inject(Router).url}`,
            switch: vi.fn(),
          },
        },
      ],
    }).compileComponents();
    router = TestBed.inject(Router);
    fixture = TestBed.createComponent(PublicShell);
    fixture.detectChanges();
    root = fixture.nativeElement;
  });

  afterEach(() => {
    fixture.destroy();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it('omits Apps by default from both header and footer', () => {
    const links = Array.from(root.querySelectorAll<HTMLAnchorElement>('.footer-main a'));
    expect(links.map((link) => link.getAttribute('href'))).toEqual(['/', '/catalogue']);
    expect(root.querySelectorAll('a[href="/apps"]')).toHaveLength(0);
    expect(root.querySelector('.footer-information a')?.textContent?.trim()).toBe('Contacts');
  });

  it('only offers cookie settings alongside the legal links when analytics is enabled', () => {
    expect(root.querySelector('.cookie-settings')).toBeNull();
    analyticsEnabled.set(true);
    fixture.detectChanges();
    const settings = root.querySelector<HTMLButtonElement>('.footer-legal .cookie-settings')!;
    expect(settings.textContent?.trim()).toBe('Cookie settings');
    expect(settings.querySelector('svg')).toBeNull();
    settings.click();
    expect(openCookies).toHaveBeenCalledOnce();
  });

  it('offers guest reports next to Contacts and closes the dialog on navigation', async () => {
    const trigger = root.querySelector<HTMLButtonElement>('.footer-information .report-error')!;
    expect(trigger.previousElementSibling?.textContent?.trim()).toBe('Contacts');
    const original = Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype, 'showModal');
    Object.defineProperty(HTMLDialogElement.prototype, 'showModal', {
      configurable: true,
      value(this: HTMLDialogElement) {
        this.open = true;
      },
    });
    try {
      await router.navigateByUrl('/catalogue/search?q=personal&return=secret#token');
      trigger.click();
      fixture.detectChanges();
      const dialog = root.querySelector<HTMLDialogElement>('dialog[open]')!;
      expect(dialog.querySelector('h2')?.textContent).toContain(
        'Help us make the catalogue more accurate',
      );
      const mail = new URL(dialog.querySelector('a')!.href);
      expect(mail.protocol).toBe('mailto:');
      expect(mail.pathname).toBe('support@omaverstas.com');
      expect(mail.searchParams.get('body')?.trim()).toBe(
        'https://omaverstas.com/en/catalogue/search',
      );
      await router.navigateByUrl('/account');
      fixture.detectChanges();
      expect(root.querySelector('app-catalogue-report-dialog')).toBeNull();
    } finally {
      if (original) Object.defineProperty(HTMLDialogElement.prototype, 'showModal', original);
      else Reflect.deleteProperty(HTMLDialogElement.prototype, 'showModal');
    }
  });

  it.each([
    '/collections/items/mine',
    '/reset-password?token=secret',
    '/catalogue/manage/items/hidden',
    '/wishlist',
    '/account',
  ])('omits private context for %s', (route) => {
    const draft = TestBed.inject(CatalogueReportContext).draft(route, 'en');
    expect(draft.model).toBe('');
    expect(draft.href).toBe('mailto:support@omaverstas.com?subject=Catalogue%20error');
  });

  async function openCatalogue(): Promise<HTMLButtonElement> {
    const trigger = root.querySelector<HTMLButtonElement>('.catalogue-disclosure')!;
    trigger.focus();
    trigger.click();
    fixture.detectChanges();
    await fixture.whenStable();
    return trigger;
  }

  it.each([false, true])(
    'uses one menu symbol with or without community access (%s)',
    async (member) => {
      viewer.set(member ? { is_owner_admin: false } : null);
      communityEnabled.set(member);
      messagesEnabled.set(member);
      fixture.detectChanges();
      const button = root.querySelector<HTMLButtonElement>('.menu-toggle')!;
      expect(button.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
      expect(!!button.querySelector('.unread-dot')).toBe(member);
      expect(root.querySelector('.project-logo')?.getAttribute('aria-label')).toBe(
        'OMA VERSTAS home',
      );
      button.click();
      fixture.detectChanges();
      await fixture.whenStable();
      const close = root.querySelector<HTMLButtonElement>('.mobile-navigation .close-menu')!;
      expect(close.getAttribute('aria-label')).toBe('Close navigation');
      expect(close.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
      close.click();
      fixture.detectChanges();
      expect(root.querySelector('.mobile-navigation')).toBeNull();
    },
  );

  it.each([
    ['guest', null],
    ['ordinary account', { is_owner_admin: false, is_catalogue_reviewer: false }],
    ['catalogue reviewer', { is_owner_admin: false, is_catalogue_reviewer: true }],
  ] as const)('does not expose Management to a %s in either navigation', async (_label, user) => {
    viewer.set(user);
    fixture.detectChanges();
    expect(root.querySelector('.main-navigation a[href="/admin"]')).toBeNull();
    root.querySelector<HTMLButtonElement>('.menu-toggle')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('#mila-public-navigation a[href="/admin"]')).toBeNull();
  });

  it('ignores obsolete catalogue grants in old sessions', () => {
    viewer.set({ is_catalogue_reviewer: true });
    fixture.detectChanges();
    expect(root.querySelector('.main-navigation a[href="/catalogue/review"]')).toBeNull();
    expect(root.querySelector('.main-navigation a[href="/admin"]')).toBeNull();
  });

  it.each([true, false])(
    'exposes Management to both administrators and closes the mobile drawer (owner %s)',
    async (owner) => {
      viewer.set({ is_owner_admin: owner, is_site_admin: !owner, is_catalogue_reviewer: false });
      fixture.detectChanges();
      expect(root.querySelector('.main-navigation a[href="/admin"]')?.textContent?.trim()).toBe(
        'Management',
      );
      root.querySelector<HTMLButtonElement>('.menu-toggle')!.click();
      fixture.detectChanges();
      await fixture.whenStable();
      root.querySelector<HTMLAnchorElement>('#mila-public-navigation a[href="/admin"]')!.click();
      fixture.detectChanges();
      await fixture.whenStable();
      expect(router.url).toBe('/admin');
      expect(root.querySelector('#mila-public-navigation')).toBeNull();
      viewer.set({ is_owner_admin: false, is_catalogue_reviewer: true });
      fixture.detectChanges();
      expect(root.querySelector('.main-navigation a[href="/admin"]')).toBeNull();
    },
  );

  it('loads the menu lazily and supports keyboard focus, Shift+Tab and Escape without a route change', async () => {
    expect(menu).not.toHaveBeenCalled();
    const trigger = await openCatalogue();
    const panel = root.querySelector<HTMLElement>('.catalogue-menu-panel')!;
    const first = panel.querySelector<HTMLElement>('a,button') || panel;
    expect(menu).toHaveBeenCalledOnce();
    expect(trigger.getAttribute('aria-expanded')).toBe('true');
    expect(document.activeElement).toBe(first);
    first.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }),
    );
    expect(document.activeElement).toBe(trigger);
    trigger.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(document.activeElement).toBe(first);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    expect(root.querySelector('#mila-catalogue-menu')).toBeNull();
    expect(document.activeElement).toBe(trigger);
    expect(router.url).toBe('/');
  });

  it('keeps the panel open across the pointer crossing and closes a hover preview after leaving', async () => {
    vi.useFakeTimers();
    const zone = root.querySelector<HTMLElement>('.catalogue-navigation')!;
    const enter = new Event('pointerenter');
    Object.defineProperty(enter, 'pointerType', { value: 'mouse' });
    zone.dispatchEvent(enter);
    await vi.advanceTimersByTimeAsync(160);
    fixture.detectChanges();
    const panel = root.querySelector<HTMLElement>('.catalogue-menu-panel')!;
    expect(panel).not.toBeNull();
    zone.dispatchEvent(new Event('pointerleave'));
    panel.dispatchEvent(new Event('pointerenter'));
    await vi.advanceTimersByTimeAsync(300);
    fixture.detectChanges();
    expect(root.querySelector('.catalogue-menu-panel')).not.toBeNull();
    panel.dispatchEvent(new Event('pointerleave'));
    await vi.advanceTimersByTimeAsync(250);
    fixture.detectChanges();
    expect(root.querySelector('.catalogue-menu-panel')).toBeNull();
  });

  it.each([true, false])(
    'lets guests search the catalogue from the site search button (community %s)',
    async (enabled) => {
      communityEnabled.set(enabled);
      fixture.detectChanges();
      const search = root.querySelector<HTMLButtonElement>(
        '.utility-navigation > .utility-search',
      )!;
      expect(search.getAttribute('aria-label')).toBe('Search site');
      search.click();
      fixture.detectChanges();
      await fixture.whenStable();
      expect(root.querySelector('.search-scopes')).toBeNull();
      const input = root.querySelector<HTMLInputElement>('#catalogue-header-query')!;
      expect(input.labels?.[0]?.textContent?.trim()).toBe('Search Catalogue');
      input.value = 'GAZ-21';
      input.dispatchEvent(new Event('input'));
      root.querySelector<HTMLButtonElement>('.submit-search')!.click();
      await fixture.whenStable();
      expect(router.url).toBe('/catalogue/search?q=GAZ-21');
    },
  );

  it('switches from catalogue to search and measures the actual header edge', async () => {
    await openCatalogue();
    vi.spyOn(
      root.querySelector<HTMLElement>('.mila-header')!,
      'getBoundingClientRect',
    ).mockReturnValue({ bottom: 131 } as DOMRect);
    root.querySelector<HTMLButtonElement>('.utility-search')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('.catalogue-menu-panel')).toBeNull();
    expect(root.querySelector('#catalogue-header-search')).not.toBeNull();
    const backdrop = root.querySelector<HTMLElement>('.catalogue-search-backdrop')!;
    expect(backdrop.style.getPropertyValue('--catalogue-panel-top')).toBe('131px');
    expect(root.querySelector('.mila-content')?.hasAttribute('inert')).toBe(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
  });

  it.each([true, false])(
    'keeps only Settings and Sign out without an active profile (community %s)',
    async (enabled) => {
      viewer.set({ is_owner_admin: false });
      communityEnabled.set(enabled);
      messagesEnabled.set(true);
      active.set(false);
      fixture.detectChanges();
      const click = async (selector: string) => {
        root.querySelector<HTMLButtonElement>(selector)!.click();
        fixture.detectChanges();
        await fixture.whenStable();
      };
      await click('.user-zone > button');
      const actions = root.querySelectorAll('.user-menu :is(a, button)');
      expect(Array.from(actions, (action) => action.textContent?.trim())).toEqual([
        'Settings',
        'Sign out',
      ]);
      expect(root.querySelector('.user-menu a[href="/account"]')).not.toBeNull();
      expect(root.querySelector('.utility-divider, .unread-dot, .inbox')).toBeNull();
      await click('.menu-toggle');
      expect(
        root.querySelector(
          '.mobile-navigation a[href="/community"], .mobile-navigation a[href="/messages"]',
        ),
      ).toBeNull();
      await click('.close-menu');
      await click('.utility-navigation > .utility-search');
      expect(root.querySelector('.search-scopes')).toBeNull();
    },
  );

  it('keeps staff moderation and management available without a public profile', () => {
    viewer.set({ is_owner_admin: true });
    communityEnabled.set(true);
    active.set(false);
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.user-zone > button')!.click();
    fixture.detectChanges();
    expect(root.querySelector('.user-menu a[href="/moderation"]')).not.toBeNull();
    expect(root.querySelector('.main-navigation a[href="/admin"]')).not.toBeNull();
    expect(root.querySelector('.user-menu a[href="/notifications"]')).toBeNull();
  });

  it('shows a dismissible path to settings after declining public setup', () => {
    viewer.set({ is_owner_admin: false });
    communityEnabled.set(true);
    active.set(false);
    postponed.set(true);
    fixture.detectChanges();
    expect(root.querySelector('.profile-reminder')?.textContent).toContain(
      'Settings → Create public profile',
    );
    root.querySelector<HTMLButtonElement>('.profile-reminder button')!.click();
    fixture.detectChanges();
    expect(root.querySelector('.profile-reminder')).toBeNull();
  });

  it('prevents a second sign-out while the first one is pending', async () => {
    viewer.set({ is_owner_admin: true });
    communityEnabled.set(true);
    fixture.detectChanges();
    let finish!: (result: boolean) => void;
    const pending = new Promise<boolean>((resolve) => (finish = resolve));
    const navigate = vi.spyOn(router, 'navigate').mockReturnValue(pending);
    root.querySelector<HTMLButtonElement>('.user-zone > button')!.click();
    fixture.detectChanges();
    const exit = root.querySelector<HTMLButtonElement>('.user-menu .sign-out')!;
    exit.click();
    exit.click();
    fixture.detectChanges();
    expect(navigate).toHaveBeenCalledTimes(1);
    expect(exit.disabled).toBe(true);
    expect(exit.getAttribute('aria-busy')).toBe('true');
    expect(exit.textContent?.trim()).toBe('Signing out…');
    finish(false);
    await fixture.whenStable();
    fixture.detectChanges();
    expect(exit.disabled).toBe(false);
    expect(exit.textContent?.trim()).toBe('Sign out');
    expect(root.querySelector('.sign-out-error')).toBeNull();
  });

  it('closes the account menu on Escape even when the pending sign-out button loses focus', async () => {
    viewer.set({ is_owner_admin: true });
    communityEnabled.set(true);
    fixture.detectChanges();
    vi.spyOn(router, 'navigate').mockResolvedValue(false);
    root.querySelector<HTMLButtonElement>('.user-zone > button')!.click();
    fixture.detectChanges();
    const exit = root.querySelector<HTMLButtonElement>('.user-menu .sign-out')!;
    exit.click();
    fixture.detectChanges();
    expect(exit.disabled).toBe(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    fixture.detectChanges();
    expect(root.querySelector('.user-menu')).toBeNull();
    await fixture.whenStable();
  });

  it('describes one compact indicator and clears each source independently', () => {
    viewer.set({ is_owner_admin: false });
    communityEnabled.set(true);
    const menu = root.querySelector<HTMLButtonElement>('.menu-toggle')!;
    const check = (ids: string | null) => {
      fixture.detectChanges();
      expect(menu.getAttribute('aria-describedby')).toBe(ids);
      expect(menu.querySelectorAll('.unread-dot')).toHaveLength(ids ? 1 : 0);
      for (const id of ids?.split(' ') ?? []) expect(root.querySelector('#' + id)).not.toBeNull();
    };
    check(null);
    messagesEnabled.set(true);
    check('messages-unread');
    unreadNotifications.set(0);
    check('messages-unread');
    messagesEnabled.set(false);
    check(null);
    unreadNotifications.set(3);
    viewer.set(null);
    check(null);
  });

  it('closes the desktop account menu when switching to compact navigation', () => {
    viewer.set({ is_owner_admin: false });
    communityEnabled.set(true);
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.user-zone > button')!.click();
    fixture.detectChanges();
    expect(root.querySelector('.user-menu')).not.toBeNull();
    window.dispatchEvent(new Event('resize'));
    fixture.detectChanges();
    expect(root.querySelector('.user-menu')).toBeNull();
  });

  it('separates community actions only for eligible users and clears the account dot independently', () => {
    viewer.set({ is_owner_admin: false });
    fixture.detectChanges();
    expect(root.querySelector('.utility-divider, #notifications-unread')).toBeNull();
    communityEnabled.set(true);
    messagesEnabled.set(true);
    fixture.detectChanges();
    expect(root.querySelectorAll('.utility-divider')).toHaveLength(2);
    const trigger = root.querySelector<HTMLButtonElement>('.user-zone > button')!;
    expect(trigger.getAttribute('aria-describedby')).toBe('notifications-unread');
    expect(trigger.querySelector('#notifications-unread')?.textContent).toContain('5');
    expect(trigger.querySelector('.unread-dot')).not.toBeNull();
    unreadNotifications.set(0);
    fixture.detectChanges();
    expect(trigger.querySelector('.unread-dot, #notifications-unread')).toBeNull();
    expect(trigger.hasAttribute('aria-describedby')).toBe(false);
    expect(root.querySelector('.inbox .unread-dot')).not.toBeNull();
    viewer.set(null);
    fixture.detectChanges();
    expect(root.querySelector('.utility-divider, .user-zone')).toBeNull();
  });

  it.each([
    ['/', true, 'Models'],
    ['/u/oma-user?next=/catalogue', true, 'Collectors'],
    ['/community/posts/123', true, 'Collectors'],
    ['/catalogue/search?q=community', false, null],
    ['/catalogue/items/123', false, null],
    ['/community', false, null],
  ] as const)(
    'opens contextual search on %s with social access %s',
    async (path, enabled, scope) => {
      communityEnabled.set(enabled);
      viewer.set({ is_owner_admin: false });
      await router.navigateByUrl(path);
      fixture.detectChanges();
      const search = root.querySelector<HTMLButtonElement>(
        '.utility-navigation > .utility-search',
      )!;
      expect(search.getAttribute('aria-label')).toBe('Search site');
      search.click();
      fixture.detectChanges();
      await fixture.whenStable();
      const choices = root.querySelectorAll('.search-scopes button');
      expect(choices).toHaveLength(scope ? 2 : 0);
      if (scope)
        expect(
          root.querySelector('.search-scopes [aria-pressed="true"]')?.textContent?.trim(),
        ).toBe(scope);
    },
  );

  it('keeps inbox and management in the drawer, with notifications under the profile icon', async () => {
    communityEnabled.set(true);
    messagesEnabled.set(true);
    viewer.set({ is_owner_admin: true });
    fixture.detectChanges();
    const click = async (selector: string) => {
      root.querySelector<HTMLElement>(selector)!.click();
      fixture.detectChanges();
      await fixture.whenStable();
    };
    await click('.menu-toggle');
    const drawer = root.querySelector<HTMLElement>('.mobile-navigation')!;
    const primary = drawer.querySelectorAll(':scope > a, :scope > button:not(.close-menu)');
    expect(Array.from(primary, (node) => node.textContent?.trim())).toEqual([
      'Home',
      'Catalogue',
      'Favourites',
      'My collection',
      'Feed',
      'Messages3',
      'Management',
    ]);
    expect(drawer.querySelector('.mobile-search, .mobile-profile-trigger, .write-post')).toBeNull();
    expect(drawer.querySelector('.languages')).toBeNull();
    expect(root.querySelectorAll('.mila-header .languages a')).toHaveLength(2);
    expect(drawer.querySelector('a[href="/support-project"]')).not.toBeNull();
    expect(drawer.querySelector('a[href="/catalogue"]')).not.toBeNull();
    expect(drawer.querySelector('a[href="/admin"]')).not.toBeNull();
    await click('.close-menu');
    await click('.user-zone > button');
    const account = root.querySelector<HTMLElement>('.user-menu')!;
    expect(account.querySelector('a[href="/notifications"] b')?.textContent).toBe('5');
    expect(account.querySelectorAll('svg.profile-icon[aria-hidden="true"]')).toHaveLength(6);
    expect(account.textContent).not.toContain('My profile');
    for (const path of ['/community?compose=1', '/saved?kind=all', '/account', '/moderation']) {
      expect(account.querySelector(`a[href="${path}"]`)).not.toBeNull();
    }
    expect(account.textContent).toContain('Sign out');
    await click('.language-toggle');
    expect(root.querySelector('.user-menu')).toBeNull();
    await click('.user-zone > button');
    expect(root.querySelector('.language-toggle')?.getAttribute('aria-expanded')).toBe('false');
    messagesEnabled.set(false);
    viewer.set({ is_owner_admin: false });
    fixture.detectChanges();
    expect(root.querySelector('.user-menu a[href="/moderation"]')).toBeNull();
    await click('.menu-toggle');
    expect(
      root.querySelector(
        '.mobile-navigation a[href="/admin"], .mobile-navigation a[href="/messages"]',
      ),
    ).toBeNull();
  });

  it('returns keyboard focus to the profile button on Escape and closes on same-page navigation', async () => {
    communityEnabled.set(true);
    viewer.set({ is_owner_admin: false });
    await router.navigateByUrl('/community');
    fixture.detectChanges();
    const trigger = root.querySelector<HTMLButtonElement>('.user-zone > button')!;
    trigger.click();
    fixture.detectChanges();
    root.querySelector<HTMLElement>('.user-menu .write-post')!.focus();
    expect(root.querySelectorAll('.user-menu svg.profile-icon[aria-hidden="true"]')).toHaveLength(
      5,
    );
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    fixture.detectChanges();
    expect(root.querySelector('.user-menu')).toBeNull();
    expect(document.activeElement).toBe(trigger);
    root.querySelector<HTMLButtonElement>('.menu-toggle')!.click();
    fixture.detectChanges();
    root.querySelector<HTMLElement>('.mobile-navigation a[href="/community"]')!.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(root.querySelector('.mobile-navigation')).toBeNull();
  });

  it.each(['/', '/catalogue', '/catalogue/search?q=Volga'])(
    'opens the catalogue grid directly from the mobile menu on %s',
    async (path) => {
      await router.navigateByUrl(path);
      fixture.detectChanges();
      const previousOverflow = document.body.style.overflow;
      root.querySelector<HTMLButtonElement>('.menu-toggle')!.click();
      fixture.detectChanges();
      const catalogue = root.querySelector<HTMLAnchorElement>(
        '.mobile-navigation a[href="/catalogue"]',
      )!;
      catalogue.click();
      await fixture.whenStable();
      fixture.detectChanges();
      expect(router.url).toBe('/catalogue');
      expect(
        root.querySelector('.mobile-navigation, #mila-catalogue-menu, app-catalogue-search-dialog'),
      ).toBeNull();
      expect(document.body.style.overflow).toBe(previousOverflow);
      expect(menu).not.toHaveBeenCalled();
    },
  );

  it('preserves the mobile scroll lock and restores focus on Escape', async () => {
    const previousOverflow = document.body.style.overflow;
    const trigger = root.querySelector<HTMLButtonElement>('.menu-toggle')!;
    trigger.focus();
    trigger.click();
    fixture.detectChanges();
    expect(document.body.style.overflow).toBe('hidden');
    root
      .querySelector<HTMLElement>('#mila-public-navigation')!
      .dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('#mila-public-navigation')).toBeNull();
    expect(document.activeElement).toBe(trigger);
    expect(document.body.style.overflow).toBe(previousOverflow);
  });

  it('closes catalogue on route navigation and keeps locale links on the new path and query', async () => {
    await openCatalogue();
    await router.navigateByUrl('/catalogue/search?q=Volga');
    fixture.detectChanges();
    expect(root.querySelector('.catalogue-menu-panel')).toBeNull();
    expect(root.querySelector('a[lang="ru"]')?.getAttribute('href')).toBe(
      '/ru/catalogue/search?q=Volga',
    );
  });

  it('refreshes locale links after query-only execution/colour navigation without replacing the base card path', async () => {
    const first = '/catalogue/items/model-a?execution=standard&colour=red';
    await router.navigateByUrl(first);
    fixture.detectChanges();
    expect(root.querySelector('a[lang="ru"]')?.getAttribute('href')).toBe('/ru' + first);
    const next = '/catalogue/items/model-a?execution=taxi&colour=white#catalogue-facts-title';
    await router.navigateByUrl(next);
    fixture.detectChanges();
    expect(root.querySelector('a[lang="ru"]')?.getAttribute('href')).toBe('/ru' + next);
    expect(root.querySelector('a[lang="en"]')?.getAttribute('href')).toBe('/en' + next);
  });

  it('opens the two language links with the globe, and dismisses on outside click and Escape', () => {
    const trigger = root.querySelector<HTMLButtonElement>('.language-toggle')!;
    const expanded = () => trigger.getAttribute('aria-expanded');
    expect(expanded()).toBe('false');
    trigger.click();
    fixture.detectChanges();
    expect(expanded()).toBe('true');
    const choices = root.querySelectorAll<HTMLAnchorElement>('#header-languages a');
    expect(Array.from(choices, (a) => a.textContent?.trim())).toEqual(['EN', 'RU']);
    choices[0].focus();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    expect(expanded()).toBe('false');
    expect(document.activeElement).toBe(trigger);
    trigger.click();
    fixture.detectChanges();
    document.body.click();
    fixture.detectChanges();
    expect(expanded()).toBe('false');
    trigger.click();
    fixture.detectChanges();
    choices[1].addEventListener('click', (event) => event.preventDefault(), { once: true });
    choices[1].click();
    fixture.detectChanges();
    expect(TestBed.inject(LocaleService).switch).toHaveBeenCalledWith(
      expect.anything(),
      'ru',
      false,
    );
    expect(expanded()).toBe('false');
  });

  it('keeps guest login next to the globe with no duplicate account in the drawer', () => {
    expect(root.querySelector('.utility-account')?.getAttribute('href')).toBe('/login');
    root.querySelector<HTMLButtonElement>('.menu-toggle')!.click();
    fixture.detectChanges();
    expect(
      root.querySelector(
        '.mobile-navigation a[href="/login"], .mobile-navigation a[href="/account"]',
      ),
    ).toBeNull();
  });

  it.each(['en', 'ru'])(
    'keeps legal links in the footer and language navigation in the header for %s',
    async (locale) => {
      fixture.destroy();
      Object.assign(TestBed.inject(LocaleService), { current: locale });
      await router.navigateByUrl('/privacy-policy');
      fixture = TestBed.createComponent(PublicShell);
      fixture.detectChanges();
      root = fixture.nativeElement;
      const footer = root.querySelector('.mila-footer')!;
      const info = footer.querySelector('.footer-information')!;
      expect(info.querySelector('a[href="/contacts"]')?.textContent).toContain('Contacts');
      expect(info.querySelectorAll('svg[aria-hidden="true"]')).toHaveLength(2);
      const legal = footer.querySelector('.footer-bottom .footer-legal')!;
      expect(legal.nextElementSibling).toBe(footer.querySelector('.design-credit'));
      expect(legal.nextElementSibling?.textContent).toContain('Oleg Shaltaev and Mila Shaltaeva');
      expect(legal.querySelector('a[href="/terms"]')?.textContent).toContain('Terms of Use');
      expect(legal.querySelector('a[href="/privacy-policy"]')?.textContent).toContain(
        'Privacy Policy',
      );
      expect(legal.querySelector('svg')).toBeNull();
      expect(footer.querySelector('a[href="/community-guidelines"]')).toBeNull();
      const brand = footer.querySelector('picture.footer-logo')!;
      expect(brand.closest('a, button')).toBeNull();
      expect(brand.querySelector('img')?.getAttribute('alt')).toBe('OMA VERSTAS');
      expect(brand.querySelector('source')?.getAttribute('srcset')).toContain('wordmark-light');
      const support = footer.querySelector('a[href="/support-project"]')!;
      expect(support.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
      expect(support.textContent).toContain('Support us');
      const header = root.querySelector('.mila-header')!;
      expect(footer.querySelector('a[lang]')).toBeNull();
      expect(header.querySelectorAll('a[lang]')).toHaveLength(2);
      expect(header.querySelector(`a[lang="${locale}"]`)?.getAttribute('aria-current')).toBe(
        'true',
      );
      expect(header.querySelector('a[lang="en"]')?.getAttribute('href')).toBe('/en/privacy-policy');
      expect(header.querySelector('a[lang="ru"]')?.getAttribute('href')).toBe('/ru/privacy-policy');
    },
  );
  it.each([
    null,
    { is_owner_admin: false, is_catalogue_reviewer: false },
    { is_owner_admin: true, is_catalogue_reviewer: true },
  ])('offers no deferred workspace links in desktop, drawer or footer for %j', async (user) => {
    viewer.set(user);
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.menu-toggle')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    for (const path of [
      '/collections/local',
      '/items/item-a',
      '/analytics',
      '/transfers',
      '/profile',
      '/privacy',
      '/community',
      '/feed',
      '/messages',
      '/notifications',
      '/demo',
      '/catalogue/logos',
      '/catalogue/media',
      '/catalogue/media-review',
      '/catalogue/duplicates',
    ])
      expect(root.querySelector(`a[href="${path}"]`)).toBeNull();
    expect(root.querySelector('.utility-navigation a[href="/wishlist"]')).not.toBeNull();
    expect(root.querySelector('.utility-navigation a[href="/collections"]')).not.toBeNull();
    expect(root.querySelector('.main-navigation a[href="/catalogue"]')).not.toBeNull();
  });
});
