import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { DestroyRef, inject, Injectable, signal } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, map, Observable, of, shareReplay, Subject, switchMap, tap } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { PRIVACY_POLICY_VERSION, TERMS_VERSION } from './legal-documents';

export interface AuthUser {
  id: string;
  email: string;
  preferred_locale: 'en' | 'ru';
  preferred_currency: string;
  status: string;
  default_collection_id: string;
  default_collection_name: string;
  /** Older clients and native snapshots lack this field. Only explicit false permits measurement. */
  analytics_excluded?: boolean;
  /** Older cached sessions can contain this inert field. */
  is_catalogue_reviewer?: boolean;
  is_owner_admin?: boolean;
  is_site_admin?: boolean;
  closed_alpha_participant?: boolean;
}

interface StatusResponse {
  code: string;
}

const signInPing = 'oma-verstas.signed-in';

/** Transient router info. Reloads and ordinary links to /login never request sign-out. */
export class SignOutNavigation {
  failed = false;
  constructor(readonly userId: string) {}
}

interface EmailVerificationResponse extends StatusResponse {
  already_verified?: true;
}

export interface LegalAcceptanceStatus {
  terms_version: string;
  privacy_policy_version: string;
  terms_accepted: boolean;
  privacy_policy_acknowledged: boolean;
}

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  readonly user = signal<AuthUser | null>(null);
  readonly initialized = signal(false);
  readonly initializationFailed = signal(false);
  private initialization: Observable<AuthUser | null> | null = null;
  private revision = 0;
  readonly signedInElsewhere = new Subject<void>();
  private sessionExpiryPending = false;
  private readonly sessionChannel = this.listenForSessionChanges();

  private listenForSessionChanges(): BroadcastChannel | null {
    if (typeof window === 'undefined') return null;
    const destroy = inject(DestroyRef);
    try {
      const channel = new window.BroadcastChannel('oma-verstas.sign-out');
      channel.onmessage = ({ data }) => {
        if (data === 'signed-in') this.signedInElsewhere.next();
        if (data === 'signed-out' && this.user()) this.expireSession();
      };
      destroy.onDestroy(() => channel.close());
      return channel;
    } catch {
      // Older browsers can still receive a transient sign-in notification.
      const receive = (event: StorageEvent) => {
        if (event.key === signInPing && event.newValue === '1') this.signedInElsewhere.next();
      };
      window.addEventListener('storage', receive);
      destroy.onDestroy(() => window.removeEventListener('storage', receive));
      return null;
    }
  }

  private notifySignIn(): void {
    if (this.sessionChannel) return this.sessionChannel.postMessage('signed-in');
    try {
      localStorage.setItem(signInPing, '1');
      localStorage.removeItem(signInPing);
    } catch {
      // Storage and cross-tab communication may both be unavailable.
    }
  }

  private signedOut(): void {
    this.revision++;
    this.user.set(null);
    this.sessionChannel?.postMessage('signed-out');
  }

  initialize(): void {
    this.ensureInitialized().subscribe();
  }

  ensureInitialized(): Observable<AuthUser | null> {
    if (this.initialized()) return of(this.user());
    if (this.initialization) return this.initialization;
    const revision = ++this.revision;
    this.initialization = this.bootstrapCsrf().pipe(
      catchError(() => of(null)),
      switchMap((csrf) => {
        if (csrf?.guest) return of({ user: null, failed: false });
        const csrfAvailable = csrf !== null;
        return this.http.get<AuthUser>(`${this.apiBase}/auth/me`).pipe(
          map((user) => ({ user, failed: !csrfAvailable || !user })),
          catchError((error: unknown) =>
            of({
              user: null,
              failed: !csrfAvailable || !this.isExpectedGuest(error),
            }),
          ),
        );
      }),
      map((result) => {
        // A late guest probe must never replace a newer login or a retry.
        if (revision !== this.revision) return this.user();
        this.user.set(result.user);
        this.initializationFailed.set(result.failed);
        this.initialized.set(true);
        return result.user;
      }),
      shareReplay({ bufferSize: 1, refCount: false }),
    );
    return this.initialization;
  }

  retryInitialization(): Observable<AuthUser | null> {
    this.initialized.set(false);
    this.initializationFailed.set(false);
    this.initialization = null;
    return this.ensureInitialized();
  }

  bootstrapCsrf(): Observable<StatusResponse & { guest: boolean }> {
    return this.http.get<StatusResponse>(`${this.apiBase}/auth/csrf`, { observe: 'response' }).pipe(
      map(({ body, headers }) => ({
        code: body?.code ?? '',
        guest: body?.code === 'AUTH_CSRF_READY' && headers.get('X-OMA-Guest') === '1',
      })),
    );
  }

  loadCurrentUser(): void {
    this.retryInitialization().subscribe();
  }

  /** A restored document can have stale UI. Never replace the user under an open editor. */
  mayMeasureCurrentSession(): Observable<boolean> {
    return this.http.get<AuthUser>(`${this.apiBase}/auth/me`).pipe(
      map((user) => user?.analytics_excluded === false),
      catchError((error: unknown) => of(this.isExpectedGuest(error))),
    );
  }

  register(input: {
    email: string;
    password: string;
    preferred_locale: 'en' | 'ru';
    terms_version: typeof TERMS_VERSION;
    accept_terms: true;
    privacy_policy_version: typeof PRIVACY_POLICY_VERSION;
    acknowledge_privacy_policy: true;
  }): Observable<StatusResponse> {
    return this.http.post<StatusResponse>(`${this.apiBase}/auth/register`, input);
  }

  registrationInviteOnly(): Observable<boolean> {
    return this.http
      .get<{ registration_invite_only: boolean }>(`${this.apiBase}/legal/configuration`)
      .pipe(map((configuration) => configuration.registration_invite_only));
  }

  verifyEmail(token: string): Observable<EmailVerificationResponse> {
    return this.http.post<EmailVerificationResponse>(`${this.apiBase}/auth/verify-email`, {
      token,
    });
  }

  resendVerification(email: string): Observable<StatusResponse> {
    return this.http.post<StatusResponse>(`${this.apiBase}/auth/resend-verification`, { email });
  }

  login(email: string, password: string): Observable<AuthUser> {
    return this.http.post<AuthUser>(`${this.apiBase}/auth/login`, { email, password }).pipe(
      tap((user) => {
        this.revision++;
        this.user.set(user);
        this.initializationFailed.set(false);
        this.initialized.set(true);
        this.notifySignIn();
      }),
    );
  }

  requestPasswordReset(email: string): Observable<StatusResponse> {
    return this.http.post<StatusResponse>(`${this.apiBase}/auth/request-password-reset`, { email });
  }

  resetPassword(token: string, password: string): Observable<StatusResponse> {
    return this.http.post<StatusResponse>(`${this.apiBase}/auth/reset-password`, {
      token,
      password,
    });
  }

  legalAcceptanceStatus(): Observable<LegalAcceptanceStatus> {
    return this.http.get<LegalAcceptanceStatus>(`${this.apiBase}/legal/acceptance`);
  }

  acceptCurrentLegalDocuments(): Observable<LegalAcceptanceStatus> {
    return this.http.post<LegalAcceptanceStatus>(`${this.apiBase}/legal/acceptance`, {
      terms_version: TERMS_VERSION,
      accept_terms: true,
      privacy_policy_version: PRIVACY_POLICY_VERSION,
      acknowledge_privacy_policy: true,
    });
  }

  endSession(): Observable<StatusResponse> {
    return this.http
      .post<StatusResponse>(`${this.apiBase}/auth/logout`, {})
      .pipe(tap(() => this.signedOut()));
  }

  logout(): Observable<StatusResponse> {
    return this.endSession().pipe(
      tap(() => {
        void this.router.navigate(['/login']);
      }),
    );
  }

  logoutAll(): Observable<StatusResponse> {
    return this.http.post<StatusResponse>(`${this.apiBase}/auth/logout-all`, {}).pipe(
      tap(() => {
        this.signedOut();
        void this.router.navigate(['/login']);
      }),
    );
  }

  expireSession(): void {
    if (this.sessionExpiryPending) return;
    const routePath = this.router.url.split(/[?#]/u, 1)[0];
    if (
      !this.user() &&
      ([
        '/',
        '/login',
        '/register',
        '/verify-email',
        '/forgot-password',
        '/reset-password',
      ].includes(routePath) ||
        routePath.startsWith('/u/') ||
        routePath.startsWith('/s/') ||
        this.isUnmatchedRoute(routePath))
    )
      return;
    this.sessionExpiryPending = true;
    this.user.set(null);
    void this.router.navigate(['/login']).finally(() => {
      this.sessionExpiryPending = false;
    });
  }

  private isUnmatchedRoute(routePath: string): boolean {
    if (!this.router.config) return false;
    const segments = routePath.split('/').filter(Boolean);
    return !this.router.config.some((route) => {
      if (route.path === '**') return false;
      const routeSegments = (route.path ?? '').split('/').filter(Boolean);
      return (
        routeSegments.length === segments.length &&
        routeSegments.every(
          (segment, index) => segment.startsWith(':') || segment === segments[index],
        )
      );
    });
  }

  private isExpectedGuest(error: unknown): boolean {
    return error instanceof HttpErrorResponse && error.status === 401;
  }

  handleError(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'AUTH_UNAVAILABLE';
    const messages: Record<string, string> = {
      AUTH_INVALID_CREDENTIALS: $localize`:@@errorInvalidCredentials:Email or password is incorrect.`,
      AUTH_EMAIL_NOT_VERIFIED: $localize`:@@errorEmailNotVerified:Verify your email before signing in.`,
      AUTH_ACCOUNT_DISABLED: $localize`:@@errorAccountDisabled:This account is unavailable.`,
      AUTH_PASSWORD_LENGTH: $localize`:@@errorPasswordLength:Use 15 to 128 characters.`,
      AUTH_PASSWORD_BLOCKED: $localize`:@@errorPasswordBlocked:Choose a less predictable password.`,
      AUTH_TOKEN_EXPIRED: $localize`:@@errorTokenExpired:This link has expired. Request a new one.`,
      AUTH_TOKEN_INVALID: $localize`:@@errorTokenInvalid:This link is invalid or has already been used.`,
      AUTH_CSRF_INVALID: $localize`:@@errorCsrf:Your security token expired. Refresh and try again.`,
      AUTH_RATE_LIMITED: $localize`:@@errorRateLimited:Too many attempts. Please wait and try again.`,
      AUTH_UNAVAILABLE: $localize`:@@errorUnavailable:We could not complete the request. Try again.`,
    };
    return messages[code] ?? messages['AUTH_UNAVAILABLE'];
  }
}
