import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { AuthService, LegalAcceptanceStatus } from '../core/auth.service';
import { AppLocale, LocaleService } from '../core/locale.service';
import { ThemeSelector } from '../ui/theme-selector';

@Component({
  imports: [FormsModule, RouterLink, ThemeSelector],
  selector: 'app-account-page',
  styleUrl: './account-page.scss',
  templateUrl: './account-page.html',
})
export class AccountPage implements OnInit {
  protected readonly auth = inject(AuthService);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly locale = inject(LocaleService);
  protected readonly legalAcceptance = signal<LegalAcceptanceStatus | null>(null);
  protected readonly legalLoading = signal(true);
  protected acceptTerms = false;
  protected acknowledgePrivacy = false;
  private readonly router = inject(Router);

  constructor() {
    if (this.auth.initialized() && !this.auth.user()) {
      void this.router.navigate(['/login']);
    }
  }

  ngOnInit(): void {
    if (!this.auth.user()) {
      this.legalLoading.set(false);
      return;
    }
    this.auth
      .legalAcceptanceStatus()
      .pipe(finalize(() => this.legalLoading.set(false)))
      .subscribe({
        next: (status) => this.legalAcceptance.set(status),
        error: (error) => this.error.set(this.auth.handleError(error)),
      });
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

  protected acceptLegalDocuments(): void {
    if (this.busy() || !this.acceptTerms || !this.acknowledgePrivacy) return;
    this.busy.set(true);
    this.error.set('');
    this.auth
      .acceptCurrentLegalDocuments()
      .pipe(finalize(() => this.busy.set(false)))
      .subscribe({
        next: (status) => {
          this.legalAcceptance.set(status);
          this.acceptTerms = false;
          this.acknowledgePrivacy = false;
        },
        error: (error) => this.error.set(this.auth.handleError(error)),
      });
  }

  protected changeLocale(event: Event, locale: AppLocale): void {
    this.locale.switch(event, locale, true);
  }
}
