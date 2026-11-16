import { createEnvironmentInjector, EnvironmentInjector } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { IDBFactory } from 'fake-indexeddb';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LocaleService } from '../core/locale.service';
import { resolveDemoAnalytics } from './demo-analytics';
import { createDemoSeed, type DemoLocale } from './demo-seed';
import { DEMO_DATABASE, DemoStateStore, type DemoState } from './demo-state';

interface StoredDemo {
  epoch: string;
  revision: number;
  seedTitleRevision?: number;
  state: DemoState;
}

describe('upgrading an existing browser demo', () => {
  const injectors: EnvironmentInjector[] = [];

  beforeEach(() => {
    vi.stubGlobal('indexedDB', new IDBFactory());
  });

  afterEach(() => {
    for (const injector of injectors.splice(0)) injector.destroy();
    vi.unstubAllGlobals();
  });

  function openTab(locale: DemoLocale): DemoStateStore {
    const injector = createEnvironmentInjector(
      [DemoStateStore, { provide: LocaleService, useValue: { current: locale } }],
      TestBed.inject(EnvironmentInjector),
    );
    injectors.push(injector);
    return injector.get(DemoStateStore);
  }

  async function storedDemo(fixture?: StoredDemo): Promise<StoredDemo> {
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
      const request = indexedDB.open(DEMO_DATABASE, 1);
      request.onupgradeneeded = () => request.result.createObjectStore('demo');
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    try {
      return await new Promise<StoredDemo>((resolve, reject) => {
        const transaction = db.transaction('demo', fixture ? 'readwrite' : 'readonly');
        const store = transaction.objectStore('demo');
        if (fixture) store.put(fixture, 'state');
        const record = store.get('state');
        transaction.oncomplete = () => resolve(record.result);
        transaction.onabort = () => reject(transaction.error);
      });
    } finally {
      db.close();
    }
  }

  it('moves just untouched seeded names once and retains existing visitor edits in concurrent opens', async () => {
    const oldFiat = 'FIAT 125P (Polonia)';
    const oldWartburg = 'WARTBURG 312 (Alemania Democrática)';
    const oldVolga = 'ГАЗ-21P "Волга" (1965-1970)';
    const oldZaz = 'ЗАЗ-968M "Запорожец" (1979-1994)';
    const oldZil = 'ZIL-118K "Youth" (1970-1998)';
    const current = createDemoSeed('ru');
    const volga = current.items[0];
    const relinked = current.items[2];
    const renamed = current.items[3];
    const removed = current.items[8];
    const fiat = current.items[14];
    const wartburg = current.items[15];
    volga.name = oldVolga;
    volga.private_notes = 'My repaired Volga';
    volga.production_date = {
      start: '1975-01-01',
      end: '1975-12-31',
      precision: 'year',
      display_text: '1975',
    };
    volga.updated_at = '2026-11-14T12:00:00.000Z';
    current.acquisitions[volga.id].price = '29.1250';
    relinked.name = oldZaz;
    relinked.catalogue_item_id = fiat.catalogue_item_id;
    renamed.name = 'My Moskvich-427 (1967–1976)';
    removed.name = oldZil;
    removed.deleted_at = removed.updated_at;
    fiat.name = oldFiat;
    wartburg.name = oldWartburg;
    const userCopy = { ...wartburg, id: crypto.randomUUID() };
    current.items.push(userCopy);
    const expected = structuredClone(current);
    expected.items[0].name = 'ГАЗ-21Р «Волга»';
    expected.items[14].name = 'Polski Fiat 125p';
    expected.items[15].name = 'Wartburg 312';
    await storedDemo({ epoch: 'same-visitor', revision: 8, state: current });

    const english = openTab('en');
    const russian = openTab('ru');
    const snapshots = await Promise.all(
      [english, russian].map((store) => store.read((state) => state)),
    );
    expect(snapshots).toEqual([expected, expected]);
    expect(await storedDemo()).toEqual({
      epoch: 'same-visitor',
      revision: 9,
      seedTitleRevision: 2,
      state: expected,
    });
    const analytics = resolveDemoAnalytics(snapshots[0], {
      scope: 'all',
      period: 'month',
      valuationScope: 'curated',
    });
    expect(analytics.recent_additions).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ id: fiat.id, name: 'Polski Fiat 125p' }),
        expect.objectContaining({ id: wartburg.id, name: 'Wartburg 312' }),
        expect.objectContaining({ id: userCopy.id, name: oldWartburg }),
      ]),
    );

    await english.write((state) => {
      // A visitor can explicitly restore the old string after their demo was upgraded.
      state.items[14].name = oldFiat;
    });
    expect(await openTab('ru').read((state) => state.items[14].name)).toBe(oldFiat);
    expect((await storedDemo()).revision).toBe(10);
  });
});
