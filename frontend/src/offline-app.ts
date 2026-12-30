/// <reference types="@angular/localize" />
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { bootstrapApplication } from '@angular/platform-browser';
import {
  provideRouter,
  Routes,
  withHashLocation,
  withInMemoryScrolling,
  withRouterConfig,
} from '@angular/router';
import { throwError } from 'rxjs';
import { API_BASE_URL } from './app/core/api-base-url';
import { AuthService } from './app/core/auth.service';
import { CATALOGUE_SECTION_KEYS, CatalogueService } from './app/core/catalogue.service';
import { CollectionService } from './app/core/collection.service';
import { ReleaseFeatures } from './app/core/release-features';
import { CollectionSync } from './app/core/collection-sync.service';
import { NativeConnection } from './app/core/native-connection';
import { DesktopWorkspace } from './app/desktop/workspace';
import { DesktopCatalogue } from './app/desktop/catalogue';
import { DesktopCollection } from './app/desktop/collection';
import type { Type } from '@angular/core';
import { MOBILE_WORKSPACE } from './app/mobile/mobile-mode';

const catalogue = () => import('./app/catalogue/catalogue-page').then((m) => m.CataloguePage);
const model = () => import('./app/shelf/shelf-model-page').then((m) => m.ShelfModelPage);
const canDeactivate = [
  (c: { canDeactivate: () => boolean | Promise<boolean> }) => c.canDeactivate(),
];
const routes: Routes = [
  {
    path: 'settings/account',
    loadComponent: () => import('./app/mobile/mobile-account').then((m) => m.MobileAccount),
  },
  { path: 'collections/local', redirectTo: 'collections', pathMatch: 'full' },
  {
    path: 'collections',
    loadComponent: () => import('./app/shelf/shelf-page').then((m) => m.ShelfPage),
  },
  { path: 'collections/new', loadComponent: model, canDeactivate },
  { path: 'collections/models/:itemId', loadComponent: model, canDeactivate },
  {
    path: 'library',
    loadComponent: () => import('./app/desktop/library-page').then((m) => m.LibraryPage),
  },
  { path: 'catalogue', loadComponent: catalogue },
  { path: 'catalogue/search', data: { catalogueSearch: true }, loadComponent: catalogue },
  ...CATALOGUE_SECTION_KEYS.map((sectionKey) => ({
    path: 'catalogue/sections/' + sectionKey,
    data: { sectionKey },
    loadComponent:
      sectionKey === 'soviet-factory-models'
        ? () =>
            import('./app/catalogue/manufacturer-group-page').then(
              (m) => m.CatalogueManufacturerGroupPage,
            )
        : catalogue,
  })),
  {
    path: 'catalogue/items/:catalogueItemId/guide',
    data: { offlineGuide: true },
    loadComponent: () =>
      import('./app/catalogue/catalogue-guide-page').then((m) => m.CatalogueGuidePage),
  },
  {
    path: 'catalogue/items/:catalogueItemId',
    data: { offlineGuide: true },
    loadComponent: () =>
      import('./app/catalogue/catalogue-detail-page').then((m) => m.CatalogueDetailPage),
  },
  {
    path: 'catalogue/manufacturers/:manufacturerId',
    loadComponent: () =>
      import('./app/catalogue/manufacturer-page').then((m) => m.CatalogueManufacturerPage),
  },
  {
    path: 'catalogue/series/:seriesId',
    loadComponent: () => import('./app/catalogue/series-page').then((m) => m.CatalogueSeriesPage),
  },
  {
    path: 'wishlist',
    loadComponent: () => import('./app/wishlist/wishlist-page').then((m) => m.WishlistPage),
  },
];

export function bootstrapOffline(root: Type<unknown>, mobile: boolean, extraRoutes: Routes = []) {
  if (mobile) document.documentElement.classList.add('oma-handheld');
  return bootstrapApplication(root, {
    providers: [
      { provide: MOBILE_WORKSPACE, useValue: mobile },
      provideRouter(
        [...routes, ...extraRoutes, { path: '**', redirectTo: 'collections' }],
        // Staying in an editor after Back must preserve the previous history entry.
        withRouterConfig({ canceledNavigationResolution: 'computed' }),
        withHashLocation(),
        withInMemoryScrolling({
          anchorScrolling: 'disabled',
          scrollPositionRestoration: 'disabled',
        }),
      ),
      provideHttpClient(
        withInterceptors([() => throwError(() => Error('DESKTOP_NETWORK_DISABLED'))]),
      ),
      { provide: API_BASE_URL, useValue: '/offline-disabled' },
      DesktopWorkspace,
      CollectionSync,
      NativeConnection,
      DesktopCollection,
      DesktopCatalogue,
      { provide: AuthService, useExisting: DesktopWorkspace },
      { provide: CatalogueService, useExisting: DesktopCatalogue },
      { provide: CollectionService, useExisting: DesktopCollection },
      {
        provide: ReleaseFeatures,
        useValue: {
          personalCollectionsEnabled: false,
          legacyWorkspaceEnabled: false,
          socialEnabled: false,
          exchangeEnabled: false,
        },
      },
    ],
  }).catch((err) => console.error(err));
}
