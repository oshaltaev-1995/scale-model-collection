import { forceCloseDatabase, IDBFactory, IDBObjectStore } from 'fake-indexeddb';
import { strToU8, unzipSync, Zip, ZipPassThrough } from 'fflate';

import { localDeparture } from './local-dispositions';
import { LocalCollectionService, type LocalPhoto } from './local-collection.service';

describe('LocalCollectionService', () => {
  let service: LocalCollectionService;
  let opfs: Map<string, Blob>;
  const oldDatabase = Object.getOwnPropertyDescriptor(globalThis, 'indexedDB');
  const oldStorage = Object.getOwnPropertyDescriptor(navigator, 'storage');

  afterEach(() => {
    vi.restoreAllMocks();
    if (oldDatabase) Object.defineProperty(globalThis, 'indexedDB', oldDatabase);
    else Reflect.deleteProperty(globalThis, 'indexedDB');
    if (oldStorage) Object.defineProperty(navigator, 'storage', oldStorage);
    else Reflect.deleteProperty(navigator, 'storage');
  });

  beforeEach(() => {
    Object.defineProperty(globalThis, 'indexedDB', {
      configurable: true,
      value: new IDBFactory(),
    });
    opfs = new Map<string, Blob>();
    const root = {
      async getFileHandle(name: string, options?: { create?: boolean }) {
        if (!options?.create && !opfs.has(name)) throw new DOMException('Missing', 'NotFoundError');
        return {
          async createWritable() {
            return {
              async write(blob: Blob) {
                opfs.set(name, blob);
              },
              async close() {
                return undefined;
              },
            };
          },
          async getFile() {
            const blob = opfs.get(name);
            if (!blob) throw new DOMException('Missing', 'NotFoundError');
            return new File([blob], name, { type: blob.type });
          },
        };
      },
      async removeEntry(name: string) {
        opfs.delete(name);
      },
    };
    Object.defineProperty(navigator, 'storage', {
      configurable: true,
      value: {
        getDirectory: async () => root,
        estimate: async () => ({ usage: 0, quota: 1024 * 1024 }),
        persist: async () => true,
      },
    });
    service = new LocalCollectionService();
  });

  function image(value: number, filename = 'фото.jpg') {
    return new File([new Uint8Array([value])], filename, { type: 'image/jpeg' });
  }

  async function bytes(photo: LocalPhoto) {
    return [...new Uint8Array(await (await service.photoBlob(photo)).arrayBuffer())];
  }

  function storage(value: Partial<StorageManager>) {
    Object.defineProperty(navigator, 'storage', { configurable: true, value });
  }

  it('MP-01 edits a collection, switches to an equally named collection and reopens both', async () => {
    const a = await service.createCollection('  Полка  ', ' первая ');
    const b = await service.createCollection('Полка', 'вторая');
    const first = await service.saveItem(a.id, { name: 'ВАЗ-2101', issueNumber: '0'.repeat(64) });
    const second = await service.saveItem(b.id, { name: first.name });
    await service.updateCollection(a, { name: '  Архив  ', description: '  1:43  ' });
    const reopened = new LocalCollectionService();
    expect(await reopened.listCollections()).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ id: a.id, name: 'Архив', description: '1:43' }),
        b,
      ]),
    );
    expect(await reopened.listItems(b.id, 'vaz')).toEqual([second]);
    expect(await reopened.listItems(a.id)).toEqual([first]);
    await expect(reopened.saveItem(b.id, { ...first, name: 'wrong shelf' })).rejects.toThrow(
      'LOCAL_ITEM_SCOPE',
    );
    await expect(reopened.updateCollection(b, { name: '   ', description: '' })).rejects.toThrow(
      'LOCAL_COLLECTION_NAME_REQUIRED',
    );
    expect(await reopened.getItem(first.id)).toEqual(first);
  });

  it('MP-02 does not recreate a removed collection or save an orphan from an open editor', async () => {
    const a = await service.createCollection('A');
    await new LocalCollectionService().deleteCollection(a.id);
    await expect(service.saveItem(a.id, { name: 'late' })).rejects.toThrow(
      'LOCAL_COLLECTION_MISSING',
    );
    await expect(service.updateCollection(a, { name: 'stale', description: '' })).rejects.toThrow(
      'LOCAL_COLLECTION_MISSING',
    );
    expect(await service.listCollections()).toEqual([]);
    expect(await service.listItems(a.id)).toEqual([]);
  });

  it('MP-03 rejects a stale edit instead of creating a new physical copy after deletion', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    await new LocalCollectionService().deleteItem(item.id);
    await expect(service.saveItem(a.id, item)).rejects.toThrow('STALE_ITEM');
    expect(await service.listItems(a.id)).toEqual([]);
  });

  it('MP-04 serializes two saves with the same revision even within a millisecond', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    const results = await Promise.allSettled(
      [service, new LocalCollectionService()].map((db, i) =>
        db.saveItem(a.id, { ...item, notes: String(i) }),
      ),
    );
    const saved = results.filter((result) => result.status === 'fulfilled');
    expect(saved).toHaveLength(1);
    expect(results).toContainEqual({
      status: 'rejected',
      reason: expect.objectContaining({ message: 'STALE_ITEM' }),
    });
    expect(await service.getItem(item.id)).toEqual(saved[0].value);
  });

  it('MP-05 restores a trashed item only once across two open views', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, {
      name: 'RAF',
      characteristics: { 'oma.deletedAt': new Date().toISOString(), 'oma.deletionId': 'discard' },
    });
    const results = await Promise.allSettled([
      service.restoreFromTrash(item),
      new LocalCollectionService().restoreFromTrash(item),
    ]);
    expect(results.filter((result) => result.status === 'fulfilled')).toHaveLength(1);
    expect(results).toContainEqual({
      status: 'rejected',
      reason: expect.objectContaining({ message: 'STALE_DELETION' }),
    });
    expect((await service.getItem(item.id))?.characteristics).toEqual({});
  });

  it('MP-06 keeps unedited fields, exact purchase price and history on a partial rename', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, {
      name: 'RAF',
      price: '0003,1415',
      currency: ' eur ',
      holdingRole: 'duplicate',
      lifecycleStatus: 'gifted',
      archivedAt: '2026-03-01T00:00:00Z',
      modelManufacturer: 'Tantal',
      series: 'A',
      scale: '1:43',
      notes: 'private',
      characteristics: { colour: 'green' },
      portableSource: { description: 'text' },
    });
    const saved = await service.saveItem(a.id, { id: item.id, name: '  RAF 2203  ' });
    expect(saved).toEqual({ ...item, updatedAt: saved.updatedAt, name: 'RAF 2203' });
    expect((await service.stats(a.id)).knownPrices).toEqual({ EUR: '3.1415' });
  });

  it.each([1, 2, 3, 4, 5])(
    'MP-07 saves %i same-name photos through IndexedDB fallback and a ZIP round trip',
    async (n) => {
      storage({});
      const a = await service.createCollection('A');
      const item = await service.saveItem(a.id, { name: 'RAF' });
      for (let i = 1; i <= n; i++) await service.addPhoto(item.id, image(i));
      const original = await service.listPhotos(item.id);
      const order = original.map((photo) => photo.id).reverse();
      await service.reorderPhotos(item.id, order);
      await service.setPrimaryPhoto(item.id, order[n - 1]);
      const backup = await service.exportPortableZip(a.id);
      const reopened = new LocalCollectionService();
      await reopened.importPortableZip(new File([backup], 'photos.zip'));
      const target = (await reopened.listCollections()).find((v) => v.id !== a.id)!;
      const [copy] = await reopened.listItems(target.id);
      const photos = await reopened.listPhotos(copy.id);
      expect(copy.id).not.toBe(item.id);
      expect(photos).toHaveLength(n);
      expect(new Set([...order, ...photos.map((p) => p.id)]).size).toBe(2 * n);
      expect(await Promise.all(photos.map(bytes))).toEqual(
        Array.from({ length: n }, (_, i) => [n - i]),
      );
      expect(
        photos.every(
          (photo, index) =>
            photo.sortOrder === index &&
            photo.isPrimary === (index === n - 1) &&
            photo.storage === 'indexeddb',
        ),
      ).toBe(true);
      expect(await service.listPhotos(item.id)).toEqual(
        original
          .slice()
          .reverse()
          .map((p, sortOrder) => ({ ...p, sortOrder })),
      );
    },
  );

  it('MP-08 gives simultaneous uploads unique positions and exactly one primary in storage', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    const saved = await Promise.all(
      [1, 2, 3, 4, 5].map((n) => service.addPhoto(item.id, image(n))),
    );
    expect(saved.map((photo) => photo.sortOrder).sort()).toEqual([0, 1, 2, 3, 4]);
    expect(saved.filter((photo) => photo.isPrimary)).toHaveLength(1);
    const reopened = await new LocalCollectionService().listPhotos(item.id);
    expect(reopened).toEqual([...saved].sort((a, b) => a.sortOrder - b.sortOrder));
  });

  it('MP-09 moves, replaces, promotes and deletes photos without changing unrelated bytes', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    const one = await service.addPhoto(item.id, image(1));
    const two = await service.addPhoto(item.id, image(2));
    expect(await service.movePhoto(item.id, one.id, -1)).toEqual([one, two]);
    expect(await service.movePhoto(item.id, two.id, 1)).toEqual([one, two]);
    await service.movePhoto(item.id, one.id, 1);
    await expect(service.reorderPhotos(item.id, [one.id, one.id])).rejects.toThrow(
      'LOCAL_PHOTO_SCOPE',
    );
    const replacement = await service.replacePhoto(item.id, one.id, image(3, 'другое.jpg'));
    expect(opfs.has(one.id)).toBe(false);
    expect(replacement).toMatchObject({ id: one.id, sortOrder: 1, isPrimary: true });
    expect(await bytes(replacement)).toEqual([3]);
    await service.deletePhoto(replacement);
    expect(await service.listPhotos(item.id)).toEqual([{ ...two, sortOrder: 0, isPrimary: true }]);
    expect(await bytes(two)).toEqual([2]);
    await service.deletePhoto(two);
    expect(opfs.size).toBe(0);
    expect(await service.listPhotos(item.id)).toEqual([]);
  });

  it('persists frame percentages on one photo, guards scope and clears them on replacement', async () => {
    const library = await service.createCollection('A');
    const item = await service.saveItem(library.id, { name: 'RAF' });
    const other = await service.saveItem(library.id, { name: 'Volga' });
    const photo = await service.addPhoto(item.id, image(1));
    await service.connectSync(library.id, 'owner', 'website');
    const frame = { x: 0, y: 100 };
    await expect(service.setPhotoFrame(other.id, photo.id, frame)).rejects.toThrow(
      'LOCAL_PHOTO_SCOPE',
    );
    for (const x of [-1, 101, 2.5, NaN]) {
      await expect(service.setPhotoFrame(item.id, photo.id, { x, y: 0 })).rejects.toThrow(
        'LOCAL_PHOTO_FRAME',
      );
    }
    expect(await service.getItem(item.id)).toEqual(item);
    const saved = await service.setPhotoFrame(item.id, photo.id, frame);
    expect(saved).toEqual({ ...photo, frame });
    expect(await bytes(saved)).toEqual([1]);
    const updated = await service.getItem(item.id);
    expect(updated?.updatedAt).toBe(item.updatedAt);
    expect(updated?.photoVersion).toBeTruthy();
    const reopened = new LocalCollectionService();
    expect(await reopened.listPhotos(item.id)).toEqual([saved]);
    await reopened.setPhotoFrame(item.id, photo.id, frame);
    expect(await reopened.getItem(item.id)).toEqual(updated);
    const replacement = await reopened.replacePhoto(item.id, photo.id, image(2));
    expect(replacement.frame).toBeNull();
    expect(await bytes(replacement)).toEqual([2]);
  });

  it('MP-10 rejects empty files on add or replace without losing the original', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    const one = await service.addPhoto(item.id, image(1));
    const empty = new File([], 'empty.jpg', { type: 'image/jpeg' });
    await expect(service.addPhoto(item.id, empty)).rejects.toThrow('LOCAL_PHOTO_MISSING');
    await expect(service.replacePhoto(item.id, one.id, empty)).rejects.toThrow(
      'LOCAL_PHOTO_MISSING',
    );
    expect(await bytes(one)).toEqual([1]);
    expect(await service.listPhotos(item.id)).toEqual([one]);
  });

  it('MP-11 drops a delayed photo and its OPFS file if the item is removed during the write', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    const root = await navigator.storage.getDirectory();
    const getHandle = root.getFileHandle.bind(root);
    vi.spyOn(root, 'getFileHandle').mockImplementationOnce(async (name, options) => {
      const handle = await getHandle(name, options);
      await new LocalCollectionService().deleteItem(item.id);
      return handle;
    });
    await expect(service.addPhoto(item.id, image(1))).rejects.toThrow('LOCAL_ITEM_SCOPE');
    expect(await service.listPhotos(item.id)).toEqual([]);
    expect(opfs.size).toBe(0);
  });

  it.each(['QuotaExceededError', 'NotSupportedError'])(
    'MP-12 cleans a partial OPFS write after %s',
    async (name) => {
      const a = await service.createCollection('A');
      const item = await service.saveItem(a.id, { name: 'RAF' });
      const root = await navigator.storage.getDirectory();
      vi.spyOn(root, 'getFileHandle').mockImplementationOnce(async (key) => {
        opfs.set(key, new Blob([]));
        throw new DOMException('write failed', name);
      });
      const add = service.addPhoto(item.id, image(1));
      if (name === 'QuotaExceededError') {
        await expect(add).rejects.toThrow('LOCAL_STORAGE_QUOTA');
        expect(await service.listPhotos(item.id)).toEqual([]);
      } else {
        const photo = await add;
        expect(photo.storage).toBe('indexeddb');
        expect(await bytes(photo)).toEqual([1]);
      }
      expect(opfs.size).toBe(0);
    },
  );

  it('MP-13 fails a backup for a missing or truncated OPFS photo and allows a retry', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    const photo = await service.addPhoto(item.id, image(1));
    opfs.delete(photo.id);
    await expect(service.exportPortableZip(a.id)).rejects.toThrow('LOCAL_PHOTO_MISSING');
    opfs.set(photo.id, new Blob([]));
    await expect(service.exportPortableZip(a.id)).rejects.toThrow('LOCAL_PHOTO_MISSING');
    opfs.set(photo.id, image(1));
    await expect(service.exportPortableZip(a.id)).resolves.toBeInstanceOf(Blob);
  });

  it('MP-14 deletes only the selected collection, its physical items and their mixed-storage photos', async () => {
    const a = await service.createCollection('A'),
      b = await service.createCollection('A');
    const x = await service.saveItem(a.id, { name: 'RAF' }),
      y = await service.saveItem(b.id, { name: 'RAF' });
    await service.addPhoto(x.id, image(1));
    const kept = await service.addPhoto(y.id, image(2));
    const root = navigator.storage;
    storage({});
    await service.addPhoto(x.id, image(3));
    storage(root);
    await service.deleteCollection(a.id);
    const reopened = new LocalCollectionService();
    expect(await reopened.listCollections()).toEqual([b]);
    expect(await reopened.listItems(a.id)).toEqual([]);
    expect(await reopened.listPhotos(x.id)).toEqual([]);
    expect(await reopened.listPhotos(y.id)).toEqual([kept]);
    expect([...opfs.keys()]).toEqual([kept.id]);
    expect(await bytes(kept)).toEqual([2]);
  });

  it('MP-15 rolls back item and photo deletions together when IndexedDB fails', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    const photo = await service.addPhoto(item.id, image(1));
    const remove = IDBObjectStore.prototype.delete;
    vi.spyOn(IDBObjectStore.prototype, 'delete').mockImplementation(function (
      this: IDBObjectStore,
      key,
    ) {
      if (this.name === 'items') throw new Error('device interrupted');
      return remove.call(this, key);
    });
    await expect(service.deleteCollection(a.id)).rejects.toThrow('device interrupted');
    expect(await service.listCollections()).toEqual([a]);
    expect(await service.listItems(a.id)).toEqual([item]);
    expect(await service.listPhotos(item.id)).toEqual([photo]);
    expect(await bytes(photo)).toEqual([1]);
  });

  it('MP-16 keeps a staged two-photo import invisible until it can commit and rolls back a quota failure', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    await service.addPhoto(item.id, image(1));
    await service.addPhoto(item.id, image(2));
    const original = await service.listPhotos(item.id);
    const backup = new File([await service.exportPortableZip(a.id)], 'backup.zip');
    const root = await navigator.storage.getDirectory();
    const open = root.getFileHandle.bind(root);
    let writes = 0,
      visible = 0;
    vi.spyOn(root, 'getFileHandle').mockImplementation(async (name, options) => {
      if (options?.create && ++writes === 2) {
        visible = (await new LocalCollectionService().listCollections()).length;
        throw new DOMException('insufficient storage', 'QuotaExceededError');
      }
      return open(name, options);
    });
    await expect(service.importPortableZip(backup)).rejects.toThrow('LOCAL_STORAGE_QUOTA');
    expect(visible).toBe(1);
    expect(await service.listCollections()).toEqual([a]);
    expect(await service.listPhotos(item.id)).toEqual(original);
    expect(opfs.size).toBe(2);
    await expect(service.importPortableZip(backup)).resolves.toEqual({
      collections: 1,
      items: 1,
      photos: 2,
    });
    expect(opfs.size).toBe(4);
  });

  it('MP-17 assigns unique copy names and fresh IDs to simultaneous restores of one ZIP', async () => {
    const a = await service.createCollection('Моя полка');
    await service.saveItem(a.id, { name: 'RAF' });
    const zip = new File([await service.exportPortableZip(a.id)], 'backup.zip');
    await Promise.all([
      service.importPortableZip(zip),
      new LocalCollectionService().importPortableZip(zip),
    ]);
    const collections = await service.listCollections();
    expect(collections.map((row) => row.name).sort()).toEqual([
      'Моя полка',
      'Моя полка (2)',
      'Моя полка (3)',
    ]);
    const items = (await Promise.all(collections.map((row) => service.listItems(row.id)))).flat();
    expect(items).toHaveLength(3);
    expect(new Set(items.map((item) => item.id)).size).toBe(3);
  });

  it('exports only the personal file when a model uses catalogue artwork', async () => {
    const shelf = await service.createCollection('A');
    const reference = { id: crypto.randomUUID(), name: 'RAF 2203' };
    const item = await service.saveItem(shelf.id, {
      name: reference.name,
      catalogueItemId: reference.id,
      catalogueReference: reference,
    });
    const files = async () => {
      const backup = await service.exportPortableZip(shelf.id);
      return unzipSync(new Uint8Array(await backup.arrayBuffer()));
    };
    const metadata = ['collection.xlsx', 'data.json', 'manifest.json'];
    expect(Object.keys(await files()).sort()).toEqual(metadata);
    await service.addPhoto(item.id, image(42, 'private.jpg'));
    const exported = await files();
    const photos = Object.keys(exported).filter((key) => key.startsWith('photos/'));
    expect(photos).toHaveLength(1);
    expect(Object.keys(exported).sort()).toEqual([...metadata, ...photos]);
    expect([...exported[photos[0]]]).toEqual([42]);
    expect(new TextDecoder().decode(exported['data.json'])).not.toContain('catalogue-media/');
  });

  it('MP-18 preserves one catalogue reference for five physical copies in a re-export', async () => {
    const a = await service.createCollection('A');
    const reference = { id: crypto.randomUUID(), name: 'RAF 2203' };
    for (let i = 0; i < 5; i++)
      await service.saveItem(a.id, {
        name: reference.name,
        holdingRole: i > 1 ? 'duplicate' : 'collection',
        catalogueItemId: reference.id,
        catalogueReference: reference,
      });
    await service.importPortableZip(
      new File([await service.exportPortableZip(a.id)], 'copies.zip'),
    );
    const target = (await service.listCollections()).find((v) => v.id !== a.id)!;
    const tables = await exportedTables(await service.exportPortableZip(target.id));
    expect(tables['CollectionItems']).toHaveLength(5);
    expect(
      tables['CollectionItems'].every((item) => item['catalogue_item_id'] === reference.id),
    ).toBe(true);
    expect(tables['CatalogueReferences']).toEqual([reference]);
  });

  it.each(['2026-03-15', null])(
    'MP-19 keeps the original leap month until the imported purchase date is changed to %s',
    async (date) => {
      const a = await service.createCollection('A');
      const old = {
        id: crypto.randomUUID(),
        acquisition_type: 'gift',
        seller_name: 'Анна',
        date_start: '2024-02-01',
        date_end: '2024-02-29',
        date_precision: 'month',
        date_display_text: 'февраль 2024',
      };
      await service.saveItem(a.id, {
        name: 'RAF',
        acquisitionDate: '2024-02-01',
        portableRecords: { Acquisitions: [old] },
      });
      await service.importPortableZip(
        new File([await service.exportPortableZip(a.id)], 'month.zip'),
      );
      const target = (await service.listCollections()).find((v) => v.id !== a.id)!;
      const [item] = await service.listItems(target.id);
      expect(
        (await exportedTables(await service.exportPortableZip(target.id)))['Acquisitions'][0],
      ).toMatchObject(old);
      await service.saveItem(target.id, { ...item, acquisitionDate: date });
      const tables = await exportedTables(await service.exportPortableZip(target.id));
      expect(tables['Acquisitions'][0]).toMatchObject({
        ...old,
        date_start: date,
        date_end: null,
        date_precision: date ? 'exact_day' : 'unknown',
        date_display_text: null,
        collection_item_id: item.id,
      });
    },
  );

  it('MP-20 keeps zero distinct from unknown, accepts whitespace and rejects invalid currency without changing a row', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, {
      name: 'zero',
      price: '000,0000',
      currency: ' eur ',
    });
    await service.saveItem(a.id, { name: 'absent', price: '   ', currency: '   ' });
    await expect(service.saveItem(a.id, { ...item, currency: '€' })).rejects.toThrow(
      'LOCAL_CURRENCY_INVALID',
    );
    expect((await service.getItem(item.id))?.currency).toBe('EUR');
    expect(await service.stats(a.id)).toMatchObject({
      total: 2,
      knownPrices: { EUR: '0.00' },
      unknownPrices: 1,
    });
  });

  it('MP-21 validates sale precision on save and keeps the preceding history after an invalid edit', async () => {
    const a = await service.createCollection('A');
    const sale = {
      kind: 'sale' as const,
      date: { precision: 'unknown' as const, start: null, end: null, display_text: null },
      amount: '0001,0001',
      currency: ' eur ',
    };
    const item = await service.saveItem(a.id, { name: 'RAF', lifecycleStatus: 'sold' }, sale);
    expect(localDeparture(item)).toMatchObject({ amount: '1.0001', currency: 'EUR' });
    await expect(service.saveItem(a.id, item, { ...sale, amount: '1.00001' })).rejects.toThrow(
      'LOCAL_MONEY_INVALID',
    );
    expect(await service.getItem(item.id)).toEqual(item);
  });

  it('MP-22 degrades gracefully when optional persistence or quota reporting is unavailable', async () => {
    storage({});
    expect(await service.storageEstimate()).toBeNull();
    expect(await service.requestPersistentStorage()).toBeNull();
    storage({ persist: async () => false, estimate: async () => ({ usage: 0, quota: 100 }) });
    expect(await service.requestPersistentStorage()).toBe(false);
    expect(await service.storageEstimate()).toEqual({ usage: 0, quota: 100 });
    storage({
      persist: async () => {
        throw new Error('unavailable');
      },
      estimate: async () => {
        throw new Error('unavailable');
      },
    });
    expect(await service.requestPersistentStorage()).toBeNull();
    expect(await service.storageEstimate()).toBeNull();
    expect(await service.createCollection('A')).toMatchObject({ name: 'A' });
  });

  it('MP-23 reopens the current database after an unexpected device storage disconnect', async () => {
    const open = vi.spyOn(indexedDB, 'open');
    const a = await service.createCollection('A');
    const db = open.mock.results[0].value.result as IDBDatabase;
    forceCloseDatabase(db as unknown as Parameters<typeof forceCloseDatabase>[0]);
    expect(await service.listCollections()).toEqual([a]);
    expect(open).toHaveBeenCalledTimes(2);
  });

  it('MP-24 keeps dates, notes, tags and physical item links together across two collections in one backup', async () => {
    const a = await service.createCollection('A');
    const first = await service.saveItem(a.id, { name: 'RAF', price: '0.01', currency: 'EUR' });
    const second = await service.saveItem(a.id, { name: 'RAF', price: '0.02', currency: 'RUB' });
    const collection = crypto.randomUUID();
    const tag = crypto.randomUUID();
    const incoming = await changeTables(await service.exportPortableZip(a.id), (tables) => {
      tables['Collections'].push({ id: collection, name: 'B', description: 'second shelf' });
      const row = tables['CollectionItems'].find((v) => v['id'] === second.id)!;
      row['collection_id'] = collection;
      tables['Tags'].push({ id: tag, name: 'rare' });
      tables['ItemTags'].push({ tag_id: tag, collection_item_id: first.id });
      tables['CustomEvents'].push({
        id: crypto.randomUUID(),
        collection_item_id: second.id,
        notes: 'kept',
        occurred_start: '2021-01-03',
      });
    });
    const file = new File([incoming.slice().buffer], 'both.zip');
    expect(await service.inspectPortableZip(file)).toMatchObject({
      collections: 2,
      names: ['A', 'B'],
      items: 2,
    });
    await service.importPortableZip(file);
    const rows = await service.listCollections();
    const left = rows.find((v) => v.name === 'A (2)')!,
      right = rows.find((v) => v.name === 'B')!;
    const l = await exportedTables(await service.exportPortableZip(left.id));
    const r = await exportedTables(await service.exportPortableZip(right.id));
    expect(l['CollectionItems']).toHaveLength(1);
    expect(r['CollectionItems']).toHaveLength(1);
    expect(l['Acquisitions'][0]).toMatchObject({
      price: '0.01',
      currency: 'EUR',
      collection_item_id: l['CollectionItems'][0]['id'],
    });
    expect(r['Acquisitions'][0]).toMatchObject({
      price: '0.02',
      currency: 'RUB',
      collection_item_id: r['CollectionItems'][0]['id'],
    });
    expect(l['ItemTags']).toEqual([
      { tag_id: tag, collection_item_id: l['CollectionItems'][0]['id'] },
    ]);
    expect(r['ItemTags']).toEqual([]);
    expect(l['CustomEvents']).toEqual([]);
    expect(r['CustomEvents']).toMatchObject([
      {
        collection_item_id: r['CollectionItems'][0]['id'],
        notes: 'kept',
        occurred_start: '2021-01-03',
      },
    ]);
    expect(await service.listItems(a.id)).toHaveLength(2);
  });

  it('MP-25 aborts an import on a primary-key collision without replacing an earlier photo', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    const original = await service.addPhoto(item.id, image(1));
    const backup = new File([await service.exportPortableZip(a.id)], 'copy.zip');
    const add = IDBObjectStore.prototype.add;
    const collision = vi.spyOn(IDBObjectStore.prototype, 'add').mockImplementation(function (
      this: IDBObjectStore,
      value,
    ) {
      return add.call(this, this.name === 'photos' ? { ...value, id: original.id } : value);
    });
    await expect(service.importPortableZip(backup)).rejects.toMatchObject({
      name: 'ConstraintError',
    });
    collision.mockRestore();
    expect(await service.listCollections()).toEqual([a]);
    expect(await service.listItems(a.id)).toEqual([item]);
    expect(await service.listPhotos(item.id)).toEqual([original]);
    expect([...opfs.keys()]).toEqual([original.id]);
    expect(await bytes(original)).toEqual([1]);
    expect(await service.importPortableZip(backup)).toEqual({
      collections: 1,
      items: 1,
      photos: 1,
    });
  });

  it('MP-26 keeps the OPFS photo if the IndexedDB replacement runs out of space', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    const original = await service.addPhoto(item.id, image(1));
    vi.spyOn(IDBObjectStore.prototype, 'put').mockImplementationOnce(() => {
      throw new DOMException('storage full', 'QuotaExceededError');
    });
    await expect(service.replacePhoto(item.id, original.id, image(2))).rejects.toThrow(
      'LOCAL_STORAGE_QUOTA',
    );
    expect(await service.listPhotos(item.id)).toEqual([original]);
    expect(await bytes(original)).toEqual([1]);
    expect(await bytes(await service.replacePhoto(item.id, original.id, image(3)))).toEqual([3]);
    expect(opfs.size).toBe(0);
  });

  it('MP-27 keeps a cleared private note separate from the model description in a ZIP', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, {
      name: 'RAF',
      notes: 'owner note',
      portableSource: { description: 'model text' },
    });
    await service.saveItem(a.id, { ...item, notes: '' });
    await service.importPortableZip(new File([await service.exportPortableZip(a.id)], 'copy.zip'));
    const target = (await service.listCollections()).find((v) => v.id !== a.id)!;
    const [row] = await service.listItems(target.id);
    expect(row.notes).toBe('');
    expect(row.portableSource?.['description']).toBe('model text');
  });

  it.each(['Collections', 'CollectionItems'])(
    'MP-28 rejects ambiguous %s primary keys before attaching a photo to the wrong copy',
    async (table) => {
      const a = await service.createCollection('A');
      const item = await service.saveItem(a.id, { name: 'RAF' });
      const photo = await service.addPhoto(item.id, image(1));
      const input = await changeTables(await service.exportPortableZip(a.id), (tables) => {
        tables[table].push({ ...tables[table][0], name: 'B' });
      });
      const copy = new File([input.slice().buffer], 'copy.zip');
      await expect(service.inspectPortableZip(copy)).rejects.toThrow('LOCAL_RESTORE_RELATIONSHIP');
      await expect(service.importPortableZip(copy)).rejects.toThrow('LOCAL_RESTORE_RELATIONSHIP');
      expect(await service.listCollections()).toEqual([a]);
      expect([...opfs.keys()]).toEqual([photo.id]);
    },
  );

  it('MP-29 editing a title does not correct a sale solely because the editor trimmed trailing zeros', async () => {
    const a = await service.createCollection('A');
    const sale = {
      kind: 'sale' as const,
      date: { precision: 'unknown' as const, start: null, end: null, display_text: null },
      amount: '9999999999999999.1200',
      currency: 'EUR',
    };
    const item = await service.saveItem(a.id, { name: 'RAF', lifecycleStatus: 'sold' }, sale);
    const saved = await service.saveItem(
      a.id,
      { ...item, name: 'RAF 2203' },
      { ...sale, amount: '9999999999999999.12' },
    );
    expect(saved.portableRecords?.Dispositions).toEqual(item.portableRecords?.Dispositions);
    const next = await service.saveItem(a.id, saved, { ...sale, amount: '9999999999999999.1201' });
    expect(next.portableRecords?.Dispositions).toHaveLength(2);
    expect(localDeparture(next)?.amount).toBe('9999999999999999.1201');
  });

  it('MP-30 keeps the recoverable trash revision after a failed restore and permits a retry', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, {
      name: 'RAF',
      characteristics: { 'oma.deletedAt': new Date().toISOString(), 'oma.deletionId': 'discard' },
    });
    const photo = await service.addPhoto(item.id, image(1));
    vi.spyOn(IDBObjectStore.prototype, 'put').mockImplementationOnce(() => {
      throw new DOMException('storage full', 'QuotaExceededError');
    });
    await expect(service.restoreFromTrash(item)).rejects.toThrow('LOCAL_STORAGE_QUOTA');
    expect(await service.getItem(item.id)).toEqual(item);
    expect((await service.stats(a.id)).total).toBe(0);
    expect(await bytes(photo)).toEqual([1]);
    await service.restoreFromTrash(item);
    expect((await service.stats(a.id)).total).toBe(1);
  });

  it('MP-31 restores an empty collection, keeps its description and accepts new items', async () => {
    const a = await service.createCollection('A', 'Empty');
    const copy = new File([await service.exportPortableZip(a.id)], 'empty.zip');
    expect(await service.inspectPortableZip(copy)).toMatchObject({
      collections: 1,
      items: 0,
      photos: 0,
    });
    await service.importPortableZip(copy);
    const target = (await service.listCollections()).find((v) => v.id !== a.id)!;
    expect(target.description).toBe('Empty');
    await service.saveItem(target.id, { name: 'RAF' });
    expect((await service.stats(target.id)).total).toBe(1);
    expect((await service.stats(a.id)).total).toBe(0);
  });

  it('MP-32 restores order deterministically if an earlier export has no designated primary', async () => {
    const a = await service.createCollection('A');
    const item = await service.saveItem(a.id, { name: 'RAF' });
    for (const n of [1, 2, 3]) await service.addPhoto(item.id, image(n));
    const data = await changeTables(await service.exportPortableZip(a.id), (tables) => {
      tables['Media'].forEach((row, index) => {
        row['is_primary'] = false;
        row['sort_order'] = [10, 4, 4][index];
      });
    });
    await service.importPortableZip(new File([data.slice().buffer], 'photo.zip'));
    const target = (await service.listCollections()).find((v) => v.id !== a.id)!;
    const [copy] = await service.listItems(target.id);
    const photos = await service.listPhotos(copy.id);
    expect(await Promise.all(photos.map(bytes))).toEqual([[2], [3], [1]]);
    expect(photos.map((p) => p.sortOrder)).toEqual([0, 1, 2]);
    expect(photos.map((p) => p.isPrimary)).toEqual([true, false, false]);
  });

  it('round-trips server prices and totals each currency without rounding', async () => {
    const source = await service.createCollection('Prices');
    for (const [price, currency] of [
      ['9999999999999999.9999', 'RUB'],
      ['0,0002', 'RUB'],
      ['1250.5000', 'EUR'],
      ['0000.005', 'EUR'],
      ['0', 'USD'],
    ]) {
      await service.saveItem(source.id, { name: price, price, currency });
    }
    const backup = await service.exportPortableZip(source.id);
    await service.importPortableZip(new File([backup], 'prices.zip'));
    const restored = (await service.listCollections()).find((row) => row.id !== source.id)!;
    expect((await service.stats(restored.id)).knownPrices).toEqual({
      RUB: '10000000000000000.0001',
      EUR: '1250.505',
      USD: '0.00',
    });
    const reexport = await service.exportPortableZip(restored.id);
    const files = unzipSync(new Uint8Array(await reexport.arrayBuffer()));
    const data = JSON.parse(new TextDecoder().decode(files['data.json'])) as {
      tables: { Acquisitions: { price: string }[] };
    };
    expect(data.tables.Acquisitions.map(({ price }) => price).sort()).toEqual([
      '0.00',
      '0.0002',
      '0.005',
      '1250.5000',
      '9999999999999999.9999',
    ]);
  });

  it('rejects invalid prices and values outside the server precision instead of rounding', async () => {
    const source = await service.createCollection('Prices');
    for (const price of ['1.12345', '10000000000000000', '-1', '1e3', '1.2.3', 'NaN']) {
      await expect(
        service.saveItem(source.id, { name: 'Item', price, currency: 'EUR' }),
      ).rejects.toThrow('LOCAL_MONEY_INVALID');
    }
    expect(await service.listItems(source.id)).toHaveLength(0);
  });

  it('persists 100 physical items and round-trips portable v1.3 with original photos', async () => {
    const source = await service.createCollection('Device collection');
    await expect(
      service.saveItem(source.id, { name: 'Invalid issue', issueNumber: 'x'.repeat(65) }),
    ).rejects.toThrow('LOCAL_ISSUE_NUMBER_TOO_LONG');
    let firstItemId = '';
    for (let index = 0; index < 100; index += 1) {
      const item = await service.saveItem(source.id, {
        name: index < 2 ? 'Duplicate model' : `Local model ${index}`,
        modelManufacturer: 'Test maker',
        issueNumber: index === 0 ? '007' : undefined,
        series: index % 2 ? 'Series B' : 'Series A',
        scale: '1:43',
        holdingRole: index === 1 ? 'duplicate' : 'collection',
        lifecycleStatus: index === 99 ? 'sold' : 'owned',
        price: index === 0 ? '1250,50' : null,
        currency: index === 0 ? 'rub' : null,
        acquisitionDate: index === 0 ? '2026-10-23' : null,
        notes: `note-${index}`,
        catalogueItemId: index === 0 ? 'b5cab3c2-412e-460e-accf-e8378aa629f2' : null,
        catalogueReference:
          index === 0
            ? {
                id: 'b5cab3c2-412e-460e-accf-e8378aa629f2',
                manufacturer_name: 'ПО «Тантал»',
                name: 'Москвич-408',
                scale: '1:43',
              }
            : undefined,
      });
      if (index === 0) firstItemId = item.id;
    }
    const original = new File([new Uint8Array([1, 2, 3, 4, 5])], 'same-name.jpg', {
      type: 'image/jpeg',
    });
    const firstPhoto = await service.addPhoto(firstItemId, original);
    const secondPhoto = await service.addPhoto(
      firstItemId,
      new File([new Uint8Array([5, 4, 3, 2, 1])], 'other.jpg', { type: 'image/jpeg' }),
    );
    await service.reorderPhotos(firstItemId, [secondPhoto.id, firstPhoto.id]);
    await service.setPrimaryPhoto(firstItemId, secondPhoto.id);

    expect((await service.listItems(source.id)).length).toBe(100);
    const reopened = new LocalCollectionService();
    expect(await reopened.listItems(source.id)).toHaveLength(100);
    expect(await service.stats(source.id)).toEqual({
      total: 100,
      current: 99,
      duplicate: 1,
      former: 1,
      knownPrices: { RUB: '1250.50' },
      unknownPrices: 99,
    });

    const backup = await service.exportPortableZip(source.id);
    const backupFile = new File([backup], 'local.zip', { type: 'application/zip' });
    const preview = await service.inspectPortableZip(backupFile);
    expect(preview).toMatchObject({ version: '1.3', collections: 1, items: 100, photos: 2 });

    const restored = await service.importPortableZip(backupFile);
    expect(restored).toEqual({ collections: 1, items: 100, photos: 2 });
    const target = (await service.listCollections()).find((row) => row.id !== source.id)!;
    const restoredItems = await service.listItems(target.id);
    expect(restoredItems.length).toBe(100);
    expect(restoredItems.filter((row) => row.name === 'Duplicate model')).toHaveLength(2);
    const restoredFirst = restoredItems.find((row) => row.price === '1250.50')!;
    expect(restoredFirst.catalogueItemId).toBe('b5cab3c2-412e-460e-accf-e8378aa629f2');
    expect(restoredFirst.issueNumber).toBe('007');
    expect(restoredItems.find((row) => row.name === 'Local model 2')?.issueNumber).toBe('');
    const photos = await service.listPhotos(restoredFirst.id);
    expect(photos.map((photo) => photo.filename)).toEqual(['other.jpg', 'same-name.jpg']);
    expect(photos.map((photo) => photo.isPrimary)).toEqual([true, false]);
    expect(photos.map((photo) => photo.sortOrder)).toEqual([0, 1]);
    expect(
      await Promise.all(
        photos.map(async (photo) => [
          ...new Uint8Array(await (await service.photoBlob(photo)).arrayBuffer()),
        ]),
      ),
    ).toEqual([
      [5, 4, 3, 2, 1],
      [1, 2, 3, 4, 5],
    ]);

    expect(await service.importPortableZip(backupFile)).toEqual({
      collections: 1,
      items: 100,
      photos: 2,
    });
    expect(await service.listCollections()).toHaveLength(3);
  }, 30_000);

  it('keeps photo commands item-scoped and promotes a deterministic primary after deletion', async () => {
    const collection = await service.createCollection('Photo commands');
    const firstItem = await service.saveItem(collection.id, { name: 'First item' });
    const secondItem = await service.saveItem(collection.id, { name: 'Second item' });
    const first = await service.addPhoto(
      firstItem.id,
      new File([new Uint8Array([1])], 'first.jpg', { type: 'image/jpeg' }),
    );
    const second = await service.addPhoto(
      firstItem.id,
      new File([new Uint8Array([2])], 'second.jpg', { type: 'image/jpeg' }),
    );
    const unrelated = await service.addPhoto(
      secondItem.id,
      new File([new Uint8Array([3])], 'unrelated.jpg', { type: 'image/jpeg' }),
    );

    await expect(service.setPrimaryPhoto(firstItem.id, unrelated.id)).rejects.toThrow(
      'LOCAL_PHOTO_SCOPE',
    );
    await expect(service.reorderPhotos(firstItem.id, [first.id, unrelated.id])).rejects.toThrow(
      'LOCAL_PHOTO_SCOPE',
    );
    await expect(service.deletePhoto({ ...unrelated, itemId: firstItem.id })).rejects.toThrow(
      'LOCAL_PHOTO_SCOPE',
    );

    await service.setPrimaryPhoto(firstItem.id, second.id);
    const replacement = new File([new Uint8Array([5, 6])], 'new.jpg', { type: 'image/jpeg' });
    await expect(service.replacePhoto(firstItem.id, unrelated.id, replacement)).rejects.toThrow(
      'LOCAL_PHOTO_SCOPE',
    );
    await service.replacePhoto(firstItem.id, second.id, replacement);
    expect(await service.listPhotos(firstItem.id)).toMatchObject([
      { id: first.id, sortOrder: 0, isPrimary: false },
      { id: second.id, filename: 'new.jpg', byteSize: 2, sortOrder: 1, isPrimary: true },
    ]);
    await service.deletePhoto(second);
    expect(await service.listPhotos(firstItem.id)).toMatchObject([
      { id: first.id, sortOrder: 0, isPrimary: true },
    ]);
    expect(await service.listPhotos(secondItem.id)).toMatchObject([
      { id: unrelated.id, sortOrder: 0, isPrimary: true },
    ]);
  });

  it('restores portable photo order independently from a later primary photo', async () => {
    const source = await service.createCollection('Ordered photos');
    const item = await service.saveItem(source.id, { name: 'Three-view model' });
    const photoA = await service.addPhoto(
      item.id,
      new File([new Uint8Array([1, 1])], 'a.jpg', { type: 'image/jpeg' }),
    );
    const photoB = await service.addPhoto(
      item.id,
      new File([new Uint8Array([2, 2])], 'b.jpg', { type: 'image/jpeg' }),
    );
    const photoC = await service.addPhoto(
      item.id,
      new File([new Uint8Array([3, 3])], 'c.jpg', { type: 'image/jpeg' }),
    );
    await service.reorderPhotos(item.id, [photoA.id, photoB.id, photoC.id]);
    await service.setPrimaryPhoto(item.id, photoC.id);

    const archive = await service.exportPortableZip(source.id);
    await service.importPortableZip(
      new File([archive], 'ordered-photos.zip', { type: 'application/zip' }),
    );
    const restoredCollection = (await service.listCollections()).find(
      (collection) => collection.id !== source.id,
    )!;
    const restoredItem = (await service.listItems(restoredCollection.id))[0];
    const restored = await service.listPhotos(restoredItem.id);

    expect(restored.map((photo) => photo.filename)).toEqual(['a.jpg', 'b.jpg', 'c.jpg']);
    expect(restored.map((photo) => photo.isPrimary)).toEqual([false, false, true]);
    expect(
      await Promise.all(
        restored.map(async (photo) => [
          ...new Uint8Array(await (await service.photoBlob(photo)).arrayBuffer()),
        ]),
      ),
    ).toEqual([
      [1, 1],
      [2, 2],
      [3, 3],
    ]);
  });

  it('imports a structurally valid v1.3 item that predates issue_number without inference', async () => {
    const source = await service.createCollection('Legacy portable source');
    await service.saveItem(source.id, {
      name: 'Legacy issue-less model',
      modelManufacturer: 'Legacy Works',
      series: 'Issue 42 must not be inferred',
    });
    const current = await service.exportPortableZip(source.id);
    const legacy = await changeFirstItem(current, (row) => {
      delete row['issue_number'];
    });

    await expect(
      service.inspectPortableZip(
        new File([legacy.slice().buffer as ArrayBuffer], 'legacy-v1.3.zip', {
          type: 'application/zip',
        }),
      ),
    ).resolves.toMatchObject({ version: '1.3', collections: 1, items: 1 });
    await service.importPortableZip(
      new File([legacy.slice().buffer as ArrayBuffer], 'legacy-v1.3.zip', {
        type: 'application/zip',
      }),
    );
    const restoredCollection = (await service.listCollections()).find(
      (row) => row.id !== source.id,
    )!;
    const restoredItem = (await service.listItems(restoredCollection.id))[0];
    expect(restoredItem.issueNumber).toBe('');

    const reexported = await service.exportPortableZip(restoredCollection.id);
    const files = unzipSync(new Uint8Array(await reexported.arrayBuffer()));
    const data = JSON.parse(new TextDecoder().decode(files['data.json'])) as {
      tables: { CollectionItems: Record<string, unknown>[] };
    };
    expect(data.tables.CollectionItems[0]['issue_number']).toBeNull();
  });

  it('accepts a single website wrapper, verifies its inner file and keeps collections separate', async () => {
    const source = await service.createCollection('Моя полка');
    await service.saveItem(source.id, { name: 'ГАЗ' });
    const inner = new File([await service.exportPortableZip(source.id)], 'backup.zip');
    const pdf = strToU8('report');
    const bundle = {
      'report.pdf': pdf,
      'collection.pdf': pdf,
      'backup.zip': new Uint8Array(await inner.arrayBuffer()),
    };
    const web = zipFile(bundle);
    expect(await service.inspectPortableZip(web)).toEqual(await service.inspectPortableZip(inner));
    await service.importPortableZip(web);
    await service.importPortableZip(inner);
    expect((await service.listCollections()).map((row) => row.name).sort()).toEqual([
      'Моя полка',
      'Моя полка (2)',
      'Моя полка (3)',
    ]);
    expect(await service.listItems(source.id)).toHaveLength(1);
    for (const bad of [
      { 'backup.zip': bundle['backup.zip'] },
      { ...bundle, 'data.json': strToU8('{}') },
      { ...bundle, 'backup.zip': testZip(bundle) },
    ]) {
      await expect(service.importPortableZip(zipFile(bad))).rejects.toThrow('LOCAL_RESTORE_FORMAT');
    }
    const files = unzipSync(bundle['backup.zip']);
    files['data.json'] = strToU8('{}');
    await expect(
      service.inspectPortableZip(zipFile({ ...bundle, 'backup.zip': testZip(files) })),
    ).rejects.toThrow('LOCAL_RESTORE_CHECKSUM');
    expect(await service.listCollections()).toHaveLength(3);
  });

  it('imports website trash, keeps its photos out of active totals and restores a duplicate exactly once', async () => {
    const source = await service.createCollection('Shelf');
    const original = await service.saveItem(source.id, {
      name: 'RAF',
      holdingRole: 'duplicate',
      price: '12.3400',
      currency: 'EUR',
    });
    await service.addPhoto(original.id, new File(['image'], 'raf.jpg', { type: 'image/jpeg' }));
    const backup = await service.exportPortableZip(source.id);
    const deleted = await changeFirstItem(backup, (row) =>
      Object.assign(row, {
        deleted_at: '2026-01-03T00:00:00Z',
        purge_after: '2026-02-02T00:00:00Z',
        deletion_generation_id: 'old',
      }),
    );
    await service.importPortableZip(new File([deleted.slice().buffer], 'backup.zip'));
    const target = (await service.listCollections()).find((row) => row.id !== source.id)!;
    const [item] = await service.listItems(target.id);
    expect(item.characteristics['oma.deletedAt']).toBeTruthy();
    expect(item.characteristics['oma.deletionId']).toBeTruthy();
    expect(item.characteristics['oma.deletionId']).not.toBe('old');
    expect(await service.stats(target.id)).toMatchObject({
      total: 0,
      duplicate: 0,
      knownPrices: {},
    });
    expect(await service.listPhotos(item.id)).toHaveLength(1);
    await expect(
      service.restoreFromTrash({
        ...item,
        characteristics: { ...item.characteristics, 'oma.deletionId': 'old' },
      }),
    ).rejects.toThrow('STALE_DELETION');
    await service.restoreFromTrash(item);
    await expect(service.restoreFromTrash(item)).rejects.toThrow('STALE_DELETION');
    expect(await service.stats(target.id)).toMatchObject({
      total: 1,
      duplicate: 1,
      knownPrices: { EUR: '12.34' },
    });
    const again = await service.exportPortableZip(target.id);
    const [copy] = await exportedItems(again);
    expect(copy).toMatchObject({
      holding_role: 'duplicate',
      deleted_at: null,
      purge_after: null,
      archived_at: null,
    });
    expect(copy).not.toHaveProperty('deletion_generation_id');
    expect(copy).not.toHaveProperty('oma_local_characteristics');
    await service.importPortableZip(new File([again], 'again.zip'));
    const third = (await service.listCollections()).find(
      (row) => ![source.id, target.id].includes(row.id),
    )!;
    const [active] = await service.listItems(third.id);
    expect(active.characteristics['oma.deletedAt']).toBeUndefined();
    expect(await service.listPhotos(active.id)).toHaveLength(1);
    const invalid = await changeFirstItem(
      backup,
      (row) => (row['deleted_at'] = '2026-01-03T00:00:00Z'),
    );
    await expect(
      service.inspectPortableZip(new File([invalid.slice().buffer], 'bad.zip')),
    ).rejects.toThrow('LOCAL_RESTORE_FORMAT');
  });

  it('exports local trash with the correct archived state and reopens older local backups', async () => {
    const source = await service.createCollection('Archive');
    for (const lifecycleStatus of ['owned', 'sold']) {
      await service.saveItem(source.id, {
        name: lifecycleStatus,
        lifecycleStatus,
        characteristics: {
          colour: 'red',
          'oma.deletedAt': '2026-01-03T00:00:00.000Z',
          'oma.deletionId': 'local',
        },
      });
    }
    const backup = await service.exportPortableZip(source.id);
    for (const row of await exportedItems(backup)) {
      expect(row).toMatchObject({
        deleted_at: '2026-01-03T00:00:00.000Z',
        purge_after: '2026-02-02T00:00:00.000Z',
      });
      expect(!!row['archived_at']).toBe(row['lifecycle_status'] === 'sold');
    }
    const older = await changeFirstItem(backup, (row) => {
      delete row['deleted_at'];
      delete row['purge_after'];
    });
    await service.importPortableZip(new File([older.slice().buffer], 'older.zip'));
    const target = (await service.listCollections()).find((row) => row.id !== source.id)!;
    expect((await service.stats(target.id)).total).toBe(0);
    for (const item of await service.listItems(target.id)) {
      expect(item.characteristics['oma.deletionId']).not.toBe('local');
      expect((await service.restoreFromTrash(item)).characteristics).toEqual({ colour: 'red' });
    }
    expect(await service.stats(target.id)).toMatchObject({ total: 2, former: 1 });
  });

  it('recovers trash from previously imported rows without changing the deletion ID on read', async () => {
    const source = await service.createCollection('Legacy');
    const original = await service.saveItem(source.id, {
      name: 'RAF',
      portableSource: { deleted_at: '2026-01-03T00:00:00Z', purge_after: '2026-02-02T00:00:00Z' },
    });
    const item = (await service.listItems(source.id))[0];
    expect(item.characteristics['oma.deletionId']).toBeTruthy();
    expect((await service.getItem(original.id))?.characteristics).toEqual(item.characteristics);
    await service.restoreFromTrash(item);
    expect((await service.stats(source.id)).total).toBe(1);
    expect(
      (await exportedItems(await service.exportPortableZip(source.id)))[0]['deleted_at'],
    ).toBeNull();
  });

  it('keeps a single reversible departure, its correction chain and the prior holding role across ZIP', async () => {
    const source = await service.createCollection('Shelf');
    const original = await service.saveItem(source.id, { name: 'RAF', holdingRole: 'duplicate' });
    const sale = {
      kind: 'sale' as const,
      amount: '1200.0400',
      currency: 'RUB',
      date: {
        precision: 'year' as const,
        start: '2025-01-01',
        end: '2025-12-31',
        display_text: null,
      },
    };
    const sold = await service.saveItem(
      source.id,
      { ...original, lifecycleStatus: 'sold', archivedAt: '2026-01-01T00:00:00Z' },
      sale,
    );
    const record = sold.portableRecords!.Dispositions![0];
    expect(record).toMatchObject({
      kind: 'sale',
      amount: sale.amount,
      currency: 'RUB',
      occurred_precision: 'year',
      prior_holding_role: 'duplicate',
      voided_at: null,
    });
    expect(localDeparture(sold)).toEqual(sale);
    const edited = await service.saveItem(source.id, { ...sold, name: 'RAF 2203' });
    expect(edited.portableRecords!.Dispositions).toEqual([record]);
    const correction = { ...sale, amount: '1212.1000' };
    const changed = await service.saveItem(source.id, edited, correction);
    const history = changed.portableRecords!.Dispositions!;
    expect(history).toHaveLength(2);
    expect(history[0]).toMatchObject({
      id: record['id'],
      voided_at: expect.any(String),
      void_reason: expect.any(String),
      amount: sale.amount,
    });
    expect(history[1]).toMatchObject({
      correction_of_id: record['id'],
      prior_holding_role: 'duplicate',
      voided_at: null,
      amount: correction.amount,
    });
    const zip = await service.exportPortableZip(source.id);
    await service.importPortableZip(new File([zip], 'sold.zip'));
    const target = (await service.listCollections()).find((row) => row.id !== source.id)!;
    const [copy] = await service.listItems(target.id);
    expect(localDeparture(copy)).toEqual(correction);
    const returned = await service.saveItem(target.id, { ...copy, lifecycleStatus: 'owned' });
    expect(localDeparture(returned)).toBeNull();
    expect(
      returned.portableRecords!.Dispositions!.every(
        (row) => row['voided_at'] && row['void_reason'],
      ),
    ).toBe(true);
    expect(returned.holdingRole).toBe('duplicate');
    expect(
      (await exportedItems(await service.exportPortableZip(target.id)))[0]['archived_at'],
    ).toBeNull();
    const archived = await service.saveItem(target.id, { ...returned, lifecycleStatus: 'gifted' });
    expect(
      archived.portableRecords!.Dispositions!.filter((row) => !row['voided_at']),
    ).toMatchObject([
      {
        kind: 'gift',
        amount: null,
        currency: null,
        occurred_precision: 'unknown',
        prior_holding_role: 'duplicate',
      },
    ]);
    expect(
      (await exportedItems(await service.exportPortableZip(target.id)))[0]['archived_at'],
    ).toBeNull();
  });

  it('reconstructs the portable sale from an older desktop snapshot when no disposition was exported', async () => {
    const source = await service.createCollection('Older desktop');
    const departure = {
      kind: 'sale',
      amount: '142.9999',
      currency: 'EUR',
      date: { precision: 'unknown', start: null, end: null, display_text: null },
    };
    const row = await service.saveItem(source.id, {
      name: 'GAZ',
      lifecycleStatus: 'sold',
      characteristics: { 'oma.desktop.v2': JSON.stringify({ history: { departure } }) },
    });
    expect(localDeparture(row)).toEqual(departure);
    expect(row.portableRecords?.Dispositions).toMatchObject([
      { kind: 'sale', amount: '142.9999', currency: 'EUR', occurred_precision: 'unknown' },
    ]);
  });

  it('rejects unsafe paths before creating local data', async () => {
    const collection = await service.createCollection('Security source');
    await service.saveItem(collection.id, { name: 'Safe item' });
    const backup = await service.exportPortableZip(collection.id);
    const files = unzipSync(new Uint8Array(await backup.arrayBuffer()));

    const unsafe = testZip({ ...files, '../outside.txt': strToU8('unsafe') });
    await expect(
      service.inspectPortableZip(
        new File([unsafe.slice().buffer as ArrayBuffer], 'unsafe.zip', {
          type: 'application/zip',
        }),
      ),
    ).rejects.toThrow('LOCAL_RESTORE_PATH');

    expect(await service.listCollections()).toHaveLength(1);
  });

  it('rejects checksum tampering before creating local data', async () => {
    const collection = await service.createCollection('Checksum source');
    await service.saveItem(collection.id, { name: 'Safe item' });
    const backup = await service.exportPortableZip(collection.id);
    const tamperedFiles = unzipSync(new Uint8Array(await backup.arrayBuffer()));
    tamperedFiles['data.json'] = strToU8('{}');
    const tampered = testZip(tamperedFiles);
    await expect(
      service.inspectPortableZip(
        new File([tampered.slice().buffer as ArrayBuffer], 'tampered.zip', {
          type: 'application/zip',
        }),
      ),
    ).rejects.toThrow('LOCAL_RESTORE_CHECKSUM');
    expect(await service.listCollections()).toHaveLength(1);
  });

  it('preserves a large original photo through export and restore', async () => {
    const collection = await service.createCollection('Large photo source');
    const item = await service.saveItem(collection.id, { name: 'Large photo model' });
    const bytes = new Uint8Array(12 * 1024 * 1024);
    for (let index = 0; index < bytes.length; index += 1) bytes[index] = index % 251;
    await service.addPhoto(
      item.id,
      new File([bytes], 'large-original.jpg', { type: 'image/jpeg' }),
    );

    const backup = await service.exportPortableZip(collection.id);
    const restored = await service.importPortableZip(
      new File([backup], 'large-photo.zip', { type: 'application/zip' }),
    );
    expect(restored).toEqual({ collections: 1, items: 1, photos: 1 });

    const restoredCollection = (await service.listCollections()).find(
      (row) => row.id !== collection.id,
    )!;
    const restoredItem = (await service.listItems(restoredCollection.id))[0];
    const restoredPhoto = (await service.listPhotos(restoredItem.id))[0];
    const restoredBytes = new Uint8Array(
      await (await service.photoBlob(restoredPhoto)).arrayBuffer(),
    );
    expect(restoredBytes.byteLength).toBe(bytes.byteLength);
    expect(restoredBytes.every((value, index) => value === index % 251)).toBe(true);
  }, 30_000);
});

function testZip(files: Record<string, Uint8Array>): Uint8Array {
  const chunks: Uint8Array[] = [];
  const archive = new Zip((error, chunk) => {
    if (error) throw error;
    if (chunk) chunks.push(chunk);
  });
  for (const [name, body] of Object.entries(files)) {
    const entry = new ZipPassThrough(name);
    archive.add(entry);
    entry.push(body, true);
  }
  archive.end();
  const result = new Uint8Array(chunks.reduce((total, chunk) => total + chunk.byteLength, 0));
  let offset = 0;
  for (const chunk of chunks) {
    result.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return result;
}

function zipFile(entries: Record<string, Uint8Array>): File {
  return new File([testZip(entries).slice().buffer], 'web.zip');
}

type TestTables = Record<string, Record<string, unknown>[]>;
async function exportedItems(archive: Blob): Promise<Record<string, unknown>[]> {
  return (await exportedTables(archive))['CollectionItems'];
}

async function exportedTables(archive: Blob): Promise<TestTables> {
  const files = unzipSync(new Uint8Array(await archive.arrayBuffer()));
  return JSON.parse(new TextDecoder().decode(files['data.json'])).tables;
}

async function changeFirstItem(
  archive: Blob,
  change: (item: Record<string, unknown>) => void,
): Promise<Uint8Array> {
  return changeTables(archive, (tables) => change(tables['CollectionItems'][0]));
}

async function changeTables(
  archive: Blob,
  change: (tables: TestTables) => void,
): Promise<Uint8Array> {
  const files = unzipSync(new Uint8Array(await archive.arrayBuffer()));
  const data = JSON.parse(new TextDecoder().decode(files['data.json'])) as { tables: TestTables };
  change(data.tables);
  files['data.json'] = strToU8(`${JSON.stringify(data)}\n`);
  const manifest = JSON.parse(new TextDecoder().decode(files['manifest.json'])) as {
    file_integrity: Record<string, { byte_size: number; sha256: string }>;
  };
  manifest.file_integrity['data.json'] = {
    byte_size: files['data.json'].byteLength,
    sha256: await testSha256(files['data.json']),
  };
  files['manifest.json'] = strToU8(JSON.stringify(manifest, null, 2));
  return testZip(files);
}

async function testSha256(bytes: Uint8Array): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', bytes.slice().buffer as ArrayBuffer);
  return [...new Uint8Array(digest)].map((value) => value.toString(16).padStart(2, '0')).join('');
}
