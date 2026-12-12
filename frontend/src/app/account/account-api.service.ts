import { HttpClient, HttpContext, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { map, Observable, switchMap, tap } from 'rxjs';

import { API_BASE_URL } from '../core/api-base-url';
import { AuthService } from '../core/auth.service';
import { IGNORE_SESSION_EXPIRY } from '../core/auth-session.interceptor';

export interface AccountProfile {
  account_name: string | null;
  email: string;
  pending_email: string | null;
}
export interface AccountStatus {
  code: string;
}
export interface AccountDeletionStatus {
  request_id: string;
  requested_at: string;
  purge_after: string;
  status: 'pending';
}
export interface AccountDeletionReceipt extends AccountDeletionStatus {
  code: string;
}

@Injectable({ providedIn: 'root' })
export class AccountApiService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);
  private readonly auth = inject(AuthService);

  profile(): Observable<AccountProfile> {
    return this.http.get<AccountProfile>(`${this.base}/account/profile`);
  }
  saveName(accountName: string | null): Observable<AccountProfile> {
    return this.http.patch<AccountProfile>(`${this.base}/account/profile`, {
      account_name: accountName,
    });
  }
  requestEmail(email: string, password: string): Observable<AccountStatus> {
    return this.http.post<AccountStatus>(`${this.base}/account/email-change`, {
      email,
      current_password: password,
    });
  }
  changePassword(currentPassword: string, newPassword: string): Observable<AccountStatus> {
    return this.http.post<AccountStatus>(`${this.base}/account/password`, {
      current_password: currentPassword,
      new_password: newPassword,
    });
  }
  requestDeletion(password: string): Observable<AccountDeletionReceipt> {
    return this.http
      .post<AccountDeletionReceipt>(`${this.base}/account/deletion`, {
        current_password: password,
        confirm: true,
      })
      .pipe(tap(() => this.auth.user.set(null)));
  }
  confirmEmail(token: string): Observable<AccountStatus> {
    return this.action<AccountStatus>('email-change/confirm', token).pipe(
      tap(() => this.auth.user.set(null)),
    );
  }
  deletionStatus(token: string): Observable<AccountDeletionStatus> {
    return this.action<AccountDeletionStatus>('deletion/status', token);
  }
  cancelDeletion(token: string): Observable<AccountStatus> {
    return this.action<AccountStatus>('deletion/cancel', token);
  }
  favouritesCount(): Observable<number> {
    return this.http
      .get<{ total: number }>(`${this.base}/wishlist`, {
        params: new HttpParams()
          .set('state', 'active')
          .set('catalogue_only', true)
          .set('page', 1)
          .set('page_size', 1),
      })
      .pipe(map((response) => response.total));
  }
  private action<T>(path: string, token: string): Observable<T> {
    return this.auth.bootstrapCsrf().pipe(
      switchMap(() =>
        this.http.post<T>(
          `${this.base}/account/${path}`,
          { token },
          {
            context: new HttpContext().set(IGNORE_SESSION_EXPIRY, true),
          },
        ),
      ),
    );
  }
  errorMessage(error: unknown): string {
    const code = error instanceof HttpErrorResponse ? error.error?.detail?.code : undefined;
    switch (code) {
      case 'AUTH_CURRENT_PASSWORD_INVALID':
        return $localize`:@@accountCurrentPasswordInvalid:The current password is incorrect.`;
      case 'ACCOUNT_NAME_INVALID':
        return $localize`:@@accountNameInvalid:Enter a name of up to 100 characters without control characters.`;
      case 'ACCOUNT_EMAIL_INVALID':
        return $localize`:@@accountEmailInvalid:Enter a valid email address.`;
      case 'ACCOUNT_TOKEN_INVALID':
        return $localize`:@@accountActionLinkInvalid:This link is invalid or has already been used.`;
      case 'ACCOUNT_TOKEN_EXPIRED':
      case 'ACCOUNT_DELETION_EXPIRED':
        return $localize`:@@accountActionLinkExpired:This link has expired. Contact us if you need help.`;
      default:
        return this.auth.handleError(error);
    }
  }
}
