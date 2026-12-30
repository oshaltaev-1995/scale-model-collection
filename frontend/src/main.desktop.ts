import { DesktopApp } from './app/desktop/desktop-app';
import { desktopRuntimeAvailable } from './app/core/native-runtime.service';
import { bootstrapOffline } from './offline-app';

if (!desktopRuntimeAvailable()) throw Error('DESKTOP_RUNTIME_REQUIRED');
void bootstrapOffline(DesktopApp, false);
