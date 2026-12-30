import { InjectionToken } from '@angular/core';

// UI configuration only. Storage selection stays with NativeRuntimeService.
export const MOBILE_WORKSPACE = new InjectionToken<boolean>('Mobile workspace', {
  factory: () => false,
});
