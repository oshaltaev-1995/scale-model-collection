import { inject } from '@angular/core';
import { CanActivateFn, CanDeactivateFn, CanMatchFn, Router, Routes } from '@angular/router';
import { catchError, map, of, shareReplay, switchMap } from 'rxjs';

import { previewRoutes } from './preview.routes';
import { staffRoutes } from './staff.routes';
import { AuthPage } from './auth/auth-page';
import { AuthService, SignOutNavigation } from './core/auth.service';
import { canAdministerSite } from './core/catalogue-access';
import {
  CATALOGUE_SECTION_KEYS,
  catalogueSectionKey,
  SARATOV_HISTORICAL_LINEAGE_GROUP,
} from './core/catalogue.service';
import { ProfileAccessService } from './core/profile-onboarding.service';
import { ModerationService } from './core/moderation.service';
import { RuntimeCapabilityService } from './core/runtime-capability.service';
import { isDeferredWebPath, ReleaseFeatures, safeReleaseReturnUrl } from './core/release-features';
import { LocalCollectionsPage } from './local-collections/local-collections-page';
import { catalogueEditorPendingChangesGuard } from './ui/editor-unsaved-changes';

export const guestOnlyGuard: CanActivateFn = (route) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  // Only an explicit menu action may end a session, after canDeactivate has accepted leaving.
  if (route.data?.['mode'] === 'login') {
    const navigation = router.currentNavigation();
    const request = navigation?.extras.info;
    if (request instanceof SignOutNavigation && auth.user()?.id === request.userId) {
      return auth.endSession().pipe(
        map(() => {
          if (router.currentNavigation() !== navigation && !auth.user()) {
            void router.navigate(['/login'], { replaceUrl: true });
          }
          return true;
        }),
        catchError(() => {
          request.failed = true;
          return of(false);
        }),
        // A subsequent click can cancel the navigation after the server accepted sign-out.
        shareReplay({ bufferSize: 1, refCount: false }),
      );
    }
  }
  return auth.ensureInitialized().pipe(map((user) => (user ? router.createUrlTree(['/']) : true)));
};

export const authenticatedGuard: CanActivateFn = (_route, state) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  return auth.ensureInitialized().pipe(
    map((user) =>
      user
        ? true
        : router.createUrlTree(['/login'], {
            queryParams: {
              returnUrl: safeReturnUrl(state.url),
              session: auth.initializationFailed?.() ? 'unavailable' : undefined,
            },
          }),
    ),
  );
};

function safeReturnUrl(value: string | null | undefined): string {
  return safeReleaseReturnUrl(value);
}

export const catalogueManagerGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  return auth
    .ensureInitialized()
    .pipe(
      map((user) =>
        canAdministerSite(user) ? true : router.createUrlTree(user ? ['/'] : ['/login']),
      ),
    );
};

const catalogueSectionRedirect: CanActivateFn = (route) => {
  const maker = route.queryParamMap.get('maker');
  const isHistoricalGroup =
    maker === SARATOV_HISTORICAL_LINEAGE_GROUP ||
    (!maker && route.queryParamMap.get('group') === SARATOV_HISTORICAL_LINEAGE_GROUP);
  const section = catalogueSectionKey(isHistoricalGroup ? 'saratov-lineage' : maker);
  if (!section) return true;
  const queryParams = { ...route.queryParams };
  if (!inject(ReleaseFeatures).personalCollectionsEnabled) {
    delete queryParams['ownership'];
    delete queryParams['addToCollection'];
  }
  if (
    section === 'soviet-factory-models' &&
    [
      'q',
      'brand',
      'series',
      'scale',
      'sort',
      'ownership',
      'page',
      'manufacturer',
      'addToCollection',
      'focusSearch',
    ].some((key) => Object.hasOwn(queryParams, key))
  ) {
    return inject(Router).createUrlTree(['/catalogue/search'], {
      queryParams: { ...queryParams, maker: section },
      fragment: route.fragment ?? undefined,
    });
  }

  delete queryParams['maker'];
  if (section === 'saratov-lineage') delete queryParams['group'];
  return inject(Router).createUrlTree(['/catalogue/sections', section], {
    queryParams,
    fragment: route.fragment ?? undefined,
  });
};

export const catalogueItemWorkspaceGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  return auth.ensureInitialized().pipe(
    map((user) => {
      const allowed = canAdministerSite(user);
      return allowed ? true : router.createUrlTree(user ? ['/'] : ['/login']);
    }),
  );
};

export const ownerAdminGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  return auth
    .ensureInitialized()
    .pipe(
      map((user) =>
        canAdministerSite(user) ? true : router.createUrlTree(user ? ['/'] : ['/login']),
      ),
    );
};

export const communityModerationGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const moderation = inject(ModerationService);
  const router = inject(Router);
  return auth.ensureInitialized().pipe(
    switchMap((user) => {
      if (!user) return of(router.createUrlTree(['/login']));
      return moderation.loadCapabilities().pipe(
        map((capabilities) =>
          capabilities.can_moderate_community ? true : router.createUrlTree(['/']),
        ),
        catchError(() => of(router.createUrlTree(['/']))),
      );
    }),
  );
};

export const messagingExchangeGuard: CanActivateFn = () => {
  const capabilities = inject(RuntimeCapabilityService);
  const router = inject(Router);
  return capabilities.load().pipe(map((enabled) => (enabled ? true : router.createUrlTree(['/']))));
};

interface PendingChangesComponent {
  canDeactivate(): boolean | Promise<boolean>;
}

export const pendingChangesGuard: CanDeactivateFn<PendingChangesComponent> = (component) =>
  component.canDeactivate();

export const communityNetworkGuard: CanActivateFn = () => {
  const capabilities = inject(RuntimeCapabilityService);
  const router = inject(Router);
  return capabilities
    .loadCommunity()
    .pipe(map((enabled) => (enabled ? true : router.createUrlTree(['/']))));
};

/** Community participation requires an active profile, including direct links.
 * Account recovery, owner profile settings and staff tools have their own rules. */
export const profileMemberGuard: CanActivateFn = () => {
  const router = inject(Router);
  const access = inject(ProfileAccessService);
  const unavailable = () => router.createUrlTree(['/profile']);
  return inject(AuthService)
    .ensureInitialized()
    .pipe(
      switchMap((user) => (user ? access.ensureLoaded() : of(false))),
      map((active) => active || unavailable()),
      catchError(() => of(unavailable())),
    );
};

/** Release availability precedes authentication and lazy legacy component loading. */
export const deferredWorkspaceGuard: CanMatchFn = (route, segments) =>
  inject(ReleaseFeatures).legacyWorkspaceEnabled
    ? true
    : inject(Router).createUrlTree([
        route.path === 'demo' && segments.length === 1 ? '/' : '/unavailable',
      ]);

export const legacyHomeGuard: CanMatchFn = () =>
  inject(ReleaseFeatures).legacyWorkspaceEnabled ? true : inject(Router).createUrlTree(['/']);

const deferredWebPrefixGuard: CanMatchFn = () =>
  inject(ReleaseFeatures).legacyWorkspaceEnabled
    ? false
    : inject(Router).createUrlTree(['/unavailable']);

const configuredRoutes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    loadComponent: () => import('./discovery/home-page').then((module) => module.DiscoveryHomePage),
  },
  {
    path: 'demo',
    children: [
      { path: '', pathMatch: 'full', redirectTo: '/' },
      { path: '**', redirectTo: '/unavailable' },
    ],
  },
  { path: 'login', component: AuthPage, canActivate: [guestOnlyGuard], data: { mode: 'login' } },
  {
    path: 'register',
    component: AuthPage,
    canActivate: [guestOnlyGuard],
    data: { mode: 'register' },
  },
  {
    path: 'verify-email',
    component: AuthPage,
    canActivate: [guestOnlyGuard],
    data: { mode: 'verify' },
  },
  {
    path: 'forgot-password',
    component: AuthPage,
    canActivate: [guestOnlyGuard],
    data: { mode: 'forgot' },
  },
  {
    path: 'reset-password',
    component: AuthPage,
    canActivate: [guestOnlyGuard],
    data: { mode: 'reset' },
  },
  {
    path: 'terms',
    loadComponent: () => import('./legal/legal-page').then((module) => module.LegalPage),
    data: { document: 'terms' },
  },
  {
    path: 'privacy-policy',
    loadComponent: () => import('./legal/legal-page').then((module) => module.LegalPage),
    data: { document: 'privacy' },
  },
  {
    path: 'community-guidelines',
    loadComponent: () => import('./legal/legal-page').then((module) => module.LegalPage),
    data: { document: 'community' },
  },
  {
    path: 'contacts',
    loadComponent: () => import('./legal/legal-page').then((module) => module.LegalPage),
    data: { document: 'contacts' },
  },
  {
    path: 'support-project',
    loadComponent: () =>
      import('./support/support-project-page').then((module) => module.SupportProjectPage),
  },
  {
    path: 'account/confirm-email',
    loadComponent: () =>
      import('./account/account-action-page').then((module) => module.AccountActionPage),
    data: { mode: 'confirm-email' },
  },
  {
    path: 'account/recover',
    loadComponent: () =>
      import('./account/account-action-page').then((module) => module.AccountActionPage),
    data: { mode: 'recover' },
  },
  {
    path: 'account',
    canActivate: [authenticatedGuard],
    canDeactivate: [catalogueEditorPendingChangesGuard],
    loadComponent: () => import('./account/account-page').then((module) => module.AccountPage),
  },
  ...previewRoutes({
    authenticatedGuard,
    communityNetworkGuard,
    profileMemberGuard,
    messagingExchangeGuard,
    pendingChangesGuard,
    communityModerationGuard,
  }),
  ...staffRoutes({
    ownerAdminGuard,
    pendingChangesGuard,
    catalogueEditorPendingChangesGuard,
    catalogueItemWorkspaceGuard,
    authenticatedGuard,
    catalogueManagerGuard,
  }),
  {
    path: 'home',
    canMatch: [legacyHomeGuard],
    loadComponent: () => import('./daily/home-page').then((module) => module.HomePage),
  },
  {
    path: 'getting-started',
    canActivate: [authenticatedGuard],
    loadComponent: () =>
      import('./onboarding/onboarding-page').then((module) => module.OnboardingPage),
  },
  {
    path: 'collections/local',
    component: LocalCollectionsPage,
  },
  {
    path: 'collections/new',
    canActivate: [authenticatedGuard],
    canDeactivate: [pendingChangesGuard],
    loadComponent: () => import('./shelf/shelf-model-page').then((m) => m.ShelfModelPage),
  },
  {
    path: 'collections/models/:itemId',
    canActivate: [authenticatedGuard],
    canDeactivate: [pendingChangesGuard],
    loadComponent: () => import('./shelf/shelf-model-page').then((m) => m.ShelfModelPage),
  },
  {
    path: 'collections',
    pathMatch: 'full',
    canMatch: [() => !inject(ReleaseFeatures).legacyWorkspaceEnabled],
    canActivate: [authenticatedGuard],
    loadComponent: () => import('./shelf/shelf-page').then((m) => m.ShelfPage),
  },
  {
    path: 'collections',
    pathMatch: 'full',
    canMatch: [() => inject(ReleaseFeatures).legacyWorkspaceEnabled],
    loadComponent: () =>
      import('./collections/collections-page').then((module) => module.CollectionsPage),
  },
  {
    path: 'wishlist',
    canActivate: [authenticatedGuard],
    loadComponent: () => import('./wishlist/wishlist-page').then((module) => module.WishlistPage),
  },
  {
    path: 'transfers',
    loadComponent: () =>
      import('./transfers/transfers-page').then((module) => module.TransfersPage),
  },
  {
    path: 'analytics',
    loadComponent: () =>
      import('./analytics/analytics-page').then((module) => module.AnalyticsPage),
  },
  {
    path: 'catalogue',
    pathMatch: 'full',
    canActivate: [catalogueSectionRedirect],
    runGuardsAndResolvers: 'paramsOrQueryParamsChange',
    loadComponent: () =>
      import('./catalogue/catalogue-page').then((module) => module.CataloguePage),
  },
  ...CATALOGUE_SECTION_KEYS.map((sectionKey) => ({
    path: `catalogue/sections/${sectionKey}`,
    data: { sectionKey },
    loadComponent: () =>
      sectionKey === 'soviet-factory-models'
        ? import('./catalogue/manufacturer-group-page').then(
            (module) => module.CatalogueManufacturerGroupPage,
          )
        : import('./catalogue/catalogue-page').then((module) => module.CataloguePage),
  })),
  {
    path: 'catalogue/search',
    data: { catalogueSearch: true },
    loadComponent: () =>
      import('./catalogue/catalogue-page').then((module) => module.CataloguePage),
  },
  {
    path: 'catalogue/items/:catalogueItemId/guide',
    canDeactivate: [catalogueEditorPendingChangesGuard],
    loadComponent: () =>
      import('./catalogue/catalogue-guide-page').then((module) => module.CatalogueGuidePage),
  },
  {
    path: 'catalogue/items/:catalogueItemId',
    loadComponent: () =>
      import('./catalogue/catalogue-detail-page').then((module) => module.CatalogueDetailPage),
  },
  {
    path: 'catalogue/manufacturers/:manufacturerId',
    loadComponent: () =>
      import('./catalogue/manufacturer-page').then((module) => module.CatalogueManufacturerPage),
  },
  {
    path: 'catalogue/series/:seriesId',
    loadComponent: () =>
      import('./catalogue/series-page').then((module) => module.CatalogueSeriesPage),
  },
  {
    path: 'items/:itemId',
    canDeactivate: [pendingChangesGuard],
    loadComponent: () => import('./collections/item-page').then((module) => module.ItemPage),
  },
  {
    path: 'unavailable',
    loadComponent: () =>
      import('./unavailable/unavailable-page').then((module) => module.UnavailablePage),
  },
  // Preserve a useful destination for old links beneath deferred sections too.
  ...[
    'apps',
    'getting-started',
    'collections',
    'items',
    'transfers',
    'analytics',
    'profile',
    'privacy',
    'feed',
    'following',
    'followers',
    'collectors',
    'saved',
    'community',
    'messages',
    'notifications',
    'moderation',
    's',
    'u',
    'catalogue/contributions',
    'catalogue/media',
    'catalogue/media-review',
    'catalogue/duplicates',
    'catalogue/logos',
  ].map((path) => ({
    path,
    canMatch: [deferredWebPrefixGuard],
    children: [
      {
        path: '**',
        loadComponent: () =>
          import('./unavailable/unavailable-page').then((module) => module.UnavailablePage),
      },
    ],
  })),
  {
    path: '**',
    loadComponent: () => import('./not-found/not-found-page').then((module) => module.NotFoundPage),
  },
];

export const routes: Routes = configuredRoutes.map((route) =>
  route.path && route.path !== 'home' && isDeferredWebPath(`/${route.path}`)
    ? { ...route, canMatch: [deferredWorkspaceGuard, ...(route.canMatch ?? [])] }
    : route,
);
