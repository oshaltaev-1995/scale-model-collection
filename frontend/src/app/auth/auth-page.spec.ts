import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { of, throwError } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { LocaleService } from '../core/locale.service';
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

  it.each(['login', 'register'] as const)(
    'presents the %s form with existing monochrome artwork and no demo or marketing block',
    async (mode) => {
      const fixture = await render(mode);
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelector('.auth-hero img')?.getAttribute('src')).toBe(
        'brand/oma-verstas-primary-monochrome-light.svg',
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
    const destination = '/collections?addToCollection=garage';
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

  it('omits an external return destination from auth links and uses the existing home fallback', async () => {
    const fixture = await render('login', '', false, false, '//external.invalid');
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.auth-switch a[routerLink="/register"]')?.getAttribute('href')).toBe(
      '/register',
    );
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fill(fixture, '#email', 'collector@example.com');
    fill(fixture, '#password', 'correct horse battery staple');
    submit(fixture);
    expect(navigate).toHaveBeenCalledExactlyOnceWith('/home');
  });

  it('requires credentials and two separate unchecked legal acknowledgements', async () => {
    const fixture = await render('register');
    expect(fixture.nativeElement.querySelector('.auth-shell')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.auth-hero img')?.getAttribute('src')).toBe(
      'brand/oma-verstas-primary-monochrome-light.svg',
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
    terms.click();
    fixture.detectChanges();
    expect(submitButton(fixture).disabled).toBe(true);
    privacy.click();
    fixture.detectChanges();
    expect(submitButton(fixture).disabled).toBe(false);
    expect(fixture.nativeElement.querySelector('a[href="/terms"]')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('a[href="/privacy-policy"]')).not.toBeNull();

    submit(fixture);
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
