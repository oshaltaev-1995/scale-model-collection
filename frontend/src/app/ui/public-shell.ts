import { Component, computed, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink, RouterLinkActive } from '@angular/router';

import { AuthService } from '../core/auth.service';
import { AppLocale, LocaleService } from '../core/locale.service';
import { DialogFocusDirective } from './dialog-focus.directive';
import { CatalogueSearchDialog } from './catalogue-search-dialog';

@Component({
  selector: 'app-public-shell',
  imports: [RouterLink, RouterLinkActive, DialogFocusDirective, CatalogueSearchDialog],
  templateUrl: './public-shell.html',
  styleUrl: './public-shell.scss',
})
export class PublicShell {
  protected readonly auth = inject(AuthService);
  protected readonly locale = inject(LocaleService);
  protected readonly menuOpen = signal(false);
  protected readonly searchOpen = signal(false);
  protected readonly overlayOpen = computed(() => this.menuOpen() || this.searchOpen());

  constructor() {
    inject(Router)
      .events.pipe(takeUntilDestroyed(inject(DestroyRef)))
      .subscribe((event) => {
        if (event instanceof NavigationEnd) {
          this.menuOpen.set(false);
          this.searchOpen.set(false);
        }
      });
  }

  protected changeLocale(event: Event, locale: AppLocale): void {
    this.locale.switch(event, locale, Boolean(this.auth.user()));
  }
}
