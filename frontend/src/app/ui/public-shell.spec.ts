import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { AuthService, AuthUser } from '../core/auth.service';
import { CatalogueReportContext } from '../core/catalogue-report';
import { LocaleService } from '../core/locale.service';
import { CatalogueNavigationService } from './catalogue-navigation.service';
import { PublicShell } from './public-shell';

@Component({ template: '<h1>Page</h1>' })
class NavigationTestPage {}

describe('PublicShell catalogue navigation', () => {
  let fixture: ComponentFixture<PublicShell>;
  let root: HTMLElement;
  let router: Router;
  const menu = vi.fn();
  const series = vi.fn();
  const viewer = signal<Pick<
    AuthUser,
    'is_owner_admin' | 'is_site_admin' | 'is_catalogue_reviewer' | 'is_community_moderator'
  > | null>(null);

  beforeEach(async () => {
    menu.mockReset().mockReturnValue(of({ manufacturers: [], groups: [] }));
    series.mockReset().mockReturnValue(of([]));
    viewer.set(null);
    vi.stubGlobal(
      'matchMedia',
      vi.fn(() => ({ matches: true })),
    );
    await TestBed.configureTestingModule({
      imports: [PublicShell],
      providers: [
        provideRouter([{ path: '**', component: NavigationTestPage }]),
        { provide: AuthService, useValue: { user: viewer } },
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
    'shows labelled compact navigation for a signed-in visitor (%s)',
    async (member) => {
      viewer.set(member ? { is_owner_admin: false } : null);
      fixture.detectChanges();
      const button = root.querySelector<HTMLButtonElement>('.menu-toggle')!;
      expect(button.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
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
    [
      'community moderator',
      {
        is_owner_admin: false,
        is_catalogue_reviewer: false,
        is_community_moderator: true,
      },
    ],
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
      viewer.set({
        is_owner_admin: owner,
        is_site_admin: !owner,
        is_catalogue_reviewer: false,
      });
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
      new KeyboardEvent('keydown', {
        key: 'Tab',
        shiftKey: true,
        bubbles: true,
      }),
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

  it('preserves the mobile drawer hierarchy, scroll lock and focus when returning to the main menu', async () => {
    const previousOverflow = document.body.style.overflow;
    const trigger = root.querySelector<HTMLButtonElement>('.menu-toggle')!;
    trigger.focus();
    trigger.click();
    fixture.detectChanges();
    expect(document.body.style.overflow).toBe('hidden');
    root.querySelector<HTMLButtonElement>('.mobile-catalogue-trigger')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('#mila-catalogue-menu')).not.toBeNull();
    expect(document.activeElement).toBe(root.querySelector('.mobile-catalogue-back'));
    root.querySelector<HTMLButtonElement>('.mobile-catalogue-back')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(document.activeElement).toBe(root.querySelector('.mobile-catalogue-trigger'));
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
      expect(footer.querySelector('a[href="/contacts"]')?.textContent).toContain('Contacts');
      expect(footer.querySelector('a[href="/terms"]')?.textContent).toContain('Terms of Use');
      expect(footer.querySelector('a[href="/privacy-policy"]')?.textContent).toContain(
        'Personal Data Processing Policy',
      );
      expect(footer.querySelector('a[href="/community-guidelines"]')).toBeNull();
      expect(footer.querySelector('a[href="/support-project"]')).not.toBeNull();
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
      '/apps',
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
