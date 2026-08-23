import { Routes } from '@angular/router';

import { AccountPage } from './auth/account-page';
import { AuthPage } from './auth/auth-page';
import { CollectionsPage } from './collections/collections-page';
import { ItemPage } from './collections/item-page';
import { HomePage } from './daily/home-page';
import { WishlistPage } from './wishlist/wishlist-page';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'login' },
  { path: 'login', component: AuthPage, data: { mode: 'login' } },
  { path: 'register', component: AuthPage, data: { mode: 'register' } },
  { path: 'verify-email', component: AuthPage, data: { mode: 'verify' } },
  { path: 'forgot-password', component: AuthPage, data: { mode: 'forgot' } },
  { path: 'reset-password', component: AuthPage, data: { mode: 'reset' } },
  { path: 'account', component: AccountPage },
  { path: 'home', component: HomePage },
  { path: 'collections', component: CollectionsPage },
  { path: 'wishlist', component: WishlistPage },
  {
    path: 'transfers',
    loadComponent: () =>
      import('./transfers/transfers-page').then((module) => module.TransfersPage),
  },
  { path: 'items/:itemId', component: ItemPage },
  { path: '**', redirectTo: 'login' },
];
