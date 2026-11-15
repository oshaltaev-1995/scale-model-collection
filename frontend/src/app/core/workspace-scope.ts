import { inject, Injectable, InjectionToken } from '@angular/core';

export const DEMO_WORKSPACE = new InjectionToken<boolean>('DEMO_WORKSPACE');

export function isDemoPath(path: string): boolean {
  return /^(?:\/(?:en|ru))?\/demo(?:\/|[?#]|$)/u.test(path);
}

@Injectable({ providedIn: 'root' })
export class WorkspaceScope {
  readonly demo = inject(DEMO_WORKSPACE, { optional: true }) === true;

  // The synthetic collection-list key belongs only to demo navigation.
  collectorId(accountId?: string): string | undefined {
    return this.demo ? 'demo-workspace' : accountId;
  }

  path(path: string): string {
    return this.demo ? '/demo' + path : path;
  }

  link(path: string, ...segments: (string | number)[]): (string | number)[] {
    if (this.demo && path === '/catalogue/sections') {
      return [this.path('/catalogue')];
    }
    return [this.path(path), ...segments];
  }
}
