import { Component, HostListener, inject, OnInit, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

import { AuthService } from './core/auth.service';
import { AppLocale, LocaleService } from './core/locale.service';
import { DialogFocusDirective } from './ui/dialog-focus.directive';

@Component({
  imports: [DialogFocusDirective, RouterLink, RouterLinkActive, RouterOutlet],
  selector: 'app-root',
  styleUrl: './app.scss',
  templateUrl: './app.html',
})
export class App implements OnInit {
  protected readonly auth = inject(AuthService);
  protected readonly locale = inject(LocaleService);
  protected readonly mobileMenuOpen = signal(false);

  ngOnInit(): void {
    this.auth.initialize();
  }

  protected logout(): void {
    this.closeMobileMenu(false);
    this.auth.logout().subscribe();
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
