import { Routes } from '@angular/router';

import { AccountPage } from './auth/account-page';
import { AuthPage } from './auth/auth-page';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'login' },
  { path: 'login', component: AuthPage, data: { mode: 'login' } },
  { path: 'register', component: AuthPage, data: { mode: 'register' } },
  { path: 'verify-email', component: AuthPage, data: { mode: 'verify' } },
  { path: 'forgot-password', component: AuthPage, data: { mode: 'forgot' } },
  { path: 'reset-password', component: AuthPage, data: { mode: 'reset' } },
  { path: 'account', component: AccountPage },
  { path: '**', redirectTo: 'login' },
];
