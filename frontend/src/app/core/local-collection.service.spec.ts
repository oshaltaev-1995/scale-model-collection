import { IDBFactory } from 'fake-indexeddb';
import { strToU8, unzipSync, Zip, ZipPassThrough } from 'fflate';

import { LocalCollectionService } from './local-collection.service';

describe('LocalCollectionService', () => {
  let service: LocalCollectionService;

  beforeEach(() => {
    Object.defineProperty(globalThis, 'indexedDB', {
      configurable: true,
      value: new IDBFactory(),
    });
    const opfs = new Map<string, Blob>();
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
    const legacy = await withoutIssueNumber(current);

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

async function withoutIssueNumber(archive: Blob): Promise<Uint8Array> {
  const files = unzipSync(new Uint8Array(await archive.arrayBuffer()));
  const data = JSON.parse(new TextDecoder().decode(files['data.json'])) as {
    tables: { CollectionItems: Record<string, unknown>[] };
  };
  delete data.tables.CollectionItems[0]['issue_number'];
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
