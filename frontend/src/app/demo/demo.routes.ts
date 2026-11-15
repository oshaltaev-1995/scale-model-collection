import { provideHttpClient, withInterceptors, withNoXsrfProtection } from '@angular/common/http';
import { Routes } from '@angular/router';

import { AnalyticsService } from '../core/analytics.service';
import { CatalogueService } from '../core/catalogue.service';
import { CollectionService } from '../core/collection.service';
import { CollectionReturnContextService } from '../core/collection-return-context.service';
import { DEMO_WORKSPACE, WorkspaceScope } from '../core/workspace-scope';
import { demoHttpInterceptor } from './demo-http';
import { DemoShell } from './demo-shell';
import { DemoStateStore } from './demo-state';

export const demoRoutes: Routes = [
  {
    path: '',
    component: DemoShell,
    providers: [
      { provide: DEMO_WORKSPACE, useValue: true },
      WorkspaceScope,
      CollectionReturnContextService,
      CollectionService,
      CatalogueService,
      AnalyticsService,
      DemoStateStore,
      provideHttpClient(withNoXsrfProtection(), withInterceptors([demoHttpInterceptor])),
    ],
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'collections' },
      {
        path: 'collections',
        loadComponent: () =>
          import('../collections/collections-page').then((module) => module.CollectionsPage),
      },
      {
        path: 'items/:itemId',
        canDeactivate: [
          (component: { canDeactivate(): boolean | Promise<boolean> }) => component.canDeactivate(),
        ],
        loadComponent: () => import('../collections/item-page').then((module) => module.ItemPage),
      },
      {
        path: 'catalogue',
        pathMatch: 'full',
        loadComponent: () =>
          import('../catalogue/catalogue-page').then((module) => module.CataloguePage),
      },
      {
        path: 'catalogue/items/:catalogueItemId',
        loadComponent: () =>
          import('../catalogue/catalogue-detail-page').then((module) => module.CatalogueDetailPage),
      },
      {
        path: 'catalogue/manufacturers/:manufacturerId',
        loadComponent: () =>
          import('../catalogue/manufacturer-page').then(
            (module) => module.CatalogueManufacturerPage,
          ),
      },
      {
        path: 'catalogue/series/:seriesId',
        loadComponent: () =>
          import('../catalogue/series-page').then((module) => module.CatalogueSeriesPage),
      },
      {
        path: 'wishlist',
        loadComponent: () =>
          import('../wishlist/wishlist-page').then((module) => module.WishlistPage),
      },
      {
        path: 'analytics',
        loadComponent: () =>
          import('../analytics/analytics-page').then((module) => module.AnalyticsPage),
      },
      { path: '**', redirectTo: 'collections' },
    ],
  },
];
