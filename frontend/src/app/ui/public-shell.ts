import {
  afterNextRender,
  Component,
  computed,
  DestroyRef,
  effect,
  ElementRef,
  HostListener,
  inject,
  Injector,
  OnDestroy,
  signal,
  viewChild,
} from '@angular/core';
import { MessagingService } from '../core/messaging.service';
import { NotificationService } from '../core/notification.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { ProfileAccessService } from '../core/profile-onboarding.service';
import { headerSearchScope, ReleaseFeatures } from '../core/release-features';
import { SiteAnalyticsService } from '../core/site-analytics.service';
import { CookieNotice } from './cookie-notice';
import { GarageIcon } from './garage-icon';
import { NgTemplateOutlet } from '@angular/common';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  NavigationEnd,
  NavigationSkipped,
  NavigationSkippedCode,
  Router,
  RouterLink,
  RouterLinkActive,
} from '@angular/router';

import { AuthService, SignOutNavigation } from '../core/auth.service';
import { ModerationService } from '../core/moderation.service';
import { canAdministerSite } from '../core/catalogue-access';
import { AppLocale, LocaleService } from '../core/locale.service';
import { DialogFocusDirective } from './dialog-focus.directive';
import { CatalogueReportDialog } from './catalogue-report-dialog';
import { CatalogueSearchDialog } from './catalogue-search-dialog';
import { CatalogueMegaMenu } from './catalogue-mega-menu';

@Component({
  selector: 'app-public-shell',
  imports: [
    CookieNotice,
    GarageIcon,
    RouterLink,
    RouterLinkActive,
    NgTemplateOutlet,
    DialogFocusDirective,
    CatalogueReportDialog,
    CatalogueSearchDialog,
    CatalogueMegaMenu,
  ],
  templateUrl: './public-shell.html',
  styleUrls: [
    './public-shell.scss',
    './public-community-header.scss',
    './public-compact-header.scss',
    './public-footer.scss',
  ],
})
export class PublicShell implements OnDestroy {
  protected readonly canAdministerSite = canAdministerSite;
  private readonly router = inject(Router);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly injector = inject(Injector);
  private readonly header = viewChild<ElementRef<HTMLElement>>('publicHeader');
  private readonly menuToggle = viewChild<ElementRef<HTMLButtonElement>>('menuToggle');
  private readonly catalogueTrigger = viewChild<ElementRef<HTMLButtonElement>>('catalogueTrigger');
  private readonly catalogueZone = viewChild<ElementRef<HTMLElement>>('catalogueZone');
  private readonly cataloguePanel = viewChild<ElementRef<HTMLElement>>('cataloguePanel');
  // The initial URL and a redirect home can both be '/'. Refresh links after either.
  private readonly navigationId = signal(0);
  private hoverTimer?: ReturnType<typeof setTimeout>;
  private closeTimer?: ReturnType<typeof setTimeout>;
  private hoverPreview = false;
  private mobilePreviousOverflow: string | null = null;
  protected searchFromMobileMenu = false;
  protected readonly analytics = inject(SiteAnalyticsService);

  protected openCookieSettings(): void {
    this.analytics.openSettings();
    afterNextRender(
      () => this.host.querySelector<HTMLElement>('#cookie-notice')?.focus({ preventScroll: true }),
      { injector: this.injector },
    );
  }

  protected readonly auth = inject(AuthService);
  protected readonly release = inject(ReleaseFeatures);
  protected readonly access = inject(ProfileAccessService);
  protected get capabilities() {
    return this.injector.get(RuntimeCapabilityService);
  }
  protected get messaging() {
    return this.injector.get(MessagingService);
  }
  protected get moderation() {
    return this.injector.get(ModerationService);
  }
  protected get notifications() {
    return this.injector.get(NotificationService);
  }
  protected readonly social = computed(
    () =>
      this.release.socialEnabled &&
      !!this.auth.user() &&
      this.capabilities.communityNetworkEnabled() &&
      this.access.active(),
  );
  protected readonly menuUnread = computed(() => {
    if (!this.social()) return null;
    return this.capabilities.messagingExchangeEnabled() && this.messaging.unreadConversationCount()
      ? 'messages-unread'
      : null;
  });
  protected readonly searchScope = computed(() => {
    this.navigationId();
    return this.social() ? headerSearchScope(this.router.url) : 'catalogue';
  });
  protected readonly searchLabel = computed(() =>
    this.searchScope() === 'catalogue'
      ? $localize`:@@milaSearchCatalogue:Search catalogue`
      : $localize`:@@circleGlobalSearch:Search models and collectors`,
  );
  protected readonly profileOpen = signal(false);
  protected readonly signingOut = signal(false);
  protected readonly logoutError = signal(false);
  private readonly profileTrigger = viewChild<ElementRef<HTMLButtonElement>>('profileTrigger');
  private readonly profileZone = viewChild<ElementRef<HTMLElement>>('profileZone');
  @HostListener('window:focus')
  refreshBadges() {
    if (!this.social()) return;
    if (this.capabilities.messagingExchangeEnabled()) this.messaging.loadUnreadCount();
    this.notifications.loadUnreadCount();
  }
  protected async signOut() {
    const viewer = this.auth.user();
    if (!viewer || this.signingOut()) return;
    const request = new SignOutNavigation(viewer.id);
    // Let an editor's leave dialog receive focus, including behind the mobile drawer.
    if (this.router.routerState.snapshot.root.firstChild?.routeConfig?.canDeactivate?.length) {
      this.closeMobileMenu();
      this.profileOpen.set(false);
    }
    this.signingOut.set(true);
    this.logoutError.set(false);
    try {
      await this.router.navigate(['/login'], { info: request });
    } catch {
      request.failed = true;
    } finally {
      this.signingOut.set(false);
    }
    if (!request.failed || this.auth.user()?.id !== viewer.id) return;
    this.logoutError.set(true);
    this.profileOpen.set(true);
    afterNextRender(
      () => {
        this.host.querySelector<HTMLElement>('.sign-out')?.focus({ preventScroll: true });
        this.host.querySelector('.sign-out-error')?.scrollIntoView({ block: 'nearest' });
      },
      { injector: this.injector },
    );
  }
  private readonly languageZone = viewChild<ElementRef<HTMLElement>>('languageZone');
  private readonly languageTrigger = viewChild<ElementRef<HTMLButtonElement>>('languageTrigger');
  protected readonly languageOpen = signal(false);

  @HostListener('document:click', ['$event.target'])
  @HostListener('document:focusin', ['$event.target'])
  protected closeOutside(target: EventTarget | null) {
    if (!(target instanceof Node)) return;
    if (!this.languageZone()?.nativeElement.contains(target)) this.languageOpen.set(false);
    if (!this.profileZone()?.nativeElement.contains(target)) this.profileOpen.set(false);
  }

  protected readonly locale = inject(LocaleService);
  protected readonly menuOpen = signal(false);
  protected readonly searchOpen = signal(false);
  protected readonly reportOpen = signal(false);
  protected readonly catalogueOpen = signal(false);
  protected readonly mobileCatalogueOpen = signal(false);
  protected readonly panelTop = signal(105);
  protected readonly overlayOpen = computed(() => this.menuOpen() || this.searchOpen());
  protected readonly localeLinks = computed(() => {
    this.navigationId();
    return { en: this.locale.url('en'), ru: this.locale.url('ru') };
  });

  constructor() {
    effect((onCleanup) => {
      if (!this.release.socialEnabled || !this.access.postponed()) return;
      const timer = setTimeout(() => this.access.dismissReminder(), 10000);
      onCleanup(() => clearTimeout(timer));
    });
    this.router.events.pipe(takeUntilDestroyed(inject(DestroyRef))).subscribe((event) => {
      if (
        event instanceof NavigationSkipped &&
        event.code === NavigationSkippedCode.IgnoredSameUrlNavigation
      ) {
        this.profileOpen.set(false);
        this.languageOpen.set(false);
        this.closeMobileMenu();
      }
      if (event instanceof NavigationEnd) {
        this.languageOpen.set(false);
        this.logoutError.set(false);
        this.profileOpen.set(false);
        this.navigationId.set(event.id);
        this.reportOpen.set(false);
        this.closeMobileMenu();
        this.searchFromMobileMenu = false;
        this.searchOpen.set(false);
        this.closeCatalogue();
      }
    });
  }

  ngOnDestroy(): void {
    this.clearHoverTimers();
    this.restoreMobileScroll();
  }

  protected openSearch(fromMobileMenu = false): void {
    this.closeCatalogue();
    this.closeMobileMenu();
    this.measureHeader();
    this.searchFromMobileMenu = fromMobileMenu;
    this.searchOpen.set(true);
  }

  protected dismissSearch(): void {
    this.searchOpen.set(false);
    if (!this.searchFromMobileMenu) return;
    this.searchFromMobileMenu = false;
    afterNextRender(() => this.menuToggle()?.nativeElement.focus({ preventScroll: true }), {
      injector: this.injector,
    });
  }

  protected openMobileMenu(): void {
    this.closeCatalogue();
    this.searchOpen.set(false);
    this.mobileCatalogueOpen.set(false);
    if (this.mobilePreviousOverflow === null)
      this.mobilePreviousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    this.menuOpen.set(true);
  }

  protected closeMobileMenu(): void {
    this.menuOpen.set(false);
    this.mobileCatalogueOpen.set(false);
    this.restoreMobileScroll();
  }

  protected showMobileCatalogue(): void {
    this.mobileCatalogueOpen.set(true);
    afterNextRender(() => this.host.querySelector<HTMLElement>('.mobile-catalogue-back')?.focus(), {
      injector: this.injector,
    });
  }

  protected showMobileLinks(): void {
    const trigger = '.mobile-catalogue-trigger';
    this.mobileCatalogueOpen.set(false);
    afterNextRender(() => this.host.querySelector<HTMLElement>(trigger)?.focus(), {
      injector: this.injector,
    });
  }

  protected toggleCatalogue(event: MouseEvent): void {
    if (this.catalogueOpen() && !this.hoverPreview) {
      this.closeCatalogue(true);
      return;
    }
    this.openCatalogue(event.detail === 0);
  }

  protected catalogueKeydown(event: KeyboardEvent): void {
    if (
      event.key === 'ArrowDown' ||
      (event.key === 'Tab' && !event.shiftKey && this.catalogueOpen())
    ) {
      event.preventDefault();
      this.openCatalogue(true);
    }
  }

  protected previewCatalogue(event: PointerEvent): void {
    this.keepCatalogueOpen();
    if (
      this.catalogueOpen() ||
      event.pointerType !== 'mouse' ||
      !matchMedia('(hover: hover) and (pointer: fine)').matches
    )
      return;
    this.hoverTimer = setTimeout(() => {
      this.openCatalogue(false);
      this.hoverPreview = true;
    }, 160);
  }

  protected keepCatalogueOpen(): void {
    this.clearHoverTimers();
  }

  protected leaveCatalogue(): void {
    if (this.hoverTimer) clearTimeout(this.hoverTimer);
    if (!this.hoverPreview) return;
    this.closeTimer = setTimeout(() => {
      if (!this.cataloguePanel()?.nativeElement.contains(document.activeElement))
        this.closeCatalogue();
    }, 250);
  }

  protected catalogueFocusOut(event: FocusEvent): void {
    const target = event.relatedTarget;
    if (target instanceof Node && !this.insideCatalogue(target)) this.closeCatalogue();
  }

  protected cataloguePanelKeydown(event: KeyboardEvent): void {
    if (event.key !== 'Tab' || !event.shiftKey) return;
    const panel = this.cataloguePanel()?.nativeElement;
    const first = panel?.querySelector<HTMLElement>('a, button') || panel;
    if (document.activeElement === first) {
      event.preventDefault();
      this.catalogueTrigger()?.nativeElement.focus({ preventScroll: true });
    }
  }

  protected closeCatalogue(restoreFocus = false): void {
    this.clearHoverTimers();
    this.catalogueOpen.set(false);
    this.hoverPreview = false;
    if (restoreFocus) this.catalogueTrigger()?.nativeElement.focus({ preventScroll: true });
  }

  @HostListener('document:keydown.escape', ['$event'])
  protected escapeNavigation(event: Event): void {
    if (event.defaultPrevented) return;
    if (this.languageOpen()) {
      event.preventDefault();
      this.languageOpen.set(false);
      this.languageTrigger()?.nativeElement.focus();
      return;
    }
    if (this.menuOpen()) {
      event.preventDefault();
      this.closeMobileMenu();
      return;
    }
    if (this.profileOpen()) {
      event.preventDefault();
      this.profileOpen.set(false);
      this.profileTrigger()?.nativeElement.focus();
      return;
    }
    if (!this.catalogueOpen()) return;
    event.preventDefault();
    this.closeCatalogue(true);
  }

  @HostListener('window:resize')
  protected viewportChanged(): void {
    this.languageOpen.set(false);
    this.measureHeader();
    if (matchMedia('(max-width: 980px)').matches) {
      this.closeCatalogue();
      this.profileOpen.set(false);
    } else if (this.menuOpen()) this.closeMobileMenu();
  }

  @HostListener('window:scroll')
  protected pageScrolled(): void {
    if (this.catalogueOpen()) this.closeCatalogue();
  }

  private openCatalogue(focusFirst: boolean): void {
    this.clearHoverTimers();
    this.hoverPreview = false;
    this.measureHeader();
    this.catalogueOpen.set(true);
    if (focusFirst)
      afterNextRender(
        () => {
          if (this.catalogueOpen()) {
            const panel = this.cataloguePanel()?.nativeElement;
            (panel?.querySelector<HTMLElement>('a, button') || panel)?.focus();
          }
        },
        { injector: this.injector },
      );
  }

  private insideCatalogue(target: Node): boolean {
    return Boolean(
      this.catalogueZone()?.nativeElement.contains(target) ||
      this.cataloguePanel()?.nativeElement.contains(target),
    );
  }

  private measureHeader(): void {
    this.panelTop.set(
      Math.max(0, this.header()?.nativeElement.getBoundingClientRect().bottom ?? 105),
    );
  }

  private clearHoverTimers(): void {
    if (this.hoverTimer) clearTimeout(this.hoverTimer);
    if (this.closeTimer) clearTimeout(this.closeTimer);
    this.hoverTimer = undefined;
    this.closeTimer = undefined;
  }

  private restoreMobileScroll(): void {
    if (this.mobilePreviousOverflow === null) return;
    document.body.style.overflow = this.mobilePreviousOverflow;
    this.mobilePreviousOverflow = null;
  }

  protected changeLocale(event: Event, locale: AppLocale): void {
    if (this.languageOpen()) {
      this.languageOpen.set(false);
      this.languageTrigger()?.nativeElement.focus({ preventScroll: true });
    }
    this.locale.switch(event, locale, Boolean(this.auth.user()));
  }
}
