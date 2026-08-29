import { Component, HostListener, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter, Subscription } from 'rxjs';

import { AuthService } from './core/auth.service';
import { AppLocale, LocaleService } from './core/locale.service';
import { DialogFocusDirective } from './ui/dialog-focus.directive';

@Component({
  imports: [DialogFocusDirective, RouterLink, RouterLinkActive, RouterOutlet],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App implements OnInit, OnDestroy {
  protected readonly auth = inject(AuthService);
  protected readonly locale = inject(LocaleService);
  protected readonly mobileMenuOpen = signal(false);
  private readonly router = inject(Router);
  private routeFocusSubscription?: Subscription;
  private lastRoutePath = '';
  private routeNavigationSeen = false;

  ngOnInit(): void {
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
