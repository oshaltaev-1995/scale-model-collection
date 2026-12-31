import { provideHttpClient, withInterceptors, withXsrfConfiguration } from '@angular/common/http';
import {
  ApplicationConfig,
  isDevMode,
  provideAppInitializer,
  provideBrowserGlobalErrorListeners,
} from '@angular/core';
import {
  provideRouter,
  withHashLocation,
  withInMemoryScrolling,
  withRouterConfig,
} from '@angular/router';
import { provideServiceWorker } from '@angular/service-worker';

import { API_BASE_URL } from './core/api-base-url';
import { appLocaleInterceptor } from './core/app-locale.interceptor';
import { authSessionInterceptor } from './core/auth-session.interceptor';
import { nativeRuntimeAvailable } from './core/native-runtime.service';
import { startPageSeo } from './core/page-seo';
import {
  OZON_SUPPORT_PROJECT_CHANNEL,
  SUPPORT_PROJECT_CHANNEL,
} from './core/support-project-channel';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideAppInitializer(startPageSeo),
    provideHttpClient(
      withXsrfConfiguration({ cookieName: 'XSRF-TOKEN', headerName: 'X-XSRF-TOKEN' }),
      withInterceptors([appLocaleInterceptor, authSessionInterceptor]),
    ),
    provideRouter(
      routes,
      // Staying in an editor after Back must preserve the previous history entry.
      withRouterConfig({ canceledNavigationResolution: 'computed' }),
      withInMemoryScrolling({
        anchorScrolling: 'disabled',
        scrollPositionRestoration: 'disabled',
      }),
      ...(nativeRuntimeAvailable() ? [withHashLocation()] : []),
    ),
    // Refresh installed workers that still have the pre-analytics connect-src policy.
    provideServiceWorker('ngsw-worker.js?v=2', {
      enabled: !isDevMode() && !nativeRuntimeAvailable(),
      registrationStrategy: 'registerWhenStable:30000',
    }),
    { provide: API_BASE_URL, useValue: '/api/v1' },
    { provide: SUPPORT_PROJECT_CHANNEL, useValue: OZON_SUPPORT_PROJECT_CHANNEL },
  ],
};
