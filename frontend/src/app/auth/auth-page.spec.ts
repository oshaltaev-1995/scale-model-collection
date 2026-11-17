import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { LocaleService } from '../core/locale.service';
import { AuthPage } from './auth-page';

type AuthMode = 'login' | 'register' | 'verify' | 'forgot' | 'reset';

async function render(
  mode: AuthMode,
  token = '',
  sessionUnavailable = false,
  inviteOnly = false,
): Promise<ComponentFixture<AuthPage>> {
  const auth = {
    handleError: () => 'error',
    login: () => of({}),
    register: () => of({ code: 'AUTH_REGISTRATION_ACCEPTED' }),
    registrationInviteOnly: () => of(inviteOnly),
    requestPasswordReset: () => of({ code: 'AUTH_RESET_ACCEPTED' }),
    resendVerification: () => of({ code: 'AUTH_VERIFICATION_ACCEPTED' }),
    resetPassword: () => of({ code: 'AUTH_PASSWORD_RESET' }),
    retryInitialization: () => of(null),
    initializationFailed: () => false,
    verifyEmail: () => of({ code: 'AUTH_EMAIL_VERIFIED' }),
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

describe('AuthPage mode-specific submission', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('requires credentials and two separate unchecked legal acknowledgements', async () => {
    const fixture = await render('register');
    expect(fixture.nativeElement.querySelector('.auth-shell')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.auth-hero img')?.getAttribute('src')).toBe(
      'brand/oma-verstas-illustration-primary-transparent.svg',
    );
    expect(fixture.nativeElement.querySelector('.auth-card')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.registration-note')?.textContent).toContain(
      'Open testing',
    );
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

  it('requires only a non-blank token for verification', async () => {
    const fixture = await render('verify');
    expect(submitButton(fixture).disabled).toBe(true);

    fill(fixture, '#token', '   ');
    expect(submitButton(fixture).disabled).toBe(true);

    fill(fixture, '#token', 'verification-token');
    expect(submitButton(fixture).disabled).toBe(false);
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

  it('prefills an encoded query token without adding JSON quotes', async () => {
    const token = 'raw-token_+/=';
    const fixture = await render('verify', token);
    const input = fixture.nativeElement.querySelector('#token') as HTMLInputElement;

    expect(input.value).toBe(token);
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
