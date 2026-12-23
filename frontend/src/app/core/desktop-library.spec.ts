import { IDBFactory } from 'fake-indexeddb';
import { LocalCollectionService } from './local-collection.service';
import { openDesktopLibrary, openLibrary } from './desktop-library';

describe('Desktop upgrade from 0.1.0', () => {
  let source: LocalCollectionService;
  let files: Map<string, Blob>;
  const oldLocks = Object.getOwnPropertyDescriptor(navigator, 'locks');
  const oldRuntime = Object.getOwnPropertyDescriptor(window, '__TAURI_INTERNALS__');
  const oldStorage = Object.getOwnPropertyDescriptor(navigator, 'storage');
  const oldFactory = Object.getOwnPropertyDescriptor(globalThis, 'indexedDB');
  const desktop = () => {
    Object.defineProperty(window, '__TAURI_INTERNALS__', { configurable: true, value: {} });
    return new LocalCollectionService();
  };
  beforeEach(() => {
    files = new Map<string, Blob>();
    Object.defineProperty(globalThis, 'indexedDB', { configurable: true, value: new IDBFactory() });
    Object.defineProperty(navigator, 'locks', {
      configurable: true,
      value: {
        request: (_name: string, callback: () => Promise<unknown>) => callback(),
      },
    });
    Object.defineProperty(navigator, 'storage', {
      configurable: true,
      value: {
        getDirectory: async () => ({
          getFileHandle: async (name: string) => ({
            createWritable: async () => ({
              write: async (file: Blob) => files.set(name, file),
              close: async () => undefined,
            }),
            getFile: async () => {
              const blob = files.get(name);
              if (!blob) throw new DOMException('Missing', 'NotFoundError');
              return blob;
            },
          }),
          removeEntry: async (name: string) => files.delete(name),
        }),
      },
    });
    source = new LocalCollectionService();
  });
  afterEach(() => {
    for (const [object, key, initial] of [
      [window, '__TAURI_INTERNALS__', oldRuntime],
      [navigator, 'locks', oldLocks],
      [navigator, 'storage', oldStorage],
      [globalThis, 'indexedDB', oldFactory],
    ] as const) {
      if (initial) Object.defineProperty(object, key, initial);
      else Reflect.deleteProperty(object, key);
    }
  });

  it('keeps stable identities, original bytes and custom fields across upgrades and rollback', async () => {
    const a = await source.createCollection('Модели', 'A');
    const b = await source.createCollection('Модели', 'B');
    const item = await source.saveItem(a.id, {
      name: 'М-412',
      characteristics: { interior: 'red' },
      price: '0',
      currency: 'RUB',
      portableSource: { category_id: 'category-1', hidden: 'retain' },
    });
    const second = await source.saveItem(b.id, {
      name: item.name,
      lifecycleStatus: 'sold',
      notes: '1976',
    });
    for (let i = 1; i <= 7; i++) {
      if (i === 6) Object.defineProperty(navigator, 'storage', { configurable: true, value: {} });
      await source.addPhoto(
        item.id,
        new File([new Uint8Array([i])], 'фото.png', { type: 'image/png' }),
      );
    }
    const originals = await source.listPhotos(item.id);
    await source.setPrimaryPhoto(item.id, originals[3].id);
    await source.reorderPhotos(item.id, originals.map((row) => row.id).reverse());
    // Restore the original OPFS handles for reads after the two fallback writes.
    Object.defineProperty(navigator, 'storage', {
      configurable: true,
      value: {
        getDirectory: async () => ({
          getFileHandle: async (name: string) => ({ getFile: async () => files.get(name) }),
        }),
      },
    });
    const app = desktop();
    expect(await app.listCollections()).toEqual(await source.listCollections());
    expect(await app.getItem(item.id)).toEqual(item);
    expect(await app.getItem(second.id)).toEqual(second);
    const copies = await app.listPhotos(item.id);
    expect(copies.map((row) => row.id)).toEqual(originals.map((row) => row.id).reverse());
    expect(copies[3].isPrimary).toBe(true);
    for (const [index, row] of copies.entries()) {
      expect([...new Uint8Array(await (await app.photoBlob(row)).arrayBuffer())]).toEqual([
        7 - index,
      ]);
    }
    await app.deletePhoto(copies[6]);
    await app.saveItem(a.id, { ...item, notes: 'updated' });
    const restart = desktop();
    expect((await restart.getItem(item.id))?.notes).toBe('updated');
    expect(await restart.listCollections()).toHaveLength(2);
    expect(await restart.listPhotos(item.id)).toHaveLength(6);
    expect(await source.getItem(item.id)).toEqual(item);
    expect(await source.listPhotos(item.id)).toHaveLength(7);
    expect(files.has(copies[6].id)).toBe(true);
  });

  it('fails closed on a missing original and retries from the untouched source', async () => {
    const group = await source.createCollection('A');
    const item = await source.saveItem(group.id, { name: 'A' });
    const photo = await source.addPhoto(
      item.id,
      new File(['original'], 'a.png', { type: 'image/png' }),
    );
    const blob = files.get(photo.id)!;
    files.delete(photo.id);
    const app = desktop();
    await expect(app.listCollections()).rejects.toThrow('LOCAL_PHOTO_MISSING');
    expect(await source.getItem(item.id)).toEqual(item);
    files.set(photo.id, blob);
    expect(await app.listCollections()).toEqual([group]);
    expect(await app.listPhotos(item.id)).toHaveLength(1);
  });

  it('leaves interrupted work inactive and rejects inconsistent parent links', async () => {
    const group = await source.createCollection('A');
    const item = await source.saveItem(group.id, { name: 'A' });
    await source.addPhoto(item.id, new File(['x'], 'a.png', { type: 'image/png' }));
    await expect(
      openDesktopLibrary(async () => {
        throw new DOMException('Full', 'QuotaExceededError');
      }),
    ).rejects.toThrow('Full');
    const db = await openLibrary();
    const tx = db.transaction('collections', 'readwrite');
    tx.objectStore('collections').delete(group.id);
    await new Promise<void>((resolve) => {
      tx.oncomplete = () => resolve();
    });
    db.close();
    await expect(desktop().listCollections()).rejects.toThrow('LOCAL_LIBRARY_VERIFICATION');
    expect(await source.getItem(item.id)).toEqual(item);
  });

  it('preserves local characteristics and a linked category through a portable copy', async () => {
    const group = await source.createCollection('A');
    const item = await source.saveItem(group.id, {
      name: 'A',
      characteristics: { seat: 'red' },
      portableSource: { category_id: 'c1' },
    });
    const file = new File([await source.exportPortableZip(group.id)], 'A.zip');
    await source.importPortableZip(file);
    const copy = (await source.listCollections()).find((row) => row.id !== group.id)!;
    const [row] = await source.listItems(copy.id);
    expect(row.characteristics).toEqual(item.characteristics);
    expect(row.portableSource?.['category_id']).toBe('c1');
  });
});
