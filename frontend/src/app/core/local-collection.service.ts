import type { ShelfDeparture } from './collection.service';
import { recordsWithDisposition } from './local-dispositions';
import { vehicleSearch } from './marque-search';
import { Injectable } from '@angular/core';
import { Subject } from 'rxjs';
import type { SyncBinding, SyncItem, SyncLink, SyncVersion } from './collection-sync.types';
import { strFromU8, strToU8, unzipSync, Zip, ZipPassThrough } from 'fflate';

import { openDesktopLibrary, openLibrary } from './desktop-library';
import { desktopRuntimeAvailable } from './native-runtime.service';
import { legacyPhotoPosition, validPhotoPosition, type PhotoFramePosition } from './photo-position';
const MAX_ARCHIVE_BYTES = 512 * 1024 * 1024;
const MAX_EXPANDED_BYTES = 2 * 1024 * 1024 * 1024;
const MAX_ARCHIVE_MEMBERS = 20_000;
const MAX_COMPRESSION_RATIO = 200;

const REQUIRED_TABLES = [
  'Collections',
  'CollectionItems',
  'CatalogueReferences',
  'Tags',
  'ItemTags',
  'Categories',
  'CharacteristicDefinitions',
  'CharacteristicValues',
  'Acquisitions',
  'Packaging',
  'Valuations',
  'Dispositions',
  'CustomEvents',
  'CollectionItemExchangeOffers',
  'Media',
] as const;

type PortableTableName = (typeof REQUIRED_TABLES)[number];
type JsonRecord = Record<string, unknown>;

export interface LocalCollection {
  // Local-only. Neither the account binding nor replay metadata belong in portable ZIPs.
  sync?: SyncBinding;
  id: string;
  name: string;
  description: string;
  createdAt: string;
  updatedAt: string;
  portableTables?: Partial<Record<PortableTableName, JsonRecord[]>>;
}

export interface LocalCollectionItem {
  sync?: SyncLink;
  photoVersion?: string;
  framesOnly?: true;
  id: string;
  collectionId: string;
  name: string;
  modelManufacturer: string;
  issueNumber?: string;
  series: string;
  scale: string;
  condition: string;
  lifecycleStatus: string;
  archivedAt?: string | null;
  holdingRole: string;
  price: string | null;
  currency: string | null;
  acquisitionDate: string | null;
  notes: string;
  catalogueItemId: string | null;
  characteristics: Record<string, string>;
  portableRecords?: Partial<Record<PortableTableName, JsonRecord[]>>;
  catalogueReference?: JsonRecord;
  portableSource?: JsonRecord;
  createdAt: string;
  updatedAt: string;
}

export interface LocalPhoto {
  id: string;
  itemId: string;
  // Undefined identifies a pre-49 record. Null is an image without a chosen crop.
  frame?: PhotoFramePosition | null;
  // The server replaces originals under a new ID. Never export this local sync link.
  syncMediaId?: string;
  filename: string;
  mediaType: string;
  byteSize: number;
  sortOrder: number;
  isPrimary: boolean;
  storage: 'opfs' | 'indexeddb';
  body?: ArrayBuffer;
  createdAt: string;
}

export interface LocalCollectionStats {
  total: number;
  current: number;
  duplicate: number;
  former: number;
  knownPrices: Record<string, string>;
  unknownPrices: number;
}

export interface LocalRestorePreview {
  version: string;
  collections: number;
  items: number;
  photos: number;
  names: string[];
  sourceSha256: string;
}

interface PortableArchive {
  manifest: JsonRecord;
  data: JsonRecord;
  files: Record<string, Uint8Array>;
  sourceSha256: string;
}

@Injectable({ providedIn: 'root' })
export class LocalCollectionService {
  private database?: Promise<IDBDatabase>;
  readonly localChanges = new Subject<void>();
  readonly remoteChanges = new Subject<void>();

  async requestPersistentStorage(): Promise<boolean | null> {
    if (!navigator.storage?.persist) return null;
    return navigator.storage.persist().catch(() => null);
  }

  async storageEstimate(): Promise<StorageEstimate | null> {
    if (!navigator.storage?.estimate) return null;
    return navigator.storage.estimate().catch(() => null);
  }

  async listCollections(): Promise<LocalCollection[]> {
    const rows = await this.all<LocalCollection>('collections');
    return rows.sort(
      (a, b) => a.createdAt.localeCompare(b.createdAt) || a.name.localeCompare(b.name),
    );
  }

  async createCollection(name: string, description = ''): Promise<LocalCollection> {
    const value = name.trim();
    if (!value) throw new Error('LOCAL_COLLECTION_NAME_REQUIRED');
    const now = new Date().toISOString();
    const collection: LocalCollection = {
      id: crypto.randomUUID(),
      name: value,
      description: description.trim(),
      createdAt: now,
      updatedAt: now,
    };
    await this.write(['collections'], (tx) => {
      tx.objectStore('collections').add(collection);
    });
    return collection;
  }

  async updateCollection(
    collection: LocalCollection,
    patch: Pick<LocalCollection, 'name' | 'description'>,
  ): Promise<LocalCollection> {
    const value = patch.name.trim();
    if (!value) throw new Error('LOCAL_COLLECTION_NAME_REQUIRED');
    return this.write(['collections'], async (tx) => {
      const store = tx.objectStore('collections');
      const current: LocalCollection | undefined = await requestResult(store.get(collection.id));
      if (!current) throw new Error('LOCAL_COLLECTION_MISSING');
      const updated = {
        ...current,
        name: value,
        description: patch.description.trim(),
        updatedAt: new Date().toISOString(),
      };
      store.put(updated);
      return updated;
    });
  }

  async deleteCollection(collectionId: string): Promise<void> {
    await this.deleteRows({ collectionId });
  }

  async listItems(collectionId: string, search = ''): Promise<LocalCollectionItem[]> {
    const items = await this.byIndex<LocalCollectionItem>('items', 'collectionId', collectionId);
    const matches = vehicleSearch(search);
    return items
      .map(normalizeStoredItem)
      .filter((item) =>
        matches(
          [item.name, item.modelManufacturer, item.issueNumber, item.series, item.scale]
            .join(' ')
            .toLocaleLowerCase(),
        ),
      )
      .sort((left, right) => right.createdAt.localeCompare(left.createdAt));
  }

  async getItem(itemId: string): Promise<LocalCollectionItem | undefined> {
    const item = await this.get<LocalCollectionItem>('items', itemId);
    return item && normalizeStoredItem(item);
  }

  async restoreFromTrash(item: LocalCollectionItem): Promise<LocalCollectionItem> {
    return this.write(['items'], async (tx) => {
      const store = tx.objectStore('items');
      const row: LocalCollectionItem | undefined = await requestResult(store.get(item.id));
      const current = row && normalizeStoredItem(row);
      if (
        !current ||
        current.collectionId !== item.collectionId ||
        !current.characteristics['oma.deletedAt'] ||
        current.characteristics['oma.deletedAt'] !== item.characteristics['oma.deletedAt'] ||
        current.characteristics['oma.deletionId'] !== item.characteristics['oma.deletionId']
      )
        throw new Error('STALE_DELETION');
      delete current.characteristics['oma.deletedAt'];
      delete current.characteristics['oma.deletionId'];
      const restored = this.itemRecord(current.collectionId, current, current);
      store.put(restored);
      return restored;
    });
  }

  async saveItem(
    collectionId: string,
    input: Partial<LocalCollectionItem> & Pick<LocalCollectionItem, 'name'>,
    departure?: ShelfDeparture | null,
  ): Promise<LocalCollectionItem> {
    return this.write(['collections', 'items'], async (tx) => {
      if (!(await requestResult(tx.objectStore('collections').getKey(collectionId))))
        throw new Error('LOCAL_COLLECTION_MISSING');
      const store = tx.objectStore('items');
      const row: LocalCollectionItem | undefined = input.id
        ? await requestResult(store.get(input.id))
        : undefined;
      const existing = row && normalizeStoredItem(row);
      if (existing && existing.collectionId !== collectionId) throw new Error('LOCAL_ITEM_SCOPE');
      if (input.id && (!existing || (input.updatedAt && existing.updatedAt !== input.updatedAt)))
        throw new Error('STALE_ITEM');
      const item = this.itemRecord(collectionId, { ...existing, ...input }, existing, departure);
      if (existing) store.put(item);
      else store.add(item);
      return item;
    });
  }

  private itemRecord(
    collectionId: string,
    input: Partial<LocalCollectionItem> & Pick<LocalCollectionItem, 'name'>,
    existing?: LocalCollectionItem,
    departure?: ShelfDeparture | null,
  ): LocalCollectionItem {
    const name = input.name.trim();
    if (!name) throw new Error('LOCAL_ITEM_NAME_REQUIRED');
    const issueNumber = input.issueNumber?.trim() ?? '';
    if (issueNumber.length > 64) throw new Error('LOCAL_ISSUE_NUMBER_TOO_LONG');
    // updatedAt is the editor revision, including two saves within one clock tick.
    const last = existing ? Date.parse(existing.updatedAt) : 0;
    const now = new Date(Math.max(Date.now(), (last || 0) + 1)).toISOString();
    const item: LocalCollectionItem = {
      ...(existing?.sync ? { sync: existing.sync } : {}),
      ...(existing?.photoVersion ? { photoVersion: existing.photoVersion } : {}),
      ...(existing?.framesOnly ? { framesOnly: true } : {}),
      id: existing?.id ?? crypto.randomUUID(),
      collectionId,
      name,
      modelManufacturer: input.modelManufacturer?.trim() ?? '',
      issueNumber,
      series: input.series?.trim() ?? '',
      scale: input.scale?.trim() ?? '',
      condition: input.condition?.trim() ?? 'unknown',
      lifecycleStatus: input.lifecycleStatus?.trim() ?? 'owned',
      holdingRole: input.holdingRole?.trim() ?? 'collection',
      price: normalizeMoney(input.price),
      currency: normalizeCurrency(input.currency),
      acquisitionDate: input.acquisitionDate || null,
      notes: input.notes?.trim() ?? '',
      catalogueItemId: input.catalogueItemId ?? null,
      characteristics: input.characteristics ?? {},
      portableRecords: input.portableRecords ?? existing?.portableRecords,
      catalogueReference: input.catalogueReference,
      portableSource: input.portableSource,
      createdAt: existing?.createdAt ?? now,
      updatedAt: now,
    };
    item.archivedAt = item.lifecycleStatus === 'owned' ? null : (input.archivedAt ?? null);
    if (departure?.kind === 'sale') {
      const amount = normalizeMoney(departure.amount);
      const currency = amount === null ? null : normalizeCurrency(departure.currency);
      if (amount !== null && !currency) throw new Error('LOCAL_CURRENCY_INVALID');
      departure = { ...departure, amount, currency };
    }
    item.portableRecords = recordsWithDisposition(item, departure);
    return item;
  }

  async deleteItem(itemId: string): Promise<void> {
    await this.deleteRows({ itemId });
  }

  // Remove parent and child rows together. Keep the originals until commit succeeds.
  private async deleteRows(target: { collectionId: string } | { itemId: string }): Promise<void> {
    const files = await this.write(['collections', 'items', 'photos'], async (tx) => {
      const items = tx.objectStore('items');
      const photos = tx.objectStore('photos');
      const ids =
        'itemId' in target
          ? [target.itemId]
          : await requestResult(items.index('collectionId').getAllKeys(target.collectionId));
      const files: string[] = [];
      if ('itemId' in target) {
        const row: LocalCollectionItem | undefined = await requestResult(items.get(target.itemId));
        if (row?.sync?.id && !row.sync.missing) {
          const store = tx.objectStore('collections');
          const library: LocalCollection = await requestResult(store.get(row.collectionId));
          if (library.sync) {
            library.sync.removed[row.sync.id] = {
              localId: row.id,
              revision: row.sync.revision,
              acknowledged: false,
            };
            store.put(library);
          }
        }
      }
      for (const id of ids) {
        const children: LocalPhoto[] = await requestResult(photos.index('itemId').getAll(id));
        for (const child of children) {
          photos.delete(child.id);
          if (child.storage === 'opfs') files.push(child.id);
        }
        items.delete(id);
      }
      if ('collectionId' in target) tx.objectStore('collections').delete(target.collectionId);
      return files;
    });
    for (const id of files) await this.deleteOpfs(id);
  }

  async addPhoto(itemId: string, file: File): Promise<LocalPhoto> {
    if (!(await this.getItem(itemId))) throw new Error('LOCAL_ITEM_SCOPE');
    const photo = await this.stagePhoto(itemId, file);
    try {
      return await this.write(['collections', 'items', 'photos'], async (tx) => {
        // OPFS may finish after a second editor has deleted the item or added another photo.
        await this.touchPhotos(tx, itemId);
        const store = tx.objectStore('photos');
        photo.sortOrder = await requestResult(store.index('itemId').count(itemId));
        photo.isPrimary = photo.sortOrder === 0;
        store.add(photo);
        return photo;
      });
    } catch (error) {
      if (photo.storage === 'opfs') await this.deleteOpfs(photo.id);
      throw error;
    }
  }

  private async stagePhoto(itemId: string, file: File): Promise<LocalPhoto> {
    validatePhoto(file);
    const photo: LocalPhoto = {
      id: crypto.randomUUID(),
      itemId,
      frame: null,
      filename: file.name || 'photo',
      mediaType: file.type,
      byteSize: file.size,
      sortOrder: 0,
      isPrimary: false,
      storage: 'indexeddb',
      createdAt: new Date().toISOString(),
    };
    if (await this.writeOpfs(photo.id, file)) {
      photo.storage = 'opfs';
    } else {
      photo.body = (await blobBytes(file)).slice().buffer as ArrayBuffer;
    }
    return photo;
  }

  async replacePhoto(itemId: string, id: string, file: File): Promise<LocalPhoto> {
    validatePhoto(file);
    const body = (await blobBytes(file)).slice().buffer as ArrayBuffer;
    let removeFile = false;
    const updated = await this.mutatePhotos(itemId, (photos) => {
      const current = photos.find((p) => p.id === id);
      if (!current) throw new Error('LOCAL_PHOTO_SCOPE');
      removeFile = current.storage === 'opfs';
      return photos.map((p) =>
        p.id !== id
          ? p
          : {
              ...p,
              storage: 'indexeddb',
              frame: null,
              syncMediaId: undefined,
              body,
              filename: file.name || 'photo',
              mediaType: file.type,
              byteSize: file.size,
            },
      );
    });
    if (removeFile) await this.deleteOpfs(id);
    return updated.find((p) => p.id === id)!;
  }

  async listPhotos(itemId: string): Promise<LocalPhoto[]> {
    const photos = await this.byIndex<LocalPhoto>('photos', 'itemId', itemId);
    return normalizePhotos(photos);
  }

  async setPhotoFrame(
    itemId: string,
    photoId: string,
    frame: PhotoFramePosition,
  ): Promise<LocalPhoto> {
    if (!validPhotoPosition(frame)) throw new Error('LOCAL_PHOTO_FRAME');
    const { x, y } = frame;
    return this.write(['collections', 'items', 'photos'], async (tx) => {
      const store = tx.objectStore('photos');
      const photo: LocalPhoto | undefined = await requestResult(store.get(photoId));
      if (!photo || photo.itemId !== itemId) throw new Error('LOCAL_PHOTO_SCOPE');
      if (photo.frame?.x === x && photo.frame.y === y) return photo;
      await this.touchPhotos(tx, itemId, true);
      photo.frame = { x, y };
      store.put(photo);
      return photo;
    });
  }

  // Builds 46–48 stored only a percentage pair keyed by the local photo UUID.
  // Inspect those keys, not every original in the library. Don't mark a stale
  // item dirty before the incoming revision and its server crop are checked.
  async migratePhotoFrames(
    collectionId: string,
    ownerId: string,
    remote: ReadonlyMap<string, SyncItem>,
    check: () => void,
  ) {
    const prefix = 'oma.photoFrame.';
    let keys: string[];
    try {
      keys = Object.keys(localStorage).filter((key) => key.startsWith(prefix));
    } catch {
      return;
    }
    if (!keys.length) return;
    const migrated = await this.write(
      ['collections', 'items', 'photos'],
      async (tx) => {
        const library: LocalCollection | undefined = await requestResult(
          tx.objectStore('collections').get(collectionId),
        );
        if (!library?.sync?.enabled || library.sync.ownerId !== ownerId)
          throw new Error('SYNC_INACTIVE');
        const photos = tx.objectStore('photos');
        const moved = [];
        const dirty = new Set<string>();
        for (const key of keys) {
          check();
          const id = key.slice(prefix.length);
          const legacy = legacyPhotoPosition(id);
          if (!legacy) continue;
          const photo: LocalPhoto | undefined = await requestResult(photos.get(id));
          if (!photo || photo.frame !== undefined) continue;
          const row: LocalCollectionItem | undefined = await requestResult(
            tx.objectStore('items').get(photo.itemId),
          );
          if (!row || row.collectionId !== collectionId) continue;
          const server = row.sync && remote.get(row.sync.id);
          if (
            row.sync &&
            (!server || server.media_pending || server.revision !== row.sync.revision)
          )
            continue;
          // Only the unchanged, linked gallery has a trustworthy one-to-one order.
          const ref =
            server && row.sync?.photoVersion === row.photoVersion
              ? [...server.media].sort((a, b) => a.sort_order - b.sort_order)[photo.sortOrder]
              : undefined;
          if (ref) {
            if (ref.filename !== photo.filename || ref.byte_size !== photo.byteSize) continue;
            photo.syncMediaId = ref.id;
          }
          if (ref?.frame != null) {
            if (!validPhotoPosition(ref.frame)) throw new Error('SYNC_MEDIA');
            photo.frame = { x: ref.frame.x, y: ref.frame.y };
          } else {
            if (!ref && server?.media.some((p) => p.frame)) continue;
            photo.frame = legacy;
            dirty.add(row.id);
          }
          check();
          photos.put(photo);
          moved.push({ key, legacy, id });
        }
        for (const id of dirty) await this.touchPhotos(tx, id, true);
        check();
        return moved;
      },
      false,
    );
    for (const { key, legacy, id } of migrated) {
      const current = legacyPhotoPosition(id);
      if (current?.x === legacy.x && current.y === legacy.y) {
        try {
          localStorage.removeItem(key);
        } catch {
          /* IndexedDB is authoritative now. */
        }
      }
    }
  }

  async setPrimaryPhoto(itemId: string, photoId: string): Promise<LocalPhoto[]> {
    return this.mutatePhotos(itemId, (photos) => {
      if (!photos.some((photo) => photo.id === photoId)) throw new Error('LOCAL_PHOTO_SCOPE');
      return photos.map((photo) => ({ ...photo, isPrimary: photo.id === photoId }));
    });
  }

  async reorderPhotos(itemId: string, orderedPhotoIds: string[]): Promise<LocalPhoto[]> {
    return this.mutatePhotos(itemId, (photos) => {
      if (
        orderedPhotoIds.length !== photos.length ||
        new Set(orderedPhotoIds).size !== photos.length ||
        orderedPhotoIds.some((id) => !photos.some((photo) => photo.id === id))
      ) {
        throw new Error('LOCAL_PHOTO_SCOPE');
      }
      const order = new Map(orderedPhotoIds.map((id, index) => [id, index]));
      return [...photos].sort((left, right) => order.get(left.id)! - order.get(right.id)!);
    });
  }

  async movePhoto(itemId: string, photoId: string, offset: -1 | 1): Promise<LocalPhoto[]> {
    return this.mutatePhotos(itemId, (photos) => {
      const index = photos.findIndex((photo) => photo.id === photoId);
      const target = index + offset;
      if (index < 0) throw new Error('LOCAL_PHOTO_SCOPE');
      if (target < 0 || target >= photos.length) return photos;
      const ordered = [...photos];
      [ordered[index], ordered[target]] = [ordered[target], ordered[index]];
      return ordered;
    });
  }

  async photoBlob(photo: LocalPhoto): Promise<Blob> {
    if (photo.storage === 'indexeddb' && photo.body) {
      if (!photo.body.byteLength || photo.body.byteLength !== photo.byteSize)
        throw new Error('LOCAL_PHOTO_MISSING');
      return new Blob([photo.body], { type: photo.mediaType });
    }
    const root = await this.opfsRoot();
    if (!root) throw new Error('LOCAL_PHOTO_MISSING');
    try {
      const handle = await root.getFileHandle(photo.id);
      const file = await handle.getFile();
      if (!file.size || file.size !== photo.byteSize) throw new Error('LOCAL_PHOTO_MISSING');
      return file;
    } catch {
      throw new Error('LOCAL_PHOTO_MISSING');
    }
  }

  async deletePhoto(photo: LocalPhoto): Promise<void> {
    const removed = await this.deletePhotoRecord(photo.itemId, photo.id);
    if (removed.storage === 'opfs') await this.deleteOpfs(removed.id);
  }

  async stats(collectionId: string): Promise<LocalCollectionStats> {
    const items = (await this.listItems(collectionId)).filter((item) => !isLocalTrash(item));
    const totals = new Map<string, bigint>();
    let unknownPrices = 0;
    for (const item of items) {
      if (item.price === null || item.currency === null) {
        unknownPrices += 1;
      } else {
        // Add ten-thousandths exactly, including values beyond Number.MAX_SAFE_INTEGER.
        const [whole, fraction = ''] = item.price.split('.');
        const amount = BigInt(whole + fraction.padEnd(4, '0'));
        totals.set(item.currency, (totals.get(item.currency) ?? 0n) + amount);
      }
    }
    return {
      total: items.length,
      current: items.filter((item) => item.lifecycleStatus === 'owned').length,
      duplicate: items.filter((item) => item.holdingRole === 'duplicate').length,
      former: items.filter((item) => item.lifecycleStatus !== 'owned').length,
      knownPrices: Object.fromEntries(
        [...totals].map(([currency, total]) => [currency, formatMoneyTotal(total)]),
      ),
      unknownPrices,
    };
  }

  async inspectPortableZip(file: File): Promise<LocalRestorePreview> {
    const archive = await inspectArchive(file).catch((error: unknown) => {
      if (error instanceof Error && error.message.startsWith('LOCAL_RESTORE_')) throw error;
      throw new Error('LOCAL_RESTORE_FORMAT', { cause: error });
    });
    const tables = archive.data['tables'] as Record<string, JsonRecord[]>;
    return {
      version: String(archive.manifest['version']),
      collections: tables['Collections'].length,
      items: tables['CollectionItems'].length,
      photos: tables['Media'].length,
      names: tables['Collections'].map((row) => String(row['name'] ?? '')),
      sourceSha256: archive.sourceSha256,
    };
  }

  async importPortableZip(
    file: File,
  ): Promise<{ collections: number; items: number; photos: number }> {
    const { collectionIds, items, photos } = await this.restorePortableCollections(file);
    return { collections: collectionIds.length, items, photos };
  }

  // IndexedDB lists rows in random UUID order. Preserve the order in the backup.
  async restorePortableCollections(file: File) {
    const archive = await inspectArchive(file);
    const tables = archive.data['tables'] as Record<PortableTableName, JsonRecord[]>;
    const collectionMap = new Map<string, string>();
    const itemMap = new Map<string, string>();
    const createdCollections: LocalCollection[] = [];
    const createdItems: LocalCollectionItem[] = [];
    const createdPhotos: LocalPhoto[] = [];
    try {
      for (const source of tables.Collections) {
        const now = new Date().toISOString();
        const collection: LocalCollection = {
          id: crypto.randomUUID(),
          name: String(source['name'] ?? '').trim() || 'OMA VERSTAS',
          description: String(source['description'] ?? '').trim(),
          createdAt: now,
          updatedAt: now,
        };
        collection.portableTables = {
          Tags: tables.Tags,
          Categories: tables.Categories.filter(
            (row) => String(row['collection_id']) === String(source['id']),
          ),
          CharacteristicDefinitions: tables.CharacteristicDefinitions.filter(
            (row) => String(row['collection_id']) === String(source['id']),
          ),
        };
        collectionMap.set(String(source['id']), collection.id);
        createdCollections.push(collection);
      }
      const catalogue = new Map(
        tables.CatalogueReferences.map((row) => [
          String(row['id'] ?? row['catalogue_item_id']),
          row,
        ]),
      );
      for (const source of tables.CollectionItems) {
        const sourceId = String(source['id']);
        const sourceCollection = String(source['collection_id']);
        const collectionId = collectionMap.get(sourceCollection);
        if (!collectionId) throw new Error('LOCAL_RESTORE_RELATIONSHIP');
        const related = relatedPortableRecords(tables, sourceId);
        const acquisition = related.Acquisitions?.[0];
        const catalogueId = source['catalogue_item_id']
          ? String(source['catalogue_item_id'])
          : null;
        const item = this.itemRecord(collectionId, {
          name: String(source['name'] || 'Imported item'),
          modelManufacturer: String(source['model_manufacturer'] ?? ''),
          issueNumber: String(source['issue_number'] ?? ''),
          series: String(source['series'] ?? ''),
          scale: String(source['scale'] ?? ''),
          condition: String(source['condition'] ?? 'unknown'),
          lifecycleStatus: String(source['lifecycle_status'] ?? 'owned'),
          archivedAt: typeof source['archived_at'] === 'string' ? source['archived_at'] : null,
          holdingRole: String(source['holding_role'] ?? 'collection'),
          price: acquisition?.['price'] == null ? null : String(acquisition['price']),
          currency: acquisition?.['currency'] == null ? null : String(acquisition['currency']),
          acquisitionDate:
            acquisition?.['date_start'] == null ? null : String(acquisition['date_start']),
          notes: String(
            ('private_notes' in source ? source['private_notes'] : source['description']) ?? '',
          ),
          catalogueItemId: catalogueId,
          catalogueReference: catalogueId ? catalogue.get(catalogueId) : undefined,
          characteristics: importedCharacteristics(source),
          portableRecords: related,
          portableSource: itemMetadata(source),
        });
        itemMap.set(sourceId, item.id);
        createdItems.push(item);
      }
      const importedPhotos = new Map<
        string,
        { photo: LocalPhoto; source: JsonRecord; sourceIndex: number }[]
      >();
      for (const [sourceIndex, source] of tables.Media.entries()) {
        const targetItem = itemMap.get(String(source['collection_item_id']));
        const path = String(source['archive_path'] ?? '');
        const body = archive.files[path];
        if (!targetItem || !body) throw new Error('LOCAL_RESTORE_MEDIA');
        const photo = await this.stagePhoto(
          targetItem,
          new File(
            [body.slice().buffer as ArrayBuffer],
            String(source['original_filename'] ?? 'photo'),
            {
              type: String(
                source['detected_media_type'] ??
                  source['declared_media_type'] ??
                  'application/octet-stream',
              ),
            },
          ),
        );
        createdPhotos.push(photo);
        const group = importedPhotos.get(targetItem) ?? [];
        group.push({ photo, source, sourceIndex });
        importedPhotos.set(targetItem, group);
      }
      for (const group of importedPhotos.values()) {
        const ordered = [...group].sort((left, right) => {
          const leftOrder = portablePhotoOrder(left.source['sort_order'], left.sourceIndex);
          const rightOrder = portablePhotoOrder(right.source['sort_order'], right.sourceIndex);
          return leftOrder - rightOrder || left.sourceIndex - right.sourceIndex;
        });
        const primary = ordered.find(({ source }) => source['is_primary'] === true) ?? ordered[0];
        ordered.forEach(({ photo }, index) => {
          photo.sortOrder = index;
          photo.isPrimary = primary.photo === photo;
        });
      }
      // Stage file writes first. A reader must never see a partially imported library.
      await this.write(['collections', 'items', 'photos'], async (tx) => {
        const store = tx.objectStore('collections');
        const existing: LocalCollection[] = await requestResult(store.getAll());
        const names = new Set(existing.map((collection) => collection.name));
        for (const collection of createdCollections) {
          const base = collection.name;
          for (let n = 2; names.has(collection.name); n++) collection.name = base + ' (' + n + ')';
          names.add(collection.name);
          store.add(collection);
        }
        for (const item of createdItems) tx.objectStore('items').add(item);
        for (const photo of createdPhotos) tx.objectStore('photos').add(photo);
      });
      return {
        collectionIds: createdCollections.map((row) => row.id),
        items: createdItems.length,
        photos: createdPhotos.length,
      };
    } catch (error) {
      for (const photo of createdPhotos)
        if (photo.storage === 'opfs') await this.deleteOpfs(photo.id);
      throw error;
    }
  }

  async exportPortableZip(collectionId: string): Promise<Blob> {
    const collection = await this.get<LocalCollection>('collections', collectionId);
    if (!collection) throw new Error('LOCAL_COLLECTION_MISSING');
    const items = await this.listItems(collectionId);
    const tables = REQUIRED_TABLES.reduce(
      (result, name) => ({ ...result, [name]: [] }),
      {} as Record<PortableTableName, JsonRecord[]>,
    );
    tables.Collections.push({
      id: collection.id,
      name: collection.name,
      description: collection.description,
      is_default: false,
      visibility: 'private',
      created_at: collection.createdAt,
      updated_at: collection.updatedAt,
    });
    for (const [name, rows] of Object.entries(collection.portableTables ?? {})) {
      if (!REQUIRED_TABLES.includes(name as PortableTableName)) continue;
      for (const row of rows ?? []) {
        tables[name as PortableTableName].push({
          ...row,
          collection_id: row['collection_id'] ? collection.id : undefined,
        });
      }
    }
    const photoBodies: Record<string, Uint8Array> = {};
    const photoManifest: JsonRecord[] = [];
    const catalogueReferences = new Set<string>();
    for (const item of items) {
      const deleted = item.characteristics['oma.deletedAt'] || null;
      const attributes = { ...item.characteristics };
      if (collection.sync && item.sync?.id) {
        attributes[portableMatchKey] = await portableMatch(collection.sync.remoteId, item.sync.id);
      }
      tables.CollectionItems.push({
        ...itemMetadata(item.portableSource ?? {}),
        deleted_at: deleted,
        purge_after: deleted ? localPurgeAfter(deleted) : null,
        archived_at:
          item.lifecycleStatus === 'owned'
            ? null
            : (item.archivedAt ?? (deleted ? item.updatedAt : null)),
        id: item.id,
        collection_id: collection.id,
        catalogue_item_id: item.catalogueItemId,
        category_id: item.portableSource?.['category_id'] ?? null,
        ...(Object.keys(attributes).length ? { oma_local_characteristics: attributes } : {}),
        name: item.name,
        model_manufacturer: item.modelManufacturer || null,
        issue_number: item.issueNumber || null,
        series: item.series || null,
        scale: item.scale || null,
        condition: item.condition,
        lifecycle_status: item.lifecycleStatus,
        holding_role: item.holdingRole,
        private_notes: item.notes || null,
        visibility: 'private',
        created_at: item.createdAt,
        updated_at: item.updatedAt,
      });
      if (
        item.catalogueItemId &&
        item.catalogueReference &&
        !catalogueReferences.has(item.catalogueItemId)
      ) {
        catalogueReferences.add(item.catalogueItemId);
        tables.CatalogueReferences.push(item.catalogueReference);
      }
      appendPortableRecords(tables, recordsWithDisposition(item), item.id, collection.id);
      const sourceAcquisition = item.portableRecords?.Acquisitions?.[0];
      if (
        sourceAcquisition ||
        item.price !== null ||
        item.currency !== null ||
        item.acquisitionDate !== null
      ) {
        const dateChanged = (sourceAcquisition?.['date_start'] ?? null) !== item.acquisitionDate;
        tables.Acquisitions.push({
          ...(sourceAcquisition ?? {}),
          id: sourceAcquisition?.['id'] ?? crypto.randomUUID(),
          collection_item_id: item.id,
          acquisition_type: sourceAcquisition?.['acquisition_type'] ?? 'purchase',
          date_start: item.acquisitionDate,
          ...(dateChanged
            ? {
                date_precision: item.acquisitionDate ? 'exact_day' : 'unknown',
                date_end: null,
                date_display_text: null,
              }
            : {
                date_precision:
                  sourceAcquisition?.['date_precision'] ??
                  (item.acquisitionDate ? 'exact_day' : 'unknown'),
              }),
          price: item.price,
          currency: item.currency,
        });
      }
      for (const photo of await this.listPhotos(item.id)) {
        const bytes = await blobBytes(await this.photoBlob(photo));
        const path = `photos/${collection.id}/${item.id}/${photo.id}/${safeFilename(photo.filename)}`;
        photoBodies[path] = bytes;
        tables.Media.push({
          id: photo.id,
          collection_item_id: item.id,
          archive_path: path,
          original_filename: photo.filename,
          declared_media_type: photo.mediaType,
          detected_media_type: photo.mediaType,
          byte_size: photo.byteSize,
          processing_status: 'ready',
          sort_order: photo.sortOrder,
          is_primary: photo.isPrimary,
          created_at: photo.createdAt,
        });
        photoManifest.push({
          media_id: photo.id,
          archive_path: path,
          byte_size: bytes.byteLength,
          sha256: await sha256(bytes),
        });
      }
    }
    const generatedAt = new Date().toISOString();
    const data = {
      format: 'scale-model-collection-portable-data',
      version: '1.3',
      scope: 'collection',
      collection_id: collection.id,
      generated_at: generatedAt,
      tables,
    };
    const dataBytes = strToU8(`${JSON.stringify(data)}\n`);
    const workbookBytes = readableWorkbook(collection, items);
    const files: Record<string, Uint8Array> = {
      'data.json': dataBytes,
      'collection.xlsx': workbookBytes,
      ...photoBodies,
    };
    const integrity: Record<string, JsonRecord> = {};
    for (const [path, body] of Object.entries(files)) {
      integrity[path] = { byte_size: body.byteLength, sha256: await sha256(body) };
    }
    const manifest = {
      format: 'scale-model-collection-portable-export',
      version: '1.3',
      export_id: crypto.randomUUID(),
      scope: 'collection',
      collection_id: collection.id,
      snapshot_at: generatedAt,
      generated_at: generatedAt,
      canonical_data: 'data.json',
      convenience_workbook: 'collection.xlsx',
      files: ['manifest.json', ...Object.keys(files)],
      file_integrity: integrity,
      sheets: Object.fromEntries(Object.entries(tables).map(([name, rows]) => [name, rows.length])),
      tables: Object.fromEntries(Object.entries(tables).map(([name, rows]) => [name, rows.length])),
      photos: photoManifest,
    };
    const archive = buildZip({
      ...files,
      'manifest.json': strToU8(JSON.stringify(manifest, null, 2)),
    });
    return new Blob([archive.slice().buffer as ArrayBuffer], { type: 'application/zip' });
  }

  // Photo edits do not change the editor's updatedAt token. Track them separately so that
  // a pull can never replace a newer gallery, including a replacement with the same name and size.
  private async touchPhotos(tx: IDBTransaction, itemId: string, frameOnly = false) {
    const store = tx.objectStore('items');
    const row: LocalCollectionItem | undefined = await requestResult(store.get(itemId));
    if (!row) throw new Error('LOCAL_ITEM_SCOPE');
    const library: LocalCollection = await requestResult(
      tx.objectStore('collections').get(row.collectionId),
    );
    if (!library.sync) return;
    if (!frameOnly) delete row.framesOnly;
    else if (row.sync && row.sync.photoVersion === row.photoVersion) row.framesOnly = true;
    row.photoVersion = new Date(
      Math.max(Date.now(), Date.parse(row.photoVersion ?? '') + 1 || 0),
    ).toISOString();
    store.put(row);
  }

  async disconnectSync(ownerId?: string, id?: string) {
    return this.write(
      ['collections'],
      async (tx) => {
        const store = tx.objectStore('collections');
        const libraries: LocalCollection[] = await requestResult(store.getAll());
        for (const row of libraries) {
          if (row.sync && (!ownerId || row.sync.ownerId === ownerId) && (!id || row.id === id)) {
            row.sync.enabled = false;
            store.put(row);
          }
        }
      },
      false,
    );
  }

  async connectSync(id: string, ownerId: string, remoteId: string) {
    return this.write(
      ['collections'],
      async (tx) => {
        const store = tx.objectStore('collections');
        const libraries: LocalCollection[] = await requestResult(store.getAll());
        const library = libraries.find((c) => c.id === id);
        if (!library) throw new Error('LOCAL_COLLECTION_MISSING');
        if (library.sync && library.sync.ownerId !== ownerId) throw new Error('SYNC_OWNER');
        if (
          (library.sync && library.sync.remoteId !== remoteId) ||
          libraries.some(
            (c) => c.id !== id && c.sync?.ownerId === ownerId && c.sync.remoteId === remoteId,
          )
        )
          throw new Error('SYNC_COLLECTION');
        library.sync ??= { ownerId, remoteId, enabled: true, removed: {} };
        library.sync.enabled = true;
        store.put(library);
        return library.sync;
      },
      false,
    );
  }

  // Local changes made while waiting for the server survive. The next sync sees the new version.
  async updateSync(
    id: string,
    ownerId: string,
    change: (binding: SyncBinding, item?: LocalCollectionItem) => void,
    localId?: string,
  ) {
    return this.write(
      ['collections', 'items'],
      async (tx) => {
        const store = tx.objectStore('collections');
        const library: LocalCollection | undefined = await requestResult(store.get(id));
        if (!library?.sync || library.sync.ownerId !== ownerId || !library.sync.enabled)
          throw new Error('SYNC_INACTIVE');
        const items = tx.objectStore('items');
        const item: LocalCollectionItem | undefined = localId
          ? await requestResult(items.get(localId))
          : undefined;
        if (item && item.collectionId !== id) throw new Error('LOCAL_ITEM_SCOPE');
        change(library.sync, item);
        if (item) items.put(item);
        store.put(library);
        return library.sync;
      },
      false,
    );
  }

  // Stage new originals before changing any live records. Recheck the item, gallery, account
  // binding and caller's session in the same commit, then retire only superseded OPFS files.
  async applySyncItem(
    ownerId: string,
    expected: SyncVersion | undefined,
    row: LocalCollectionItem & { sync: SyncLink },
    images: {
      source: File | LocalPhoto;
      primary: boolean;
      frame?: PhotoFramePosition | null;
      syncMediaId?: string;
    }[],
    check: () => void,
  ) {
    const staged: LocalPhoto[] = [];
    const originals = new Set<string>();
    const photos: LocalPhoto[] = [];
    try {
      for (const { source, primary, frame, syncMediaId } of images) {
        check();
        if (frame != null && !validPhotoPosition(frame)) throw new Error('SYNC_MEDIA');
        let photo: LocalPhoto;
        if (source instanceof File) {
          photo = await this.stagePhoto(row.id, source);
          staged.push(photo);
        } else {
          photo = source;
          originals.add(photo.id);
        }
        photos.push({
          ...photo,
          isPrimary: primary,
          sortOrder: photos.length,
          frame: frame === undefined ? photo.frame : frame && { x: frame.x, y: frame.y },
          syncMediaId: syncMediaId ?? photo.syncMediaId,
        });
      }
      const retired = await this.write(
        ['collections', 'items', 'photos'],
        async (tx) => {
          const libraries = tx.objectStore('collections');
          const library: LocalCollection | undefined = await requestResult(
            libraries.get(row.collectionId),
          );
          if (!library?.sync?.enabled || library.sync.ownerId !== ownerId)
            throw new Error('SYNC_INACTIVE');
          const items = tx.objectStore('items');
          const current: LocalCollectionItem | undefined = await requestResult(items.get(row.id));
          if (
            current?.updatedAt !== expected?.updatedAt ||
            current?.photoVersion !== expected?.photoVersion ||
            (current && current.collectionId !== row.collectionId)
          )
            throw new Error('SYNC_STALE');
          const store = tx.objectStore('photos');
          const old: LocalPhoto[] = await requestResult(store.index('itemId').getAll(row.id));
          check();
          for (const photo of old) if (!originals.has(photo.id)) store.delete(photo.id);
          for (const photo of photos) {
            if (originals.has(photo.id)) {
              if (photo.itemId !== row.id || !old.some((p) => p.id === photo.id))
                throw new Error('LOCAL_PHOTO_SCOPE');
              store.put(photo);
            } else store.add(photo);
          }
          if (library.sync.removed[row.sync.id]) {
            delete library.sync.removed[row.sync.id];
            libraries.put(library);
          }
          items.put(row);
          return old.filter((p) => p.storage === 'opfs' && !originals.has(p.id));
        },
        false,
      );
      for (const photo of retired) await this.deleteOpfs(photo.id);
    } catch (error) {
      for (const photo of staged) if (photo.storage === 'opfs') await this.deleteOpfs(photo.id);
      throw error;
    }
  }

  private async open(): Promise<IDBDatabase> {
    if (!this.database) {
      const connection = desktopRuntimeAvailable()
        ? openDesktopLibrary((row) => this.photoBlob(row))
        : openLibrary();
      this.database = connection
        .then((db) => {
          const reset = () => {
            this.database = undefined;
          };
          db.addEventListener('close', reset, { once: true });
          db.addEventListener('versionchange', reset, { once: true });
          return db;
        })
        .catch((error) => {
          this.database = undefined;
          throw error;
        });
    }
    return this.database;
  }

  private async all<T>(store: string): Promise<T[]> {
    const db = await this.open();
    return requestResult<T[]>(db.transaction(store).objectStore(store).getAll());
  }

  private async get<T>(store: string, key: IDBValidKey): Promise<T | undefined> {
    const db = await this.open();
    return requestResult<T | undefined>(db.transaction(store).objectStore(store).get(key));
  }

  // Await only requests from this transaction inside the callback. In particular,
  // file I/O must happen outside the IndexedDB transaction for WebKit.
  private async write<T>(
    stores: string[],
    change: (tx: IDBTransaction) => T | Promise<T>,
    notify = true,
  ): Promise<T> {
    const tx = (await this.open()).transaction(stores, 'readwrite');
    const done = transactionDone(tx);
    try {
      const result = await change(tx);
      await done;
      if (notify) this.localChanges.next();
      return result;
    } catch (error) {
      try {
        tx.abort();
      } catch {
        /* The browser may have aborted the transaction already. */
      }
      await done.catch(() => undefined);
      if (isQuotaError(error)) throw new Error('LOCAL_STORAGE_QUOTA', { cause: error });
      throw error;
    }
  }

  private async byIndex<T>(store: string, index: string, key: IDBValidKey): Promise<T[]> {
    const db = await this.open();
    return requestResult<T[]>(db.transaction(store).objectStore(store).index(index).getAll(key));
  }

  private async mutatePhotos(
    itemId: string,
    mutation: (photos: LocalPhoto[]) => LocalPhoto[],
  ): Promise<LocalPhoto[]> {
    return this.write(['collections', 'items', 'photos'], async (tx) => {
      await this.touchPhotos(tx, itemId);
      const store = tx.objectStore('photos');
      const current = normalizePhotos(await requestResult(store.index('itemId').getAll(itemId)));
      const result = normalizePhotos(
        mutation(current).map((photo, sortOrder) => ({ ...photo, sortOrder })),
      );
      if (
        result.length !== current.length ||
        new Set(result.map((photo) => photo.id)).size !== current.length ||
        result.some((photo) => photo.itemId !== itemId)
      )
        throw new Error('LOCAL_PHOTO_SCOPE');
      for (const photo of result) store.put(photo);
      return result;
    });
  }

  private async deletePhotoRecord(itemId: string, photoId: string): Promise<LocalPhoto> {
    return this.write(['collections', 'items', 'photos'], async (tx) => {
      await this.touchPhotos(tx, itemId);
      const store = tx.objectStore('photos');
      const photos = normalizePhotos(await requestResult(store.index('itemId').getAll(itemId)));
      const removed = photos.find((photo) => photo.id === photoId);
      if (!removed) throw new Error('LOCAL_PHOTO_SCOPE');
      store.delete(photoId);
      for (const photo of normalizePhotos(photos.filter((row) => row.id !== photoId)))
        store.put(photo);
      return removed;
    });
  }

  private async opfsRoot(): Promise<FileSystemDirectoryHandle | null> {
    const storage = navigator.storage as StorageManager & {
      getDirectory?: () => Promise<FileSystemDirectoryHandle>;
    };
    if (!storage?.getDirectory) return null;
    try {
      return await storage.getDirectory();
    } catch {
      return null;
    }
  }

  private async writeOpfs(id: string, blob: Blob): Promise<boolean> {
    const root = await this.opfsRoot();
    if (!root) return false;
    let writable: FileSystemWritableFileStream | undefined;
    try {
      const handle = await root.getFileHandle(id, { create: true });
      writable = await handle.createWritable();
      await writable.write(blob);
      await writable.close();
      return true;
    } catch (error) {
      await writable?.abort().catch(() => undefined);
      await this.deleteOpfs(id);
      if (isQuotaError(error)) throw new Error('LOCAL_STORAGE_QUOTA', { cause: error });
      return false;
    }
  }

  private async deleteOpfs(id: string): Promise<void> {
    const root = await this.opfsRoot();
    if (!root) return;
    try {
      await root.removeEntry(id);
    } catch {
      // Already absent is the desired end state.
    }
  }
}

// The website wraps the portable file in a ZIP with human-readable PDF reports.
const reportFiles = new Set(['report.pdf', 'collection.pdf', 'duplicates.pdf', 'archive.pdf']);

function unpack(source: Uint8Array, allowReports: boolean) {
  if (source.length > MAX_ARCHIVE_BYTES) throw new Error('LOCAL_RESTORE_TOO_LARGE');
  let stored = true;
  let members = 0;
  let expanded = 0;
  const names = new Set<string>();
  const files = unzipSync(source, {
    filter(info) {
      members += 1;
      if (members > MAX_ARCHIVE_MEMBERS) throw new Error('LOCAL_RESTORE_MEMBER_LIMIT');
      if (!safePath(info.name) || names.has(info.name)) throw new Error('LOCAL_RESTORE_PATH');
      names.add(info.name);
      expanded += info.originalSize;
      if (expanded > MAX_EXPANDED_BYTES) throw new Error('LOCAL_RESTORE_EXPANDED_LIMIT');
      if (
        info.originalSize > 0 &&
        (info.size === 0 || info.originalSize / info.size > MAX_COMPRESSION_RATIO)
      ) {
        throw new Error('LOCAL_RESTORE_COMPRESSION_LIMIT');
      }
      if (info.compression !== 0 || info.originalSize !== info.size) stored = false;
      return !reportFiles.has(info.name);
    },
  });
  if (names.has('backup.zip')) {
    if (
      !allowReports ||
      !stored ||
      !names.has('report.pdf') ||
      [...names].some((name) => name !== 'backup.zip' && !reportFiles.has(name))
    ) {
      throw new Error('LOCAL_RESTORE_FORMAT');
    }
  } else if (names.size !== Object.keys(files).length) {
    throw new Error('LOCAL_RESTORE_FILE_SET');
  }
  return files;
}

async function inspectArchive(file: File): Promise<PortableArchive> {
  if (file.size > MAX_ARCHIVE_BYTES) throw new Error('LOCAL_RESTORE_TOO_LARGE');
  let source = await blobBytes(file);
  let files = unpack(source, true);
  if (files['backup.zip']) {
    source = files['backup.zip'];
    files = unpack(source, false);
  }
  const manifest = jsonFile(files, 'manifest.json');
  if (manifest['format'] !== 'scale-model-collection-portable-export') {
    if (files['account-data.json']) throw new Error('LOCAL_RESTORE_ACCOUNT_DATA_UNSUPPORTED');
    throw new Error('LOCAL_RESTORE_FORMAT');
  }
  if (String(manifest['version']) !== '1.3') throw new Error('LOCAL_RESTORE_VERSION');
  const listed = manifest['files'];
  const integrity = manifest['file_integrity'];
  if (
    !Array.isArray(listed) ||
    !isRecord(integrity) ||
    !sameSet(listed.map(String), Object.keys(files))
  ) {
    throw new Error('LOCAL_RESTORE_FILE_SET');
  }
  for (const [path, expected] of Object.entries(integrity)) {
    if (!isRecord(expected) || !files[path]) throw new Error('LOCAL_RESTORE_FILE_SET');
    if (
      files[path].byteLength !== Number(expected['byte_size']) ||
      (await sha256(files[path])) !== expected['sha256']
    ) {
      throw new Error('LOCAL_RESTORE_CHECKSUM');
    }
  }
  const data = jsonFile(files, 'data.json');
  if (
    data['format'] !== 'scale-model-collection-portable-data' ||
    String(data['version']) !== '1.3'
  ) {
    throw new Error('LOCAL_RESTORE_DATA_FORMAT');
  }
  const tables = data['tables'];
  if (!isRecord(tables) || REQUIRED_TABLES.some((name) => !Array.isArray(tables[name]))) {
    throw new Error('LOCAL_RESTORE_TABLES');
  }
  validateRelationships(tables as Record<string, JsonRecord[]>, manifest);
  return { manifest, data, files, sourceSha256: await sha256(source) };
}

export function isLocalTrash(item: LocalCollectionItem): boolean {
  return !!item.characteristics?.['oma.deletedAt'];
}

export function localPurgeAfter(deleted: string): string {
  return new Date(Date.parse(deleted) + 30 * 86400000).toISOString();
}

// Keep the live trash state in exactly one place so a later restore survives re-export.
function itemMetadata(source: JsonRecord): JsonRecord {
  const metadata = { ...source };
  delete metadata['deleted_at'];
  delete metadata['purge_after'];
  delete metadata['deletion_generation_id'];
  delete metadata['oma_local_characteristics'];
  return metadata;
}

function importedCharacteristics(source: JsonRecord): Record<string, string> {
  const attrs = localCharacteristics(source['oma_local_characteristics']);
  delete attrs['oma.deletionId'];
  if (source['deleted_at'] != null || attrs['oma.deletedAt']) {
    // As on the server, each restored copy starts its own recovery period.
    attrs['oma.deletedAt'] = new Date().toISOString();
    attrs['oma.deletionId'] = crypto.randomUUID();
  }
  return attrs;
}

// Earlier imports kept server deletion fields only in portableSource. The copy's
// original local creation time and ID are stable until its first explicit write.
function normalizeStoredItem(item: LocalCollectionItem): LocalCollectionItem {
  const source = item.portableSource;
  if (item.archivedAt === undefined && item.lifecycleStatus !== 'owned') {
    item.archivedAt =
      typeof source?.['archived_at'] === 'string'
        ? source['archived_at']
        : item.characteristics?.['oma.desktop.v2']
          ? item.updatedAt
          : null;
  }
  if (source?.['deleted_at'] != null && !isLocalTrash(item)) {
    item.characteristics = {
      ...item.characteristics,
      'oma.deletedAt': item.createdAt,
      'oma.deletionId': item.id,
    };
  }
  if (source && ('deleted_at' in source || 'oma_local_characteristics' in source)) {
    item.portableSource = itemMetadata(source);
  }
  return item;
}

function localCharacteristics(raw: unknown): Record<string, string> {
  if (!isRecord(raw)) return {};
  return Object.fromEntries(
    Object.entries(raw).filter((entry): entry is [string, string] => typeof entry[1] === 'string'),
  );
}

function validateRelationships(tables: Record<string, JsonRecord[]>, manifest: JsonRecord): void {
  const collections = new Set(tables['Collections'].map((row) => String(row['id'])));
  const items = new Set(tables['CollectionItems'].map((row) => String(row['id'])));
  // Primary keys drive the import's remapping. Repeated names are fine, but a
  // repeated key makes the destination of related history and photos ambiguous.
  if (
    !collections.size ||
    collections.size !== tables['Collections'].length ||
    items.size !== tables['CollectionItems'].length ||
    [...tables['Collections'], ...tables['CollectionItems']].some(
      (row) => row['id'] == null || row['id'] === '',
    )
  ) {
    throw new Error('LOCAL_RESTORE_RELATIONSHIP');
  }
  for (const row of tables['CollectionItems']) {
    if ((row['deleted_at'] != null) !== (row['purge_after'] != null)) {
      throw new Error('LOCAL_RESTORE_FORMAT');
    }
    if (!collections.has(String(row['collection_id']))) {
      throw new Error('LOCAL_RESTORE_RELATIONSHIP');
    }
  }
  for (const name of [
    'Acquisitions',
    'Packaging',
    'Valuations',
    'Dispositions',
    'CustomEvents',
    'CharacteristicValues',
    'CollectionItemExchangeOffers',
    'Media',
  ]) {
    if (tables[name].some((row) => !items.has(String(row['collection_item_id'])))) {
      throw new Error('LOCAL_RESTORE_RELATIONSHIP');
    }
  }
  const photos = manifest['photos'];
  if (!Array.isArray(photos) || photos.length !== tables['Media'].length)
    throw new Error('LOCAL_RESTORE_MEDIA');
  const media = new Map(tables['Media'].map((row) => [String(row['id']), row]));
  for (const entry of photos) {
    if (!isRecord(entry)) throw new Error('LOCAL_RESTORE_MEDIA');
    const row = media.get(String(entry['media_id']));
    if (!row || row['archive_path'] !== entry['archive_path'])
      throw new Error('LOCAL_RESTORE_MEDIA');
  }
}

function relatedPortableRecords(
  tables: Record<PortableTableName, JsonRecord[]>,
  itemId: string,
): Partial<Record<PortableTableName, JsonRecord[]>> {
  const result: Partial<Record<PortableTableName, JsonRecord[]>> = {};
  for (const name of REQUIRED_TABLES) {
    if (['Collections', 'CollectionItems', 'CatalogueReferences', 'Media'].includes(name)) continue;
    const matches = tables[name].filter(
      (row) => String(row['collection_item_id'] ?? '') === itemId,
    );
    if (matches.length) result[name] = matches;
  }
  return result;
}

function appendPortableRecords(
  tables: Record<PortableTableName, JsonRecord[]>,
  records: LocalCollectionItem['portableRecords'],
  itemId: string,
  collectionId: string,
): void {
  if (!records) return;
  for (const [name, rows] of Object.entries(records)) {
    if (!REQUIRED_TABLES.includes(name as PortableTableName) || name === 'Acquisitions') continue;
    for (const row of rows ?? []) {
      tables[name as PortableTableName].push({
        ...row,
        id: row['id'],
        collection_item_id: itemId,
        collection_id: row['collection_id'] ? collectionId : undefined,
      });
    }
  }
}

function readableWorkbook(collection: LocalCollection, items: LocalCollectionItem[]): Uint8Array {
  const rows = [
    [
      'Name',
      'Model manufacturer',
      'Issue number',
      'Series',
      'Scale',
      'Lifecycle',
      'Price',
      'Currency',
    ],
    ...items.map((item) => [
      item.name,
      item.modelManufacturer,
      item.issueNumber ?? '',
      item.series,
      item.scale,
      item.lifecycleStatus,
      item.price ?? '',
      item.currency ?? '',
    ]),
  ];
  const sheetRows = rows
    .map(
      (row, rowIndex) =>
        `<row r="${rowIndex + 1}">${row.map((value, columnIndex) => `<c r="${columnName(columnIndex)}${rowIndex + 1}" t="inlineStr"><is><t>${xmlEscape(String(value))}</t></is></c>`).join('')}</row>`,
    )
    .join('');
  return buildZip({
    '[Content_Types].xml': strToU8(
      '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
    ),
    '_rels/.rels': strToU8(
      '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
    ),
    'xl/workbook.xml': strToU8(
      `<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="${xmlEscape(collection.name.slice(0, 31) || 'Collection')}" sheetId="1" r:id="rId1"/></sheets></workbook>`,
    ),
    'xl/_rels/workbook.xml.rels': strToU8(
      '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
    ),
    'xl/worksheets/sheet1.xml': strToU8(
      `<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>${sheetRows}</sheetData></worksheet>`,
    ),
  });
}

function buildZip(files: Record<string, Uint8Array>): Uint8Array {
  const chunks: Uint8Array[] = [];
  let failure: Error | null = null;
  let complete = false;
  const archive = new Zip((error, chunk, final) => {
    if (error) {
      failure = error;
      return;
    }
    if (chunk) chunks.push(chunk);
    complete = final;
  });
  for (const [name, body] of Object.entries(files)) {
    const entry = new ZipPassThrough(name);
    archive.add(entry);
    entry.push(body, true);
  }
  archive.end();
  if (failure) throw failure;
  if (!complete) throw new Error('LOCAL_ZIP_INCOMPLETE');
  const length = chunks.reduce((total, chunk) => total + chunk.byteLength, 0);
  const result = new Uint8Array(length);
  let offset = 0;
  for (const chunk of chunks) {
    result.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return result;
}

function jsonFile(files: Record<string, Uint8Array>, name: string): JsonRecord {
  const body = files[name];
  if (!body)
    throw new Error(
      name === 'manifest.json' ? 'LOCAL_RESTORE_MANIFEST_MISSING' : 'LOCAL_RESTORE_REQUIRED_FILE',
    );
  try {
    const value: unknown = JSON.parse(strFromU8(body));
    if (!isRecord(value)) throw new Error();
    return value;
  } catch {
    throw new Error('LOCAL_RESTORE_JSON');
  }
}

function normalizeMoney(value: string | null | undefined): string | null {
  if (value == null || value.trim() === '') return null;
  // Portable ZIP stores the server's NUMERIC(20, 4) as a decimal string.
  const normalized = value
    .trim()
    .replace(',', '.')
    .replace(/^0+(?=\d)/u, '');
  if (!/^\d{1,16}(?:\.\d{1,4})?$/u.test(normalized)) throw new Error('LOCAL_MONEY_INVALID');
  const [whole, fraction = ''] = normalized.split('.');
  return `${whole}.${fraction.padEnd(2, '0')}`;
}

function formatMoneyTotal(total: bigint): string {
  const fraction = (total % 10000n).toString().padStart(4, '0').replace(/0+$/u, '').padEnd(2, '0');
  return `${total / 10000n}.${fraction}`;
}

function normalizeCurrency(value: string | null | undefined): string | null {
  if (value == null || value.trim() === '') return null;
  const normalized = value.trim().toUpperCase();
  if (!/^[A-Z]{3}$/.test(normalized)) throw new Error('LOCAL_CURRENCY_INVALID');
  return normalized;
}

function validatePhoto(file: File): void {
  if (!file.type.startsWith('image/')) throw new Error('LOCAL_PHOTO_TYPE');
  if (!file.size) throw new Error('LOCAL_PHOTO_MISSING');
}

function normalizePhotos(photos: LocalPhoto[]): LocalPhoto[] {
  const ordered = photos
    .map((photo, sourceIndex) => ({ photo, sourceIndex }))
    .sort((left, right) => {
      const leftOrder = validPhotoOrder(left.photo.sortOrder) ?? Number.MAX_SAFE_INTEGER;
      const rightOrder = validPhotoOrder(right.photo.sortOrder) ?? Number.MAX_SAFE_INTEGER;
      return (
        leftOrder - rightOrder ||
        left.photo.createdAt.localeCompare(right.photo.createdAt) ||
        left.photo.id.localeCompare(right.photo.id) ||
        left.sourceIndex - right.sourceIndex
      );
    })
    .map(({ photo }) => photo);
  const primaryId = ordered.find((photo) => photo.isPrimary)?.id ?? ordered[0]?.id;
  return ordered.map((photo, sortOrder) => ({
    ...photo,
    sortOrder,
    isPrimary: photo.id === primaryId,
  }));
}

function validPhotoOrder(value: unknown): number | null {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0 ? value : null;
}

function portablePhotoOrder(value: unknown, fallback: number): number {
  return validPhotoOrder(value) ?? fallback;
}

function safeFilename(value: string): string {
  return value.replaceAll('\\', '_').replaceAll('/', '_').replaceAll('..', '_') || 'photo';
}

function safePath(value: string): boolean {
  return (
    !!value &&
    !value.includes('\\') &&
    !value.startsWith('/') &&
    value.split('/').every((part) => !!part && part !== '.' && part !== '..')
  );
}

function sameSet(left: string[], right: string[]): boolean {
  return left.length === right.length && left.every((value) => right.includes(value));
}

function isRecord(value: unknown): value is JsonRecord {
  return !!value && typeof value === 'object' && !Array.isArray(value);
}

function isQuotaError(error: unknown): boolean {
  return (
    error instanceof DOMException &&
    (error.name === 'QuotaExceededError' || error.name === 'NS_ERROR_DOM_QUOTA_REACHED')
  );
}

// The opaque hint is for comparing imported copies only. Never transfer an
// account ID, sync permission, pending write or live binding in a ZIP file.
export const portableMatchKey = 'oma.portableMatch.v1';
export function portableMatch(collection: string, item: string) {
  return sha256(strToU8([portableMatchKey, collection, item].join('/')));
}

export async function sha256(value: Uint8Array): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', value as BufferSource);
  return [...new Uint8Array(digest)].map((part) => part.toString(16).padStart(2, '0')).join('');
}

function requestResult<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

function transactionDone(transaction: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    transaction.oncomplete = () => resolve();
    transaction.onabort = () => reject(transaction.error ?? new Error('LOCAL_DATABASE_ABORTED'));
  });
}

function columnName(index: number): string {
  let value = index + 1;
  let result = '';
  while (value > 0) {
    result = String.fromCharCode(65 + ((value - 1) % 26)) + result;
    value = Math.floor((value - 1) / 26);
  }
  return result;
}

function xmlEscape(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

export function blobBytes(blob: Blob): Promise<Uint8Array> {
  if (typeof blob.arrayBuffer === 'function') {
    return blob.arrayBuffer().then((buffer) => new Uint8Array(buffer));
  }
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(reader.error);
    reader.onload = () => resolve(new Uint8Array(reader.result as ArrayBuffer));
    reader.readAsArrayBuffer(blob);
  });
}
