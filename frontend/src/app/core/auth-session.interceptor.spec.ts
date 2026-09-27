import { HttpClient, HttpContext, provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideHttpClientTesting, HttpTestingController } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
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
