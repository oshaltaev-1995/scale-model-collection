import { DestroyRef, Injectable, effect, inject, signal, untracked } from '@angular/core';
import { DesktopWorkspace } from '../desktop/workspace';
import { NativeAccountService } from './native-account.service';
import { SyncEngine, type SyncConflict, type SyncDecision } from './collection-sync.engine';

const pauseAfterLogout = 'oma-verstas.sync.pause-on-start';

export type SyncStatus =
  | 'idle'
  | 'syncing'
  | 'synced'
  | 'offline'
  | 'error'
  | 'conflict'
  | 'other-account'
  | 'other-collection';

@Injectable({ providedIn: 'root' })
export class CollectionSync {
  private readonly workspace = inject(DesktopWorkspace);
  private readonly db = this.workspace.storage;
  private readonly account = inject(NativeAccountService);

  readonly status = signal<SyncStatus>('idle');
  readonly enabled = signal(false);
  readonly imported = signal(false);
  readonly expired = signal(false);
  readonly lastSync = signal<string | null>(null);
  readonly errorCode = signal<
    'quota' | 'invalid' | 'expired' | 'unavailable' | 'processing' | null
  >(null);
  readonly conflicts = signal<SyncConflict[]>([]);

  private epoch = 0;
  private startedFor?: string;
  private pending?: Promise<void>;
  private timer?: ReturnType<typeof setTimeout>;
  private dirty = false;
  private quickRetries = 0;
  private pauseRequested?: string;

  constructor() {
    // Re-load the binding when the user explicitly switches a local library.
    // The local collection ID used for offline navigation is never a server account ID.
    effect(() => {
      const key = this.key();
      if (this.startedFor !== undefined && key !== this.startedFor) {
        untracked(() => {
          if (!this.account.user() && this.status() === 'syncing') this.expired.set(true);
          void this.start();
        });
      }
    });
    const edits = this.db.localChanges.subscribe(() => {
      if (!this.enabled()) return;
      this.dirty = true;
      this.schedule(1500);
    });
    const resume = () => {
      if (!document.hidden && this.enabled()) this.schedule(300);
    };
    const poll = setInterval(resume, 180000);
    window.addEventListener('online', resume);
    window.addEventListener('focus', resume);
    document.addEventListener('visibilitychange', resume);
    inject(DestroyRef).onDestroy(() => {
      this.reset();
      clearInterval(poll);
      edits.unsubscribe();
      window.removeEventListener('online', resume);
      window.removeEventListener('focus', resume);
      document.removeEventListener('visibilitychange', resume);
    });
  }

  private key() {
    return [
      this.workspace.active(),
      this.account.user()?.id,
      this.account.user()?.default_collection_id,
    ].join('/');
  }
  private reset() {
    this.epoch++;
    this.quickRetries = 0;
    this.startedFor = undefined;
    this.pending = undefined;
    this.dirty = false;
    clearTimeout(this.timer);
    this.enabled.set(false);
    this.imported.set(false);
    this.status.set('idle');
    this.lastSync.set(null);
    this.conflicts.set([]);
    this.errorCode.set(null);
  }

  async start() {
    this.reset();
    this.startedFor = this.key();
    const epoch = this.epoch;
    const user = this.account.user();
    const id = this.workspace.active();
    if (!user || !id) return;
    this.expired.set(false);
    try {
      await this.finishLogout();
      const libraries = await this.db.listCollections();
      if (epoch !== this.epoch || this.startedFor !== this.key()) return;
      const library = libraries.find((c) => c.id === id);
      this.imported.set(!!library?.portableTables);
      const link = library?.sync;
      if (link && link.ownerId !== user.id) {
        this.status.set('other-account');
        return;
      }
      if (
        (link && link.remoteId !== user.default_collection_id) ||
        libraries.some(
          (c) =>
            c.id !== id &&
            c.sync?.ownerId === user.id &&
            c.sync.remoteId === user.default_collection_id,
        )
      ) {
        this.status.set('other-collection');
        return;
      }
      this.lastSync.set(link?.lastSync ?? null);
      if (link?.enabled) {
        this.enabled.set(true);
        await this.sync();
      }
    } catch (error) {
      if (epoch === this.epoch) this.failed(error);
    }
  }

  enable() {
    return this.run(true);
  }

  sync() {
    return this.run(false);
  }

  async resolve(id: string, keep: 'local' | 'remote') {
    const conflict = this.conflicts().find((c) => c.id === id);
    if (conflict) await this.run(false, { conflict, keep });
  }

  async disable() {
    const user = this.account.user();
    const id = this.workspace.active();
    const imported = this.imported();
    this.reset();
    this.imported.set(imported);
    this.startedFor = this.key();
    if (user && id) {
      try {
        await this.db.disconnectSync(user.id, id);
      } catch (error) {
        this.queuePause(id);
        this.failed(error);
      }
    }
  }

  private queuePause(target = 'all') {
    this.pauseRequested = target;
    try {
      localStorage.setItem(pauseAfterLogout, target);
    } catch {
      // The collection database may still be writable when Web Storage is full.
    }
  }

  private async finishLogout() {
    const target = this.pauseRequested ?? localStorage.getItem(pauseAfterLogout);
    if (!target) return;
    await this.db.disconnectSync(undefined, target === 'all' ? undefined : target);
    this.pauseRequested = undefined;
    localStorage.removeItem(pauseAfterLogout);
  }

  async beforeLogout() {
    this.reset();
    this.expired.set(false);
    // A user can sign out offline before an account is known. Disable all auto-sync
    // switches on this installation, without removing ownership or outstanding receipts.
    // Retry an interrupted IndexedDB transaction before any future automatic connection.
    this.queuePause();
    await this.finishLogout();
  }

  private schedule(delay: number) {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => void this.sync(), delay);
  }

  private run(enable: boolean, decision?: SyncDecision): Promise<void> {
    const user = this.account.user();
    const id = this.workspace.active();
    if (!id || !user || (!enable && !this.enabled())) return Promise.resolve();
    if (this.pending) return this.pending;
    if (enable) this.startedFor = this.key();
    const epoch = this.epoch;
    const check = () => {
      if (epoch !== this.epoch || this.startedFor !== this.key()) throw new Error('SYNC_INACTIVE');
    };
    this.dirty = false;
    clearTimeout(this.timer);
    this.status.set('syncing');
    this.errorCode.set(null);
    const task = async () => {
      check();
      await this.finishLogout();
      check();
      const binding = enable
        ? await this.db.connectSync(id, user.id, user.default_collection_id)
        : (await this.db.listCollections()).find((row) => row.id === id)?.sync;
      check();
      if (!binding?.enabled) {
        this.reset();
        this.startedFor = this.key();
        return;
      }
      if (binding.ownerId !== user.id) throw new Error('SYNC_OWNER');
      if (binding.remoteId !== user.default_collection_id) throw new Error('SYNC_COLLECTION');
      this.enabled.set(true);
      if (navigator.onLine === false) {
        this.status.set('offline');
        return;
      }
      for (let attempt = 0; ; attempt++) {
        try {
          const result = await new SyncEngine(
            this.db,
            this.account,
            id,
            binding,
            check,
            decision,
          ).run();
          check();
          this.conflicts.set(result.conflicts);
          this.lastSync.set(result.lastSync);
          if (result.invalid) {
            this.errorCode.set('invalid');
            this.status.set('error');
          } else if (result.processing) {
            this.errorCode.set('processing');
            this.status.set('error');
            if (this.quickRetries++ < 3) this.schedule(20000);
          } else {
            this.quickRetries = 0;
            this.status.set(result.conflicts.length ? 'conflict' : 'synced');
          }
          return;
        } catch (error) {
          check();
          if (attempt || !(error instanceof Error && error.message === 'SYNC_STALE')) throw error;
          // A concurrent edit won the race. Re-read both sides and surface any conflict.
          const fresh = (await this.db.listCollections()).find((r) => r.id === id)?.sync;
          check();
          if (!fresh?.enabled || fresh.ownerId !== user.id || fresh.remoteId !== binding.remoteId)
            throw new Error('SYNC_INACTIVE', { cause: error });
          Object.assign(binding, { pending: undefined }, fresh);
        }
      }
    };
    const current = (navigator.locks ? navigator.locks.request('oma-sync-' + id, task) : task())
      .catch((error) => {
        if (epoch === this.epoch && error?.status === 401) this.expired.set(true);
        if (epoch === this.epoch && this.startedFor === this.key()) this.failed(error);
      })
      .finally(() => {
        if (epoch === this.epoch) {
          this.pending = undefined;
          if (this.dirty && this.enabled()) this.schedule(1500);
        }
      });
    this.pending = current;
    return current;
  }

  private failed(error: unknown) {
    const status = (error as { status?: number })?.status;
    const message = error instanceof Error ? error.message : '';
    if (message === 'SYNC_OWNER' || message === 'SYNC_COLLECTION') {
      this.enabled.set(false);
      this.status.set(message === 'SYNC_OWNER' ? 'other-account' : 'other-collection');
    } else if (message === 'SYNC_INACTIVE') this.reset();
    else if (status === 0 || navigator.onLine === false) this.status.set('offline');
    else {
      this.errorCode.set(
        status === 401
          ? 'expired'
          : message === 'LOCAL_STORAGE_QUOTA' ||
              (error instanceof DOMException && error.name === 'QuotaExceededError')
            ? 'quota'
            : [400, 413, 415, 422].includes(status ?? 0) ||
                ['SYNC_MEDIA', 'SYNC_INVALID', 'LOCAL_PHOTO_MISSING'].includes(message)
              ? 'invalid'
              : 'unavailable',
      );
      this.status.set('error');
    }
  }
}
