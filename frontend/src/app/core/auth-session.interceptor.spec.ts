import {
  HttpClient,
  HttpContext,
  HttpXsrfTokenExtractor,
  provideHttpClient,
  withInterceptors,
} from '@angular/common/http';
import { provideHttpClientTesting, HttpTestingController } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { vi } from 'vitest';

import { API_BASE_URL } from './api-base-url';
import { authSessionInterceptor, IGNORE_SESSION_EXPIRY } from './auth-session.interceptor';
import { AuthService, AuthUser } from './auth.service';

const user: AuthUser = {
  id: 'owner-a',
  email: 'collector@example.test',
  preferred_locale: 'en',
  preferred_currency: 'EUR',
  status: 'active',
  default_collection_id: 'collection-a',
  default_collection_name: 'My Collection',
  is_catalogue_reviewer: false,
};

describe('authSessionInterceptor', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('expires an authenticated private request but leaves login failures local', () => {
    const expireSession = vi.fn();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authSessionInterceptor])),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: { expireSession } },
      ],
    });
    const http = TestBed.inject(HttpClient);
    const controller = TestBed.inject(HttpTestingController);

    http.get('/api/v1/collections').subscribe({ error: () => undefined });
    controller
      .expectOne('/api/v1/collections')
      .flush({}, { status: 401, statusText: 'Unauthorized' });
    expect(expireSession).toHaveBeenCalledTimes(1);

    http.post('/api/v1/auth/login', {}).subscribe({ error: () => undefined });
    controller
      .expectOne('/api/v1/auth/login')
      .flush({}, { status: 401, statusText: 'Unauthorized' });
    expect(expireSession).toHaveBeenCalledTimes(1);
    controller.verify();
  });

  it('treats the current-session probe as an expected guest response', () => {
    const expireSession = vi.fn();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authSessionInterceptor])),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: { expireSession } },
      ],
    });
    const http = TestBed.inject(HttpClient);
    const controller = TestBed.inject(HttpTestingController);

    http.get('/api/v1/auth/me').subscribe({ error: () => undefined });
    controller.expectOne('/api/v1/auth/me').flush({}, { status: 401, statusText: 'Unauthorized' });

    expect(expireSession).not.toHaveBeenCalled();
    controller.verify();
  });

  it('keeps optional shell data failures from tearing down the active view', () => {
    const expireSession = vi.fn();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authSessionInterceptor])),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: { expireSession } },
      ],
    });
    const http = TestBed.inject(HttpClient);
    const controller = TestBed.inject(HttpTestingController);

    http
      .get('/api/v1/notifications/unread-count', {
        context: new HttpContext().set(IGNORE_SESSION_EXPIRY, true),
      })
      .subscribe({ error: () => undefined });
    controller
      .expectOne('/api/v1/notifications/unread-count')
      .flush({}, { status: 401, statusText: 'Unauthorized' });

    expect(expireSession).not.toHaveBeenCalled();
    controller.verify();
  });

  it('refreshes and retries once only for an exact unsafe CSRF rejection', () => {
    const expireSession = vi.fn();
    const bootstrapCsrf = vi.fn();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authSessionInterceptor])),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: { bootstrapCsrf, expireSession } },
        { provide: HttpXsrfTokenExtractor, useValue: { getToken: () => 'fresh-csrf' } },
      ],
    });
    const http = TestBed.inject(HttpClient);
    const controller = TestBed.inject(HttpTestingController);

    bootstrapCsrf.mockReturnValue(http.get('/api/v1/auth/csrf'));
    let completed = false;
    http.delete('/api/v1/direct-conversations/conversation-a/block-other', { body: {} }).subscribe({
      next: () => (completed = true),
    });
    controller
      .expectOne('/api/v1/direct-conversations/conversation-a/block-other')
      .flush({ detail: { code: 'AUTH_CSRF_INVALID' } }, { status: 403, statusText: 'Forbidden' });

    controller.expectOne('/api/v1/auth/csrf').flush({ code: 'AUTH_CSRF_READY' });
    const retry = controller.expectOne('/api/v1/direct-conversations/conversation-a/block-other');
    expect(retry.request.headers.get('X-XSRF-TOKEN')).toBe('fresh-csrf');
    expect(retry.request.body).toEqual({});
    retry.flush({ viewer_blocked_other: false, send_available: true });

    expect(completed).toBe(true);
    expect(bootstrapCsrf).toHaveBeenCalledOnce();
    expect(expireSession).not.toHaveBeenCalled();
    controller.verify();
  });

  it('does not retry a generic forbidden unsafe request', () => {
    const bootstrapCsrf = vi.fn();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authSessionInterceptor])),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: { bootstrapCsrf, expireSession: vi.fn() } },
      ],
    });
    const http = TestBed.inject(HttpClient);
    const controller = TestBed.inject(HttpTestingController);

    http.post('/api/v1/direct-conversations', {}).subscribe({ error: () => undefined });
    controller
      .expectOne('/api/v1/direct-conversations')
      .flush(
        { detail: { code: 'MESSAGING_UNAVAILABLE' } },
        { status: 403, statusText: 'Forbidden' },
      );

    expect(bootstrapCsrf).not.toHaveBeenCalled();
    controller.verify();
  });
});

describe('AuthService session expiry', () => {
  it('clears the shell and coalesces simultaneous expiry navigation', async () => {
    const navigate = vi.fn(() => Promise.resolve(true));
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: Router, useValue: { navigate, url: '/collections' } },
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    const auth = TestBed.inject(AuthService);
    auth.user.set(user);

    auth.expireSession();
    auth.expireSession();
    await Promise.resolve();

    expect(auth.user()).toBeNull();
    expect(navigate).toHaveBeenCalledTimes(1);
    expect(navigate).toHaveBeenCalledWith(['/login']);
  });

  it('redirects an expired hard-loaded private route even before a user is published', async () => {
    const navigate = vi.fn(() => Promise.resolve(true));
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: Router, useValue: { navigate, url: '/items/item-a' } },
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    const auth = TestBed.inject(AuthService);

    auth.expireSession();
    await Promise.resolve();

    expect(navigate).toHaveBeenCalledOnce();
    expect(navigate).toHaveBeenCalledWith(['/login']);
  });

  it('keeps an anonymous public profile route in place when account probing returns 401', async () => {
    const navigate = vi.fn(() => Promise.resolve(true));
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: Router, useValue: { navigate, url: '/u/collector-43' } },
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    const auth = TestBed.inject(AuthService);

    auth.expireSession();
    await Promise.resolve();

    expect(auth.user()).toBeNull();
    expect(navigate).not.toHaveBeenCalled();
  });

  it('keeps an anonymous bearer-share route in place when account probing returns 401', async () => {
    const navigate = vi.fn(() => Promise.resolve(true));
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: Router, useValue: { navigate, url: '/s/opaque-capability' } },
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    const auth = TestBed.inject(AuthService);

    auth.expireSession();
    await Promise.resolve();

    expect(auth.user()).toBeNull();
    expect(navigate).not.toHaveBeenCalled();
  });

  it('keeps an unmatched not-found route in place when account probing returns 401', async () => {
    const navigate = vi.fn(() => Promise.resolve(true));
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: Router,
          useValue: {
            config: [{ path: 'login' }, { path: 'items/:itemId' }, { path: '**' }],
            navigate,
            url: '/missing-page',
          },
        },
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    const auth = TestBed.inject(AuthService);

    auth.expireSession();
    await Promise.resolve();

    expect(auth.user()).toBeNull();
    expect(navigate).not.toHaveBeenCalled();
  });
});

describe('AuthService sign-out across tabs', () => {
  afterEach(() => {
    TestBed.resetTestingModule();
    vi.unstubAllGlobals();
  });

  function setup() {
    const navigate = vi.fn().mockResolvedValue(true);
    const channel = {
      postMessage: vi.fn(),
      close: vi.fn(),
      onmessage: null as null | ((event: { data: string }) => void),
    };
    vi.stubGlobal(
      'BroadcastChannel',
      class {
        constructor() {
          return channel;
        }
      },
    );
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: Router, useValue: { navigate, url: '/saved' } },
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    const auth = TestBed.inject(AuthService);
    auth.user.set(user);
    return { auth, channel, navigate, http: TestBed.inject(HttpTestingController) };
  }

  it('signals other tabs only after a successful logout', async () => {
    const { auth, channel, http } = setup();
    const failure = firstValueFrom(auth.endSession());
    http.expectOne('/api/v1/auth/logout').flush({}, { status: 503, statusText: 'Unavailable' });
    await expect(failure).rejects.toBeDefined();
    expect(channel.postMessage).not.toHaveBeenCalled();
    expect(auth.user()).toBe(user);
    const retry = firstValueFrom(auth.endSession());
    http.expectOne('/api/v1/auth/logout').flush({ code: 'AUTH_LOGGED_OUT' });
    await retry;
    expect(channel.postMessage).toHaveBeenCalledExactlyOnceWith('signed-out');
    expect(auth.user()).toBeNull();
  });

  it('announces sign-in without sharing account details with other tabs', async () => {
    const { auth, channel, http } = setup();
    const observed = vi.fn();
    auth.signedInElsewhere.subscribe(observed);
    const login = firstValueFrom(auth.login(user.email, 'test-only'));
    http.expectOne('/api/v1/auth/login').flush({ ...user, analytics_excluded: true });
    await login;
    expect(channel.postMessage).toHaveBeenCalledExactlyOnceWith('signed-in');
    channel.onmessage?.({ data: 'signed-in' });
    expect(observed).toHaveBeenCalledOnce();
    http.verify();
  });

  it('leaves the private page once without re-sending a logout request', () => {
    const { auth, channel, navigate, http } = setup();
    channel.onmessage?.({ data: 'other' });
    expect(auth.user()).toBe(user);
    channel.onmessage?.({ data: 'signed-out' });
    channel.onmessage?.({ data: 'signed-out' });
    expect(auth.user()).toBeNull();
    expect(navigate).toHaveBeenCalledExactlyOnceWith(['/login']);
    expect(channel.postMessage).not.toHaveBeenCalled();
    http.verify();
    TestBed.resetTestingModule();
    expect(channel.close).toHaveBeenCalledOnce();
  });
});

describe('AuthService initialization', () => {
  afterEach(() => TestBed.resetTestingModule());

  function setup(): { auth: AuthService; controller: HttpTestingController } {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: Router, useValue: { navigate: vi.fn(), url: '/account', config: [] } },
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    return {
      auth: TestBed.inject(AuthService),
      controller: TestBed.inject(HttpTestingController),
    };
  }

  it('skips the protected identity request only for a confirmed guest', async () => {
    const { auth, controller } = setup();
    const result = firstValueFrom(auth.ensureInitialized());
    controller
      .expectOne('/api/v1/auth/csrf')
      .flush({ code: 'AUTH_CSRF_READY' }, { headers: { 'X-OMA-Guest': '1' } });
    expect(await result).toBeNull();
    controller.expectNone('/api/v1/auth/me');
    expect(auth.initialized()).toBe(true);
    expect(auth.initializationFailed()).toBe(false);
    controller.verify();
  });

  it('treats a normal 401 probe as an initialized guest', async () => {
    const { auth, controller } = setup();
    const result = firstValueFrom(auth.ensureInitialized());
    controller.expectOne('/api/v1/auth/csrf').flush({ code: 'AUTH_CSRF_READY' });
    controller.expectOne('/api/v1/auth/me').flush({}, { status: 401, statusText: 'Unauthorized' });
    expect(await result).toBeNull();
    expect(auth.initialized()).toBe(true);
    expect(auth.initializationFailed()).toBe(false);
  });

  it('does not replace a successful internal login with an earlier guest response', async () => {
    const { auth, controller } = setup();
    const bootstrap = firstValueFrom(auth.ensureInitialized());
    controller.expectOne('/api/v1/auth/csrf').flush({ code: 'AUTH_CSRF_READY' });
    const guest = controller.expectOne('/api/v1/auth/me');
    const login = firstValueFrom(auth.login(user.email, 'test-only'));
    const internal = { ...user, analytics_excluded: true };
    controller.expectOne('/api/v1/auth/login').flush(internal);
    guest.flush({}, { status: 401, statusText: 'Unauthorized' });
    expect(await login).toEqual(internal);
    expect(await bootstrap).toEqual(internal);
    expect(auth.user()).toEqual(internal);
    controller.verify();
  });

  it('checks restored sessions without replacing the open page owner', async () => {
    const { auth, controller } = setup();
    auth.user.set(user);
    for (const [body, expected] of [
      [user, false],
      [{ ...user, analytics_excluded: true }, false],
      [{ ...user, analytics_excluded: false }, true],
    ] as const) {
      const allowed = firstValueFrom(auth.mayMeasureCurrentSession());
      controller.expectOne('/api/v1/auth/me').flush(body);
      expect(await allowed).toBe(expected);
    }
    for (const status of [401, 503]) {
      const allowed = firstValueFrom(auth.mayMeasureCurrentSession());
      controller.expectOne('/api/v1/auth/me').flush({}, { status, statusText: 'Unavailable' });
      expect(await allowed).toBe(status === 401);
    }
    expect(auth.user()).toEqual(user);
    controller.verify();
  });

  it('exposes a retryable state for a failed session probe and recovers', async () => {
    const { auth, controller } = setup();
    const failed = firstValueFrom(auth.ensureInitialized());
    controller.expectOne('/api/v1/auth/csrf').flush({ code: 'AUTH_CSRF_READY' });
    controller.expectOne('/api/v1/auth/me').flush({}, { status: 503, statusText: 'Unavailable' });
    expect(await failed).toBeNull();
    expect(auth.initializationFailed()).toBe(true);

    const retried = firstValueFrom(auth.retryInitialization());
    controller.expectOne('/api/v1/auth/csrf').flush({ code: 'AUTH_CSRF_READY' });
    controller.expectOne('/api/v1/auth/me').flush(user);
    expect(await retried).toEqual(user);
    expect(auth.initializationFailed()).toBe(false);
    controller.verify();
  });
});
