import {
  HttpContextToken,
  HttpErrorResponse,
  HttpInterceptorFn,
  HttpXsrfTokenExtractor,
} from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError } from 'rxjs';

import { AuthService } from './auth.service';

const guestAuthEndpoints = [
  '/auth/csrf',
  '/auth/me',
  '/auth/login',
  '/auth/register',
  '/auth/verify-email',
  '/auth/resend-verification',
  '/auth/request-password-reset',
  '/auth/reset-password',
];

/** Optional shell data may fail without invalidating an otherwise usable authenticated view. */
export const IGNORE_SESSION_EXPIRY = new HttpContextToken<boolean>(() => false);
const CSRF_REFRESH_ATTEMPTED = new HttpContextToken<boolean>(() => false);

function isGuestAuthRequest(url: string): boolean {
  return guestAuthEndpoints.some((endpoint) => url.endsWith(endpoint));
}

function isCsrfRejection(error: HttpErrorResponse): boolean {
  return error.status === 403 && error.error?.detail?.code === 'AUTH_CSRF_INVALID';
}

function isUnsafeApiRequest(method: string, url: string): boolean {
  return !['GET', 'HEAD', 'OPTIONS'].includes(method.toUpperCase()) && url.startsWith('/api/');
}

export const authSessionInterceptor: HttpInterceptorFn = (request, next) => {
  const auth = inject(AuthService);
  const xsrf = inject(HttpXsrfTokenExtractor);
  return next(request).pipe(
    catchError((error: unknown) => {
      if (
        error instanceof HttpErrorResponse &&
        isCsrfRejection(error) &&
        isUnsafeApiRequest(request.method, request.url) &&
        !request.context.get(CSRF_REFRESH_ATTEMPTED)
      ) {
        return auth.bootstrapCsrf().pipe(
          catchError(() => throwError(() => error)),
          switchMap(() => {
            const token = xsrf.getToken();
            const retried = request.clone({
              context: request.context.set(CSRF_REFRESH_ATTEMPTED, true),
              ...(token ? { setHeaders: { 'X-XSRF-TOKEN': token } } : {}),
            });
            return next(retried);
          }),
        );
      }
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
