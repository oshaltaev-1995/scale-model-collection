import { HttpContextToken, HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, throwError } from 'rxjs';

import { AuthService } from './auth.service';

const guestAuthEndpoints = [
  '/auth/csrf',
  '/auth/login',
  '/auth/register',
  '/auth/verify-email',
  '/auth/resend-verification',
  '/auth/request-password-reset',
  '/auth/reset-password',
];

/** Optional shell data may fail without invalidating an otherwise usable authenticated view. */
export const IGNORE_SESSION_EXPIRY = new HttpContextToken<boolean>(() => false);

function isGuestAuthRequest(url: string): boolean {
  return guestAuthEndpoints.some((endpoint) => url.endsWith(endpoint));
}

export const authSessionInterceptor: HttpInterceptorFn = (request, next) => {
  const auth = inject(AuthService);
  return next(request).pipe(
    catchError((error: unknown) => {
      if (
        error instanceof HttpErrorResponse &&
        error.status === 401 &&
        !request.context.get(IGNORE_SESSION_EXPIRY) &&
        !isGuestAuthRequest(request.url)
      ) {
        auth.expireSession();
      }
      return throwError(() => error);
    }),
  );
};
