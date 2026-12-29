import { DOCUMENT, ViewportScroller } from '@angular/common';
import { inject, Injectable } from '@angular/core';
import {
  NavigationEnd,
  NavigationStart,
  NavigationSkipped,
  NavigationSkippedCode,
  Router,
  Scroll,
} from '@angular/router';
import { filter, Subscription } from 'rxjs';

const RETRY_INTERVAL_MS = 25;
const RETRY_LIMIT = 80;
const STICKY_HEADER_GAP_PX = 12;

@Injectable({ providedIn: 'root' })
export class NavigationScrollService {
  private readonly document = inject(DOCUMENT);
  private readonly router = inject(Router);
  private readonly viewport = inject(ViewportScroller);

  private lastRouteFragment: string | null = null;
  private lastRoutePath = '';
  private lastRouteUrl = '';
  private hasProcessedScroll = false;
  private restoringHistory = false;
  private pendingRetry: ReturnType<typeof setTimeout> | undefined;
  private subscription?: Subscription;

  start(): void {
    if (this.subscription) return;

    this.lastRoutePath = routePath(this.router.url);
    this.lastRouteFragment = routeFragment(this.router.url);
    this.lastRouteUrl = logicalRouteUrl(this.router.url);
    this.hasProcessedScroll = false;
    this.restoringHistory = false;
    this.viewport.setHistoryScrollRestoration('manual');
    this.viewport.setOffset(() => this.stickyHeaderOffset());
    this.subscription = this.router.events
      .pipe(
        filter(
          (event): event is Scroll | NavigationStart =>
            event instanceof Scroll || event instanceof NavigationStart,
        ),
      )
      .subscribe((event) => {
        if (event instanceof NavigationStart) {
          this.restoringHistory = event.navigationTrigger !== 'imperative';
          return;
        }
        this.restore(event);
      });
  }

  stop(): void {
    if (!this.subscription) return;

    this.cancelPendingRetry();
    this.subscription.unsubscribe();
    this.subscription = undefined;
    this.viewport.setOffset([0, 0]);
    this.viewport.setHistoryScrollRestoration('auto');
  }

  restorePosition(position: [number, number]): void {
    const normalized: [number, number] = [
      Number.isFinite(position[0]) ? Math.max(0, Math.floor(position[0])) : 0,
      Number.isFinite(position[1]) ? Math.max(0, Math.floor(position[1])) : 0,
    ];
    this.cancelPendingRetry();
    this.retry(
      () => this.positionIsReachable(normalized),
      () => this.viewport.scrollToPosition(normalized),
      () => this.viewport.scrollToPosition(normalized),
    );
  }

  private restore(event: Scroll): void {
    this.cancelPendingRetry();

    const eventUrl = scrollEventUrl(event);
    const nextRouteUrl = logicalRouteUrl(eventUrl);
    const nextPath = routePath(eventUrl);
    const nextFragment = event.anchor ? decodeAnchor(event.anchor) : routeFragment(eventUrl);
    const initialUrlActivation = !this.hasProcessedScroll && nextRouteUrl === this.lastRouteUrl;
    const sameUrlAnchorReactivation =
      event.routerEvent instanceof NavigationSkipped &&
      event.routerEvent.code === NavigationSkippedCode.IgnoredSameUrlNavigation &&
      nextRouteUrl === this.lastRouteUrl;
    const pathChanged = nextPath !== this.lastRoutePath;
    const fragmentChanged = nextFragment !== this.lastRouteFragment;
    this.hasProcessedScroll = true;
    this.lastRouteUrl = nextRouteUrl;
    this.lastRoutePath = nextPath;
    this.lastRouteFragment = nextFragment;

    if (event.position) {
      this.retry(
        () => this.positionIsReachable(event.position!),
        () => this.viewport.scrollToPosition(event.position!),
        () => this.viewport.scrollToPosition(event.position!),
      );
      return;
    }

    if (
      event.anchor &&
      (initialUrlActivation || sameUrlAnchorReactivation || pathChanged || fragmentChanged)
    ) {
      const anchor = decodeAnchor(event.anchor);
      if (pathChanged) this.viewport.scrollToPosition([0, 0]);
      this.retry(
        () => this.anchorExists(anchor),
        () => this.viewport.scrollToAnchor(anchor),
        () => undefined,
      );
      return;
    }

    const catalogueSearchIntent =
      nextPath === '/catalogue' &&
      new URLSearchParams(logicalRouteUrl(eventUrl).split('?')[1]?.split('#')[0]).get(
        'focusSearch',
      ) === 'true';
    if (pathChanged && (this.restoringHistory || !catalogueSearchIntent))
      this.viewport.scrollToPosition([0, 0]);
  }

  private retry(ready: () => boolean, complete: () => void, expired: () => void): void {
    let attempts = 0;
    const check = () => {
      this.pendingRetry = undefined;
      if (ready()) {
        complete();
        return;
      }
      attempts += 1;
      if (attempts >= RETRY_LIMIT) {
        expired();
        return;
      }
      this.pendingRetry = setTimeout(check, RETRY_INTERVAL_MS);
    };

    this.pendingRetry = setTimeout(check);
  }

  private anchorExists(anchor: string): boolean {
    return Boolean(
      this.document.getElementById(anchor) || this.document.getElementsByName(anchor).length,
    );
  }

  private stickyHeaderOffset(): [number, number] {
    const headers = this.document.querySelectorAll<HTMLElement>(
      '.mobile-header, .native-site-header, .phone-bar',
    );
    for (const header of headers) {
      const height = header.getBoundingClientRect().height;
      const style = this.document.defaultView?.getComputedStyle(header);
      if (height > 0 && style?.display !== 'none' && style?.visibility !== 'hidden') {
        return [0, Math.ceil(height + STICKY_HEADER_GAP_PX)];
      }
    }
    return [0, 0];
  }

  private positionIsReachable(position: [number, number]): boolean {
    const viewportHeight = this.document.defaultView?.innerHeight ?? 0;
    const documentHeight = Math.max(
      this.document.documentElement.scrollHeight,
      this.document.body?.scrollHeight ?? 0,
    );
    return position[1] <= Math.max(0, documentHeight - viewportHeight) + 1;
  }

  private cancelPendingRetry(): void {
    if (this.pendingRetry === undefined) return;
    clearTimeout(this.pendingRetry);
    this.pendingRetry = undefined;
  }
}

function scrollEventUrl(event: Scroll): string {
  return event.routerEvent instanceof NavigationEnd
    ? event.routerEvent.urlAfterRedirects
    : event.routerEvent.url;
}

function routePath(url: string): string {
  const logicalUrl = logicalRouteUrl(url);
  return logicalUrl.split(/[?#]/u, 1)[0] || '/';
}

function routeFragment(url: string): string | null {
  const logicalUrl = logicalRouteUrl(url);
  const fragmentIndex = logicalUrl.indexOf('#');
  return fragmentIndex === -1 ? null : decodeAnchor(logicalUrl.slice(fragmentIndex + 1));
}

function logicalRouteUrl(url: string): string {
  return url.startsWith('#/') ? url.slice(1) : url;
}

function decodeAnchor(anchor: string): string {
  try {
    return decodeURIComponent(anchor);
  } catch {
    return anchor;
  }
}
