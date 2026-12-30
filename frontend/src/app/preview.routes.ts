import type { CanActivateFn, Routes } from '@angular/router';

// This module is replaced before the release bundler follows any of these imports.
export function previewRoutes({
  authenticatedGuard,
  communityNetworkGuard,
  profileMemberGuard,
  messagingExchangeGuard,
  pendingChangesGuard,
  communityModerationGuard,
}: {
  authenticatedGuard: CanActivateFn;
  communityNetworkGuard: CanActivateFn;
  profileMemberGuard: CanActivateFn;
  messagingExchangeGuard: CanActivateFn;
  pendingChangesGuard: typeof import('./app.routes').pendingChangesGuard;
  communityModerationGuard: CanActivateFn;
}): Routes {
  return [
    {
      path: 'apps',
      loadComponent: () => import('./apps/apps-page').then((module) => module.AppsPage),
    },
    {
      path: 'profile',
      canDeactivate: [pendingChangesGuard],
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
      canActivate: [authenticatedGuard, communityNetworkGuard, profileMemberGuard],
      loadComponent: () =>
        import('./community/community-page').then((module) => module.CommunityPage),
    },
    {
      path: 'community/posts/:postId',
      canActivate: [authenticatedGuard, communityNetworkGuard, profileMemberGuard],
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
      canActivate: [authenticatedGuard, profileMemberGuard],
      loadComponent: () =>
        import('./following/following-page').then((module) => module.FollowingPage),
    },
    {
      path: 'followers',
      canActivate: [authenticatedGuard, profileMemberGuard],
      loadComponent: () =>
        import('./followers/followers-page').then((module) => module.FollowersPage),
    },
    {
      path: 'collectors',
      canActivate: [authenticatedGuard, communityNetworkGuard, profileMemberGuard],
      loadComponent: () =>
        import('./collectors/collector-directory-page').then(
          (module) => module.CollectorDirectoryPageComponent,
        ),
    },
    {
      path: 'saved',
      canActivate: [authenticatedGuard, profileMemberGuard],
      loadComponent: () => import('./saved/saved-page').then((module) => module.SavedPage),
    },
    {
      path: 'messages',
      canActivate: [authenticatedGuard, messagingExchangeGuard, profileMemberGuard],
      loadComponent: () => import('./messages/messages-page').then((module) => module.MessagesPage),
    },
    {
      path: 'messages/:conversationId',
      canActivate: [authenticatedGuard, messagingExchangeGuard, profileMemberGuard],
      loadComponent: () => import('./messages/messages-page').then((module) => module.MessagesPage),
    },
    {
      path: 'notifications/preferences',
      canActivate: [authenticatedGuard, profileMemberGuard],
      loadComponent: () =>
        import('./notification-preferences/notification-preferences-page').then(
          (module) => module.NotificationPreferencesPage,
        ),
    },
    {
      path: 'notifications',
      canActivate: [authenticatedGuard, profileMemberGuard],
      loadComponent: () =>
        import('./notifications/notifications-page').then((module) => module.NotificationsPage),
    },
    {
      path: 's/:token',
      loadComponent: () =>
        import('./share/shared-resource-page').then((module) => module.SharedResourcePage),
    },
    {
      path: 'u/:handle/collections/:collectionSlug',
      canActivate: [authenticatedGuard, profileMemberGuard],
      loadComponent: () =>
        import('./public-collections/public-collection-page').then(
          (module) => module.PublicCollectionPage,
        ),
    },
    {
      path: 'u/:handle/items/:publicItemId',
      canActivate: [authenticatedGuard, profileMemberGuard],
      loadComponent: () =>
        import('./public-collections/public-item-page').then((module) => module.PublicItemPage),
    },
    {
      path: 'u/:handle',
      canActivate: [authenticatedGuard, profileMemberGuard],
      loadComponent: () =>
        import('./profile/public-profile-page').then((module) => module.PublicProfilePage),
    },
    {
      path: 'moderation',
      canActivate: [communityModerationGuard],
      loadComponent: () =>
        import('./moderation/moderation-page').then((module) => module.ModerationPage),
    },
  ];
}
