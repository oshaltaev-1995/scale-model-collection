import { Component, inject, OnInit, signal } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { PRIVACY_POLICY_VERSION, TERMS_VERSION } from '../core/legal-documents';
import { LocaleService } from '../core/locale.service';
import { ThemeService } from '../core/theme.service';

type AuthMode = 'login' | 'register' | 'verify' | 'forgot' | 'reset';

@Component({
  imports: [ReactiveFormsModule, RouterLink],
  selector: 'app-auth-page',
  styleUrl: './auth-page.scss',
  templateUrl: './auth-page.html',
})
export class AuthPage implements OnInit {
  private readonly auth = inject(AuthService);
  private readonly locale = inject(LocaleService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly theme = inject(ThemeService);
  protected readonly mode = this.route.snapshot.data['mode'] as AuthMode;
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly success = signal('');
  protected readonly inviteOnly = signal<boolean | null>(null);
  protected readonly termsVersion = TERMS_VERSION;
  protected readonly privacyPolicyVersion = PRIVACY_POLICY_VERSION;
  protected readonly sessionUnavailable = signal(
    this.route.snapshot.queryParamMap.get('session') === 'unavailable',
  );
  protected readonly form = new FormGroup({
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
    password: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.minLength(15), Validators.maxLength(128)],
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

  ngOnInit(): void {
    if (this.mode === 'register') {
      this.auth.registrationInviteOnly().subscribe({
        next: (inviteOnly) => this.inviteOnly.set(inviteOnly),
        error: () => this.inviteOnly.set(null),
      });
    }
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
        return controls.token.value.trim().length > 0;
      case 'forgot':
        return controls.email.valid;
      case 'reset':
        return controls.token.value.trim().length > 0 && controls.password.valid;
    }
  }

  protected submit(): void {
    if (this.busy() || !this.canSubmit()) return;
    this.error.set('');
    this.success.set('');
    this.busy.set(true);
    const value = this.form.getRawValue();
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
        request = this.auth.verifyEmail(value.token);
        break;
      case 'forgot':
        request = this.auth.requestPasswordReset(value.email);
        break;
      case 'reset':
        request = this.auth.resetPassword(value.token, value.password);
        break;
      default:
        this.auth
          .login(value.email, value.password)
          .pipe(finalize(() => this.busy.set(false)))
          .subscribe({
            next: (user) => {
              const navigate = () => void this.router.navigateByUrl(this.returnUrl());
              if (user.preferred_locale === this.locale.current) navigate();
              else this.locale.updatePreference(this.locale.current).subscribe({ next: navigate });
            },
            error: (error: unknown) => this.error.set(this.auth.handleError(error)),
          });
        return;
    }
    request.pipe(finalize(() => this.busy.set(false))).subscribe({
      next: () => this.success.set(this.successMessage()),
      error: (error: unknown) => this.error.set(this.auth.handleError(error)),
    });
  }

  protected resend(): void {
    this.busy.set(true);
    this.auth
      .resendVerification(this.form.controls.email.value)
      .pipe(finalize(() => this.busy.set(false)))
      .subscribe({
        next: () =>
          this.success.set(
            $localize`:@@verificationGeneric:If the account is eligible, a new email is on its way.`,
          ),
        error: (error: unknown) => this.error.set(this.auth.handleError(error)),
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

  private returnUrl(): string {
    const value = this.route.snapshot.queryParamMap.get('returnUrl');
    return value?.startsWith('/') && !value.startsWith('//') ? value : '/home';
  }

  private successMessage(): string {
    switch (this.mode) {
      case 'register':
        return $localize`:@@registrationAccepted:Check your email to finish registration.`;
      case 'verify':
        return $localize`:@@verificationComplete:Email verified. You can now sign in.`;
      case 'forgot':
        return $localize`:@@resetGeneric:If the account is eligible, reset instructions are on their way.`;
      case 'reset':
        return $localize`:@@resetComplete:Password updated. Sign in with your new password.`;
      default:
        return '';
    }
  }
}
