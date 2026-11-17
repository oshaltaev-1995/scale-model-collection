import { Component, HostListener, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { AuthService, LegalAcceptanceStatus } from '../core/auth.service';
import { PRIVACY_POLICY_VERSION, TERMS_VERSION } from '../core/legal-documents';
import { AppLocale, LocaleService } from '../core/locale.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { ThemeSelector } from '../ui/theme-selector';

@Component({
  imports: [DialogFocusDirective, FormsModule, RouterLink, ThemeSelector],
  selector: 'app-account-page',
  styleUrl: './account-page.scss',
  templateUrl: './account-page.html',
})
export class AccountPage implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly auth = inject(AuthService);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly logoutAllConfirmationOpen = signal(false);
  protected readonly logoutAllError = signal('');
  protected readonly locale = inject(LocaleService);
  protected readonly legalAcceptance = signal<LegalAcceptanceStatus | null>(null);
  protected readonly legalLoading = signal(true);
  protected readonly termsVersion = TERMS_VERSION;
  protected readonly privacyPolicyVersion = PRIVACY_POLICY_VERSION;
  protected acceptTerms = false;
  protected acknowledgePrivacy = false;
  protected readonly exchangeReturnItem = this.safeItemId(
    this.route.snapshot.queryParamMap.get('exchangeItem'),
  );
  protected readonly exchangeReturnContext = this.safeItemId(
    this.route.snapshot.queryParamMap.get('returnContext'),
  );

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

  protected openLogoutAllConfirmation(): void {
    if (this.busy()) return;
    this.logoutAllError.set('');
    this.logoutAllConfirmationOpen.set(true);
  }

  protected cancelLogoutAll(): void {
    if (this.busy()) return;
    this.logoutAllConfirmationOpen.set(false);
    this.logoutAllError.set('');
  }

  protected logoutAll(event?: Event): void {
    if (this.busy() || !this.logoutAllConfirmationOpen()) return;
    this.busy.set(true);
    this.logoutAllError.set('');
    if (event?.currentTarget instanceof HTMLElement) event.currentTarget.focus();
    this.auth.logoutAll().subscribe({
      error: (error) => {
        this.logoutAllError.set(this.auth.handleError(error));
        this.busy.set(false);
      },
    });
  }

  @HostListener('document:keydown.escape')
  protected cancelLogoutAllOnEscape(): void {
    if (this.logoutAllConfirmationOpen()) this.cancelLogoutAll();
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
          if (status.terms_accepted && status.privacy_policy_acknowledged) this.returnToExchange();
        },
        error: (error) => this.error.set(this.auth.handleError(error)),
      });
  }

  protected changeLocale(event: Event, locale: AppLocale): void {
    this.locale.switch(event, locale, true);
  }

  protected returnToExchange(): void {
    if (!this.exchangeReturnItem) return;
    void this.router.navigate(['/items', this.exchangeReturnItem], {
      queryParams: { returnContext: this.exchangeReturnContext || null },
      fragment: 'item-exchange-heading',
    });
  }

  private safeItemId(value: string | null): string {
    return value && /^[a-zA-Z0-9-]{1,100}$/u.test(value) ? value : '';
  }
}
