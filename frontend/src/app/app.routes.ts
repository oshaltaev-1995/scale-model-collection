import { Routes } from '@angular/router';

import { AuthPage } from './auth/auth-page';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'login' },
  { path: 'login', component: AuthPage, data: { mode: 'login' } },
  { path: 'register', component: AuthPage, data: { mode: 'register' } },
  { path: 'verify-email', component: AuthPage, data: { mode: 'verify' } },
  { path: 'forgot-password', component: AuthPage, data: { mode: 'forgot' } },
  { path: 'reset-password', component: AuthPage, data: { mode: 'reset' } },
  {
    path: 'account',
    loadComponent: () => import('./auth/account-page').then((module) => module.AccountPage),
  },
  {
    path: 'home',
    loadComponent: () => import('./daily/home-page').then((module) => module.HomePage),
  },
  {
    path: 'collections',
    loadComponent: () =>
      import('./collections/collections-page').then((module) => module.CollectionsPage),
  },
  {
    path: 'wishlist',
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
    path: 'items/:itemId',
    loadComponent: () => import('./collections/item-page').then((module) => module.ItemPage),
  },
  { path: '**', redirectTo: 'login' },
];
