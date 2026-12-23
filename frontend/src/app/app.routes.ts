import { inject } from '@angular/core';
import { CanActivateFn, CanDeactivateFn, CanMatchFn, Router, Routes } from '@angular/router';
import { catchError, map, of, switchMap } from 'rxjs';

import { AuthPage } from './auth/auth-page';
import { AuthService } from './core/auth.service';
import { canManageCatalogue } from './core/catalogue-access';
import {
  CATALOGUE_SECTION_KEYS,
  catalogueSectionKey,
  SARATOV_HISTORICAL_LINEAGE_GROUP,
} from './core/catalogue.service';
import { ModerationService } from './core/moderation.service';
import { RuntimeCapabilityService } from './core/runtime-capability.service';
import { isDeferredWebPath, ReleaseFeatures, safeReleaseReturnUrl } from './core/release-features';
import { LocalCollectionsPage } from './local-collections/local-collections-page';
import { catalogueEditorPendingChangesGuard } from './ui/editor-unsaved-changes';

export const guestOnlyGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);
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
        canManageCatalogue(user) ? true : router.createUrlTree(user ? ['/'] : ['/login']),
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
      const allowed = Boolean(user?.is_owner_admin);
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
        user?.is_owner_admin ? true : router.createUrlTree(user ? ['/'] : ['/login']),
      ),
    );
};

export const communityModeratorGuard: CanActivateFn = () => {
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
    loadChildren: () => import('./demo/demo.routes').then((module) => module.demoRoutes),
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
    path: 'apps',
    loadComponent: () => import('./apps/apps-page').then((module) => module.AppsPage),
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
  {
    path: 'profile',
    canActivate: [authenticatedGuard],
    loadComponent: () => import('./profile/profile-page').then((module) => module.ProfilePage),
  },
  {
    path: 'privacy',
    canActivate: [authenticatedGuard],
    loadComponent: () => import('./privacy/privacy-page').then((module) => module.PrivacyPage),
  },
  {
    path: 'community',
    canActivate: [authenticatedGuard, communityNetworkGuard],
    loadComponent: () =>
      import('./community/community-page').then((module) => module.CommunityPage),
  },
  {
    path: 'community/posts/:postId',
    canActivate: [communityNetworkGuard],
    loadComponent: () =>
      import('./community/community-detail-page').then((module) => module.CommunityDetailPage),
  },
  {
    path: 'feed',
    canActivate: [authenticatedGuard],
    loadComponent: () => import('./feed/feed-page').then((module) => module.FeedPage),
  },
  {
    path: 'following',
    canActivate: [authenticatedGuard],
    loadComponent: () =>
      import('./following/following-page').then((module) => module.FollowingPage),
  },
  {
    path: 'followers',
    canActivate: [authenticatedGuard],
    loadComponent: () =>
      import('./followers/followers-page').then((module) => module.FollowersPage),
  },
  {
    path: 'collectors',
    canActivate: [authenticatedGuard],
    loadComponent: () =>
      import('./collectors/collector-directory-page').then(
        (module) => module.CollectorDirectoryPageComponent,
      ),
  },
  {
    path: 'saved',
    canActivate: [authenticatedGuard],
    loadComponent: () => import('./saved/saved-page').then((module) => module.SavedPage),
  },
  {
    path: 'messages',
    canActivate: [authenticatedGuard, messagingExchangeGuard],
    loadComponent: () => import('./messages/messages-page').then((module) => module.MessagesPage),
  },
  {
    path: 'messages/:conversationId',
    canActivate: [authenticatedGuard, messagingExchangeGuard],
    loadComponent: () => import('./messages/messages-page').then((module) => module.MessagesPage),
  },
  {
    path: 'notifications/preferences',
    canActivate: [authenticatedGuard],
    loadComponent: () =>
      import('./notification-preferences/notification-preferences-page').then(
        (module) => module.NotificationPreferencesPage,
      ),
  },
  {
    path: 'notifications',
    canActivate: [authenticatedGuard],
    loadComponent: () =>
      import('./notifications/notifications-page').then((module) => module.NotificationsPage),
  },
  {
    path: 'moderation',
    canActivate: [communityModeratorGuard],
    loadComponent: () =>
      import('./moderation/moderation-page').then((module) => module.ModerationPage),
  },
  {
    path: 'admin/catalogue-archive',
    canActivate: [ownerAdminGuard],
    loadComponent: () =>
      import('./catalogue/catalogue-archive-page').then((module) => module.CatalogueArchivePage),
  },
  {
    path: 'admin',
    canActivate: [ownerAdminGuard],
    loadComponent: () => import('./admin/admin-page').then((module) => module.AdminPage),
  },
  {
    path: 's/:token',
    loadComponent: () =>
      import('./share/shared-resource-page').then((module) => module.SharedResourcePage),
  },
  {
    path: 'u/:handle/collections/:collectionSlug',
    loadComponent: () =>
      import('./public-collections/public-collection-page').then(
        (module) => module.PublicCollectionPage,
      ),
  },
  {
    path: 'u/:handle/items/:publicItemId',
    loadComponent: () =>
      import('./public-collections/public-item-page').then((module) => module.PublicItemPage),
  },
  {
    path: 'u/:handle',
    loadComponent: () =>
      import('./profile/public-profile-page').then((module) => module.PublicProfilePage),
  },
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
    path: 'collections',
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
    path: 'catalogue/manage/items/:catalogueItemId',
    canActivate: [catalogueItemWorkspaceGuard],
    canDeactivate: [catalogueEditorPendingChangesGuard],
    runGuardsAndResolvers: 'paramsOrQueryParamsChange',
    loadComponent: () =>
      import('./catalogue/catalogue-item-workspace-page').then(
        (module) => module.CatalogueItemWorkspacePage,
      ),
  },
  {
    path: 'catalogue/manage',
    canActivate: [ownerAdminGuard],
    canDeactivate: [catalogueEditorPendingChangesGuard],
    runGuardsAndResolvers: 'paramsOrQueryParamsChange',
    loadComponent: () =>
      import('./catalogue/catalogue-manage-page').then((module) => module.CatalogueManagePage),
  },
  {
    path: 'catalogue/logos',
    canActivate: [ownerAdminGuard],
    canDeactivate: [catalogueEditorPendingChangesGuard],
    runGuardsAndResolvers: 'paramsOrQueryParamsChange',
    loadComponent: () =>
      import('./catalogue/catalogue-logo-page').then((module) => module.CatalogueLogoPage),
  },
  {
    path: 'catalogue/contributions',
    canActivate: [authenticatedGuard],
    loadComponent: () =>
      import('./catalogue/contributions-page').then((module) => module.ContributionsPage),
  },
  {
    path: 'catalogue/media',
    canActivate: [ownerAdminGuard],
    loadComponent: () =>
      import('./catalogue/media-page').then((module) => module.CatalogueMediaPage),
  },
  {
    path: 'catalogue/media-review',
    canActivate: [catalogueManagerGuard],
    loadComponent: () =>
      import('./catalogue/media-review-page').then((module) => module.CatalogueMediaReviewPage),
  },
  {
    path: 'catalogue/duplicates',
    canActivate: [catalogueManagerGuard],
    loadComponent: () =>
      import('./catalogue/duplicate-review-page').then((module) => module.DuplicateReviewPage),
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
    'demo',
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
    'apps',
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
