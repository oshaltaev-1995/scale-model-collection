import { DOCUMENT } from '@angular/common';
import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import type {
  AcquisitionRecord,
  Category,
  CollectionItem,
  CollectionSummary,
  PackagingRecord,
  TagResponse,
  WishlistItem,
} from '../core/collection.service';
import { LocaleService } from '../core/locale.service';
import { createDemoSeed, DEMO_SEED_TITLE_REVISION, refreshSeededDemoItemTitles } from './demo-seed';

export type DemoItem = CollectionItem & {
  created_at: string;
  deleted_purpose?: 'mistaken_entry' | 'privacy_removal';
};

export interface DemoState {
  collections: CollectionSummary[];
  items: DemoItem[];
  acquisitions: Record<string, AcquisitionRecord>;
  packaging: Record<string, PackagingRecord[]>;
  categories: Category[];
  tags: TagResponse[];
  itemTags: Record<string, string[]>;
  wishlist: WishlistItem[];
}

interface Snapshot {
  epoch: string;
  revision: number;
  seedTitleRevision?: number;
  state: DemoState;
}

export const DEMO_DATABASE = 'oma-verstas-public-demo-v1';
const OBJECT_STORE = 'demo';
const SNAPSHOT = 'state';

export class DemoChangedError extends Error {}

@Injectable()
export class DemoStateStore {
  private readonly document = inject(DOCUMENT);
  private readonly locale = inject(LocaleService).current;
  private readonly destroyRef = inject(DestroyRef);
  private database?: Promise<IDBDatabase | null>;
  private memory?: Snapshot;
  private boundEpoch?: string;
  private latestRevision = -1;
  private latestExternalReset?: string;
  private channel?: BroadcastChannel;

  readonly unavailable = signal(false);
  readonly externalRevision = signal(0);
  readonly peerChanges = signal(false);

  constructor() {
    if (this.document.defaultView && typeof BroadcastChannel !== 'undefined') {
      try {
        this.channel = new BroadcastChannel(DEMO_DATABASE);
        this.channel.onmessage = () => {
          // Messages from different tabs can arrive out of order. Consult the committed state.
          void this.checkPeer().catch(() => {
            // The next real action will still run the transaction fence.
          });
        };
      } catch {
        // IndexedDB's transaction fence still prevents an obsolete tab from writing.
      }
    }
    this.destroyRef.onDestroy(() => {
      this.channel?.close();
      void this.database?.then((db) => db?.close());
    });
  }

  async read<T>(select: (state: DemoState) => T): Promise<T> {
    const db = await this.getDatabase();
    const row = db ? await this.transact(db, 'readonly', (current) => current) : this.memory!;
    this.observe(row);
    return select(structuredClone(row.state));
  }

  async write<T>(update: (state: DemoState) => T): Promise<T> {
    const db = await this.getDatabase();
    const expected = this.boundEpoch;
    let result!: T;
    const change = (current: Snapshot) => {
      if (current.epoch !== expected) {
        this.announceExternalReset(current.epoch);
        throw new DemoChangedError('DEMO_STATE_RESET');
      }
      const state = structuredClone(current.state);
      result = update(state);
      return { ...current, state, revision: current.revision + 1 };
    };
    const row = db
      ? await this.transact(db, 'readwrite', change)
      : (this.memory = change(this.memory!));
    this.observe(row);
    this.broadcast(row);
    return result;
  }

  async reset(): Promise<void> {
    const db = await this.getDatabase();
    const next = this.seed();
    // The replacement and the epoch change are one serialized write. Do not clear the database.
    const row = db ? await this.transact(db, 'readwrite', () => next) : (this.memory = next);
    this.boundEpoch = row.epoch;
    this.latestRevision = row.revision;
    this.latestExternalReset = undefined;
    this.peerChanges.set(false);
    this.broadcast(row);
  }

  private async checkPeer(): Promise<void> {
    if (this.unavailable() || !this.boundEpoch) return;
    const db = await this.database;
    if (!db) return;
    const row = await this.transact(db, 'readonly', (current) => current);
    if (row.epoch !== this.boundEpoch) this.announceExternalReset(row.epoch);
    else if (row.revision > this.latestRevision) {
      this.latestRevision = row.revision;
      this.peerChanges.set(true);
    }
  }

  private seed(): Snapshot {
    return {
      epoch: crypto.randomUUID(),
      revision: 0,
      seedTitleRevision: DEMO_SEED_TITLE_REVISION,
      state: createDemoSeed(this.locale),
    };
  }

  private observe(row: Snapshot): void {
    if (!this.boundEpoch) this.boundEpoch = row.epoch;
    if (row.epoch === this.boundEpoch)
      this.latestRevision = Math.max(row.revision, this.latestRevision);
    else this.announceExternalReset(row.epoch);
  }

  private announceExternalReset(epoch: string): void {
    if (this.latestExternalReset === epoch) return;
    this.latestExternalReset = epoch;
    this.peerChanges.set(false);
    this.externalRevision.update((value) => value + 1);
  }

  private broadcast({ epoch, revision }: Snapshot): void {
    if (!this.unavailable()) this.channel?.postMessage({ epoch, revision });
  }

  private getDatabase(): Promise<IDBDatabase | null> {
    this.database ??= this.open().catch(() => {
      this.unavailable.set(true);
      this.memory = this.seed();
      this.observe(this.memory);
      return null;
    });
    return this.database;
  }

  private async open(): Promise<IDBDatabase> {
    const factory = this.document.defaultView?.indexedDB;
    if (!factory) throw new Error('DEMO_INDEXEDDB_UNAVAILABLE');
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
      const request = factory.open(DEMO_DATABASE, 1);
      request.onupgradeneeded = () => request.result.createObjectStore(OBJECT_STORE);
      request.onblocked = () => reject(new Error('DEMO_INDEXEDDB_BLOCKED'));
      request.onerror = () => reject(request.error);
      request.onsuccess = () => resolve(request.result);
    });
    try {
      db.onversionchange = () => db.close();
      let titlesChanged = false;
      const record = await this.transact(db, 'readwrite', (current) => {
        const previousRevision = current.seedTitleRevision ?? 1;
        if (previousRevision >= DEMO_SEED_TITLE_REVISION) return current;
        const state = refreshSeededDemoItemTitles(current.state, previousRevision);
        titlesChanged = state !== current.state;
        return {
          ...current,
          state,
          revision: current.revision + (titlesChanged ? 1 : 0),
          seedTitleRevision: DEMO_SEED_TITLE_REVISION,
        };
      });
      this.observe(record);
      if (titlesChanged) this.broadcast(record);
      return db;
    } catch (error) {
      db.close();
      throw error;
    }
  }

  private transact(
    db: IDBDatabase,
    mode: 'readonly' | 'readwrite',
    handle: (current: Snapshot) => Snapshot,
  ): Promise<Snapshot> {
    return new Promise((resolve, reject) => {
      const transaction = db.transaction(OBJECT_STORE, mode);
      const store = transaction.objectStore(OBJECT_STORE);
      const request = store.get(SNAPSHOT);
      let row: Snapshot;
      let mutationError: unknown;
      request.onsuccess = () => {
        try {
          row = handle((request.result as Snapshot | undefined) ?? this.seed());
          if (mode === 'readwrite') store.put(row, SNAPSHOT);
        } catch (error) {
          mutationError = error;
          transaction.abort();
        }
      };
      transaction.oncomplete = () => resolve(row);
      transaction.onabort = () => reject(mutationError ?? transaction.error);
    });
  }
}
