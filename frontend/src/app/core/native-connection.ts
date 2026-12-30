import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { DesktopWorkspace } from '../desktop/workspace';
import { CollectionSync } from './collection-sync.service';
import { NativeAccountService } from './native-account.service';

// These providers belong to the installed apps. The website has a separate sign-in flow.
@Injectable()
export class NativeConnection {
  private readonly workspace = inject(DesktopWorkspace);
  private readonly account = inject(NativeAccountService);
  private readonly sync = inject(CollectionSync);
  readonly restoring = signal(false);
  readonly needsRetry = signal(false);
  readonly busy = signal(false);
  readonly storageUnavailable = signal(false);
  private readonly reconnect = () => {
    if (this.needsRetry() && !this.account.user()) void this.restore();
  };

  constructor() {
    window.addEventListener('online', this.reconnect);
    inject(DestroyRef).onDestroy(() => window.removeEventListener('online', this.reconnect));
  }

  async start() {
    await this.workspace.start();
    // Never block access to a local collection on a network request.
    if (this.workspace.ready()) await this.restore();
  }

  async restore() {
    if (this.busy() || this.restoring()) return;
    this.restoring.set(true);
    this.storageUnavailable.set(false);
    this.needsRetry.set(false);
    try {
      await this.account.restore();
      await this.sync.start();
    } catch (error) {
      this.storageUnavailable.set((error as { code?: string })?.code === 'NATIVE_STORAGE');
      this.needsRetry.set(true);
    } finally {
      this.restoring.set(false);
    }
  }

  async login(email: string, password: string) {
    if (this.busy() || this.restoring()) return;
    this.busy.set(true);
    try {
      try {
        await this.account.login(email.trim(), password);
      } catch (error) {
        if ((error as { code?: string })?.code === 'NATIVE_RESTORE_REQUIRED')
          this.needsRetry.set(true);
        throw error;
      }
      this.needsRetry.set(false);
      await this.sync.start();
    } finally {
      this.busy.set(false);
    }
  }

  async logout() {
    if (this.busy() || this.restoring()) return;
    this.busy.set(true);
    this.needsRetry.set(false);
    try {
      try {
        await this.sync.beforeLogout();
      } finally {
        await this.account.logout();
      }
    } finally {
      this.busy.set(false);
    }
  }
}
