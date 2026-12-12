import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { of, Subject } from 'rxjs';

import { API_BASE_URL } from '../core/api-base-url';
import { AuthService } from '../core/auth.service';
import { IGNORE_SESSION_EXPIRY } from '../core/auth-session.interceptor';
import { AccountApiService } from './account-api.service';

describe('AccountApiService', () => {
  let api: AccountApiService;
  let http: HttpTestingController;
  let auth: {
    user: ReturnType<typeof signal<{ id: string } | null>>;
    bootstrapCsrf: ReturnType<typeof vi.fn>;
    handleError: ReturnType<typeof vi.fn>;
  };
  beforeEach(() => {
    auth = {
      user: signal<{ id: string } | null>({ id: 'viewer' }),
      bootstrapCsrf: vi.fn(() => of({ code: 'OK' })),
      handleError: vi.fn(() => 'Unavailable'),
    };
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
        { provide: AuthService, useValue: auth },
      ],
    });
    api = TestBed.inject(AccountApiService);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());
  it('uses the private profile contract without caching or publishing a public profile', () => {
    api.profile().subscribe();
    http
      .expectOne('/api/v1/account/profile')
      .flush({ account_name: 'Private name', email: 'a@example.test', pending_email: null });
    api.profile().subscribe();
    http
      .expectOne('/api/v1/account/profile')
      .flush({ account_name: null, email: 'b@example.test', pending_email: null });
    api.saveName(null).subscribe();
    const save = http.expectOne('/api/v1/account/profile');
    expect(save.request.method).toBe('PATCH');
    expect(save.request.body).toEqual({ account_name: null });
    save.flush({ account_name: null });
    http.expectNone('/api/v1/public-profile');
  });
  it('sends only the authored current-password email and password-change fields', () => {
    api.requestEmail('new@example.test', 'current-secret').subscribe();
    const email = http.expectOne('/api/v1/account/email-change');
    expect(email.request.body).toEqual({
      email: 'new@example.test',
      current_password: 'current-secret',
    });
    email.flush({ code: 'ACCOUNT_EMAIL_CHANGE_REQUESTED' });
    api.changePassword('current-secret', 'new-secret').subscribe();
    const password = http.expectOne('/api/v1/account/password');
    expect(password.request.body).toEqual({
      current_password: 'current-secret',
      new_password: 'new-secret',
    });
    password.flush({ code: 'ACCOUNT_PASSWORD_CHANGED' });
    expect(auth.user()).toEqual({ id: 'viewer' });
  });
  it('bootstraps CSRF before an anonymous email confirmation and clears identity only on success', () => {
    const csrf = new Subject<{ code: string }>();
    auth.bootstrapCsrf.mockReturnValueOnce(csrf);
    api.confirmEmail('synthetic-token').subscribe();
    http.expectNone('/api/v1/account/email-change/confirm');
    csrf.next({ code: 'OK' });
    csrf.complete();
    const confirm = http.expectOne('/api/v1/account/email-change/confirm');
    expect(confirm.request.body).toEqual({ token: 'synthetic-token' });
    expect(confirm.request.context.get(IGNORE_SESSION_EXPIRY)).toBe(true);
    confirm.flush({ code: 'ACCOUNT_EMAIL_CHANGED' });
    expect(auth.user()).toBeNull();
  });
  it('keeps recovery credentials out of URLs and never treats status as cancellation', () => {
    api.deletionStatus('synthetic-token').subscribe();
    const status = http.expectOne('/api/v1/account/deletion/status');
    expect(status.request.method).toBe('POST');
    expect(status.request.urlWithParams).not.toContain('synthetic-token');
    status.flush({ request_id: 'request-a', status: 'pending', requested_at: '', purge_after: '' });
    http.expectNone('/api/v1/account/deletion/cancel');
    api.cancelDeletion('synthetic-token').subscribe();
    const cancel = http.expectOne('/api/v1/account/deletion/cancel');
    expect(cancel.request.body).toEqual({ token: 'synthetic-token' });
    cancel.flush({ code: 'ACCOUNT_DELETION_CANCELLED' });
    expect(auth.user()).toEqual({ id: 'viewer' });
  });
  it('requests recoverable deletion with explicit confirmation and clears the local identity after acceptance', () => {
    api.requestDeletion('current-secret').subscribe();
    const request = http.expectOne('/api/v1/account/deletion');
    expect(request.request.body).toEqual({ current_password: 'current-secret', confirm: true });
    request.flush({
      code: 'ACCOUNT_DELETION_REQUESTED',
      request_id: 'request-a',
      status: 'pending',
      requested_at: '',
      purge_after: '',
    });
    expect(auth.user()).toBeNull();
  });
  it('loads the server total of active Catalogue-linked favourites with a bounded single preview', () => {
    let total: number | undefined;
    api.favouritesCount().subscribe((value) => (total = value));
    const request = http.expectOne((request) => request.url === '/api/v1/wishlist');
    expect(request.request.params.get('state')).toBe('active');
    expect(request.request.params.get('catalogue_only')).toBe('true');
    expect(request.request.params.get('page')).toBe('1');
    expect(request.request.params.get('page_size')).toBe('1');
    request.flush({ total: 37, items: [{}] });
    expect(total).toBe(37);
  });
});
