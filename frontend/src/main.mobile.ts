import { nativeRuntimeAvailable } from './app/core/native-runtime.service';
import { MobileApp } from './app/mobile/mobile-app';
import { bootstrapOffline } from './offline-app';

if (!nativeRuntimeAvailable()) throw Error('MOBILE_RUNTIME_REQUIRED');
void bootstrapOffline(MobileApp, true, [
  {
    path: 'settings',
    loadComponent: () => import('./app/mobile/settings-page').then((m) => m.MobileSettings),
  },
]);
