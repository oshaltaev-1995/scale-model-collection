import { DOCUMENT } from '@angular/common';
import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';

export const appLocaleInterceptor: HttpInterceptorFn = (request, next) => {
  if (!request.url.startsWith('/api/')) return next(request);
  const selected = request.headers.get('X-OMA-Locale');
  const explicitCatalogueLocale =
    /^\/api\/v1\/catalogue(?:\/|\?|$)/u.test(request.url) &&
    (selected === 'ru' || selected === 'en');
  const language = explicitCatalogueLocale
    ? selected
    : inject(DOCUMENT).documentElement.lang === 'ru'
      ? 'ru'
      : 'en';
  return next(request.clone({ setHeaders: { 'X-OMA-Locale': language } }));
};
