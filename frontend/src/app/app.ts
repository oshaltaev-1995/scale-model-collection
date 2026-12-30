import { ActionHintsDirective } from './ui/action-hints.directive';
import { NgTemplateOutlet } from '@angular/common';
import {
  Component,
  computed,
  effect,
  HostBinding,
  HostListener,
  Injector,
  untracked,
  inject,
  OnDestroy,
  OnInit,
  signal,
} from '@angular/core';
import {
  NavigationEnd,
  NavigationStart,
  PRIMARY_OUTLET,
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
} from '@angular/router';
import { filter, Subscription } from 'rxjs';

import { AuthService } from './core/auth.service';
import { canAdministerSite } from './core/catalogue-access';
import { AppLocale, LocaleService } from './core/locale.service';
import { MessagingService } from './core/messaging.service';
import { ModerationService } from './core/moderation.service';
import { NavigationScrollService } from './core/navigation-scroll.service';
import { NativeRuntimeService } from './core/native-runtime.service';
import { NotificationService } from './core/notification.service';
import { ProfileAccessService } from './core/profile-onboarding.service';
import { PwaStatusService } from './core/pwa-status.service';
import { RuntimeCapabilityService } from './core/runtime-capability.service';
import { ReleaseFeatures } from './core/release-features';
import { ThemeService } from './core/theme.service';
import { DialogFocusDirective } from './ui/dialog-focus.directive';
import { PublicShell } from './ui/public-shell';

@Component({
  hostDirectives: [ActionHintsDirective],
  imports: [
    DialogFocusDirective,
    NgTemplateOutlet,
    RouterLink,
    RouterLinkActive,
    RouterOutlet,
    PublicShell,
  ],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App implements OnInit, OnDestroy {
  protected readonly canAdministerSite = canAdministerSite;
  protected readonly auth = inject(AuthService);
  protected readonly locale = inject(LocaleService);
  protected readonly moderation = inject(ModerationService);
  protected readonly native = inject(NativeRuntimeService);
  protected readonly messaging = inject(MessagingService);
  protected readonly notifications = inject(NotificationService);
  protected readonly pwa = inject(PwaStatusService);
  protected readonly capabilities = inject(RuntimeCapabilityService);
  protected readonly release = inject(ReleaseFeatures);
  protected readonly theme = inject(ThemeService);
  private readonly injector = inject(Injector);
  private readonly navigationScroll = inject(NavigationScrollService);
  @HostBinding('class.native-runtime')
  protected readonly nativeRuntime = this.native.isNative;
  protected readonly mobileMenuOpen = signal(false);
  protected readonly publicMenuOpen = signal(false);
  private readonly router = inject(Router);
  private readonly routePath = signal(this.router.url.split(/[?#]/u, 1)[0]);
  protected readonly publicDesign = computed(
    () => !this.native.isNative || !this.release.legacyWorkspaceEnabled,
  );
  protected readonly catalogueMediaSection = computed(() => {
    const url =
      this.router.lastSuccessfulNavigation()?.finalUrl ?? this.router.parseUrl(this.router.url);
    const route = url.root.children[PRIMARY_OUTLET]?.segments.map((segment) => segment.path);
    if (route?.length !== 2 || route[0] !== 'catalogue') return null;
    if (route[1] === 'media') return 'images';
    if (route[1] === 'media-review') {
      return url.queryParamMap.get('view') === 'images' ? 'images' : 'review';
    }
    return null;
  });
  private routeFocusSubscription?: Subscription;
  private lastRoutePath = '';
  private routeNavigationSeen = false;
  private routeNavigationRestoresHistory = false;

  constructor() {
    let notificationUserId: string | null = null;
    let messagingUserId: string | null = null;
    let moderationUserId: string | null = null;
    effect((onCleanup) => {
      const userId = this.auth.user()?.id;
      if (userId && this.release.socialEnabled && this.capabilities.communityNetworkEnabled()) {
        const request = untracked(() =>
          this.injector
            .get(ProfileAccessService)
            .ensureLoaded()
            .subscribe({ error: () => undefined }),
        );
        onCleanup(() => request.unsubscribe());
      }
    });
    effect(() => {
      const userId = this.auth.user()?.id ?? null;
      const memberId =
        this.release.socialEnabled && this.capabilities.communityNetworkEnabled() ? userId : null;
      const socialUserId =
        memberId && this.injector.get(ProfileAccessService).active() ? memberId : null;
      const enabled = this.release.exchangeEnabled && this.capabilities.messagingExchangeEnabled();
      if (memberId !== moderationUserId) {
        moderationUserId = memberId;
        if (memberId) this.moderation.refreshCapabilities();
        else this.moderation.reset();
      }
      if (socialUserId !== notificationUserId) {
        notificationUserId = socialUserId;
        if (socialUserId) {
          this.notifications.loadUnreadCount();
        } else {
          this.notifications.reset();
        }
      }
      const nextMessagingUserId = enabled ? socialUserId : null;
      if (nextMessagingUserId !== messagingUserId) {
        messagingUserId = nextMessagingUserId;
        if (nextMessagingUserId) this.messaging.loadUnreadCount();
        else this.messaging.reset();
      }
      if (!userId) {
        this.messaging.reset();
      }
    });
  }

  ngOnInit(): void {
    if (!this.native.isNative) this.theme.setPreference('light');
    this.initializeWeb();
    this.navigationScroll.start();
    this.lastRoutePath = this.router.url.split(/[?#]/u, 1)[0];
    this.routeFocusSubscription = this.router.events
      .pipe(
        filter(
          (event): event is NavigationStart | NavigationEnd =>
            event instanceof NavigationStart || event instanceof NavigationEnd,
        ),
      )
      .subscribe((event) => {
        if (event instanceof NavigationStart) {
          this.routeNavigationRestoresHistory = event.navigationTrigger !== 'imperative';
          return;
        }
        const routePath = event.urlAfterRedirects.split(/[?#]/u, 1)[0];
        this.routePath.set(routePath);
        if (!this.routeNavigationSeen) {
          this.routeNavigationSeen = true;
          this.lastRoutePath = routePath;
          return;
        }
        if (routePath === this.lastRoutePath) return;
        this.lastRoutePath = routePath;
        if (this.routeNavigationRestoresHistory) return;
        setTimeout(() => {
          const main = document.querySelector<HTMLElement>('#main-content');
          const active = document.activeElement;
          if (!main || (active !== main && main.contains(active))) return;
          main.focus({ preventScroll: true });
        });
      });
  }

  private initializeWeb(): void {
    if (this.native.isNative) return;
    if (this.release.socialEnabled || this.release.exchangeEnabled)
      this.capabilities.load().subscribe();
    this.auth.initialize();
  }

  ngOnDestroy(): void {
    this.routeFocusSubscription?.unsubscribe();
    this.navigationScroll.stop();
  }

  protected logout(): void {
    this.closeMobileMenu(false);
    this.auth.logout().subscribe();
  }

  protected openNativeAccountMode(): void {
    void this.native.openExternal(`https://omaverstas.com/${this.locale.current}/login`);
  }

  protected focusMainContent(event?: Event): void {
    event?.preventDefault();
    document.querySelector<HTMLElement>('#main-content')?.focus();
  }

  protected changeLocale(event: Event, locale: AppLocale): void {
    this.locale.switch(event, locale, Boolean(this.auth.user()));
  }

  protected unreadLabel(count: number): string {
    return $localize`:@@notificationsUnreadLabel:${count} unread notifications`;
  }

  protected messagesUnreadLabel(count: number): string {
    return $localize`:@@messagesUnreadLabel:${count} unread conversations`;
  }

  protected badgeCount(count: number): string {
    return count > 99 ? '99+' : String(count);
  }

  protected openMobileMenu(): void {
    this.mobileMenuOpen.set(true);
    setTimeout(() => document.querySelector<HTMLElement>('#mobile-navigation a')?.focus());
  }

  protected openPublicMenu(): void {
    this.publicMenuOpen.set(true);
    setTimeout(() => document.querySelector<HTMLElement>('#public-navigation a')?.focus());
  }

  protected closePublicMenu(restoreFocus = true): void {
    if (!this.publicMenuOpen()) return;
    this.publicMenuOpen.set(false);
    if (restoreFocus) {
      setTimeout(() => document.querySelector<HTMLElement>('#public-menu-button')?.focus());
    }
  }

  protected closeMobileMenu(restoreFocus = true): void {
    if (!this.mobileMenuOpen()) return;
    this.mobileMenuOpen.set(false);
    if (restoreFocus) {
      setTimeout(() => document.querySelector<HTMLElement>('#mobile-menu-button')?.focus());
    }
  }

  @HostListener('document:keydown.escape')
  protected closeMobileMenuOnEscape(): void {
    this.closeMobileMenu();
    this.closePublicMenu();
  }

  @HostListener('document:click', ['$event'])
  protected openExternalLinksInSystemBrowser(event: MouseEvent): void {
    if (!this.native.isNative || event.defaultPrevented) return;
    const target =
      event.target instanceof Element ? event.target.closest<HTMLAnchorElement>('a') : null;
    if (!target?.href) return;
    const url = new URL(target.href, document.location.href);
    if (url.origin === document.location.origin && target.target !== '_blank') return;
    if (!['http:', 'https:', 'mailto:'].includes(url.protocol)) return;
    event.preventDefault();
    void this.native.openExternal(url.toString());
  }
}
