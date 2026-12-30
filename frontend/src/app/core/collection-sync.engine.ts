import {
  incomingItem,
  missingItem,
  unchanged,
  changedAt,
  outgoingItem,
} from './collection-sync.records';
import { photoReads, photoWrites } from './collection-sync.media';
import { legacyPhotoPosition } from './photo-position';
import {
  isLocalTrash,
  portableMatch,
  portableMatchKey,
  type LocalCollectionItem,
  type LocalCollectionService,
} from './local-collection.service';
import type { NativeAccountService } from './native-account.service';
import type {
  SyncBinding,
  SyncItem,
  SyncLink,
  SyncPending,
  SyncSnapshot,
  SyncVersion,
  SyncWrite,
} from './collection-sync.types';

export interface SyncConflict {
  id: string;
  name: string;
  localTime: string | null;
  remoteTime: string | null;
  localVersion?: SyncVersion;
  revision?: string;
}
export interface SyncDecision {
  conflict: SyncConflict;
  keep: 'local' | 'remote';
}

function status(error: unknown) {
  return (error as { status?: number })?.status;
}

// One pass over an account-scoped, complete snapshot. Only the server IDs captured
// in the binding establish identity. Two physical copies may have identical content.
export class SyncEngine {
  private changed = false;
  private readonly rejected = new Set<string>();
  private readonly conflicts: SyncConflict[] = [];
  private readonly request = async <T>(method: 'GET' | 'POST', path: string, body?: unknown) => {
    this.check();
    const response = await this.native.request<T>(method, path, body, this.binding.ownerId);
    this.check();
    return response;
  };
  constructor(
    private readonly db: LocalCollectionService,
    private readonly native: NativeAccountService,
    private readonly localId: string,
    private binding: SyncBinding,
    private readonly check: () => void,
    private readonly decision?: SyncDecision,
  ) {}

  // A permanently invalid card should not starve the rest of a large library.
  // Stop immediately on ambiguous writes, storage errors, expired sessions or network failure.
  private async transfer(key: string, work: () => Promise<void>) {
    if (this.rejected.has(key)) return;
    try {
      await work();
    } catch (error) {
      const confirmed = [400, 413, 415, 422].includes(status(error) ?? 0);
      const invalid =
        error instanceof Error && ['SYNC_MEDIA', 'LOCAL_PHOTO_MISSING'].includes(error.message);
      if (this.binding.pending || !(confirmed || invalid)) throw error;
      this.rejected.add(key);
    }
  }

  async run() {
    try {
      const pending = this.binding.pending;
      if (pending) await this.transfer(pending.localId, () => this.send(pending, true));
      const data = await this.request<SyncSnapshot>('GET', '/api/v1/sync');
      if (data.owner_id !== this.binding.ownerId) throw new Error('SYNC_OWNER');
      if (data.collection_id !== this.binding.remoteId) throw new Error('SYNC_COLLECTION');
      const remote = new Map<string, SyncItem>();
      for (const row of data.items) {
        this.validate(row);
        if (remote.has(row.id)) throw new Error('SYNC_INVALID');
        remote.set(row.id, row);
      }
      // During website processing the ready-photo subset is not a complete gallery.
      // Leave such copies untouched and finish the other models independently.
      const processing = data.items.some((row) => row.media_pending);
      await this.db.migratePhotoFrames(this.localId, this.binding.ownerId, remote, this.check);
      const local = await this.db.listItems(this.localId);
      this.check();
      for (const [id, removed] of Object.entries(this.binding.removed)) {
        const row = remote.get(id);
        if (row?.media_pending) continue;
        if (!row || row.deleted_at) {
          if (!removed.acknowledged)
            await this.update((b) => {
              b.removed[id].acknowledged = true;
            });
        } else {
          const choice = removed.acknowledged
            ? 'remote'
            : row.revision === removed.revision
              ? 'local'
              : this.choose(removed.localId, undefined, row);
          if (choice === 'local')
            await this.transfer(removed.localId, () => this.pushDeletion(removed.localId, row));
          if (choice === 'remote') await this.transfer(removed.localId, () => this.pull(row));
        }
        remote.delete(id);
      }
      const claimed = new Set(local.flatMap((row) => (row.sync ? [row.sync.id] : [])));
      const hints = new Map<string, string>();
      if (
        local.some(
          (row) => !row.sync && row.portableSource && row.characteristics[portableMatchKey],
        )
      ) {
        for (let i = 0; i < data.items.length; i += 100) {
          this.check();
          await Promise.all(
            data.items.slice(i, i + 100).map(async (row) => {
              hints.set(await portableMatch(data.collection_id, row.id), row.id);
            }),
          );
        }
      }
      for (const row of local) {
        this.check();
        if (row.sync) {
          const server = remote.get(row.sync.id);
          remote.delete(row.sync.id);
          if (!server?.media_pending) await this.transfer(row.id, () => this.compare(row, server));
        } else {
          // A portable website backup can contain the very same owner/item ID. Do
          // not infer identity from a name and do not silently overwrite either copy.
          const source = row.portableSource;
          const sourceId =
            source?.['collection_id'] === data.collection_id
              ? String(source['id'] ?? '')
              : source
                ? (hints.get(row.characteristics[portableMatchKey]) ?? '')
                : '';
          const server = !claimed.has(sourceId) ? remote.get(sourceId) : undefined;
          if (!server) await this.transfer(row.id, () => this.push(row));
          else {
            remote.delete(sourceId);
            if (server.media_pending) continue;
            const choice = this.choose(row.id, row, server);
            if (choice === 'local') await this.transfer(row.id, () => this.push(row, server, true));
            if (choice === 'remote') await this.transfer(row.id, () => this.pull(server, row));
          }
        }
      }
      for (const row of remote.values())
        if (!row.media_pending) await this.transfer(row.id, () => this.pull(row));
      this.check();
      const invalid = this.rejected.size > 0;
      if (!this.conflicts.length && !processing && !invalid)
        await this.update((b) => {
          b.lastSync = new Date().toISOString();
        });
      return {
        conflicts: this.conflicts,
        lastSync: this.binding.lastSync ?? null,
        processing,
        invalid,
      };
    } finally {
      if (this.changed) this.db.remoteChanges.next();
    }
  }

  private validate(row: SyncItem) {
    if (
      !row.id ||
      !row.revision ||
      row.collection_id !== this.binding.remoteId ||
      !row.name ||
      !Array.isArray(row.media) ||
      !Number.isFinite(Date.parse(row.updated_at))
    )
      throw new Error('SYNC_INVALID');
  }

  private choose(id: string, row?: LocalCollectionItem, remote?: SyncItem) {
    const previous = this.decision?.conflict;
    if (
      previous?.id === id &&
      unchanged(row, previous.localVersion) &&
      previous.revision === remote?.revision
    )
      return this.decision?.keep;
    this.conflicts.push({
      id,
      name: row?.name ?? remote!.name,
      localTime: row ? changedAt(row) : null,
      remoteTime: remote?.updated_at ?? null,
      localVersion: row && { updatedAt: row.updatedAt, photoVersion: row.photoVersion },
      revision: remote?.revision,
    });
    return undefined;
  }

  private async compare(row: LocalCollectionItem, server?: SyncItem) {
    const link = row.sync!;
    const dirty = !unchanged(row, link);
    if (!server) {
      if (link.missing && !dirty) return;
      const choice = this.choose(row.id, row);
      if (choice === 'remote') {
        const files = await this.db.listPhotos(row.id);
        await this.db.applySyncItem(
          this.binding.ownerId,
          row,
          missingItem(row),
          files.map((source) => ({ source, primary: source.isPrimary })),
          this.check,
        );
        this.changed = true;
      }
      if (choice === 'local') await this.push(row);
      return;
    }
    const serverChanged = server.revision !== link.revision || link.missing;
    if (!dirty && !serverChanged) return;
    const review = serverChanged || this.relinks(row, server);
    const choice = !dirty ? 'remote' : !review ? 'local' : this.choose(row.id, row, server);
    if (choice === 'remote') await this.pull(server, row);
    if (choice === 'local') await this.push(row, server, review);
  }

  private async pull(server: SyncItem, row?: LocalCollectionItem) {
    this.check();
    const images = await photoReads(this.db, row?.id, server, this.request);
    const next: LocalCollectionItem & { sync: SyncLink } = incomingItem(server, this.localId, row);
    delete next.framesOnly;
    // The website changed since the old installation's last sync. Only carry a
    // legacy position over to the same verified original, never a new file.
    if (row?.sync && unchanged(row, row.sync)) {
      for (const image of images) {
        if (image.frame || image.source instanceof File || image.source.frame !== undefined)
          continue;
        const legacy = legacyPhotoPosition(image.source.id);
        if (legacy) {
          image.frame = legacy;
          next.photoVersion = next.updatedAt;
          next.framesOnly = true;
        }
      }
    }
    this.check();
    await this.db.applySyncItem(this.binding.ownerId, row, next, images, this.check);
    this.changed = true;
    if (next.photoVersion) await this.push(next, server);
  }

  private async update(
    change: (binding: SyncBinding, row?: LocalCollectionItem) => void,
    id?: string,
  ) {
    this.check();
    this.binding = await this.db.updateSync(
      this.localId,
      this.binding.ownerId,
      (binding, row) => {
        this.check();
        if (binding.remoteId !== this.binding.remoteId) throw new Error('SYNC_COLLECTION');
        change(binding, row);
      },
      id,
    );
  }

  private relinks(row: LocalCollectionItem, server: SyncItem) {
    if (row.catalogueItemId !== server.catalogue_item_id) return true;
    const selection = outgoingItem(row).catalogue_selection;
    if (!selection) return false;
    const current = server.catalogue_selection;
    return (['generation_key', 'execution_id', 'colour_id', 'media_id'] as const).some(
      (key) =>
        selection[key] !== undefined && (selection[key] ?? null) !== (current?.[key] ?? null),
    );
  }

  private async push(row: LocalCollectionItem, server?: SyncItem, full = false) {
    const body: SyncWrite = {
      collection_id: this.binding.remoteId,
      client_request_id: crypto.randomUUID(),
      id: server?.id,
      revision: server?.revision,
      deleted: isLocalTrash(row),
      item: outgoingItem(row),
    };
    if (full && server && this.relinks(row, server)) body.allow_relink = true;
    if (!server || full || row.sync?.photoVersion !== row.photoVersion)
      body.media = await photoWrites(
        this.db,
        row.id,
        server,
        this.request,
        !full && !!server && row.sync?.revision === server.revision && !!row.framesOnly,
      );
    const pending = {
      localId: row.id,
      updatedAt: row.updatedAt,
      photoVersion: row.photoVersion,
      body,
    };
    await this.update((binding, current) => {
      if (!unchanged(row, current) || binding.pending) throw new Error('SYNC_STALE');
      binding.pending = pending;
    }, row.id);
    await this.send(pending);
  }

  private async pushDeletion(localId: string, row: SyncItem) {
    const pending = {
      localId,
      updatedAt: row.updated_at,
      body: {
        id: row.id,
        revision: row.revision,
        deleted: true,
        collection_id: this.binding.remoteId,
        client_request_id: crypto.randomUUID(),
      },
    };
    await this.update((binding) => {
      if (binding.pending || !binding.removed[row.id]) throw new Error('SYNC_STALE');
      binding.pending = pending;
    });
    await this.send(pending);
  }

  // Persist the operation BEFORE dispatch. Even a crash after a successful creation
  // will replay the same request ID, body and upload IDs, never a new physical copy.
  private async send(pending: SyncPending, replay = false) {
    const { body, localId, updatedAt, photoVersion } = pending;
    const clear = (b: SyncBinding) => {
      if (b.pending?.body.client_request_id !== body.client_request_id)
        throw new Error('SYNC_STALE');
      delete b.pending;
    };
    let saved: SyncItem & { written_revision: string };
    try {
      saved = await this.request('POST', '/api/v1/sync/items', body);
    } catch (error) {
      const http = status(error);
      const code = (error as { code?: string })?.code;
      if (
        replay &&
        !body.id &&
        ((http === 404 && code === 'RESOURCE_NOT_FOUND') ||
          (http === 409 && code === 'RECOVERY_WINDOW_EXPIRED'))
      ) {
        // Creation was acknowledged, then the server copy was purged before the
        // reply reached this installation. No remote UUID can be reconstructed.
        // An empty ID never matches a snapshot and requires the owner's decision.
        await this.update((b, row) => {
          clear(b);
          if (row) row.sync = { id: '', revision: '', updatedAt, photoVersion };
        }, localId);
        return;
      }
      if (http === 410 || ((http === 409 || http === 404) && body.id)) {
        await this.update(clear);
        throw new Error('SYNC_STALE', { cause: error });
      }
      // Only a definitive validation rejection allows a new request ID.
      if (http && [400, 413, 415, 422].includes(http)) await this.update(clear);
      throw error;
    }
    this.validate(saved);
    if (!saved.written_revision || (body.id && body.id !== saved.id))
      throw new Error('SYNC_INVALID');
    await this.update((b, row) => {
      clear(b);
      if (row) {
        if (row.photoVersion === photoVersion) delete row.framesOnly;
        row.sync = { id: saved.id, revision: saved.written_revision, updatedAt, photoVersion };
      } else
        b.removed[saved.id] = {
          localId,
          revision: saved.written_revision,
          acknowledged: body.deleted,
        };
    }, localId);
  }
}
