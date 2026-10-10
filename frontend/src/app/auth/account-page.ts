import { Component, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';

import { AuthService } from '../core/auth.service';
import { AppLocale, LocaleService } from '../core/locale.service';
import { ThemeSelector } from '../ui/theme-selector';

@Component({
  imports: [RouterLink, ThemeSelector],
  selector: 'app-account-page',
  styleUrl: './account-page.scss',
  templateUrl: './account-page.html',
})
export class AccountPage {
  protected readonly auth = inject(AuthService);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly locale = inject(LocaleService);
  private readonly router = inject(Router);

  constructor() {
    if (this.auth.initialized() && !this.auth.user()) {
      void this.router.navigate(['/login']);
    }
  }

  protected collectionName(): string {
    return this.auth.user()?.default_collection_name ?? '';
  }

  protected logoutAll(): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    this.auth.logoutAll().subscribe({
      error: (error) => {
        this.error.set(this.auth.handleError(error));
        this.busy.set(false);
      },
    });
  }

  protected changeLocale(event: Event, locale: AppLocale): void {
    this.locale.switch(event, locale, true);
  }
}
