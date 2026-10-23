import { NgTemplateOutlet } from '@angular/common';
import { Component, effect, HostListener, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter, Subscription } from 'rxjs';

import { AuthService } from './core/auth.service';
import { canManageCatalogue } from './core/catalogue-access';
import { AppLocale, LocaleService } from './core/locale.service';
import { MessagingService } from './core/messaging.service';
import { ModerationService } from './core/moderation.service';
import { NotificationService } from './core/notification.service';
import { PwaStatusService } from './core/pwa-status.service';
import { RuntimeCapabilityService } from './core/runtime-capability.service';
import { ThemeService } from './core/theme.service';
import { DialogFocusDirective } from './ui/dialog-focus.directive';
import { ThemeSelector } from './ui/theme-selector';

@Component({
  imports: [
    DialogFocusDirective,
    NgTemplateOutlet,
    RouterLink,
    RouterLinkActive,
    RouterOutlet,
    ThemeSelector,
  ],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App implements OnInit, OnDestroy {
  protected readonly auth = inject(AuthService);
  protected readonly locale = inject(LocaleService);
  protected readonly moderation = inject(ModerationService);
  protected readonly messaging = inject(MessagingService);
  protected readonly notifications = inject(NotificationService);
  protected readonly pwa = inject(PwaStatusService);
  protected readonly capabilities = inject(RuntimeCapabilityService);
  protected readonly theme = inject(ThemeService);
  protected readonly mobileMenuOpen = signal(false);
  protected readonly canManageCatalogue = canManageCatalogue;
  private readonly router = inject(Router);
  private routeFocusSubscription?: Subscription;
  private lastRoutePath = '';
  private routeNavigationSeen = false;

  constructor() {
    let notificationUserId: string | null = null;
    let messagingUserId: string | null = null;
    effect(() => {
      const userId = this.auth.user()?.id ?? null;
      const enabled = this.capabilities.messagingExchangeEnabled();
      if (userId !== notificationUserId) {
        notificationUserId = userId;
        if (userId) {
          this.notifications.loadUnreadCount();
          this.moderation.refreshCapabilities();
        } else {
          this.notifications.reset();
          this.moderation.reset();
        }
      }
      const nextMessagingUserId = enabled ? userId : null;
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
    this.capabilities.load().subscribe();
    this.auth.initialize();
    this.lastRoutePath = this.router.url.split(/[?#]/u, 1)[0];
    this.routeFocusSubscription = this.router.events
      .pipe(filter((event): event is NavigationEnd => event instanceof NavigationEnd))
      .subscribe((event) => {
        const routePath = event.urlAfterRedirects.split(/[?#]/u, 1)[0];
        if (!this.routeNavigationSeen) {
          this.routeNavigationSeen = true;
          this.lastRoutePath = routePath;
          return;
        }
        if (routePath === this.lastRoutePath) return;
        this.lastRoutePath = routePath;
        setTimeout(() => document.querySelector<HTMLElement>('#main-content')?.focus());
      });
  }

  ngOnDestroy(): void {
    this.routeFocusSubscription?.unsubscribe();
  }

  protected logout(): void {
    this.closeMobileMenu(false);
    this.auth.logout().subscribe();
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
  }
}
