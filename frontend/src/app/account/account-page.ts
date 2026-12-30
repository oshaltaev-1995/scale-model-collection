import { AccountNav } from '../ui/account-nav';
import { DatePipe, ViewportScroller } from '@angular/common';
import {
  afterRenderEffect,
  Component,
  computed,
  DestroyRef,
  effect,
  HostListener,
  inject,
  OnInit,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  AbstractControl,
  FormControl,
  FormGroup,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, of, Subscription, switchMap, tap } from 'rxjs';

import { AuthService, LegalAcceptanceStatus } from '../core/auth.service';
import { PRIVACY_POLICY_VERSION, TERMS_VERSION } from '../core/legal-documents';
import { localizedCountNoun } from '../core/localized-count';
import { ReleaseFeatures } from '../core/release-features';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { EditorLeaveState, EditorUnsavedChangesDialog } from '../ui/editor-unsaved-changes';
import { AccountApiService, AccountDeletionReceipt, AccountProfile } from './account-api.service';
import { passwordLength } from './password-length';
import { AccountPasswordField } from './password-field';

function passwordsMatch(control: AbstractControl): ValidationErrors | null {
  return control.get('newPassword')?.value === control.get('confirmPassword')?.value
    ? null
    : { passwordMismatch: true };
}

@Component({
  selector: 'app-account-settings-page',
  imports: [
    AccountNav,
    DatePipe,
    DialogFocusDirective,
    EditorUnsavedChangesDialog,
    ReactiveFormsModule,
    RouterLink,
    AccountPasswordField,
  ],
  templateUrl: './account-page.html',
  styleUrl: './account-page.scss',
})
export class AccountPage implements OnInit {
  protected readonly communityEnabled = inject(ReleaseFeatures).socialEnabled;
  protected readonly auth = inject(AuthService);
  readonly leaveState = new EditorLeaveState();
  protected readonly localeNavigation = inject(PendingLocaleNavigationService);
  private readonly localeGuard = this.localeNavigation.register(() => this.canDeactivate());
  private readonly api = inject(AccountApiService);
  private readonly release = inject(ReleaseFeatures);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private requests = new Subscription();
  private viewer = this.auth.user()?.id;
  private emailDraft: { name: string | null; email: string } | null = null;
  protected readonly profile = signal<AccountProfile | null>(null);
  protected readonly loading = signal(true);
  protected readonly profileError = signal('');
  protected readonly detailsError = signal('');
  protected readonly detailsStatus = signal('');
  protected readonly passwordError = signal('');
  protected readonly passwordStatus = signal('');
  protected readonly favouritesCount = signal<number | null>(null);
  protected readonly favouritesError = signal('');
  protected readonly legal = signal<LegalAcceptanceStatus | null>(null);
  protected readonly legalLoading = signal(true);
  protected readonly legalError = signal('');
  protected readonly modal = signal<'email' | 'delete' | 'logout-all' | null>(null);
  protected readonly modalError = signal('');
  protected readonly savingDetails = signal(false);
  protected readonly savingPassword = signal(false);
  protected readonly deleting = signal(false);
  protected readonly loggingOut = signal(false);
  protected readonly confirmingLegal = signal(false);
  protected readonly deletionReceipt = signal<AccountDeletionReceipt | null>(null);
  protected readonly busy = computed(
    () =>
      this.savingDetails() ||
      this.savingPassword() ||
      this.deleting() ||
      this.loggingOut() ||
      this.confirmingLegal(),
  );
  protected readonly savedModels = computed(() => {
    const count = this.favouritesCount();
    if (count === null) return '';
    const noun = localizedCountNoun(count, 'model');
    return $localize`:@@accountSavedModels:${count}:COUNT: saved ${noun}:MODEL_NOUN:`;
  });
  protected readonly details = new FormGroup({
    name: new FormControl('', { nonNullable: true, validators: [Validators.maxLength(100)] }),
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email, Validators.maxLength(320)],
    }),
  });
  protected readonly passwords = new FormGroup(
    {
      currentPassword: new FormControl('', {
        nonNullable: true,
        validators: [Validators.required, passwordLength(true)],
      }),
      newPassword: new FormControl('', {
        nonNullable: true,
        validators: [Validators.required, passwordLength(false)],
      }),
      confirmPassword: new FormControl('', {
        nonNullable: true,
        validators: [Validators.required, passwordLength(true)],
      }),
    },
    { validators: passwordsMatch },
  );
  protected readonly modalPassword = new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, passwordLength(true)],
  });
  protected readonly legalChoices = new FormGroup({
    acceptTerms: new FormControl(false, {
      nonNullable: true,
      validators: [Validators.requiredTrue],
    }),
    acknowledgePrivacy: new FormControl(false, {
      nonNullable: true,
      validators: [Validators.requiredTrue],
    }),
  });
  protected readonly termsVersion = TERMS_VERSION;
  protected readonly privacyPolicyVersion = PRIVACY_POLICY_VERSION;
  protected readonly currentPasswordLabel = $localize`:@@accountCurrentPassword:Current password`;
  protected readonly newPasswordLabel = $localize`:@@accountNewPassword:New password`;
  protected readonly confirmPasswordLabel = $localize`:@@accountConfirmNewPassword:Confirm new password`;

  constructor() {
    const viewport = inject(ViewportScroller);
    // The short receipt replaces a long form. Keep it visible when the browser retains scroll.
    afterRenderEffect(() => {
      if (this.deletionReceipt()) viewport.scrollToAnchor('deletion-requested-title');
    });

    // On WebKit, the sections loading above this anchor push the settings back below the fold.
    if (this.route.snapshot.fragment === 'account-settings-title') {
      const anchor = afterRenderEffect(() => {
        if (this.loading() || this.legalLoading()) return;
        if (
          this.route.snapshot.fragment === 'account-settings-title' &&
          !this.modal() &&
          !this.hasDraftChanges()
        )
          viewport.scrollToAnchor('account-settings-title');
        anchor.destroy();
      });
    }
    this.destroyRef.onDestroy(() => {
      this.localeGuard.destroy();
      this.leaveState.destroy();
      this.requests.unsubscribe();
    });
    effect(() => {
      const viewer = this.auth.user()?.id;
      untracked(() => {
        if (viewer === this.viewer) return;
        this.viewer = viewer;
        this.leaveState.destroy();
        this.requests.unsubscribe();
        this.requests = new Subscription();
        this.profile.set(null);
        this.emailDraft = null;
        this.detailsError.set('');
        this.detailsStatus.set('');
        this.passwordError.set('');
        this.passwordStatus.set('');
        this.modalError.set('');
        this.favouritesError.set('');
        this.details.reset();
        this.passwords.reset();
        this.modal.set(null);
        this.modalPassword.reset();
        this.legalChoices.reset();
        this.legal.set(null);
        this.favouritesCount.set(null);
        if (viewer) {
          this.deletionReceipt.set(null);
          this.load();
        }
      });
    });
    effect(() => {
      // A requested navigation can continue after its pending save finishes cleanly.
      if (this.leaveState.open() && !this.hasUnsavedChanges()) this.leaveState.leave();
    });
  }
  ngOnInit(): void {
    this.load();
  }
  hasUnsavedChanges(): boolean {
    return Boolean(
      this.auth.user() && !this.deletionReceipt() && (this.busy() || this.hasDraftChanges()),
    );
  }
  canDeactivate(): boolean | Promise<boolean> {
    // Session expiry and completed deletion must not be held behind a private draft.
    if (!this.auth.user() || this.deletionReceipt()) return true;
    return this.leaveState.request(this.hasUnsavedChanges());
  }
  @HostListener('window:beforeunload', ['$event'])
  protected beforeUnload(event: BeforeUnloadEvent): void {
    if (this.localeGuard.consumeApprovedUnload()) return;
    if (!this.hasUnsavedChanges()) return;
    event.preventDefault();
    event.returnValue = '';
  }
  private hasDraftChanges(): boolean {
    return this.hasAccountDraftChanges() || this.modalPassword.value.length > 0;
  }
  protected hasAccountDraftChanges(): boolean {
    return (
      this.detailsChanged() ||
      Object.values(this.passwords.getRawValue()).some((value) => value.length > 0) ||
      Object.values(this.legalChoices.getRawValue()).some(Boolean)
    );
  }
  protected load(): void {
    if (!this.auth.user()) {
      this.loading.set(false);
      this.legalLoading.set(false);
      return;
    }
    this.loadProfile();
    this.loadFavourites();
    this.loadLegal();
  }
  protected loadProfile(): void {
    this.loading.set(true);
    this.profileError.set('');
    this.requests.add(
      this.api
        .profile()
        .pipe(
          finalize(() => this.loading.set(false)),
          takeUntilDestroyed(this.destroyRef),
        )
        .subscribe({
          next: (profile) => {
            this.profile.set(profile);
            this.details.reset({ name: profile.account_name ?? '', email: profile.email });
          },
          error: (error) => this.profileError.set(this.api.errorMessage(error)),
        }),
    );
  }
  protected loadFavourites(): void {
    this.favouritesError.set('');
    this.requests.add(
      this.api
        .favouritesCount()
        .pipe(takeUntilDestroyed(this.destroyRef))
        .subscribe({
          next: (count) => this.favouritesCount.set(count),
          error: (error) => this.favouritesError.set(this.api.errorMessage(error)),
        }),
    );
  }
  protected loadLegal(): void {
    this.legalLoading.set(true);
    this.legalError.set('');
    this.requests.add(
      this.auth
        .legalAcceptanceStatus()
        .pipe(
          finalize(() => this.legalLoading.set(false)),
          takeUntilDestroyed(this.destroyRef),
        )
        .subscribe({
          next: (status) => this.legal.set(status),
          error: (error) => this.legalError.set(this.auth.handleError(error)),
        }),
    );
  }
  protected detailsChanged(): boolean {
    const profile = this.profile();
    return (
      !!profile &&
      (this.nameValue() !== profile.account_name || this.emailValue() !== profile.email)
    );
  }
  private nameValue(): string | null {
    return this.details.controls.name.value.trim() || null;
  }
  private emailValue(): string {
    return this.details.controls.email.value.trim().toLowerCase();
  }
  protected saveDetails(): void {
    this.details.markAllAsTouched();
    if (this.busy() || this.details.invalid || !this.detailsChanged()) return;
    this.detailsError.set('');
    this.detailsStatus.set('');
    if (this.emailValue() !== this.profile()?.email) {
      this.emailDraft = { name: this.nameValue(), email: this.emailValue() };
      this.modalPassword.reset();
      this.modalError.set('');
      this.modal.set('email');
      return;
    }
    this.savingDetails.set(true);
    this.requests.add(
      this.api
        .saveName(this.nameValue())
        .pipe(
          finalize(() => this.savingDetails.set(false)),
          takeUntilDestroyed(this.destroyRef),
        )
        .subscribe({
          next: (profile) => {
            this.profile.set(profile);
            this.cancelDetails();
            this.detailsStatus.set(
              $localize`:@@accountDetailsSaved:Your personal details have been saved.`,
            );
          },
          error: (error) => this.detailsError.set(this.api.errorMessage(error)),
        }),
    );
  }
  protected cancelDetails(): void {
    if (this.busy() && !this.savingDetails()) return;
    const profile = this.profile();
    if (profile) this.details.reset({ name: profile.account_name ?? '', email: profile.email });
    this.detailsError.set('');
  }
  protected confirmEmailRequest(): void {
    const draft = this.emailDraft;
    const profile = this.profile();
    if (this.busy() || this.modalPassword.invalid || !draft || !profile) return;
    this.savingDetails.set(true);
    this.modalError.set('');
    let nameSaved = false;
    const nameRequest =
      draft.name !== profile.account_name
        ? this.api.saveName(draft.name).pipe(
            tap((value) => {
              this.profile.set(value);
              nameSaved = true;
            }),
          )
        : of(profile);
    this.requests.add(
      nameRequest
        .pipe(
          switchMap(() => this.api.requestEmail(draft.email, this.modalPassword.value)),
          finalize(() => this.savingDetails.set(false)),
          takeUntilDestroyed(this.destroyRef),
        )
        .subscribe({
          next: () => {
            this.profile.update((value) =>
              value ? { ...value, pending_email: draft.email } : value,
            );
            this.modal.set(null);
            this.modalPassword.reset();
            this.emailDraft = null;
            this.cancelDetails();
            this.detailsStatus.set(
              $localize`:@@accountEmailRequested:Check the new inbox to confirm the email change. Your current email stays unchanged until confirmation.`,
            );
          },
          error: (error) => {
            this.modalError.set(this.api.errorMessage(error));
            if (nameSaved) {
              const status = $localize`:@@accountNameSavedEmailFailed:Your name was saved. We could not confirm the email-change request.`;
              this.detailsStatus.set(status);
              this.modalError.set(status + ' ' + this.api.errorMessage(error));
            }
          },
        }),
    );
  }
  protected changePassword(): void {
    this.passwords.markAllAsTouched();
    if (this.busy() || this.passwords.invalid) return;
    this.passwordError.set('');
    this.passwordStatus.set('');
    this.savingPassword.set(true);
    const value = this.passwords.getRawValue();
    this.requests.add(
      this.api
        .changePassword(value.currentPassword, value.newPassword)
        .pipe(
          finalize(() => this.savingPassword.set(false)),
          takeUntilDestroyed(this.destroyRef),
        )
        .subscribe({
          next: () => {
            this.passwords.reset();
            this.profile.update((value) => (value ? { ...value, pending_email: null } : value));
            this.passwordStatus.set(
              $localize`:@@accountPasswordChanged:Your password has been changed. Other devices have been signed out.`,
            );
          },
          error: (error) => this.passwordError.set(this.api.errorMessage(error)),
        }),
    );
  }
  protected openLogoutAll(): void {
    if (this.busy()) return;
    this.modalPassword.reset();
    this.modalError.set('');
    this.modal.set('logout-all');
  }
  protected confirmLogoutAll(event?: Event): void {
    if (this.busy() || this.modal() !== 'logout-all') return;
    this.loggingOut.set(true);
    this.modalError.set('');
    if (event?.currentTarget instanceof HTMLElement) event.currentTarget.focus();
    this.requests.add(
      this.auth
        .logoutAll()
        .pipe(
          finalize(() => this.loggingOut.set(false)),
          takeUntilDestroyed(this.destroyRef),
        )
        .subscribe({
          error: (error) => this.modalError.set(this.auth.handleError(error)),
        }),
    );
  }
  protected openDeletion(): void {
    if (this.busy()) return;
    this.modalPassword.reset();
    this.modalError.set('');
    this.modal.set('delete');
  }
  protected closeModal(): void {
    if (this.busy()) return;
    this.modal.set(null);
    this.modalPassword.reset();
    this.modalError.set('');
    this.emailDraft = null;
  }
  @HostListener('document:keydown.escape') protected onEscape(): void {
    if (this.modal()) this.closeModal();
  }
  protected requestDeletion(): void {
    if (this.busy() || this.modalPassword.invalid) return;
    this.deleting.set(true);
    this.modalError.set('');
    this.requests.add(
      this.api
        .requestDeletion(this.modalPassword.value)
        .pipe(
          finalize(() => this.deleting.set(false)),
          takeUntilDestroyed(this.destroyRef),
        )
        .subscribe({
          next: (receipt) => {
            this.deletionReceipt.set(receipt);
            this.modal.set(null);
            this.modalPassword.reset();
            this.passwords.reset();
          },
          error: (error) => this.modalError.set(this.api.errorMessage(error)),
        }),
    );
  }
  protected logout(): void {
    if (this.busy() || !this.auth.user()) return;
    const viewer = this.auth.user()?.id;
    const decision = this.leaveState.request(this.hasDraftChanges());
    if (typeof decision === 'boolean') {
      if (decision) this.performLogout();
      return;
    }
    void decision.then((leave) => {
      if (leave && !this.busy() && this.auth.user()?.id === viewer) this.performLogout();
    });
  }
  private performLogout(): void {
    this.loggingOut.set(true);
    this.detailsError.set('');
    this.requests.add(
      this.auth
        .logout()
        .pipe(
          finalize(() => this.loggingOut.set(false)),
          takeUntilDestroyed(this.destroyRef),
        )
        .subscribe({ error: (error) => this.detailsError.set(this.auth.handleError(error)) }),
    );
  }
  protected acceptLegal(): void {
    if (this.busy() || this.legalChoices.invalid) return;
    this.confirmingLegal.set(true);
    this.legalError.set('');
    this.requests.add(
      this.auth
        .acceptCurrentLegalDocuments()
        .pipe(
          finalize(() => this.confirmingLegal.set(false)),
          takeUntilDestroyed(this.destroyRef),
        )
        .subscribe({
          next: (status) => {
            this.legal.set(status);
            this.legalChoices.reset();
            const item = this.safeId(this.route.snapshot.queryParamMap.get('exchangeItem'));
            const context = this.safeId(this.route.snapshot.queryParamMap.get('returnContext'));
            if (
              this.release.exchangeEnabled &&
              item &&
              status.terms_accepted &&
              status.privacy_policy_acknowledged
            )
              void this.router.navigate(['/items', item], {
                queryParams: { returnContext: context || null },
                fragment: 'item-exchange-heading',
              });
          },
          error: (error) => this.legalError.set(this.auth.handleError(error)),
        }),
    );
  }
  private safeId(value: string | null): string {
    return value && /^[a-zA-Z0-9-]{1,100}$/u.test(value) ? value : '';
  }
}
