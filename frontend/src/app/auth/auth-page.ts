import { HttpErrorResponse } from '@angular/common/http';
import {
  afterNextRender,
  ChangeDetectorRef,
  Component,
  DestroyRef,
  ElementRef,
  HostListener,
  inject,
  Injector,
  NgZone,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catchError, finalize, map, of, switchMap, take, timeout } from 'rxjs';

import { AuthService, SignOutNavigation } from '../core/auth.service';
import { ProfileAccessService } from '../core/profile-onboarding.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { ReleaseFeatures, safeReleaseReturnUrl } from '../core/release-features';
import { PRIVACY_POLICY_VERSION, TERMS_VERSION } from '../core/legal-documents';
import { LocaleService } from '../core/locale.service';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { passwordLength } from '../account/password-length';
import { AccountPasswordField } from '../account/password-field';
import { EditorLeaveState, EditorUnsavedChangesDialog } from '../ui/editor-unsaved-changes';

type AuthMode = 'login' | 'register' | 'verify' | 'forgot' | 'reset';

@Component({
  imports: [AccountPasswordField, EditorUnsavedChangesDialog, ReactiveFormsModule, RouterLink],
  selector: 'app-auth-page',
  styleUrl: './auth-page.scss',
  templateUrl: './auth-page.html',
})
export class AuthPage implements OnInit {
  private readonly auth = inject(AuthService);
  private readonly changes = inject(ChangeDetectorRef);
  private readonly entryForm = viewChild<ElementRef<HTMLFormElement>>('entryForm');
  protected readonly communityEnabled = inject(ReleaseFeatures).socialEnabled;
  protected readonly offerProfile = signal(false);
  private readonly locale = inject(LocaleService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly injector = inject(Injector);
  private readonly destroyRef = inject(DestroyRef);
  protected readonly localeNavigation = inject(PendingLocaleNavigationService);
  readonly leaveState = new EditorLeaveState();
  private localeBaseline: string | null = null;
  private readonly verificationTarget = viewChild<ElementRef<HTMLElement>>('verificationTarget');
  protected readonly authLinkQuery = { returnUrl: this.requestedReturnUrl() };
  protected readonly mode = this.route.snapshot.data['mode'] as AuthMode;
  private readonly credentialEntry = this.mode === 'login' || this.mode === 'register';
  protected readonly signedOut =
    this.router.currentNavigation?.()?.extras.info instanceof SignOutNavigation;
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly success = signal('');
  protected readonly inviteOnly = signal<boolean | null>(null);
  protected readonly hasVerificationLink = !!this.route.snapshot.queryParamMap.get('token')?.trim();
  protected readonly confirmEmailLabel = $localize`:@@verifyAction:Confirm email`;
  protected readonly emailInvalidMessage = $localize`:@@accountEmailInvalid:Enter a valid email address.`;
  protected readonly verificationFinished = signal(false);
  protected readonly verificationLinkRejected = signal(false);
  protected readonly resendStatus = signal('');
  protected readonly resendError = signal('');
  protected readonly loginNeedsVerification = signal(false);
  protected readonly accountDisabled = signal(false);
  private readonly signInTarget = viewChild<ElementRef<HTMLElement>>('signInTarget');
  protected readonly termsVersion = TERMS_VERSION;
  protected readonly privacyPolicyVersion = PRIVACY_POLICY_VERSION;
  protected readonly sessionUnavailable = signal(
    this.route.snapshot.queryParamMap.get('session') === 'unavailable',
  );
  protected readonly form = new FormGroup({
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email, Validators.pattern(/@[^@]+\.[^.]+$/u)],
    }),
    password: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, passwordLength(this.mode === 'login')],
    }),
    token: new FormControl(this.route.snapshot.queryParamMap.get('token') ?? '', {
      nonNullable: true,
    }),
    acceptTerms: new FormControl(false, {
      nonNullable: true,
      validators: [Validators.requiredTrue],
    }),
    acknowledgePrivacy: new FormControl(false, {
      nonNullable: true,
      validators: [Validators.requiredTrue],
    }),
  });
  private readonly localeGuard = this.localeNavigation.register(() => {
    // Switching the language on an entry page is like switching the login/register tab.
    // Never persist credentials across bundles or interrupt a request already in flight.
    if (this.credentialEntry) return !this.busy();
    return this.leaveState.request(this.hasUnsavedChanges());
  });

  constructor() {
    // iOS Keychain and password managers may fill or clear both inputs without
    // events. Watch only the mounted credential form, outside change detection.
    if (this.credentialEntry) {
      const zone = inject(NgZone);
      afterNextRender(() => {
        this.refreshCredentials();
        const timer = zone.runOutsideAngular(() =>
          window.setInterval(() => this.refreshCredentials(), 250),
        );
        this.destroyRef.onDestroy(() => window.clearInterval(timer));
      });
    }
    this.destroyRef.onDestroy(() => {
      this.localeGuard.destroy();
      this.leaveState.destroy();
      this.localeBaseline = null;
    });
  }

  ngOnInit(): void {
    this.localeBaseline = this.formSnapshot();
    if (this.mode === 'register') {
      this.auth.registrationInviteOnly().subscribe({
        next: (inviteOnly) => this.inviteOnly.set(inviteOnly),
        error: () => this.inviteOnly.set(null),
      });
    }
  }

  hasUnsavedChanges(): boolean {
    if (this.credentialEntry && this.form.pristine) return this.busy();
    return (
      this.busy() || (this.localeBaseline !== null && this.formSnapshot() !== this.localeBaseline)
    );
  }

  private formSnapshot(): string {
    return JSON.stringify(this.form.getRawValue());
  }

  @HostListener('window:beforeunload', ['$event'])
  protected beforeUnload(event: BeforeUnloadEvent): void {
    if (this.localeGuard.consumeApprovedUnload() || !this.hasUnsavedChanges()) return;
    event.preventDefault();
    event.returnValue = '';
  }

  protected canSubmit(): boolean {
    const controls = this.form.controls;
    switch (this.mode) {
      case 'register':
        return (
          controls.email.valid &&
          controls.password.valid &&
          controls.acceptTerms.valid &&
          controls.acknowledgePrivacy.valid
        );
      case 'login':
        return controls.email.valid && controls.password.valid;
      case 'verify':
        return (
          !this.verificationFinished() &&
          !this.verificationLinkRejected() &&
          controls.token.value.trim().length > 0
        );
      case 'forgot':
        return controls.email.valid;
      case 'reset':
        return !this.success() && controls.token.value.trim().length > 0 && controls.password.valid;
    }
  }

  protected get passwordInvalid(): boolean {
    const password = this.form.controls.password;
    return password.touched && password.invalid;
  }

  protected get consentMissing(): boolean {
    const { acceptTerms, acknowledgePrivacy } = this.form.controls;
    return (
      (acceptTerms.touched && acceptTerms.invalid) ||
      (acknowledgePrivacy.touched && acknowledgePrivacy.invalid)
    );
  }

  @HostListener('window:pageshow')
  @HostListener('document:visibilitychange')
  protected refreshCredentials(): void {
    const form = this.entryForm()?.nativeElement;
    if (form && !document.hidden && !this.busy()) this.syncCredentials(form);
  }

  // Autofill and restored pages can change native inputs without sending
  // Angular an input event. Read only the fields of the current form.
  protected syncCredentials(form: HTMLFormElement): void {
    if (!this.credentialEntry) return;
    for (const key of ['email', 'password'] as const) {
      const field = form.elements.namedItem(key);
      const control = this.form.controls[key];
      if (field instanceof HTMLInputElement && field.value !== control.value) {
        // A silent autofill is not a user edit. Native input events still mark the form dirty.
        control.setValue(field.value, { emitModelToViewChange: false });
        this.changes.markForCheck();
      }
    }
  }

  protected submit(entryForm?: HTMLFormElement): void {
    if (this.busy()) return;
    if (entryForm) this.syncCredentials(entryForm);
    if (!this.canSubmit()) {
      if (entryForm && this.credentialEntry) {
        this.error.set('');
        this.form.markAllAsTouched();
        const fields = this.form.controls;
        const id = fields.email.invalid
          ? 'email'
          : fields.password.invalid
            ? 'password'
            : fields.acceptTerms.invalid
              ? 'accept-terms'
              : 'acknowledge-privacy';
        entryForm.querySelector<HTMLInputElement>('#' + id)?.focus();
      }
      return;
    }
    this.error.set('');
    this.success.set('');
    this.loginNeedsVerification.set(false);
    this.busy.set(true);
    const value = this.form.getRawValue();
    const submittedSnapshot = this.formSnapshot();
    let request;
    switch (this.mode) {
      case 'register':
        request = this.auth.register({
          email: value.email,
          password: value.password,
          preferred_locale: this.locale.current,
          terms_version: this.termsVersion,
          accept_terms: true,
          privacy_policy_version: this.privacyPolicyVersion,
          acknowledge_privacy_policy: true,
        });
        break;
      case 'verify':
        this.confirmAddress(value.token.trim());
        return;
      case 'forgot':
        request = this.auth.requestPasswordReset(value.email);
        break;
      case 'reset':
        request = this.auth.resetPassword(value.token, value.password);
        break;
      default:
        this.auth
          .login(value.email, value.password)
          .pipe(
            take(1),
            switchMap((user) =>
              user.preferred_locale === this.locale.current
                ? of(true)
                : this.locale.updatePreference(this.locale.current).pipe(
                    timeout(2500),
                    catchError(() => of(false)),
                    take(1),
                  ),
            ),
            switchMap(() => this.loginDestination()),
            takeUntilDestroyed(this.destroyRef),
            finalize(() => this.busy.set(false)),
          )
          .subscribe({
            next: (destination) => {
              this.localeBaseline = submittedSnapshot;
              void this.router.navigateByUrl(destination);
            },
            error: (error: unknown) => {
              const code = this.errorCode(error);
              if (code === 'AUTH_ACCOUNT_DISABLED') {
                this.form.reset();
                this.localeBaseline = this.formSnapshot();
                this.sessionUnavailable.set(false);
                this.showAccountRestriction(true);
                return;
              }
              this.loginNeedsVerification.set(code === 'AUTH_EMAIL_NOT_VERIFIED');
              this.error.set(this.auth.handleError(error));
            },
          });
        return;
    }
    request.pipe(finalize(() => this.busy.set(false))).subscribe({
      next: () => {
        this.localeBaseline = submittedSnapshot;
        this.success.set(this.successMessage());
      },
      error: (error: unknown) => this.error.set(this.auth.handleError(error)),
    });
  }

  protected showAccountRestriction(disabled: boolean): void {
    this.accountDisabled.set(disabled);
    afterNextRender(() => this.signInTarget()?.nativeElement.focus(), { injector: this.injector });
  }

  private confirmAddress(token: string): void {
    const submittedSnapshot = this.formSnapshot();
    this.auth
      .verifyEmail(token)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.busy.set(false)),
      )
      .subscribe({
        next: (result) => {
          this.localeBaseline = submittedSnapshot;
          this.success.set(
            result.already_verified
              ? $localize`:@@verificationAlreadyComplete:Your email is already confirmed. Sign in to continue.`
              : $localize`:@@verificationComplete:Email verified. You can now sign in.`,
          );
          this.offerProfile.set(this.communityEnabled && !result.already_verified);
          this.verificationFinished.set(true);
          this.focusVerificationTarget();
        },
        error: (error: unknown) => {
          const code = this.errorCode(error);
          if (
            code === 'AUTH_TOKEN_EXPIRED' ||
            code === 'AUTH_TOKEN_INVALID' ||
            (error instanceof HttpErrorResponse && error.status === 422)
          ) {
            this.error.set(
              code === 'AUTH_TOKEN_EXPIRED'
                ? this.auth.handleError(error)
                : $localize`:@@verificationLinkInvalid:This verification link or code is invalid. Request a new email.`,
            );
            this.verificationLinkRejected.set(this.hasVerificationLink);
            if (this.hasVerificationLink) this.focusVerificationTarget();
          } else {
            this.error.set(this.auth.handleError(error));
          }
        },
      });
  }

  private focusVerificationTarget(): void {
    afterNextRender(() => this.verificationTarget()?.nativeElement.focus(), {
      injector: this.injector,
    });
  }

  private errorCode(error: unknown): string | undefined {
    const code = error instanceof HttpErrorResponse ? error.error?.detail?.code : undefined;
    return typeof code === 'string' ? code : undefined;
  }

  protected resend(): void {
    if (this.busy() || this.form.controls.email.invalid) return;
    const submittedEmail = this.form.controls.email.value;
    this.resendStatus.set('');
    this.resendError.set('');
    this.busy.set(true);
    this.auth
      .resendVerification(submittedEmail)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.busy.set(false)),
      )
      .subscribe({
        next: () => {
          if (this.localeBaseline !== null) {
            const baseline = JSON.parse(this.localeBaseline) as Record<string, unknown>;
            this.localeBaseline = JSON.stringify({ ...baseline, email: submittedEmail });
          }
          this.resendStatus.set(
            $localize`:@@verificationGeneric:If the account is eligible, a new email is on its way.`,
          );
        },
        error: (error: unknown) => this.resendError.set(this.auth.handleError(error)),
      });
  }

  protected retrySessionCheck(): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    this.auth
      .retryInitialization()
      .pipe(finalize(() => this.busy.set(false)))
      .subscribe({
        next: (user) => {
          if (user) void this.router.navigateByUrl(this.returnUrl());
          else if (this.auth.initializationFailed())
            this.error.set(
              $localize`:@@authSessionCheckUnavailable:We could not check your session. Check your connection and try again.`,
            );
          else this.sessionUnavailable.set(false);
        },
      });
  }

  private loginDestination() {
    const destination = this.returnUrl();
    if (!this.communityEnabled || this.route.snapshot.queryParamMap.get('welcome') !== 'profile')
      return of(destination);
    const access = this.injector.get(ProfileAccessService);
    return this.injector
      .get(RuntimeCapabilityService)
      .loadCommunity()
      .pipe(
        switchMap((enabled) => (enabled ? access.ensureLoaded() : of(null))),
        map((active) =>
          active === false && access.missing()
            ? this.router.createUrlTree(['/profile'], {
                queryParams: { ...this.authLinkQuery, welcome: 'profile' },
              })
            : destination,
        ),
        timeout(4000),
        catchError(() => of(destination)),
      );
  }

  private requestedReturnUrl(): string | null {
    const value = this.route.snapshot.queryParamMap.get('returnUrl');
    if (!value) return null;
    const destination = safeReleaseReturnUrl(value);
    return destination === '/' ? null : destination;
  }

  private returnUrl(): string {
    return this.requestedReturnUrl() ?? '/';
  }

  private successMessage(): string {
    switch (this.mode) {
      case 'register':
        return $localize`:@@registrationAccepted:Check your inbox for the email we sent to confirm your address.`;
      case 'forgot':
        return $localize`:@@resetGeneric:If the account is eligible, reset instructions are on their way.`;
      case 'reset':
        return $localize`:@@resetComplete:Password updated. Sign in with your new password.`;
      default:
        return '';
    }
  }
}
