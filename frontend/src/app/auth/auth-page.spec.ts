import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { LocaleService } from '../core/locale.service';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { AuthPage } from './auth-page';

type AuthMode = 'login' | 'register' | 'verify' | 'forgot' | 'reset';

async function render(
  mode: AuthMode,
  token = '',
  sessionUnavailable = false,
  inviteOnly = false,
  returnUrl?: string,
): Promise<ComponentFixture<AuthPage>> {
  const auth = {
    handleError: () => 'error',
    login: vi.fn(() => of({ preferred_locale: 'en' })),
    register: () => of({ code: 'AUTH_REGISTRATION_ACCEPTED' }),
    registrationInviteOnly: () => of(inviteOnly),
    requestPasswordReset: () => of({ code: 'AUTH_RESET_ACCEPTED' }),
    resendVerification: () => of({ code: 'AUTH_VERIFICATION_ACCEPTED' }),
    resetPassword: () => of({ code: 'AUTH_PASSWORD_RESET' }),
    retryInitialization: () => of(null),
    initializationFailed: () => false,
    verifyEmail: vi.fn(() => of({ code: 'AUTH_EMAIL_VERIFIED' })),
  };
  await TestBed.configureTestingModule({
    imports: [AuthPage],
    providers: [
      provideRouter([]),
      { provide: AuthService, useValue: auth },
      {
        provide: LocaleService,
        useValue: { current: 'en', updatePreference: () => of(true) },
      },
      {
        provide: ActivatedRoute,
        useValue: {
          snapshot: {
            data: { mode },
            queryParamMap: convertToParamMap({
              ...(token ? { token } : {}),
              ...(returnUrl ? { returnUrl } : {}),
              ...(sessionUnavailable ? { session: 'unavailable' } : {}),
            }),
          },
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(AuthPage);
  fixture.detectChanges();
  return fixture;
}

function fill(fixture: ComponentFixture<AuthPage>, selector: string, value: string): void {
  const input = fixture.nativeElement.querySelector(selector) as HTMLInputElement;
  input.value = value;
  input.dispatchEvent(new Event('input'));
  fixture.detectChanges();
}

function submitButton(fixture: ComponentFixture<AuthPage>): HTMLButtonElement {
  return fixture.nativeElement.querySelector('form button[type="submit"]') as HTMLButtonElement;
}

function submit(fixture: ComponentFixture<AuthPage>): void {
  submitButton(fixture).form?.dispatchEvent(new Event('submit', { cancelable: true }));
  fixture.detectChanges();
}

describe('AuthPage mode-specific submission', () => {
  afterEach(() => TestBed.resetTestingModule());

  it.each(['login', 'register', 'forgot', 'reset', 'verify'] as const)(
    'protects current %s input on locale leave while Stay preserves all entered values',
    async (mode) => {
      const fixture = await render(mode, mode === 'reset' ? 'synthetic-prefilled-token' : '');
      const navigation = TestBed.inject(PendingLocaleNavigationService);
      expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
      expect(navigation.request()).toBe(true);
      navigation.cancel();
      if (mode === 'verify') {
        fill(fixture, '#resend-email', 'draft@example.test');
        fill(fixture, '#token', 'synthetic-manual-token');
      } else if (mode === 'reset') {
        fill(fixture, '#password', 'synthetic unsaved password');
        fill(fixture, '#token', 'synthetic-modified-token');
      } else {
        fill(fixture, '#email', 'draft@example.test');
        if (mode !== 'forgot') fill(fixture, '#password', 'synthetic unsaved password');
      }
      if (mode === 'register') {
        for (const id of ['accept-terms', 'acknowledge-privacy']) {
          const checkbox = fixture.nativeElement.querySelector('#' + id) as HTMLInputElement;
          checkbox.checked = true;
          checkbox.dispatchEvent(new Event('change'));
        }
      }
      const form = (fixture.componentInstance as unknown as { form: { getRawValue(): unknown } })
        .form;
      const draft = form.getRawValue();
      const updateLocale = vi.spyOn(TestBed.inject(LocaleService), 'updatePreference');
      const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
      const cookie = document.cookie;
      const decision = navigation.request();
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelector('[role="alertdialog"]')?.textContent).toContain('Unsaved changes');
      expect(root.querySelector('.auth-shell')?.hasAttribute('inert')).toBe(true);
      root.querySelector<HTMLButtonElement>('app-editor-unsaved-changes .primary')!.click();
      expect(await decision).toBe(false);
      fixture.detectChanges();
      expect(form.getRawValue()).toEqual(draft);
      expect(fixture.componentInstance.hasUnsavedChanges()).toBe(true);
      expect(root.querySelector('.auth-shell')?.hasAttribute('inert')).toBe(false);
      expect(updateLocale).not.toHaveBeenCalled();
      expect(navigate).not.toHaveBeenCalled();
      expect(document.cookie).toBe(cookie);
      const reload = new Event('beforeunload', { cancelable: true });
      window.dispatchEvent(reload);
      expect(reload.defaultPrevented).toBe(true);
    },
  );

  it('treats a URL-prefilled verification token as clean and suppresses only one approved document unload', async () => {
    const fixture = await render('verify', 'synthetic-prefilled-token');
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
    const clean = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(clean);
    expect(clean.defaultPrevented).toBe(false);
    const form = (
      fixture.componentInstance as unknown as {
        form: { controls: { token: { setValue(value: string): void } } };
      }
    ).form;
    form.controls.token.setValue('synthetic-new-token');
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const decision = navigation.request();
    fixture.detectChanges();
    fixture.nativeElement.querySelector('app-editor-unsaved-changes .danger-outline').click();
    expect(await decision).toBe(true);
    expect(navigation.armUnload()).toBe(true);
    const approved = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(approved);
    expect(approved.defaultPrevented).toBe(false);
    navigation.cancel();
    const laterReload = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(laterReload);
    expect(laterReload.defaultPrevented).toBe(true);
  });

  it('keeps an active verification request pending while Stay closes the locale warning', async () => {
    const fixture = await render('verify', 'synthetic-prefilled-token');
    const pending = new Subject<{ code: string }>();
    vi.mocked(TestBed.inject(AuthService).verifyEmail).mockReturnValueOnce(pending);
    submit(fixture);
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const decision = navigation.request();
    fixture.detectChanges();
    const leave = fixture.nativeElement.querySelector(
      'app-editor-unsaved-changes .danger-outline',
    ) as HTMLButtonElement;
    expect(leave.disabled).toBe(true);
    expect(fixture.nativeElement.querySelector('[role="alertdialog"]')?.textContent).toContain(
      'Wait for the current action',
    );
    fixture.nativeElement.querySelector('app-editor-unsaved-changes .primary').click();
    expect(await decision).toBe(false);
    expect(pending.observed).toBe(true);
    pending.next({ code: 'AUTH_EMAIL_VERIFIED' });
    pending.complete();
    fixture.detectChanges();
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
    fixture.destroy();
    expect(navigation.request()).toBe(true);
    navigation.cancel();
  });

  it.each(['login', 'register'] as const)(
    'presents the %s form with the standalone car artwork and no demo or marketing block',
    async (mode) => {
      const fixture = await render(mode);
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelector('.auth-hero img')?.getAttribute('src')).toBe(
        'brand/oma-verstas-auth-car-grey-red-v1.png',
      );
      expect(root.querySelector('.auth-hero')?.getAttribute('aria-hidden')).toBe('true');
      expect(root.querySelector('.auth-public')).toBeNull();
      expect(root.querySelector('a[href="/demo"]')).toBeNull();
      expect(root.querySelector('.auth-switch a[aria-current="page"]')?.getAttribute('href')).toBe(
        `/${mode}`,
      );
      expect(root.querySelector('#email')?.getAttribute('autocomplete')).toBe('email');
      expect(root.querySelector('#password')?.getAttribute('autocomplete')).toBe(
        mode === 'login' ? 'current-password' : 'new-password',
      );
    },
  );

  it('preserves an internal return destination between auth pages without copying token or session parameters', async () => {
    const destination = '/catalogue/search?q=GAZ&page=2';
    const fixture = await render('login', 'private-verification-token', true, false, destination);
    const root = fixture.nativeElement as HTMLElement;
    for (const selector of [
      '.auth-switch a[routerLink="/register"]',
      '.auth-links a[routerLink="/forgot-password"]',
    ]) {
      const href = root.querySelector(selector)?.getAttribute('href');
      expect(href).toContain(encodeURIComponent(destination));
      expect(href).not.toContain('private-verification-token');
      expect(href).not.toContain('session=');
    }
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fill(fixture, '#email', 'collector@example.com');
    fill(fixture, '#password', 'correct horse battery staple');
    submit(fixture);
    expect(navigate).toHaveBeenCalledExactlyOnceWith(destination);
  });

  it('omits an external return destination from auth links and uses the public Home fallback', async () => {
    const fixture = await render('login', '', false, false, '//external.invalid');
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.auth-switch a[routerLink="/register"]')?.getAttribute('href')).toBe(
      '/register',
    );
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fill(fixture, '#email', 'collector@example.com');
    fill(fixture, '#password', 'correct horse battery staple');
    submit(fixture);
    expect(navigate).toHaveBeenCalledExactlyOnceWith('/');
  });

  it.each([
    '/collections?addToCollection=garage',
    '/items/item-a',
    '/home',
    '/demo',
    '/catalogue/media',
    '/messages/conversation-a',
    '/ru/analytics',
  ])('does not return a signed-in visitor to deferred %s', async (destination) => {
    const fixture = await render('login', '', false, false, destination);
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.auth-switch a[routerLink="/register"]')?.getAttribute('href')).toBe(
      '/register',
    );
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fill(fixture, '#email', 'collector@example.com');
    fill(fixture, '#password', 'correct horse battery staple');
    submit(fixture);
    expect(navigate).toHaveBeenCalledExactlyOnceWith('/');
  });

  it('requires credentials and two separate unchecked legal acknowledgements', async () => {
    const fixture = await render('register');
    const register = vi.spyOn(TestBed.inject(AuthService), 'register');
    expect(fixture.nativeElement.querySelector('.auth-shell')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.auth-hero img')?.getAttribute('src')).toBe(
      'brand/oma-verstas-auth-car-grey-red-v1.png',
    );
    expect(fixture.nativeElement.querySelector('.auth-card')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.registration-note')?.textContent).toContain(
      'Open testing',
    );
    expect(fixture.nativeElement.querySelector('.registration-note')?.textContent).toContain(
      'After you register, we will send an email to verify your address.',
    );
    expect(fixture.nativeElement.querySelector('[role="status"]')).toBeNull();
    expect(fixture.nativeElement.querySelector('#locale')).toBeNull();
    expect(fixture.nativeElement.querySelector('#currency')).toBeNull();
    expect(submitButton(fixture).disabled).toBe(true);

    fill(fixture, '#email', 'collector@example.com');
    fill(fixture, '#password', 'correct horse battery staple');
    expect(submitButton(fixture).disabled).toBe(true);

    const terms = fixture.nativeElement.querySelector('#accept-terms') as HTMLInputElement;
    const privacy = fixture.nativeElement.querySelector('#acknowledge-privacy') as HTMLInputElement;
    expect(terms.checked).toBe(false);
    expect(privacy.checked).toBe(false);
    expect(terms.required).toBe(true);
    expect(privacy.required).toBe(true);
    terms.click();
    fixture.detectChanges();
    expect(submitButton(fixture).disabled).toBe(true);
    submit(fixture);
    expect(register).not.toHaveBeenCalled();
    privacy.click();
    fixture.detectChanges();
    expect(submitButton(fixture).disabled).toBe(false);
    expect(fixture.nativeElement.querySelector('a[href="/terms"]')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('a[href="/privacy-policy"]')).not.toBeNull();

    submit(fixture);
    expect(register).toHaveBeenCalledExactlyOnceWith({
      email: 'collector@example.com',
      password: 'correct horse battery staple',
      preferred_locale: 'en',
      terms_version: '2026-11-17',
      accept_terms: true,
      privacy_policy_version: '2026-11-17',
      acknowledge_privacy_policy: true,
    });
    expect(fixture.nativeElement.querySelector('[role="status"]')?.textContent).toContain(
      'Check your inbox for the email we sent to confirm your address.',
    );
  });

  it('shows invitation wording only when the server requires an invitation', async () => {
    const fixture = await render('register', '', false, true);
    const note = fixture.nativeElement.querySelector('.registration-note');
    expect(note?.textContent).toContain('Registration by invitation');
    expect(note?.textContent).toContain('Use the email address from your invitation');
    expect(note?.textContent).not.toContain('Open testing');
  });

  it('requires complete valid credentials for login', async () => {
    const fixture = await render('login');
    fill(fixture, '#email', 'not-an-email');
    fill(fixture, '#password', 'correct horse battery staple');
    expect(submitButton(fixture).disabled).toBe(true);

    fill(fixture, '#email', 'collector@example.com');
    expect(submitButton(fixture).disabled).toBe(false);
  });

  it.each(['login', 'register', 'reset'] as const)(
    'shows and hides the %s password without submitting or changing the draft',
    async (mode) => {
      const fixture = await render(mode, mode === 'reset' ? 'reset-token' : '');
      const auth = TestBed.inject(AuthService);
      const login = vi.spyOn(auth, 'login');
      const register = vi.spyOn(auth, 'register');
      const reset = vi.spyOn(auth, 'resetPassword');
      fill(fixture, '#password', 'correct horse battery staple');
      const input = fixture.nativeElement.querySelector('#password') as HTMLInputElement;
      const toggle = fixture.nativeElement.querySelector(
        'app-account-password-field button',
      ) as HTMLButtonElement;
      expect(input.type).toBe('password');
      expect(toggle.type).toBe('button');
      expect(toggle.getAttribute('aria-label')).toBe('Show password');
      toggle.click();
      fixture.detectChanges();
      expect(input.type).toBe('text');
      expect(input.value).toBe('correct horse battery staple');
      expect(toggle.getAttribute('aria-pressed')).toBe('true');
      expect(toggle.getAttribute('aria-label')).toBe('Hide password');
      expect(input.autocomplete).toBe(mode === 'login' ? 'current-password' : 'new-password');
      toggle.click();
      fixture.detectChanges();
      expect(input.type).toBe('password');
      expect(login).not.toHaveBeenCalled();
      expect(register).not.toHaveBeenCalled();
      expect(reset).not.toHaveBeenCalled();
    },
  );

  it.each(['', 'too short', 'x'.repeat(129)])(
    'does not send registration for an invalid password even with both legal boxes checked',
    async (password) => {
      const fixture = await render('register');
      const register = vi.spyOn(TestBed.inject(AuthService), 'register');
      fill(fixture, '#email', 'collector@example.com');
      fill(fixture, '#password', password);
      fixture.nativeElement.querySelector('#accept-terms').click();
      fixture.nativeElement.querySelector('#acknowledge-privacy').click();
      fixture.detectChanges();
      expect(submitButton(fixture).disabled).toBe(true);
      submit(fixture);
      expect(register).not.toHaveBeenCalled();
    },
  );

  it('prevents duplicate registration while pending and keeps a failed draft with truthful feedback', async () => {
    const fixture = await render('register');
    const pending = new Subject<never>();
    const register = vi.spyOn(TestBed.inject(AuthService), 'register').mockReturnValue(pending);
    fill(fixture, '#email', 'collector@example.com');
    fill(fixture, '#password', 'correct horse battery staple');
    fixture.nativeElement.querySelector('#accept-terms').click();
    fixture.nativeElement.querySelector('#acknowledge-privacy').click();
    fixture.detectChanges();
    submit(fixture);
    submit(fixture);
    expect(register).toHaveBeenCalledOnce();
    expect(submitButton(fixture).disabled).toBe(true);
    pending.error(new Error('offline'));
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="alert"]')?.textContent).toContain('error');
    expect(fixture.nativeElement.querySelector('[role="status"]')).toBeNull();
    expect(fixture.nativeElement.querySelector('#email').value).toBe('collector@example.com');
    expect(fixture.nativeElement.querySelector('#password').value).toBe(
      'correct horse battery staple',
    );
    expect(fixture.nativeElement.querySelector('#accept-terms').checked).toBe(true);
    expect(fixture.nativeElement.querySelector('#acknowledge-privacy').checked).toBe(true);
    expect(submitButton(fixture).disabled).toBe(false);
  });

  it('keeps a collapsed manual code fallback when no verification link was provided', async () => {
    const fixture = await render('verify');
    const manual = fixture.nativeElement.querySelector(
      '.verification-manual',
    ) as HTMLDetailsElement;
    const confirm = manual.querySelector('button[type="submit"]') as HTMLButtonElement;
    expect(manual.open).toBe(false);
    expect(confirm.disabled).toBe(true);

    manual.open = true;
    fill(fixture, '#token', '   ');
    expect(confirm.disabled).toBe(true);

    fill(fixture, '#token', 'verification-token');
    expect(confirm.disabled).toBe(false);
    expect(fixture.nativeElement.querySelector('#resend-email')).not.toBeNull();
  });

  it('uses the encoded link only on explicit submit and replaces the form with Sign in', async () => {
    const token = 'raw-token_+/=';
    const fixture = await render('verify', token);
    const auth = TestBed.inject(AuthService);
    expect(auth.verifyEmail).not.toHaveBeenCalled();
    expect(fixture.nativeElement.querySelector('#token')).toBeNull();
    expect(fixture.nativeElement.querySelector('#resend-email')).toBeNull();

    submit(fixture);
    expect(auth.verifyEmail).toHaveBeenCalledExactlyOnceWith(token);
    expect(fixture.nativeElement.querySelector('form')).toBeNull();
    expect(fixture.nativeElement.querySelector('[role="status"]')?.textContent).toContain(
      'Email verified. You can now sign in.',
    );
    expect(
      fixture.nativeElement.querySelector('.verification-result a')?.getAttribute('href'),
    ).toBe('/login');
  });

  it('explains a consumed link without offering to resend', async () => {
    const fixture = await render('verify', 'used-verification-code');
    vi.mocked(TestBed.inject(AuthService).verifyEmail).mockReturnValueOnce(
      of({ code: 'AUTH_EMAIL_VERIFIED', already_verified: true }),
    );

    submit(fixture);
    expect(fixture.nativeElement.querySelector('[role="status"]')?.textContent).toContain(
      'Your email is already confirmed.',
    );
    expect(fixture.nativeElement.querySelector('#resend-email')).toBeNull();
  });

  it('offers recovery after an invalid link while keeping network failures retryable', async () => {
    const fixture = await render('verify', 'broken-verification-code');
    const verify = vi.mocked(TestBed.inject(AuthService).verifyEmail);
    verify
      .mockReturnValueOnce(throwError(() => new HttpErrorResponse({ status: 503 })))
      .mockReturnValueOnce(
        throwError(
          () =>
            new HttpErrorResponse({
              status: 400,
              error: { detail: { code: 'AUTH_TOKEN_INVALID' } },
            }),
        ),
      );

    submit(fixture);
    expect(fixture.nativeElement.querySelector('#resend-email')).toBeNull();

    submit(fixture);
    expect(fixture.nativeElement.querySelector('[role="alert"]')?.textContent).toContain(
      'This verification link or code is invalid.',
    );
    expect(fixture.nativeElement.querySelector('#resend-email')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('#token')).toBeNull();
  });

  it('requires only a valid email for forgot password', async () => {
    const fixture = await render('forgot');
    expect(submitButton(fixture).disabled).toBe(true);

    fill(fixture, '#email', 'invalid');
    expect(submitButton(fixture).disabled).toBe(true);

    fill(fixture, '#email', 'collector@example.com');
    expect(submitButton(fixture).disabled).toBe(false);
  });

  it('requires only a non-blank token and valid password for reset', async () => {
    const fixture = await render('reset', 'reset-token');
    expect(submitButton(fixture).disabled).toBe(true);

    fill(fixture, '#password', 'too short');
    expect(submitButton(fixture).disabled).toBe(true);

    fill(fixture, '#password', 'correct horse battery staple');
    expect(submitButton(fixture).disabled).toBe(false);
  });

  it('presents an unavailable session check as a bounded alert with one retry action', async () => {
    const fixture = await render('login', '', true);
    const warning = fixture.nativeElement.querySelector('.auth-session-warning');

    expect(warning?.getAttribute('role')).toBe('alert');
    expect(warning?.textContent).toContain('could not check your session');
    expect(warning?.querySelectorAll('button')).toHaveLength(1);
  });
});
