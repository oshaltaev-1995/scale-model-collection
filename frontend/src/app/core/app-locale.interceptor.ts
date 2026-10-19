import { DOCUMENT } from '@angular/common';
import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';

export const appLocaleInterceptor: HttpInterceptorFn = (request, next) => {
  if (!request.url.startsWith('/api/')) return next(request);
  const language = inject(DOCUMENT).documentElement.lang === 'ru' ? 'ru' : 'en';
  return next(request.clone({ setHeaders: { 'X-OMA-Locale': language } }));
};
