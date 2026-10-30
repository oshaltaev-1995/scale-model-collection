import { Injectable } from '@angular/core';
import { strFromU8, strToU8, unzipSync, Zip, ZipPassThrough } from 'fflate';

const DATABASE_NAME = 'oma-verstas-local';
const DATABASE_VERSION = 1;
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
  id: string;
  name: string;
  description: string;
  createdAt: string;
  updatedAt: string;
  portableTables?: Partial<Record<PortableTableName, JsonRecord[]>>;
}

export interface LocalCollectionItem {
  id: string;
  collectionId: string;
  name: string;
  modelManufacturer: string;
  issueNumber?: string;
  series: string;
  scale: string;
  condition: string;
  lifecycleStatus: string;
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

  async requestPersistentStorage(): Promise<boolean | null> {
    if (!navigator.storage?.persist) return null;
    return navigator.storage.persist();
  }

  async storageEstimate(): Promise<StorageEstimate | null> {
    if (!navigator.storage?.estimate) return null;
    return navigator.storage.estimate();
  }

  async listCollections(): Promise<LocalCollection[]> {
    return this.all<LocalCollection>('collections');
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
    await this.put('collections', collection);
    return collection;
  }

  async updateCollection(
    collection: LocalCollection,
    patch: Pick<LocalCollection, 'name' | 'description'>,
  ): Promise<LocalCollection> {
    const value = patch.name.trim();
    if (!value) throw new Error('LOCAL_COLLECTION_NAME_REQUIRED');
    const updated = {
      ...collection,
      name: value,
      description: patch.description.trim(),
      updatedAt: new Date().toISOString(),
    };
    await this.put('collections', updated);
    return updated;
  }

  async deleteCollection(collectionId: string): Promise<void> {
    const items = await this.listItems(collectionId);
    for (const item of items) await this.deleteItem(item.id);
    await this.remove('collections', collectionId);
  }

  async listItems(collectionId: string, search = ''): Promise<LocalCollectionItem[]> {
    const items = await this.byIndex<LocalCollectionItem>('items', 'collectionId', collectionId);
    const query = search.trim().toLocaleLowerCase();
    return items
      .filter((item) =>
        !query
          ? true
          : [item.name, item.modelManufacturer, item.issueNumber, item.series, item.scale]
              .join(' ')
              .toLocaleLowerCase()
              .includes(query),
      )
      .sort((left, right) => right.createdAt.localeCompare(left.createdAt));
  }

  async getItem(itemId: string): Promise<LocalCollectionItem | undefined> {
    return this.get<LocalCollectionItem>('items', itemId);
  }

  async saveItem(
    collectionId: string,
    input: Partial<LocalCollectionItem> & Pick<LocalCollectionItem, 'name'>,
  ): Promise<LocalCollectionItem> {
    const name = input.name.trim();
    if (!name) throw new Error('LOCAL_ITEM_NAME_REQUIRED');
    const issueNumber = input.issueNumber?.trim() ?? '';
    if (issueNumber.length > 64) throw new Error('LOCAL_ISSUE_NUMBER_TOO_LONG');
    const existing = input.id ? await this.getItem(input.id) : undefined;
    if (existing && existing.collectionId !== collectionId) throw new Error('LOCAL_ITEM_SCOPE');
    const now = new Date().toISOString();
    const item: LocalCollectionItem = {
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
      portableRecords: input.portableRecords,
      catalogueReference: input.catalogueReference,
      portableSource: input.portableSource,
      createdAt: existing?.createdAt ?? now,
      updatedAt: now,
    };
    await this.put('items', item);
    return item;
  }

  async deleteItem(itemId: string): Promise<void> {
    for (const photo of await this.listPhotos(itemId)) await this.deletePhoto(photo);
    await this.remove('items', itemId);
  }

  async addPhoto(itemId: string, file: File): Promise<LocalPhoto> {
    if (!file.type.startsWith('image/')) throw new Error('LOCAL_PHOTO_TYPE');
    if (!(await this.getItem(itemId))) throw new Error('LOCAL_ITEM_SCOPE');
    const existing = await this.listPhotos(itemId);
    const photo: LocalPhoto = {
      id: crypto.randomUUID(),
      itemId,
      filename: file.name || 'photo',
      mediaType: file.type,
      byteSize: file.size,
      sortOrder: existing.length,
      isPrimary: existing.length === 0,
      storage: 'indexeddb',
      createdAt: new Date().toISOString(),
    };
    if (await this.writeOpfs(photo.id, file)) {
      photo.storage = 'opfs';
    } else {
      photo.body = (await blobBytes(file)).slice().buffer as ArrayBuffer;
    }
    try {
      await this.put('photos', photo);
    } catch (error) {
      if (photo.storage === 'opfs') await this.deleteOpfs(photo.id);
      if (isQuotaError(error)) throw new Error('LOCAL_STORAGE_QUOTA', { cause: error });
      throw error;
    }
    return photo;
  }

  async listPhotos(itemId: string): Promise<LocalPhoto[]> {
    const photos = await this.byIndex<LocalPhoto>('photos', 'itemId', itemId);
    return normalizePhotos(photos);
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
      return new Blob([photo.body], { type: photo.mediaType });
    }
    const root = await this.opfsRoot();
    if (!root) throw new Error('LOCAL_PHOTO_MISSING');
    try {
      const handle = await root.getFileHandle(photo.id);
      return handle.getFile();
    } catch {
      throw new Error('LOCAL_PHOTO_MISSING');
    }
  }

  async deletePhoto(photo: LocalPhoto): Promise<void> {
    const removed = await this.deletePhotoRecord(photo.itemId, photo.id);
    if (removed.storage === 'opfs') await this.deleteOpfs(removed.id);
  }

  async stats(collectionId: string): Promise<LocalCollectionStats> {
    const items = await this.listItems(collectionId);
    const totals = new Map<string, number>();
    let unknownPrices = 0;
    for (const item of items) {
      if (item.price === null || item.currency === null) {
        unknownPrices += 1;
      } else {
        totals.set(item.currency, (totals.get(item.currency) ?? 0) + Number(item.price));
      }
    }
    return {
      total: items.length,
      current: items.filter((item) => item.lifecycleStatus === 'owned').length,
      duplicate: items.filter((item) => item.holdingRole === 'duplicate').length,
      former: items.filter((item) => item.lifecycleStatus !== 'owned').length,
      knownPrices: Object.fromEntries(
        [...totals].map(([currency, total]) => [currency, total.toFixed(2)]),
      ),
      unknownPrices,
    };
  }

  async inspectPortableZip(file: File): Promise<LocalRestorePreview> {
    const archive = await inspectArchive(file);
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
    const archive = await inspectArchive(file);
    const tables = archive.data['tables'] as Record<PortableTableName, JsonRecord[]>;
    const collectionMap = new Map<string, string>();
    const itemMap = new Map<string, string>();
    const createdCollections: string[] = [];
    const createdItems: string[] = [];
    const createdPhotos: LocalPhoto[] = [];
    try {
      for (const source of tables.Collections) {
        const collection = await this.createCollection(
          `${String(source['name'] || 'Imported')} — imported`,
          String(source['description'] ?? ''),
        );
        collection.portableTables = {
          Tags: tables.Tags,
          Categories: tables.Categories.filter(
            (row) => String(row['collection_id']) === String(source['id']),
          ),
          CharacteristicDefinitions: tables.CharacteristicDefinitions.filter(
            (row) => String(row['collection_id']) === String(source['id']),
          ),
        };
        await this.put('collections', collection);
        collectionMap.set(String(source['id']), collection.id);
        createdCollections.push(collection.id);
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
        const item = await this.saveItem(collectionId, {
          name: String(source['name'] || 'Imported item'),
          modelManufacturer: String(source['model_manufacturer'] ?? ''),
          issueNumber: String(source['issue_number'] ?? ''),
          series: String(source['series'] ?? ''),
          scale: String(source['scale'] ?? ''),
          condition: String(source['condition'] ?? 'unknown'),
          lifecycleStatus: String(source['lifecycle_status'] ?? 'owned'),
          holdingRole: String(source['holding_role'] ?? 'collection'),
          price: acquisition?.['price'] == null ? null : String(acquisition['price']),
          currency: acquisition?.['currency'] == null ? null : String(acquisition['currency']),
          acquisitionDate:
            acquisition?.['date_start'] == null ? null : String(acquisition['date_start']),
          notes: String(source['private_notes'] ?? source['description'] ?? ''),
          catalogueItemId: catalogueId,
          catalogueReference: catalogueId ? catalogue.get(catalogueId) : undefined,
          portableRecords: related,
          portableSource: source,
        });
        itemMap.set(sourceId, item.id);
        createdItems.push(item.id);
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
        const photo = await this.addPhoto(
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
      for (const [targetItem, group] of importedPhotos) {
        const ordered = [...group].sort((left, right) => {
          const leftOrder = portablePhotoOrder(left.source['sort_order'], left.sourceIndex);
          const rightOrder = portablePhotoOrder(right.source['sort_order'], right.sourceIndex);
          return leftOrder - rightOrder || left.sourceIndex - right.sourceIndex;
        });
        await this.reorderPhotos(
          targetItem,
          ordered.map(({ photo }) => photo.id),
        );
        const primary = ordered.find(({ source }) => source['is_primary'] === true) ?? ordered[0];
        if (primary) await this.setPrimaryPhoto(targetItem, primary.photo.id);
      }
      return {
        collections: createdCollections.length,
        items: createdItems.length,
        photos: createdPhotos.length,
      };
    } catch (error) {
      for (const collectionId of createdCollections) await this.deleteCollection(collectionId);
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
    for (const item of items) {
      tables.CollectionItems.push({
        ...(item.portableSource ?? {}),
        id: item.id,
        collection_id: collection.id,
        catalogue_item_id: item.catalogueItemId,
        category_id: null,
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
      if (item.catalogueItemId && item.catalogueReference) {
        tables.CatalogueReferences.push(item.catalogueReference);
      }
      appendPortableRecords(tables, item.portableRecords, item.id, collection.id);
      const sourceAcquisition = item.portableRecords?.Acquisitions?.[0];
      if (
        sourceAcquisition ||
        item.price !== null ||
        item.currency !== null ||
        item.acquisitionDate !== null
      ) {
        tables.Acquisitions.push({
          ...(sourceAcquisition ?? {}),
          id: sourceAcquisition?.['id'] ?? crypto.randomUUID(),
          collection_item_id: item.id,
          acquisition_type: sourceAcquisition?.['acquisition_type'] ?? 'purchase',
          date_start: item.acquisitionDate,
          date_precision: item.acquisitionDate
            ? (sourceAcquisition?.['date_precision'] ?? 'exact_day')
            : 'unknown',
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

  private async open(): Promise<IDBDatabase> {
    if (!this.database) {
      this.database = new Promise((resolve, reject) => {
        const request = indexedDB.open(DATABASE_NAME, DATABASE_VERSION);
        request.onupgradeneeded = () => {
          const database = request.result;
          if (!database.objectStoreNames.contains('collections')) {
            database.createObjectStore('collections', { keyPath: 'id' });
          }
          if (!database.objectStoreNames.contains('items')) {
            const store = database.createObjectStore('items', { keyPath: 'id' });
            store.createIndex('collectionId', 'collectionId');
          }
          if (!database.objectStoreNames.contains('photos')) {
            const store = database.createObjectStore('photos', { keyPath: 'id' });
            store.createIndex('itemId', 'itemId');
          }
        };
        request.onerror = () => reject(request.error);
        request.onblocked = () => reject(new Error('LOCAL_DATABASE_BLOCKED'));
        request.onsuccess = () => {
          request.result.onversionchange = () => request.result.close();
          resolve(request.result);
        };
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

  private async put<T>(store: string, value: T): Promise<void> {
    const db = await this.open();
    const transaction = db.transaction(store, 'readwrite');
    transaction.objectStore(store).put(value);
    await transactionDone(transaction);
  }

  private async remove(store: string, key: IDBValidKey): Promise<void> {
    const db = await this.open();
    const transaction = db.transaction(store, 'readwrite');
    transaction.objectStore(store).delete(key);
    await transactionDone(transaction);
  }

  private async byIndex<T>(store: string, index: string, key: IDBValidKey): Promise<T[]> {
    const db = await this.open();
    return requestResult<T[]>(db.transaction(store).objectStore(store).index(index).getAll(key));
  }

  private async mutatePhotos(
    itemId: string,
    mutation: (photos: LocalPhoto[]) => LocalPhoto[],
  ): Promise<LocalPhoto[]> {
    const db = await this.open();
    return new Promise((resolve, reject) => {
      const transaction = db.transaction('photos', 'readwrite');
      const store = transaction.objectStore('photos');
      const request = store.index('itemId').getAll(itemId);
      let result: LocalPhoto[] = [];
      request.onsuccess = () => {
        try {
          const current = normalizePhotos(request.result as LocalPhoto[]);
          result = normalizePhotos(
            mutation(current).map((photo, sortOrder) => ({ ...photo, sortOrder })),
          );
          if (
            result.length !== current.length ||
            new Set(result.map((photo) => photo.id)).size !== current.length ||
            result.some((photo) => photo.itemId !== itemId)
          ) {
            throw new Error('LOCAL_PHOTO_SCOPE');
          }
          for (const photo of result) store.put(photo);
        } catch (error) {
          transaction.abort();
          reject(error);
        }
      };
      request.onerror = () => reject(request.error);
      transaction.oncomplete = () => resolve(result);
      transaction.onerror = () => reject(transaction.error);
      transaction.onabort = () => reject(transaction.error ?? new Error('LOCAL_DATABASE_ABORTED'));
    });
  }

  private async deletePhotoRecord(itemId: string, photoId: string): Promise<LocalPhoto> {
    const db = await this.open();
    return new Promise((resolve, reject) => {
      const transaction = db.transaction('photos', 'readwrite');
      const store = transaction.objectStore('photos');
      const request = store.index('itemId').getAll(itemId);
      let removed: LocalPhoto | undefined;
      request.onsuccess = () => {
        try {
          const photos = normalizePhotos(request.result as LocalPhoto[]);
          removed = photos.find((photo) => photo.id === photoId);
          if (!removed) throw new Error('LOCAL_PHOTO_SCOPE');
          store.delete(photoId);
          for (const photo of normalizePhotos(photos.filter((row) => row.id !== photoId))) {
            store.put(photo);
          }
        } catch (error) {
          transaction.abort();
          reject(error);
        }
      };
      request.onerror = () => reject(request.error);
      transaction.oncomplete = () => resolve(removed!);
      transaction.onerror = () => reject(transaction.error);
      transaction.onabort = () => reject(transaction.error ?? new Error('LOCAL_DATABASE_ABORTED'));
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
    try {
      const handle = await root.getFileHandle(id, { create: true });
      const writable = await handle.createWritable();
      await writable.write(blob);
      await writable.close();
      return true;
    } catch (error) {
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

async function inspectArchive(file: File): Promise<PortableArchive> {
  if (file.size > MAX_ARCHIVE_BYTES) throw new Error('LOCAL_RESTORE_TOO_LARGE');
  const source = await blobBytes(file);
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
      return true;
    },
  });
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

function validateRelationships(tables: Record<string, JsonRecord[]>, manifest: JsonRecord): void {
  const collections = new Set(tables['Collections'].map((row) => String(row['id'])));
  const items = new Set(tables['CollectionItems'].map((row) => String(row['id'])));
  if (collections.size === 0 || collections.has('undefined'))
    throw new Error('LOCAL_RESTORE_RELATIONSHIP');
  for (const row of tables['CollectionItems']) {
    if (!items.has(String(row['id'])) || !collections.has(String(row['collection_id']))) {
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
  if (value == null || value === '') return null;
  const normalized = value.trim().replace(',', '.');
  if (!/^\d+(\.\d{1,2})?$/.test(normalized)) throw new Error('LOCAL_MONEY_INVALID');
  return Number(normalized).toFixed(2);
}

function normalizeCurrency(value: string | null | undefined): string | null {
  if (value == null || value.trim() === '') return null;
  const normalized = value.trim().toUpperCase();
  if (!/^[A-Z]{3}$/.test(normalized)) throw new Error('LOCAL_CURRENCY_INVALID');
  return normalized;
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

async function sha256(value: Uint8Array): Promise<string> {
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
    transaction.onerror = () => reject(transaction.error);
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

function blobBytes(blob: Blob): Promise<Uint8Array> {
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
