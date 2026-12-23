import type { CanActivateFn, Routes } from '@angular/router';

export const staffPagesAvailable = true;

// Keep all administrative lazy imports in one web-only module.
export function staffRoutes({
  communityModeratorGuard,
  ownerAdminGuard,
  pendingChangesGuard,
  catalogueEditorPendingChangesGuard,
  catalogueItemWorkspaceGuard,
  authenticatedGuard,
  catalogueManagerGuard,
}: {
  communityModeratorGuard: CanActivateFn;
  ownerAdminGuard: CanActivateFn;
  pendingChangesGuard: typeof import('./app.routes').pendingChangesGuard;
  catalogueEditorPendingChangesGuard: typeof import('./ui/editor-unsaved-changes').catalogueEditorPendingChangesGuard;
  catalogueItemWorkspaceGuard: CanActivateFn;
  authenticatedGuard: CanActivateFn;
  catalogueManagerGuard: CanActivateFn;
}): Routes {
  return [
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
      canDeactivate: [pendingChangesGuard],
      loadComponent: () => import('./admin/admin-page').then((module) => module.AdminPage),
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
      path: 'catalogue/review',
      canActivate: [catalogueManagerGuard],
      loadComponent: () =>
        import('./catalogue/media-review-page').then((module) => module.CatalogueMediaReviewPage),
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
  ];
}
