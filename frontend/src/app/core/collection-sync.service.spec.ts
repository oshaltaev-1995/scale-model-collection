import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { IDBFactory } from 'fake-indexeddb';
import { strFromU8, unzipSync } from 'fflate';
import { DesktopWorkspace, sectionOfLocal } from '../desktop/workspace';
import { snapshot } from '../desktop/collection';
import {
  LocalCollectionService,
  sha256,
  blobBytes,
  type LocalPhoto,
} from './local-collection.service';
import { openLibrary } from './desktop-library';
import { NativeAccountError, NativeAccountService } from './native-account.service';
import { CollectionSync } from './collection-sync.service';
import type { SyncItem, SyncPhoto, SyncWrite } from './collection-sync.types';

const account = { id: 'owner-a', default_collection_id: 'server-a' };
const other = { id: 'owner-b', default_collection_id: 'server-b' };
const date = '2026-01-03T11:45:00.000Z';
const file = (text: string) => new File([text], 'a.jpg', { type: 'image/jpeg' });
function remote(fields: Partial<SyncItem> = {}) {
  return {
    id: crypto.randomUUID(),
    collection_id: account.default_collection_id,
    revision: crypto.randomUUID(),
    updated_at: date,
    name: 'Volga',
    media: [],
    holding_role: 'collection',
    lifecycle_status: 'owned',
    private_notes: 'Private',
    catalogue_item_id: null,
    ...fields,
  } as SyncItem;
}
async function jpg(text: string, fields: Partial<SyncPhoto> = {}): Promise<SyncPhoto> {
  const bytes = new TextEncoder().encode(text);
  return {
    id: crypto.randomUUID(),
    filename: 'a.jpg',
    byte_size: bytes.length,
    media_type: 'image/jpeg',
    is_primary: true,
    sort_order: 0,
    sha256: await sha256(bytes),
    ...fields,
  };
}

// Recreate the actual schema of a pre-49 library, without mutating these records
// through the modern editor (which would register a new local gallery edit).
async function legacyPhoto(photo: LocalPhoto, frame: unknown) {
  const record = { ...photo };
  delete record.frame;
  delete record.syncMediaId;
  const library = await openLibrary();
  try {
    await new Promise<void>((resolve, reject) => {
      const tx = library.transaction('photos', 'readwrite');
      tx.oncomplete = () => resolve();
      tx.onabort = () => reject(tx.error);
      tx.objectStore('photos').put(record);
    });
  } finally {
    library.close();
  }
  localStorage.setItem('oma.photoFrame.' + photo.id, JSON.stringify(frame));
}

describe('CollectionSync', () => {
  let sync: CollectionSync;
  let workspace: DesktopWorkspace;
  let db: LocalCollectionService;
  let id: string;
  let rows: SyncItem[];
  let uploaded: string[];
  let writes: SyncWrite[];
  let original: string;
  let owner: string;
  const user = signal<typeof account | null>(null);
  const oldDatabase = Object.getOwnPropertyDescriptor(globalThis, 'indexedDB');
  const online = Object.getOwnPropertyDescriptor(navigator, 'onLine');
  const setOnline = (value: boolean) =>
    Object.defineProperty(navigator, 'onLine', { configurable: true, value });
  const get = vi.fn(async () => ({
    owner_id: owner,
    collection_id: account.default_collection_id,
    items: structuredClone(rows),
  }));
  const readPhoto = vi.fn(async () => ({
    body: btoa(original),
    sha256: await sha256(new TextEncoder().encode(original)),
  }));
  const post = vi.fn(async (body: SyncWrite) => {
    const old = rows.find((r) => r.id === body.id);
    const saved = remote({
      ...old,
      ...body.item,
      revision: crypto.randomUUID(),
      deleted_at: body.deleted ? date : null,
      ...(body.item?.shelf_section === 'duplicates' ? { holding_role: 'duplicate' as const } : {}),
    } as Partial<SyncItem>);
    if (old) rows.splice(rows.indexOf(old), 1);
    rows.push(saved);
    return { ...saved, written_revision: saved.revision };
  });
  const request = vi.fn(async (method: string, path: string, body: unknown, expected: string) => {
    expect(expected).toBe(user()!.id);
    if (method === 'GET' && path === '/api/v1/sync') return get();
    if (method === 'GET' && path.startsWith('/api/v1/sync/media/')) return readPhoto();
    if (method === 'POST' && path === '/api/v1/sync/media') {
      const text = atob((body as { body: string }).body);
      uploaded.push(text);
      return {
        sha256: await sha256(new TextEncoder().encode(text)),
        upload_id: crypto.randomUUID(),
      };
    }
    if (method === 'POST' && path === '/api/v1/sync/items') {
      writes.push(structuredClone(body as SyncWrite));
      return post(body as SyncWrite);
    }
    throw new Error('unexpected path');
  });

  beforeEach(async () => {
    Object.defineProperty(globalThis, 'indexedDB', { configurable: true, value: new IDBFactory() });
    localStorage.clear();
    setOnline(true);
    owner = account.id;
    user.set(account);
    rows = [];
    writes = [];
    uploaded = [];
    original = 'abc';
    vi.clearAllMocks();
    TestBed.configureTestingModule({
      providers: [DesktopWorkspace, { provide: NativeAccountService, useValue: { user, request } }],
    });
    workspace = TestBed.inject(DesktopWorkspace);
    db = workspace.storage;
    await workspace.start();
    id = workspace.active();
    sync = TestBed.inject(CollectionSync);
    await sync.start();
  });
  afterEach(() => {
    TestBed.resetTestingModule();
    if (oldDatabase) Object.defineProperty(globalThis, 'indexedDB', oldDatabase);
    else Reflect.deleteProperty(globalThis, 'indexedDB');
    if (online) Object.defineProperty(navigator, 'onLine', online);
    else Reflect.deleteProperty(navigator, 'onLine');
    vi.useRealTimers();
  });

  it('requires explicit opt-in, keeps multiple physical copies, and never exports bindings', async () => {
    await db.saveItem(id, { name: 'Volga' });
    await db.saveItem(id, { name: 'Volga', holdingRole: 'duplicate' });
    rows = [remote()];
    await sync.sync();
    expect(request).not.toHaveBeenCalled();
    await Promise.all([sync.enable(), sync.enable(), sync.sync()]);
    expect(sync.status()).toBe('synced');
    expect(get).toHaveBeenCalledTimes(1);
    expect(writes).toHaveLength(2);
    expect(rows).toHaveLength(3);
    const local = await db.listItems(id);
    expect(new Set(local.map((row) => row.sync?.id))).toEqual(new Set(rows.map((row) => row.id)));
    expect(local.filter((row) => sectionOfLocal(row) === 'duplicates')).toHaveLength(1);
    await sync.sync();
    expect(writes).toHaveLength(2);
    const body = strFromU8(unzipSync(await blobBytes(await db.exportPortableZip(id)))['data.json']);
    expect(body).not.toContain('owner-a');
    expect(body).not.toContain('server-a');
    for (const row of rows) expect(body).not.toContain(row.revision);
  });

  it('restores archive, acquisition, colour choice and catalogue links without sending display metadata', async () => {
    rows = [
      remote({
        lifecycle_status: 'sold',
        archived_at: date,
        catalogue_item_id: 'catalogue',
        issue_number: '42',
        catalogue_selection: {
          generation_key: '1975',
          execution_id: 'v1',
          colour_id: 'green',
          media_id: 'picture',
          generation: null,
          execution: null,
          colour: null,
          period: null,
        },
        copy_history: {
          acquisition: {
            acquisition_type: 'gift',
            price: '12.3400',
            currency: 'EUR',
            date: null,
            seller_name: 'Seller',
            source: null,
            notes: null,
          },
          packaging: 'Factory',
          departure: {
            kind: 'sale',
            date: { start: null, end: null, precision: 'unknown', display_text: null },
            amount: '1000.0100',
            currency: 'RUB',
          },
        },
      }),
    ];
    await sync.enable();
    const [row] = await db.listItems(id);
    expect(sectionOfLocal(row)).toBe('archive');
    expect(row.price).toBe('12.3400');
    expect(snapshot(row).history?.departure?.amount).toBe('1000.0100');
    expect(snapshot(row).history?.packaging).toBe('Factory');
    await db.saveItem(id, { ...row, notes: 'New note' });
    await sync.sync();
    expect(writes[0].item?.catalogue_selection).toEqual({
      generation_key: '1975',
      execution_id: 'v1',
      colour_id: 'green',
      media_id: 'picture',
    });
    expect(writes[0].item).toMatchObject({
      name: 'Volga',
      private_notes: 'New note',
      issue_number: '42',
      shelf_section: 'archive',
    });
    expect(writes[0].media).toBeUndefined();
  });

  it('replays a lost creation response with the same request and upload, then uploads a subsequent edit', async () => {
    const row = await db.saveItem(id, { name: 'Volga' });
    await db.addPhoto(row.id, file('first'));
    const record = remote();
    post.mockImplementationOnce(async () => {
      rows.push(record);
      throw new NativeAccountError(0, 'offline');
    });
    await sync.enable();
    expect(sync.status()).toBe('offline');
    const pending = (await db.listCollections())[0].sync?.pending;
    expect(pending?.body.client_request_id).toBe(writes[0].client_request_id);
    expect(JSON.stringify(pending)).not.toContain(btoa('first'));
    await db.saveItem(id, { ...row, name: 'Edited offline' });
    post.mockResolvedValueOnce({ ...record, written_revision: record.revision });
    await sync.start();
    expect(sync.status()).toBe('synced');
    expect(writes[1]).toEqual(writes[0]);
    expect(writes[2]).toMatchObject({ id: record.id, item: { name: 'Edited offline' } });
    expect(rows).toHaveLength(1);
    expect(uploaded).toEqual(['first']);
    expect((await db.listCollections())[0].sync?.pending).toBeUndefined();
  });

  it('recognises website edits after an acknowledged write whose response was lost', async () => {
    await db.saveItem(id, { name: 'Original' });
    const saved = remote({ name: 'Newer edit on website' });
    post.mockRejectedValueOnce(new NativeAccountError(503, 'temporary'));
    await sync.enable();
    expect(sync.status()).toBe('error');
    rows = [saved];
    post.mockResolvedValueOnce({ ...saved, written_revision: 'previous' });
    await sync.sync();
    expect((await db.listItems(id))[0].name).toBe('Newer edit on website');
    expect(sync.status()).toBe('synced');
  });

  it.each(['remote', 'local'] as const)(
    'presents a new conflict on further edits, then applies the explicit %s choice',
    async (keep) => {
      rows = [remote()];
      await sync.enable();
      const [row] = await db.listItems(id);
      await db.saveItem(id, { ...row, name: 'Here' });
      rows[0] = { ...rows[0], name: 'There', revision: 'v2' };
      await sync.sync();
      expect(sync.status()).toBe('conflict');
      expect(sync.conflicts()).toMatchObject([{ id: row.id, name: 'Here', remoteTime: date }]);
      expect(writes).toHaveLength(0);
      rows[0] = { ...rows[0], name: 'There again', revision: 'v3' };
      await sync.resolve(row.id, keep);
      expect(sync.status()).toBe('conflict');
      expect(writes).toHaveLength(0);
      await sync.resolve(row.id, keep);
      expect(sync.status()).toBe('synced');
      expect(sync.conflicts()).toEqual([]);
      expect(rows[0].name).toBe(keep === 'remote' ? 'There again' : 'Here');
      expect((await db.listItems(id))[0].name).toBe(rows[0].name);
      if (keep === 'local') expect(writes[0].revision).toBe('v3');
    },
  );

  it('re-reads after a revision conflict during a write', async () => {
    rows = [remote()];
    await sync.enable();
    const [row] = await db.listItems(id);
    await db.saveItem(id, { ...row, name: 'Local edit' });
    post.mockImplementationOnce(async () => {
      rows[0] = { ...rows[0], name: 'Concurrent', revision: 'v2' };
      throw new NativeAccountError(409, 'conflict');
    });
    await sync.sync();
    expect(sync.status()).toBe('conflict');
    expect(writes).toHaveLength(1);
    expect((await db.listItems(id))[0].name).toBe('Local edit');
  });

  it('retries expired photo staging, recognises a same-size replacement and propagates removal', async () => {
    const row = await db.saveItem(id, { name: 'Car' });
    const photo = await db.addPhoto(row.id, file('one'));
    post.mockRejectedValueOnce(new NativeAccountError(410, 'SYNC_UPLOAD_EXPIRED'));
    await sync.enable();
    expect(sync.status()).toBe('synced');
    expect(uploaded).toEqual(['one', 'one']);
    const replaced = await db.replacePhoto(row.id, photo.id, file('two'));
    await sync.sync();
    expect(uploaded).toEqual(['one', 'one', 'two']);
    await db.deletePhoto(replaced);
    await sync.sync();
    expect(writes.at(-1)?.media).toEqual([]);
  });

  it('validates remote bytes before replacing an original, including legacy media without a stored hash', async () => {
    rows = [remote({ media: [await jpg(original, { sha256: null })] })];
    await sync.enable();
    const [row] = await db.listItems(id);
    const [old] = await db.listPhotos(row.id);
    expect(await (await db.photoBlob(old)).text()).toBe('abc');
    rows[0] = { ...rows[0], name: 'Edited', revision: 'v2', media: [await jpg('new')] };
    await sync.sync();
    expect(sync.errorCode()).toBe('invalid');
    expect((await db.listPhotos(row.id))[0].id).toBe(old.id);
    expect((await db.getItem(row.id))?.name).toBe('Volga');
    original = 'new';
    await sync.sync();
    const [fresh] = await db.listPhotos(row.id);
    expect(await (await db.photoBlob(fresh)).text()).toBe('new');
    expect((await db.getItem(row.id))?.name).toBe('Edited');
  });

  it('reorders existing media by identity, switches the cover and does not upload bytes twice', async () => {
    const first = await jpg(original);
    const second = await jpg('xyz', { is_primary: false, sort_order: 1 });
    rows = [remote({ media: [first, second] })];
    readPhoto
      .mockResolvedValueOnce({ body: btoa('abc'), sha256: first.sha256! })
      .mockResolvedValueOnce({ body: btoa('xyz'), sha256: second.sha256! });
    await sync.enable();
    const [row] = await db.listItems(id);
    const [a, b] = await db.listPhotos(row.id);
    await db.reorderPhotos(row.id, [b.id, a.id]);
    await db.setPrimaryPhoto(row.id, b.id);
    await sync.sync();
    expect(uploaded).toEqual([]);
    expect(writes[0].media).toMatchObject([
      { id: second.id, is_primary: true },
      { id: first.id, is_primary: false },
    ]);
  });

  it('migrates only this library’s old positions on an otherwise clean item without replacing a server frame', async () => {
    const center = { x: 50, y: 50 };
    const first = await jpg(original, { sha256: null, frame: null });
    const second = await jpg(original, {
      sha256: null,
      frame: center,
      sort_order: 1,
      is_primary: false,
    });
    rows = [remote({ media: [second, first] })];
    await sync.enable();
    const [row] = await db.listItems(id);
    const [a, b] = await db.listPhotos(row.id);
    const legacy = { x: 10, y: 92 };
    await legacyPhoto(a, legacy);
    await legacyPhoto(b, { x: 77, y: 89 });
    const other = await db.createCollection('Not linked');
    const another = await db.saveItem(other.id, { name: 'Unrelated' });
    const elsewhere = await db.addPhoto(another.id, file('abc'));
    await legacyPhoto(elsewhere, legacy);
    readPhoto.mockClear();
    await sync.sync();
    expect(sync.status()).toBe('synced');
    expect(writes[0].media).toMatchObject([
      { id: first.id, frame: legacy },
      { id: second.id, frame: center },
    ]);
    expect(await db.listPhotos(row.id)).toMatchObject([{ frame: legacy }, { frame: center }]);
    expect((await db.listPhotos(another.id))[0].frame).toBeUndefined();
    expect(localStorage.getItem('oma.photoFrame.' + elsewhere.id)).toBe(JSON.stringify(legacy));
    await sync.sync();
    expect(writes).toHaveLength(1);
    expect(uploaded).toEqual([]);
    expect(readPhoto).not.toHaveBeenCalled();
  });

  it.each([null, { x: 50, y: 50 }])(
    'preserves a concurrent website edit while migrating a legacy frame with website position %j',
    async (frame) => {
      const photo = await jpg(original);
      rows = [remote({ media: [photo] })];
      await sync.enable();
      const [row] = await db.listItems(id);
      const [old] = await db.listPhotos(row.id);
      const legacy = { x: 84, y: 53 };
      await legacyPhoto(old, legacy);
      rows[0] = {
        ...rows[0],
        name: 'Changed online',
        revision: 'v2',
        media: [{ ...photo, frame }],
      };
      await sync.sync();
      expect(sync.status()).toBe('synced');
      expect((await db.getItem(row.id))?.name).toBe('Changed online');
      expect(await db.listPhotos(row.id)).toMatchObject([{ id: old.id, frame: frame ?? legacy }]);
      if (frame) expect(writes).toHaveLength(0);
      else
        expect(writes).toMatchObject([
          {
            revision: 'v2',
            item: { name: 'Changed online' },
            media: [{ id: photo.id, frame: legacy }],
          },
        ]);
      expect(uploaded).toEqual([]);
    },
  );

  it('migrates new local items once and ignores malformed or replaced legacy photos', async () => {
    const row = await db.saveItem(id, { name: 'Mini' });
    const a = await db.addPhoto(row.id, file('a'));
    const b = await db.addPhoto(row.id, file('b'));
    const c = await db.addPhoto(row.id, file('c'));
    const frame = { x: 11, y: 90 };
    await legacyPhoto(a, frame);
    await legacyPhoto(b, { x: -50, y: 80 });
    await legacyPhoto(c, frame);
    await db.replacePhoto(row.id, c.id, file('d'));
    await sync.enable();
    expect(sync.status()).toBe('synced');
    expect(uploaded).toEqual(['a', 'b', 'd']);
    const media = writes[0].media!;
    expect(media[0].frame).toEqual(frame);
    expect(media[1].frame).toBeUndefined();
    expect(media[2].frame).toBeNull();
    expect((await db.listPhotos(row.id))[2].frame).toBeNull();
  });

  it.each(['remote', 'local'] as const)(
    'resolves simultaneous crop changes, choosing %s without transferring the original',
    async (keep) => {
      const local = { x: 50, y: 50 };
      const online = { x: 80, y: 94 };
      const photo = await jpg(original, { sha256: null, frame: { x: 25, y: 10 } });
      rows = [remote({ media: [photo] })];
      await sync.enable();
      const [row] = await db.listItems(id);
      const [old] = await db.listPhotos(row.id);
      expect(old.frame).toEqual(photo.frame);
      readPhoto.mockClear();
      await db.setPhotoFrame(row.id, old.id, local);
      rows[0] = { ...rows[0], revision: 'v2', media: [{ ...photo, frame: online }] };
      await sync.sync();
      expect(sync.status()).toBe('conflict');
      expect(writes).toHaveLength(0);
      await sync.resolve(row.id, keep);
      expect(sync.status()).toBe('synced');
      if (keep === 'local')
        expect(writes).toMatchObject([{ revision: 'v2', media: [{ id: photo.id, frame: local }] }]);
      else expect(writes).toHaveLength(0);
      expect(await db.listPhotos(row.id)).toMatchObject([
        { id: old.id, frame: keep === 'remote' ? online : local },
      ]);
      expect(uploaded).toEqual([]);
      expect(readPhoto).not.toHaveBeenCalled();
    },
  );

  it('never applies an invalid incoming crop or changes its local version', async () => {
    const photo = await jpg(original);
    rows = [remote({ media: [photo] })];
    await sync.enable();
    const [row] = await db.listItems(id);
    const before = await db.listPhotos(row.id);
    rows[0] = { ...rows[0], revision: 'v2', media: [{ ...photo, frame: { x: 50, y: 105 } }] };
    await sync.sync();
    expect(sync.errorCode()).toBe('invalid');
    expect(await db.listPhotos(row.id)).toEqual(before);
    expect(await db.getItem(row.id)).toEqual(row);
  });

  it('updates just the frames on a pre-49 gallery, including a second edit during the request', async () => {
    const first = await jpg(original, { sha256: null });
    const second = await jpg(original, { sha256: null, sort_order: 1, is_primary: false });
    rows = [remote({ media: [first, second] })];
    await sync.enable();
    const [row] = await db.listItems(id);
    const [a, b] = await db.listPhotos(row.id);
    await legacyPhoto(a, null);
    await legacyPhoto(b, null);
    const frame = { x: 82, y: 33 };
    const newer = { x: 45, y: 50 };
    await db.setPhotoFrame(row.id, b.id, frame);
    readPhoto.mockClear();
    const read = vi.spyOn(db, 'photoBlob');
    post.mockImplementationOnce(async () => {
      await db.setPhotoFrame(row.id, b.id, newer);
      rows[0] = { ...rows[0], media: [first, { ...second, frame }], revision: 'v2' };
      return { ...rows[0], written_revision: 'v2' };
    });
    await sync.sync();
    await sync.sync();
    expect(sync.status()).toBe('synced');
    expect(writes).toMatchObject([
      { media: [{ id: first.id }, { id: second.id, frame }] },
      { revision: 'v2', media: [{ id: first.id }, { id: second.id, frame: newer }] },
    ]);
    expect(read).not.toHaveBeenCalled();
    read.mockRestore();
    expect(readPhoto).not.toHaveBeenCalled();
    expect(uploaded).toEqual([]);
    expect((await db.getItem(row.id))?.framesOnly).toBeUndefined();
  });

  it('never treats a same-name same-size replacement as a simple crop change', async () => {
    const photo = await jpg(original, { frame: { x: 50, y: 50 } });
    rows = [remote({ media: [photo] })];
    await sync.enable();
    const [row] = await db.listItems(id);
    const [old] = await db.listPhotos(row.id);
    await db.setPhotoFrame(row.id, old.id, { x: 97, y: 36 });
    const next = await db.replacePhoto(row.id, old.id, file('xyz'));
    const frame = { x: 26, y: 17 };
    await db.setPhotoFrame(row.id, next.id, frame);
    await sync.sync();
    expect(sync.status()).toBe('synced');
    expect(uploaded).toEqual(['xyz']);
    expect(writes[0].media).toMatchObject([{ upload_id: expect.any(String), frame }]);
    expect(writes[0].media![0].id).toBeUndefined();
  });

  it('protects a gallery edited while a remote photo was downloading', async () => {
    rows = [remote()];
    await sync.enable();
    const [row] = await db.listItems(id);
    const incoming = await jpg('abc');
    rows[0] = { ...rows[0], media: [incoming], revision: 'v2' };
    readPhoto.mockImplementationOnce(async () => {
      await db.addPhoto(row.id, file('local'));
      return { body: btoa('abc'), sha256: incoming.sha256! };
    });
    await sync.sync();
    expect(sync.status()).toBe('conflict');
    const [kept] = await db.listPhotos(row.id);
    expect(await (await db.photoBlob(kept)).text()).toBe('local');
    expect(writes).toHaveLength(0);
  });

  it('updates local trash, and never hard-deletes the website copy after a local purge', async () => {
    rows = [remote({ deleted_at: date, deletion_generation_id: 'deletion' })];
    await sync.enable();
    const [row] = await db.listItems(id);
    expect(sectionOfLocal(row)).toBe('trash');
    await db.restoreFromTrash(row);
    await sync.sync();
    expect(writes[0].deleted).toBe(false);
    await db.deleteItem(row.id);
    await sync.sync();
    expect(writes[1].deleted).toBe(true);
    expect(writes[1].item).toBeUndefined();
    await sync.sync();
    expect(await db.listItems(id)).toHaveLength(0);
    expect(writes).toHaveLength(2);
    rows[0] = { ...rows[0], deleted_at: null, revision: 'restored' };
    await sync.sync();
    expect(await db.listItems(id)).toHaveLength(1);
  });

  it('does not silently erase a local item missing from a snapshot, even after confirmation it remains recoverable', async () => {
    rows = [remote()];
    await sync.enable();
    const [row] = await db.listItems(id);
    rows = [];
    await sync.sync();
    expect(sync.status()).toBe('conflict');
    expect(sectionOfLocal((await db.listItems(id))[0])).toBe('collection');
    await sync.resolve(row.id, 'remote');
    expect(sectionOfLocal((await db.listItems(id))[0])).toBe('trash');
    await sync.sync();
    expect(sync.status()).toBe('synced');
    expect(writes).toHaveLength(0);
  });

  it('blocks another account and refuses a second binding on the same device', async () => {
    await sync.enable();
    await sync.beforeLogout();
    user.set(other);
    await sync.start();
    expect(sync.status()).toBe('other-account');
    await sync.enable();
    expect(sync.status()).toBe('other-account');
    user.set(account);
    await sync.start();
    expect(sync.enabled()).toBe(false);
    const second = await db.createCollection('Separate library');
    workspace.active.set(second.id);
    await sync.start();
    expect(sync.status()).toBe('other-collection');
    await sync.enable();
    expect(sync.status()).toBe('other-collection');
    expect(get).toHaveBeenCalledTimes(1);
  });

  it('checks the owner and selected collection again before accepting a response', async () => {
    rows = [remote()];
    owner = other.id;
    await sync.enable();
    expect(sync.status()).toBe('other-account');
    expect(await db.listItems(id)).toHaveLength(0);
    owner = account.id;
    const second = await db.createCollection('Second');
    get.mockImplementationOnce(async () => {
      workspace.active.set(second.id);
      return { owner_id: owner, collection_id: account.default_collection_id, items: rows };
    });
    await sync.enable();
    expect(await db.listItems(id)).toHaveLength(0);
    expect(await db.listItems(second.id)).toHaveLength(0);
  });

  it('cancels downloads on logout or removal of the local library', async () => {
    rows = [remote()];
    get.mockImplementationOnce(async () => {
      await sync.beforeLogout();
      return { owner_id: owner, collection_id: account.default_collection_id, items: rows };
    });
    await sync.enable();
    expect(await db.listItems(id)).toHaveLength(0);
    expect(sync.enabled()).toBe(false);
    get.mockImplementationOnce(async () => {
      await db.deleteCollection(id);
      return { owner_id: owner, collection_id: account.default_collection_id, items: rows };
    });
    await sync.enable();
    expect(await db.listCollections()).toHaveLength(0);
    expect(await db.listItems(id)).toHaveLength(0);
    expect(writes).toHaveLength(0);
  });

  it('resumes when online, coalesces local edits and stops when disabled', async () => {
    setOnline(false);
    await db.saveItem(id, { name: 'First' });
    await sync.enable();
    expect(sync.status()).toBe('offline');
    expect(request).not.toHaveBeenCalled();
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    setOnline(true);
    window.dispatchEvent(new Event('online'));
    await vi.advanceTimersByTimeAsync(310);
    await sync.sync();
    expect(writes).toHaveLength(1);
    await db.saveItem(id, { name: 'Second' });
    await db.saveItem(id, { name: 'Third' });
    await vi.advanceTimersByTimeAsync(1510);
    expect(sync.status()).not.toBe('idle');
    await sync.sync();
    expect(writes).toHaveLength(3);
    await sync.disable();
    await db.saveItem(id, { name: 'Fourth' });
    await vi.advanceTimersByTimeAsync(2000);
    expect(writes).toHaveLength(3);
    expect(sync.enabled()).toBe(false);
  });

  it('pauses even when signing out offline before the session has been restored', async () => {
    await sync.enable();
    setOnline(false);
    user.set(null);
    await sync.beforeLogout();
    user.set(account);
    setOnline(true);
    await sync.start();
    expect(sync.enabled()).toBe(false);
    expect((await db.listCollections())[0].sync).toMatchObject({
      enabled: false,
      ownerId: account.id,
    });
    expect(get).toHaveBeenCalledTimes(1);
  });

  it('recovers a failed pause before automatic sync can send edits again', async () => {
    await sync.enable();
    const failing = vi
      .spyOn(db, 'disconnectSync')
      .mockRejectedValueOnce(new DOMException('Full', 'QuotaExceededError'));
    await expect(sync.beforeLogout()).rejects.toThrow();
    await db.saveItem(id, { name: 'Held locally' });
    await sync.start();
    expect(failing).toHaveBeenCalledTimes(2);
    expect(sync.enabled()).toBe(false);
    expect((await db.listCollections())[0].sync?.enabled).toBe(false);
    expect(writes).toHaveLength(0);
    failing.mockRestore();
  });

  it('prompts for sign-in after the server expires the session, and resumes only for its owner', async () => {
    get.mockImplementationOnce(async () => {
      user.set(null);
      throw new NativeAccountError(401, 'AUTH_SESSION_EXPIRED');
    });
    await sync.enable();
    TestBed.tick();
    expect(sync.expired()).toBe(true);
    expect(sync.enabled()).toBe(false);
    user.set(account);
    await sync.start();
    expect(sync.expired()).toBe(false);
    expect(sync.status()).toBe('synced');
  });

  it('bounds quick retries while website processing is pending and never re-uploads accepted cards', async () => {
    rows = [remote({ media_pending: true })];
    const row = await db.saveItem(id, { name: 'Here' });
    await db.addPhoto(row.id, file('first'));
    const timer = vi.spyOn(globalThis, 'setTimeout');
    try {
      await sync.enable();
      for (let i = 0; i < 5; i++) await sync.sync();
      expect(sync.errorCode()).toBe('processing');
      expect(timer.mock.calls.filter((call) => call[1] === 20000)).toHaveLength(3);
      expect(uploaded).toEqual(['first']);
      expect(await db.listItems(id)).toHaveLength(1);
      expect(writes).toHaveLength(1);
      rows[0] = { ...rows[0], media_pending: false };
      await sync.sync();
      expect(sync.status()).toBe('synced');
      expect(await db.listItems(id)).toHaveLength(2);
    } finally {
      timer.mockRestore();
    }
  });

  it('never sends a relink without the owner explicitly choosing the local version', async () => {
    rows = [remote({ catalogue_item_id: 'old' })];
    await sync.enable();
    const [row] = await db.listItems(id);
    await db.saveItem(id, { ...row, notes: 'New note' });
    rows[0] = { ...rows[0], revision: 'new', catalogue_item_id: 'new' };
    await sync.sync();
    expect(sync.status()).toBe('conflict');
    expect(writes).toHaveLength(0);
    await sync.resolve(row.id, 'local');
    expect(writes[0]).toMatchObject({
      allow_relink: true,
      revision: 'new',
      item: { catalogue_item_id: 'old' },
    });
    await sync.sync();
    expect(sync.status()).toBe('synced');
  });

  it('handles a concurrent website purge instead of replaying the rejected update forever', async () => {
    rows = [remote()];
    await sync.enable();
    const [row] = await db.listItems(id);
    await db.saveItem(id, { ...row, name: 'Still here' });
    post.mockImplementationOnce(async () => {
      rows = [];
      throw new NativeAccountError(404, 'RESOURCE_NOT_FOUND');
    });
    await sync.sync();
    expect(sync.status()).toBe('conflict');
    expect(writes).toHaveLength(1);
    expect((await db.listCollections())[0].sync?.pending).toBeUndefined();
    await sync.resolve(row.id, 'local');
    expect(rows).toHaveLength(1);
    expect(rows[0].name).toBe('Still here');
  });

  it('continues past one invalid change in a large collection and retries only that change', async () => {
    rows = Array.from({ length: 250 }, () => remote());
    for (let i = 0; i < 30; i++) await db.saveItem(id, { name: 'Identical' });
    post.mockRejectedValueOnce(new NativeAccountError(422, 'REQUEST_INVALID'));
    await sync.enable();
    expect(sync.errorCode()).toBe('invalid');
    expect(sync.lastSync()).toBeNull();
    expect(writes).toHaveLength(30);
    expect(rows).toHaveLength(279);
    expect(await db.listItems(id)).toHaveLength(280);
    await sync.sync();
    expect(writes).toHaveLength(31);
    expect(rows).toHaveLength(280);
    expect(sync.status()).toBe('synced');
  });

  it('detects an imported website item by the exact collection and item ID, not its name', async () => {
    rows = [remote(), remote()];
    await db.saveItem(id, {
      name: 'Renamed offline',
      portableSource: { id: rows[1].id, collection_id: account.default_collection_id },
    });
    await sync.enable();
    expect(sync.status()).toBe('conflict');
    expect(writes).toHaveLength(0);
    await sync.resolve(sync.conflicts()[0].id, 'local');
    expect(writes[0].id).toBe(rows[1].id);
    expect(await db.listItems(id)).toHaveLength(2);
  });

  it('round-trips an app ZIP as a separate library without reconnecting or duplicating linked models', async () => {
    rows = [remote(), remote()];
    await sync.enable();
    const zip = await db.exportPortableZip(id);
    const data = strFromU8(unzipSync(await blobBytes(zip))['data.json']);
    expect(data).not.toContain(rows[0].id);
    expect(data).not.toContain(account.default_collection_id);
    await sync.beforeLogout();
    await db.deleteCollection(id);
    const { collectionIds } = await db.restorePortableCollections(
      new File([zip], 'collection.zip'),
    );
    workspace.active.set(collectionIds[0]);
    await sync.start();
    expect(sync.imported()).toBe(true);
    expect(sync.enabled()).toBe(false);
    await sync.enable();
    expect(sync.conflicts()).toHaveLength(2);
    expect(writes).toHaveLength(0);
    for (const conflict of sync.conflicts()) await sync.resolve(conflict.id, 'remote');
    expect(sync.status()).toBe('synced');
    expect(writes).toHaveLength(0);
    expect(await db.listItems(collectionIds[0])).toHaveLength(2);
  });

  it.each([
    [404, 'RESOURCE_NOT_FOUND'],
    [409, 'RECOVERY_WINDOW_EXPIRED'],
  ] as const)(
    'does not re-create a purged item after a lost response (%i)',
    async (status, code) => {
      const row = await db.saveItem(id, { name: 'Saved locally' });
      post.mockRejectedValueOnce(new NativeAccountError(0, 'offline'));
      await sync.enable();
      post.mockRejectedValueOnce(new NativeAccountError(status, code));
      await sync.sync();
      expect(sync.status()).toBe('conflict');
      await sync.sync();
      expect(writes).toHaveLength(2);
      expect(writes[1]).toEqual(writes[0]);
      await sync.resolve(row.id, 'remote');
      expect(sectionOfLocal((await db.listItems(id))[0])).toBe('trash');
      expect(rows).toHaveLength(0);
      expect(sync.status()).toBe('synced');
    },
  );

  it('retains the original acquisition and prototype from an imported website ZIP', async () => {
    await db.saveItem(id, {
      name: 'Raf',
      price: '12.3400',
      currency: 'EUR',
      acquisitionDate: '1984-01-01',
      catalogueItemId: 'catalogue-model',
      portableSource: {
        id: 'old',
        collection_id: 'old-library',
        prototype_model: '2203',
        colour: 'White',
        production_start: '1981-01-01',
        production_end: '1981-12-31',
        production_precision: 'year',
        catalogue_selection: { generation_key: '2' },
      },
      portableRecords: {
        Acquisitions: [
          {
            acquisition_type: 'gift',
            seller_name: 'Seller',
            date_start: '1984-01-01',
            date_end: '1984-12-31',
            date_precision: 'year',
          },
        ],
        Packaging: [{ description: 'Box' }],
      },
    });
    await sync.enable();
    expect(writes[0].item).toMatchObject({
      catalogue_selection: { generation_key: '2' },
      prototype_model: '2203',
      colour: 'White',
      production_date: { start: '1981-01-01', end: '1981-12-31', precision: 'year' },
      copy_history: {
        acquisition: {
          acquisition_type: 'gift',
          seller_name: 'Seller',
          price: '12.3400',
          date: { start: '1984-01-01', end: '1984-12-31', precision: 'year' },
        },
        packaging: 'Box',
      },
    });
  });

  it('recovers an interrupted manual pause before restarting automatic transfers', async () => {
    await sync.enable();
    const failing = vi
      .spyOn(db, 'disconnectSync')
      .mockRejectedValueOnce(new DOMException('Full', 'QuotaExceededError'));
    await sync.disable();
    expect(sync.errorCode()).toBe('quota');
    await db.saveItem(id, { name: 'Private edit' });
    await sync.start();
    expect(sync.enabled()).toBe(false);
    expect(writes).toHaveLength(0);
    expect(failing).toHaveBeenLastCalledWith(undefined, id);
    failing.mockRestore();
  });

  it('rejects an oversized local image before reading its bytes or attempting upload', async () => {
    const row = await db.saveItem(id, { name: 'Large' });
    const photo = await db.addPhoto(row.id, file('abc'));
    const inventory = vi
      .spyOn(db, 'listPhotos')
      .mockResolvedValueOnce([{ ...photo, byteSize: 20 * 1024 * 1024 + 1 }]);
    const read = vi.spyOn(db, 'photoBlob');
    await sync.enable();
    expect(sync.errorCode()).toBe('invalid');
    expect(read).not.toHaveBeenCalled();
    expect(uploaded).toHaveLength(0);
    expect(writes).toHaveLength(0);
    read.mockRestore();
    inventory.mockRestore();
  });
});
