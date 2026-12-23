import type { LocalCollection, LocalCollectionItem, LocalPhoto } from './local-collection.service';

const LIBRARY = 'oma-verstas-desktop-v2';
const SOURCE = 'oma-verstas-local';
const ACTIVE = 'verified-library';
const TABLES = ['collections', 'items', 'photos'] as const;

export function openLibrary(name = SOURCE): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(name, 1);
    let blocked = false;
    request.onupgradeneeded = () => {
      const db = request.result;
      db.createObjectStore('collections', { keyPath: 'id' });
      db.createObjectStore('items', { keyPath: 'id' }).createIndex('collectionId', 'collectionId');
      db.createObjectStore('photos', { keyPath: 'id' }).createIndex('itemId', 'itemId');
      if (name === LIBRARY) db.createObjectStore('metadata');
    };
    request.onerror = () => reject(request.error);
    request.onblocked = () => {
      blocked = true;
      reject(new Error('LOCAL_DATABASE_BLOCKED'));
    };
    request.onsuccess = () => {
      if (blocked) return request.result.close();
      request.result.onversionchange = () => request.result.close();
      resolve(request.result);
    };
  });
}

function read<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

function write(
  db: IDBDatabase,
  store: string,
  operation: (s: IDBObjectStore) => void,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(store, 'readwrite');
    transaction.oncomplete = () => resolve();
    transaction.onabort = () => reject(transaction.error ?? new Error('LOCAL_DATABASE_ABORTED'));
    try {
      operation(transaction.objectStore(store));
    } catch (error) {
      transaction.abort();
      reject(error);
    }
  });
}

function inventory(db: IDBDatabase) {
  const snapshot = db.transaction([...TABLES], 'readonly');
  return Promise.all([
    read<LocalCollection[]>(snapshot.objectStore('collections').getAll()),
    read<LocalCollectionItem[]>(snapshot.objectStore('items').getAll()),
    read(snapshot.objectStore('photos').getAllKeys()),
  ]);
}

function verify(condition: boolean) {
  if (!condition) throw new Error('LOCAL_LIBRARY_VERIFICATION');
}

async function digest(blob: ArrayBuffer) {
  const bytes = new Uint8Array(await crypto.subtle.digest('SHA-256', blob));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

function photo(db: IDBDatabase, key: IDBValidKey): Promise<LocalPhoto> {
  return read(db.transaction('photos').objectStore('photos').get(key));
}

// All writes before the marker go to a disposable database. Never delete or
// upgrade the former WebKit database or reuse its OPFS files for editable data.
async function prepare(readOriginal: (row: LocalPhoto) => Promise<Blob>) {
  const target = await openLibrary(LIBRARY);
  let source: IDBDatabase | undefined;
  try {
    const marker = await read(target.transaction('metadata').objectStore('metadata').get(ACTIVE));
    if (marker) {
      verify(marker.version === 1);
      return target;
    }
    source = await openLibrary();
    const before = await inventory(source);
    const [collections, items, ids] = before;
    const parents = new Set(collections.map((row) => row.id));
    const owners = new Set(items.map((row) => row.id));
    verify(items.every((row) => parents.has(row.collectionId)));
    for (const table of TABLES) await write(target, table, (store) => store.clear());
    await write(target, 'collections', (store) => collections.forEach((row) => store.add(row)));
    await write(target, 'items', (store) => items.forEach((row) => store.add(row)));

    // Only one original is decoded at a time, including on the fallback path.
    for (const id of ids) {
      const original = await photo(source, id);
      verify(!!original && owners.has(original.itemId));
      const body = await (await readOriginal(original)).arrayBuffer();
      verify(body.byteLength === original.byteSize && body.byteLength > 0);
      const checksum = await digest(body);
      const copy: LocalPhoto = { ...original, storage: 'indexeddb', body };
      await write(target, 'photos', (store) => store.add(copy));
      const saved = await photo(target, id);
      verify(!!saved.body && (await digest(saved.body)) === checksum);
      const meta = (p: LocalPhoto) => JSON.stringify({ ...p, body: undefined });
      verify(meta(copy) === meta(saved) && meta(original) === meta(await photo(source, id)));
    }
    const expected = JSON.stringify(before);
    verify(expected === JSON.stringify(await inventory(target)));
    verify(expected === JSON.stringify(await inventory(source)));
    await write(target, 'metadata', (store) =>
      store.add(
        { version: 1, collections: collections.length, items: items.length, photos: ids.length },
        ACTIVE,
      ),
    );
    return target;
  } catch (error) {
    target.close();
    throw error;
  } finally {
    source?.close();
  }
}

export function openDesktopLibrary(readOriginal: (row: LocalPhoto) => Promise<Blob>) {
  // A second instance must never clear the first instance's staging data.
  if (!navigator.locks) return Promise.reject(new Error('LOCAL_DATABASE_BLOCKED'));
  return navigator.locks.request(LIBRARY, () => prepare(readOriginal));
}
