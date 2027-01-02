import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';

import { ProfileAccessService } from '../core/profile-onboarding.service';
import { ReleaseFeatures } from '../core/release-features';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { AuthService, AuthUser } from '../core/auth.service';
import { LocaleService } from '../core/locale.service';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { AuthPage } from './auth-page';

type AuthMode = 'login' | 'register' | 'verify' | 'forgot' | 'reset';

const signedInUser: AuthUser = {
  id: 'synthetic-user',
  email: 'collector@example.test',
  preferred_locale: 'ru',
  preferred_currency: 'EUR',
  status: 'active',
  default_collection_id: 'synthetic-default-collection',
  default_collection_name: 'Synthetic default collection',
  is_catalogue_reviewer: false,
};

async function render(
  mode: AuthMode,
  token = '',
  sessionUnavailable = false,
  inviteOnly = false,
  returnUrl?: string,
  welcome = false,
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
      { provide: ReleaseFeatures, useValue: { socialEnabled: welcome } },
      { provide: RuntimeCapabilityService, useValue: { loadCommunity: () => of(true) } },
      {
        provide: ProfileAccessService,
        useValue: { ensureLoaded: () => of(false), missing: () => true },
      },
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
              ...(welcome && mode === 'login' ? { welcome: 'profile' } : {}),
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
  afterEach(() => {
    TestBed.resetTestingModule();
    vi.useRealTimers();
  });

  it.each(['login', 'register'] as const)(
    'switches language on %s without a leave prompt, including after silent autofill or typing',
    async (mode) => {
      const fixture = await render(mode);
      const root = fixture.nativeElement as HTMLElement;
      const navigation = TestBed.inject(PendingLocaleNavigationService);
      const changeLanguage = () => {
        expect(navigation.request()).toBe(true);
        fixture.detectChanges();
        expect(root.querySelector('[role="alertdialog"]')).toBeNull();
        expect(navigation.armUnload()).toBe(true);
        const unload = new Event('beforeunload', { cancelable: true });
        window.dispatchEvent(unload);
        expect(unload.defaultPrevented).toBe(false);
        navigation.cancel();
        fixture.detectChanges();
      };
      changeLanguage();
      root.querySelector<HTMLInputElement>('#email')!.value = 'collector@example.test';
      root.querySelector<HTMLInputElement>('#password')!.value = 'autofilled test value';
      window.dispatchEvent(new Event('pageshow'));
      fixture.detectChanges();
      expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
      changeLanguage();
      fill(fixture, '#password', 'synthetic input for locale test');
      if (mode === 'register') {
        root.querySelector<HTMLInputElement>('#accept-terms')!.click();
        root.querySelector<HTMLInputElement>('#acknowledge-privacy')!.click();
      }
      changeLanguage();
      // The one-time approval must not mask ordinary reloads of an edited form.
      const reload = new Event('beforeunload', { cancelable: true });
      window.dispatchEvent(reload);
      expect(reload.defaultPrevented).toBe(true);
      expect(TestBed.inject(AuthService).login).not.toHaveBeenCalled();
    },
  );

  it.each(['login', 'register'] as const)(
    'does not interrupt a pending %s with a language switch',
    async (mode) => {
      const fixture = await render(mode);
      const auth = TestBed.inject(AuthService);
      if (mode === 'login') vi.mocked(auth.login).mockReturnValueOnce(new Subject<AuthUser>());
      else {
        vi.spyOn(auth, 'register').mockReturnValueOnce(new Subject<{ code: string }>());
        fixture.nativeElement.querySelector('#accept-terms').click();
        fixture.nativeElement.querySelector('#acknowledge-privacy').click();
      }
      fill(fixture, '#email', 'collector@example.test');
      fill(fixture, '#password', 'synthetic input for pending test');
      submit(fixture);
      expect(auth[mode]).toHaveBeenCalledOnce();
      expect(TestBed.inject(PendingLocaleNavigationService).request()).toBe(false);
      expect(fixture.nativeElement.querySelector('[role="alertdialog"]')).toBeNull();
    },
  );

  it.each(['forgot', 'reset', 'verify'] as const)(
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
      expect(root.querySelector('#email')?.getAttribute('autocomplete')).toBe(
        mode === 'login' ? 'username' : 'email',
      );
      expect(root.querySelector('#password')?.getAttribute('autocomplete')).toBe(
        mode === 'login' ? 'current-password' : 'new-password',
      );
    },
  );

  it.each([
    '/account#account-settings-title',
    '/catalogue/search?q=GAZ&page=2',
    '/collections?view=list',
    '/collections/new',
  ])(
    'preserves %s between auth pages without copying token or session parameters',
    async (destination) => {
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
    },
  );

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
    '/collections/local',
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

  it('enables sign-in on the first password character only for a complete email', async () => {
    const fixture = await render('login');
    expect(submitButton(fixture).disabled).toBe(true);
    fill(fixture, '#email', 'collector@example.test');
    expect(submitButton(fixture).disabled).toBe(true);
    fill(fixture, '#password', 'x');
    expect(submitButton(fixture).disabled).toBe(false);
    fill(fixture, '#email', 'collector@example');
    expect(submitButton(fixture).disabled).toBe(true);
    fill(fixture, '#email', 'collector@example.test');
    fill(fixture, '#password', '');
    expect(submitButton(fixture).disabled).toBe(true);
  });

  it.each(['login', 'register'] as const)(
    'enables %s on silent autofill before a click and disables on clear',
    async (mode) => {
      vi.useFakeTimers();
      const fixture = await render(mode);
      const root = fixture.nativeElement as HTMLElement;
      if (mode === 'register') {
        root.querySelector<HTMLInputElement>('#accept-terms')!.click();
        root.querySelector<HTMLInputElement>('#acknowledge-privacy')!.click();
      }
      const password = root.querySelector<HTMLInputElement>('#password')!;
      root.querySelector<HTMLInputElement>('#email')!.value = 'collector@example.test';
      password.value = mode === 'register' ? 'a'.repeat(14) + 'e\u0301' : 'x';
      await vi.advanceTimersByTimeAsync(300);
      fixture.detectChanges();
      expect(submitButton(fixture).disabled).toBe(false);
      password.value = '';
      window.dispatchEvent(new Event('pageshow'));
      fixture.detectChanges();
      expect(submitButton(fixture).disabled).toBe(true);
      fixture.destroy();
    },
  );

  it('offers optional setup after fresh verification only in the community build', async () => {
    const fixture = await render('verify', 'synthetic-link', false, false, undefined, true);
    submit(fixture);
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.verification-result a')?.getAttribute('href')).toBe(
      '/login?welcome=profile',
    );
    expect(root.textContent).toContain('can also create a public profile');
    expect(root.textContent).not.toContain('synthetic-link');
  });

  it('routes a newly verified collector to optional profile setup and keeps the private return route', async () => {
    const fixture = await render('login', '', false, false, '/wishlist', true);
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    fill(fixture, '#email', 'collector@example.test');
    fill(fixture, '#password', 'x');
    submit(fixture);
    expect(navigate).toHaveBeenCalledOnce();
    expect(navigate.mock.calls[0][0].toString()).toBe(
      '/profile?returnUrl=%2Fwishlist&welcome=profile',
    );
  });

  it('requires credentials and two separate unchecked legal acknowledgements', async () => {
    const fixture = await render('register');
    const register = vi.spyOn(TestBed.inject(AuthService), 'register');
    expect(fixture.nativeElement.querySelector('.auth-shell')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.auth-hero img')?.getAttribute('src')).toBe(
      'brand/oma-verstas-auth-car-grey-red-v1.png',
    );
    expect(fixture.nativeElement.querySelector('.auth-card')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.registration-note')?.textContent).not.toMatch(
      /Open testing|invitation|alpha/i,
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
    expect(privacy.getAttribute('aria-invalid')).toBe('true');
    expect(document.activeElement).toBe(privacy);
    expect(fixture.nativeElement.querySelector('#auth-consent-error')).not.toBeNull();
    privacy.click();
    fixture.detectChanges();
    expect(submitButton(fixture).disabled).toBe(false);
    expect(fixture.nativeElement.querySelector('#auth-consent-error')).toBeNull();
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

  it('shows a private review path after a disabled login and returns to a clean form', async () => {
    const fixture = await render('login');
    const root = fixture.nativeElement as HTMLElement;
    vi.mocked(TestBed.inject(AuthService).login).mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 403,
            error: { detail: { code: 'AUTH_ACCOUNT_DISABLED', reason: 'internal reason' } },
          }),
      ),
    );
    fill(fixture, '#email', 'collector@example.test');
    fill(fixture, '#password', 'synthetic sign-in password');
    submit(fixture);
    await fixture.whenStable();
    expect(root.querySelector('h1')?.textContent).toContain('Access restricted');
    expect(root.textContent).not.toContain('internal reason');
    expect(root.textContent).not.toContain('collector@example.test');
    expect(root.querySelector('form')).toBeNull();
    expect(root.querySelector('.auth-switch')).toBeNull();
    expect(root.querySelector('.access-restricted a')?.getAttribute('href')).toBe('/contacts');
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
    root.querySelector<HTMLButtonElement>('.back-to-login')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector<HTMLInputElement>('#password')?.value).toBe('');
    expect(root.querySelector<HTMLInputElement>('#email')?.value).toBe('');
    expect(root.querySelector('.access-restricted')).toBeNull();
    expect(submitButton(fixture).disabled).toBe(true);
  });

  it('keeps ordinary sign-in failures on the login form', async () => {
    const fixture = await render('login');
    vi.mocked(TestBed.inject(AuthService).login).mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 403,
            error: { detail: { code: 'AUTH_INVALID_CREDENTIALS' } },
          }),
      ),
    );
    fill(fixture, '#email', 'collector@example.test');
    fill(fixture, '#password', 'synthetic sign-in password');
    submit(fixture);
    expect(fixture.nativeElement.querySelector('form')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.access-restricted')).toBeNull();
  });

  it('focuses and explains invalid login fields without making a request', async () => {
    const fixture = await render('login');
    const login = TestBed.inject(AuthService).login;
    const root = fixture.nativeElement as HTMLElement;
    fill(fixture, '#email', 'not-an-email');
    submit(fixture);
    expect(document.activeElement).toBe(root.querySelector('#email'));
    expect(root.querySelector('#auth-email-error')).not.toBeNull();
    fill(fixture, '#email', 'collector@example.com');
    submit(fixture);
    expect(document.activeElement).toBe(root.querySelector('#password'));
    expect(root.querySelector('#auth-password-hint')?.textContent).toContain(
      'Enter your password.',
    );
    expect(root.querySelector('#password')?.getAttribute('aria-describedby')).toBe(
      'auth-password-hint',
    );
    fill(fixture, '#password', 'X'.repeat(129));
    submit(fixture);
    expect(root.querySelector('#auth-password-hint')?.textContent).toContain('128');
    expect(login).not.toHaveBeenCalled();
    fill(fixture, '#password', '12345678');
    expect(root.querySelector('#auth-password-hint')).toBeNull();
    expect(root.querySelector('#password')?.getAttribute('aria-invalid')).toBeNull();
    expect(submitButton(fixture).disabled).toBe(false);
  });

  it.each(['a', '12345678', '  test  ', 'a'.repeat(128)])(
    'submits an existing password unchanged, independent of registration length rules',
    async (password) => {
      const fixture = await render('login');
      const login = vi
        .mocked(TestBed.inject(AuthService).login)
        .mockReturnValue(new Subject<AuthUser>());
      fill(fixture, '#email', 'collector@example.test');
      fill(fixture, '#password', password);
      submit(fixture);
      submit(fixture);
      expect(login).toHaveBeenCalledExactlyOnceWith('collector@example.test', password);
      expect(submitButton(fixture).disabled).toBe(true);
    },
  );

  it.each(['login', 'register'] as const)(
    'reads silent browser autofill before validating %s',
    async (mode) => {
      const fixture = await render(mode);
      const root = fixture.nativeElement as HTMLElement;
      const auth = TestBed.inject(AuthService);
      const register = vi.spyOn(auth, 'register');
      const login = vi.mocked(auth.login).mockReturnValue(new Subject<AuthUser>());
      if (mode === 'register') {
        root.querySelector<HTMLInputElement>('#accept-terms')!.click();
        root.querySelector<HTMLInputElement>('#acknowledge-privacy')!.click();
      }
      root.querySelector<HTMLInputElement>('#email')!.value = 'collector@example.test';
      const password = 'new filled password';
      root.querySelector<HTMLInputElement>('#password')!.value = password;
      submit(fixture);
      if (mode === 'register') {
        expect(register).toHaveBeenCalledExactlyOnceWith(
          expect.objectContaining({
            email: 'collector@example.test',
            password,
            accept_terms: true,
            acknowledge_privacy_policy: true,
          }),
        );
      } else {
        expect(login).toHaveBeenCalledExactlyOnceWith('collector@example.test', password);
      }
    },
  );

  it('does not send stale values after a password manager clears the field silently', async () => {
    const fixture = await render('login');
    fill(fixture, '#email', 'collector@example.test');
    fill(fixture, '#password', 'an existing password');
    fixture.nativeElement.querySelector('#password').value = '';
    submit(fixture);
    expect(TestBed.inject(AuthService).login).not.toHaveBeenCalled();
    expect(fixture.nativeElement.querySelector('#password').getAttribute('aria-invalid')).toBe(
      'true',
    );
  });

  it.each([true, false])(
    'counts new password characters and rechecks both consents with invitation mode %s',
    async (invite) => {
      const fixture = await render('register', '', false, invite);
      const register = vi.spyOn(TestBed.inject(AuthService), 'register');
      const root = fixture.nativeElement as HTMLElement;
      const terms = root.querySelector<HTMLInputElement>('#accept-terms')!;
      const privacy = root.querySelector<HTMLInputElement>('#acknowledge-privacy')!;
      const hint = root.querySelector('#auth-password-hint')!;
      fill(fixture, '#email', 'collector@example.test');
      fill(fixture, '#password', 'a'.repeat(12));
      terms.click();
      privacy.click();
      submit(fixture);
      expect(hint.textContent).toContain('Add 3 more.');
      expect(document.activeElement).toBe(root.querySelector('#password'));
      expect(hint.classList).toContain('field-error');
      expect(register).not.toHaveBeenCalled();
      fill(fixture, '#password', 'a'.repeat(12) + '🚗' + 'e\u0301');
      expect(hint.textContent).toContain('Add 1 more.');
      fill(fixture, '#password', 'a'.repeat(12) + '🚗' + 'e\u0301Z');
      expect(hint.textContent).not.toContain('more');
      expect(hint.classList).not.toContain('field-error');
      terms.click();
      submit(fixture);
      expect(document.activeElement).toBe(terms);
      expect(register).not.toHaveBeenCalled();
      terms.click();
      submit(fixture);
      expect(register).toHaveBeenCalledOnce();
    },
  );

  it.each([
    ['login', '#email', 'auth-email-error'],
    ['register', '#email', 'auth-email-error'],
    ['forgot', '#email', 'auth-email-error'],
    ['verify', '#resend-email', 'resend-email-error'],
  ] as const)(
    'explains a touched invalid email in %s and clears its accessible error after correction',
    async (mode, selector, messageId) => {
      const fixture = await render(mode);
      const root = fixture.nativeElement as HTMLElement;
      const email = root.querySelector<HTMLInputElement>(selector)!;
      expect(root.querySelector('#' + messageId)).toBeNull();
      expect(email.getAttribute('aria-invalid')).toBeNull();
      fill(fixture, selector, 'not-an-email');
      expect(root.querySelector('#' + messageId)).toBeNull();
      email.dispatchEvent(new Event('blur'));
      fixture.detectChanges();
      expect(root.querySelector('#' + messageId)?.textContent?.trim()).toBe(
        'Enter a valid email address.',
      );
      expect(email.getAttribute('aria-invalid')).toBe('true');
      expect(email.getAttribute('aria-describedby')).toBe(messageId);
      fill(fixture, selector, 'collector@example.test');
      expect(root.querySelector('#' + messageId)).toBeNull();
      expect(email.getAttribute('aria-invalid')).toBeNull();
      expect(email.getAttribute('aria-describedby')).toBeNull();
    },
  );

  it('finishes sign-in once when the locale preference request stalls', async () => {
    vi.useFakeTimers();
    const fixture = await render('login', '', false, false, '/wishlist?page=2');
    vi.mocked(TestBed.inject(AuthService).login).mockReturnValueOnce(of(signedInUser));
    const preference = new Subject<boolean>();
    vi.spyOn(TestBed.inject(LocaleService), 'updatePreference').mockReturnValueOnce(preference);
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fill(fixture, '#email', 'collector@example.test');
    fill(fixture, '#password', 'synthetic sign-in password');
    submit(fixture);
    expect(preference.observed).toBe(true);
    expect(submitButton(fixture).disabled).toBe(true);
    await vi.advanceTimersByTimeAsync(2499);
    expect(navigate).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    fixture.detectChanges();
    expect(preference.observed).toBe(false);
    expect(navigate).toHaveBeenCalledExactlyOnceWith('/wishlist?page=2');
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
    preference.next(true);
    expect(navigate).toHaveBeenCalledTimes(1);
  });

  it.each(['credentials', 'locale'] as const)(
    'cancels a destroyed sign-in during %s without stale navigation',
    async (stage) => {
      const fixture = await render('login');
      const login = new Subject<AuthUser>();
      const preference = new Subject<boolean>();
      vi.mocked(TestBed.inject(AuthService).login).mockReturnValueOnce(login);
      const updatePreference = vi
        .spyOn(TestBed.inject(LocaleService), 'updatePreference')
        .mockReturnValueOnce(preference);
      const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
      fill(fixture, '#email', 'collector@example.test');
      fill(fixture, '#password', 'synthetic sign-in password');
      submit(fixture);
      if (stage === 'locale') {
        login.next(signedInUser);
        expect(preference.observed).toBe(true);
      } else expect(updatePreference).not.toHaveBeenCalled();
      fixture.destroy();
      expect(login.observed).toBe(false);
      expect(preference.observed).toBe(false);
      login.next(signedInUser);
      preference.next(true);
      expect(navigate).not.toHaveBeenCalled();
    },
  );

  it('navigates only once after the first locale response despite duplicate success emissions', async () => {
    const fixture = await render('login');
    const login = new Subject<AuthUser>();
    const preference = new Subject<boolean>();
    vi.mocked(TestBed.inject(AuthService).login).mockReturnValueOnce(login);
    vi.spyOn(TestBed.inject(LocaleService), 'updatePreference').mockReturnValueOnce(preference);
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fill(fixture, '#email', 'collector@example.test');
    fill(fixture, '#password', 'synthetic sign-in password');
    submit(fixture);
    login.next(signedInUser);
    login.next(signedInUser);
    preference.next(true);
    preference.next(true);
    expect(navigate).toHaveBeenCalledExactlyOnceWith('/');
    expect(login.observed).toBe(false);
    expect(preference.observed).toBe(false);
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
      expect(fixture.nativeElement.querySelector('#password').getAttribute('aria-invalid')).toBe(
        'true',
      );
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

  it.each(['AUTH_TOKEN_INVALID', 'AUTH_TOKEN_EXPIRED', 'validation'])(
    'keeps manual verification retryable after %s and accepts the corrected code',
    async (code) => {
      const fixture = await render('verify');
      const root = fixture.nativeElement as HTMLElement;
      const verify = vi.mocked(TestBed.inject(AuthService).verifyEmail);
      verify.mockReturnValueOnce(
        throwError(
          () =>
            new HttpErrorResponse({
              status: code === 'validation' ? 422 : 400,
              error: { detail: { code } },
            }),
        ),
      );
      root.querySelector<HTMLDetailsElement>('.verification-manual')!.open = true;
      fill(fixture, '#token', 'synthetic-incorrect-verification-token');
      root
        .querySelector<HTMLFormElement>('.verification-manual form')!
        .dispatchEvent(new Event('submit', { cancelable: true }));
      fixture.detectChanges();
      expect(root.querySelector('.verification-manual [role=alert]')).not.toBeNull();
      expect(root.querySelector('#resend-email')).not.toBeNull();
      expect(root.querySelector('#token')).not.toBeNull();
      fill(fixture, '#token', 'synthetic-corrected-verification-token');
      root
        .querySelector<HTMLFormElement>('.verification-manual form')!
        .dispatchEvent(new Event('submit', { cancelable: true }));
      fixture.detectChanges();
      expect(verify).toHaveBeenNthCalledWith(1, 'synthetic-incorrect-verification-token');
      expect(verify).toHaveBeenNthCalledWith(2, 'synthetic-corrected-verification-token');
      expect(root.querySelector('.verification-result [role=status]')?.textContent).toContain(
        'Email verified. You can now sign in.',
      );
      expect(root.querySelector('form')).toBeNull();
    },
  );

  it.each(['', 'synthetic-invalid-link-token'])(
    'does not warn about a successfully submitted verification resend email with link %j',
    async (token) => {
      const fixture = await render('verify', token);
      if (token) {
        vi.mocked(TestBed.inject(AuthService).verifyEmail).mockReturnValueOnce(
          throwError(
            () =>
              new HttpErrorResponse({
                status: 400,
                error: { detail: { code: 'AUTH_TOKEN_INVALID' } },
              }),
          ),
        );
        submit(fixture);
      }
      const root = fixture.nativeElement as HTMLElement;
      const resend = vi.spyOn(TestBed.inject(AuthService), 'resendVerification');
      fill(fixture, '#resend-email', 'collector@example.test');
      root
        .querySelector<HTMLFormElement>('form.secondary')!
        .dispatchEvent(new Event('submit', { cancelable: true }));
      fixture.detectChanges();
      expect(resend).toHaveBeenCalledExactlyOnceWith('collector@example.test');
      expect(root.querySelector('form.secondary [role=status]')?.textContent).toContain(
        'a new email is on its way',
      );
      expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
      const navigation = TestBed.inject(PendingLocaleNavigationService);
      expect(navigation.request()).toBe(true);
      navigation.cancel();
      fixture.detectChanges();
      expect(root.querySelector('[role=alertdialog]')).toBeNull();
      const reload = new Event('beforeunload', { cancelable: true });
      window.dispatchEvent(reload);
      expect(reload.defaultPrevented).toBe(false);
    },
  );

  it('protects a pending or failed verification resend email without clearing its draft', async () => {
    const fixture = await render('verify');
    const response = new Subject<{ code: string }>();
    vi.spyOn(TestBed.inject(AuthService), 'resendVerification').mockReturnValueOnce(response);
    const root = fixture.nativeElement as HTMLElement;
    fill(fixture, '#resend-email', 'collector@example.test');
    root
      .querySelector<HTMLFormElement>('form.secondary')!
      .dispatchEvent(new Event('submit', { cancelable: true }));
    fixture.detectChanges();
    const decision = TestBed.inject(PendingLocaleNavigationService).request();
    fixture.detectChanges();
    expect(
      root.querySelector<HTMLButtonElement>('[role=alertdialog] .danger-outline')?.disabled,
    ).toBe(true);
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    expect(await decision).toBe(false);
    response.error(new HttpErrorResponse({ status: 503 }));
    fixture.detectChanges();
    expect(root.querySelector<HTMLInputElement>('#resend-email')?.value).toBe(
      'collector@example.test',
    );
    expect(root.querySelector('form.secondary [role=alert]')).not.toBeNull();
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(true);
    const reload = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(reload);
    expect(reload.defaultPrevented).toBe(true);
  });

  it.each(['before', 'pending'] as const)(
    'keeps an unsent manual verification code protected when it was entered %s the resend',
    async (stage) => {
      const fixture = await render('verify');
      const response = new Subject<{ code: string }>();
      vi.spyOn(TestBed.inject(AuthService), 'resendVerification').mockReturnValueOnce(response);
      const root = fixture.nativeElement as HTMLElement;
      if (stage === 'before') fill(fixture, '#token', 'synthetic-unsent-manual-token');
      fill(fixture, '#resend-email', 'collector@example.test');
      root
        .querySelector<HTMLFormElement>('form.secondary')!
        .dispatchEvent(new Event('submit', { cancelable: true }));
      if (stage === 'pending') fill(fixture, '#token', 'synthetic-unsent-manual-token');
      response.next({ code: 'AUTH_VERIFICATION_ACCEPTED' });
      response.complete();
      fixture.detectChanges();
      expect(fixture.componentInstance.hasUnsavedChanges()).toBe(true);
      const decision = TestBed.inject(PendingLocaleNavigationService).request();
      fixture.detectChanges();
      expect(root.querySelector('[role=alertdialog]')).not.toBeNull();
      root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
      expect(await decision).toBe(false);
      expect(root.querySelector<HTMLInputElement>('#token')?.value).toBe(
        'synthetic-unsent-manual-token',
      );
      expect(root.querySelector<HTMLInputElement>('#resend-email')?.value).toBe(
        'collector@example.test',
      );
    },
  );

  it('marks only the submitted verification email clean when the field changes during its request', async () => {
    const fixture = await render('verify');
    const response = new Subject<{ code: string }>();
    vi.spyOn(TestBed.inject(AuthService), 'resendVerification').mockReturnValueOnce(response);
    const root = fixture.nativeElement as HTMLElement;
    fill(fixture, '#resend-email', 'submitted@example.test');
    root
      .querySelector<HTMLFormElement>('form.secondary')!
      .dispatchEvent(new Event('submit', { cancelable: true }));
    fill(fixture, '#resend-email', 'unsent@example.test');
    response.next({ code: 'AUTH_VERIFICATION_ACCEPTED' });
    response.complete();
    fixture.detectChanges();
    expect(root.querySelector<HTMLInputElement>('#resend-email')?.value).toBe(
      'unsent@example.test',
    );
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(true);
    fill(fixture, '#resend-email', 'submitted@example.test');
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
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

  it('finishes password reset without allowing a repeated submit to replace its success', async () => {
    const fixture = await render('reset', 'synthetic-password-reset-token');
    const reset = vi.spyOn(TestBed.inject(AuthService), 'resetPassword');
    fill(fixture, '#password', 'synthetic password for reset');
    submit(fixture);
    const root = fixture.nativeElement as HTMLElement;
    expect(reset).toHaveBeenCalledExactlyOnceWith(
      'synthetic-password-reset-token',
      'synthetic password for reset',
    );
    expect(root.querySelector('form')).toBeNull();
    expect(root.querySelector('#password')).toBeNull();
    expect(root.querySelector('#token')).toBeNull();
    expect(root.querySelector('[role=status]')?.textContent).toContain(
      'Password updated. Sign in with your new password.',
    );
    expect(root.querySelector('.verification-result a')?.getAttribute('href')).toBe('/login');
    const component = fixture.componentInstance as unknown as {
      canSubmit(): boolean;
      submit(): void;
    };
    expect(component.canSubmit()).toBe(false);
    component.submit();
    fixture.detectChanges();
    expect(reset).toHaveBeenCalledTimes(1);
    expect(root.querySelector('[role=status]')?.textContent).toContain(
      'Password updated. Sign in with your new password.',
    );
    expect(root.querySelector('[role=alert]')).toBeNull();
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
  });

  it('preserves a rejected reset draft and allows correction before its terminal success', async () => {
    const fixture = await render('reset', 'synthetic-password-reset-token');
    const reset = vi.spyOn(TestBed.inject(AuthService), 'resetPassword').mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 422,
            error: { detail: { code: 'AUTH_PASSWORD_BLOCKED' } },
          }),
      ),
    );
    fill(fixture, '#password', 'synthetic rejected password');
    submit(fixture);
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('[role=alert]')).not.toBeNull();
    expect(root.querySelector('[role=status]')).toBeNull();
    expect(root.querySelector<HTMLInputElement>('#token')?.value).toBe(
      'synthetic-password-reset-token',
    );
    expect(root.querySelector<HTMLInputElement>('#password')?.value).toBe(
      'synthetic rejected password',
    );
    expect(submitButton(fixture).disabled).toBe(false);
    fill(fixture, '#password', 'synthetic corrected password');
    submit(fixture);
    expect(reset).toHaveBeenNthCalledWith(
      2,
      'synthetic-password-reset-token',
      'synthetic corrected password',
    );
    expect(root.querySelector('form')).toBeNull();
    expect(root.querySelector('[role=status]')?.textContent).toContain('Password updated.');
    expect(root.querySelector('[role=alert]')).toBeNull();
  });

  it('presents an unavailable session check as a bounded alert with one retry action', async () => {
    const fixture = await render('login', '', true);
    const warning = fixture.nativeElement.querySelector('.auth-session-warning');

    expect(warning?.getAttribute('role')).toBe('alert');
    expect(warning?.textContent).toContain('could not check your session');
    expect(warning?.querySelectorAll('button')).toHaveLength(1);
  });
});
