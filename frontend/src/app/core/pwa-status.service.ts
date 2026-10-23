import { Injectable, OnDestroy, inject, signal } from '@angular/core';
import { SwUpdate, VersionEvent } from '@angular/service-worker';
import { Subscription } from 'rxjs';

import { NativeRuntimeService } from './native-runtime.service';

@Injectable({ providedIn: 'root' })
export class PwaStatusService implements OnDestroy {
  private readonly updates = inject(SwUpdate, { optional: true });
  private readonly native = inject(NativeRuntimeService);
  private readonly subscriptions = new Subscription();
  private readonly onlineListener = () => void this.refreshConnectivity();
  private readonly offlineListener = () => this.online.set(false);
  private connectivityTimer: ReturnType<typeof setInterval> | undefined;
  readonly online = signal(typeof navigator === 'undefined' ? true : navigator.onLine);
  readonly updateAvailable = signal(false);
  readonly updateError = signal(false);

  constructor() {
    if (typeof window !== 'undefined') {
      window.addEventListener('online', this.onlineListener);
      window.addEventListener('offline', this.offlineListener);
    }
    if (this.updates?.isEnabled && !this.native.isNative) {
      void this.refreshConnectivity();
      this.connectivityTimer = setInterval(() => void this.refreshConnectivity(), 30_000);
      this.subscriptions.add(
        this.updates.versionUpdates.subscribe((event: VersionEvent) => {
          if (event.type === 'VERSION_READY') this.updateAvailable.set(true);
          if (event.type === 'VERSION_INSTALLATION_FAILED') this.updateError.set(true);
        }),
      );
    }
  }

  async refreshConnectivity(): Promise<void> {
    if (typeof window === 'undefined' || typeof navigator === 'undefined') return;
    if (!navigator.onLine) {
      this.online.set(false);
      return;
    }
    if (this.native.isNative) {
      this.online.set(true);
      return;
    }
    const timeout = new AbortController();
    const timeoutId = setTimeout(() => timeout.abort(), 5_000);
    try {
      const response = await fetch(new URL('/health/live', window.location.origin), {
        cache: 'no-store',
        credentials: 'omit',
        method: 'HEAD',
        signal: timeout.signal,
      });
      this.online.set(response.ok);
    } catch {
      this.online.set(false);
    } finally {
      clearTimeout(timeoutId);
    }
  }

  async activateUpdate(): Promise<void> {
    if (!this.updates?.isEnabled) return;
    try {
      await this.updates.activateUpdate();
      location.reload();
    } catch {
      this.updateError.set(true);
    }
  }

  ngOnDestroy(): void {
    this.subscriptions.unsubscribe();
    if (this.connectivityTimer) clearInterval(this.connectivityTimer);
    if (typeof window !== 'undefined') {
      window.removeEventListener('online', this.onlineListener);
      window.removeEventListener('offline', this.offlineListener);
    }
  }
}
