import { createEnvironmentInjector, EnvironmentInjector } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { IDBFactory } from 'fake-indexeddb';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LocaleService } from '../core/locale.service';
import { resolveDemoAnalytics } from './demo-analytics';
import { createDemoSeed, demoCatalogue, type DemoLocale } from './demo-seed';
import { DEMO_DATABASE, DemoStateStore, type DemoState } from './demo-state';

interface StoredDemo {
  epoch: string;
  revision: number;
  seedTitleRevision?: number;
  state: DemoState;
}

const sportCatalogueId = '059b0628-5305-4438-ba2c-65c5b3c6913c';
const sportSeedId = 'de000002-2025-4000-8000-000000000013';
const oldSportTitle = {
  en: 'GAZ-M-20 Pobeda "Victory" Sport SG1',
  ru: 'ГАЗ-M-20 Победа "Победа" Sport SG1',
};
const sportTitle = { en: 'GAZ-M20V «Pobeda-Sport»', ru: 'ГАЗ-М20В «Победа-Спорт»' };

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
    current.items[12].name = oldSportTitle.ru;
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
    expected.items[12].name = sportTitle.ru;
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
      seedTitleRevision: 3,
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

  it.each(['en', 'ru'] as const)(
    'ships and upgrades the exact sports model (%s)',
    async (locale) => {
      const current = createDemoSeed(locale);
      const sport = current.items.find(({ id }) => id === sportSeedId)!;
      expect(sport).toMatchObject({
        catalogue_item_id: sportCatalogueId,
        name: sportTitle[locale],
      });
      expect(demoCatalogue(locale).find(({ id }) => id === sportCatalogueId)).toMatchObject({
        name: sportTitle[locale],
        aliases: expect.arrayContaining([oldSportTitle[locale]]),
        primary_image: {
          media_id: '29d510ed-1773-53f8-93a8-bb859fc5fdac',
          alt_text: sportTitle[locale],
        },
      });

      sport.name = oldSportTitle[locale];
      sport.private_notes = 'My restoration notes';
      sport.primary_media_id = 'e690a6f0-5696-45fc-a716-614b5b0e96ac';
      sport.personal_media_state = 'ready';
      sport.personal_media_summary.ready_count = 1;
      current.acquisitions[sport.id].price = '41.70';
      // An earlier migration has already run. The visitor then chose the legacy Fiat label.
      current.items[14].name = 'FIAT 125P (Polonia)';
      current.items.push({ ...sport, id: crypto.randomUUID(), deleted_at: sport.updated_at });
      current.items.push({
        ...sport,
        id: crypto.randomUUID(),
        collection_id: current.collections[0].id,
      });
      const expected = structuredClone(current);
      expected.items.find(({ id }) => id === sportSeedId)!.name = sportTitle[locale];
      await storedDemo({
        epoch: 'version-two-visitor',
        revision: 8,
        seedTitleRevision: 2,
        state: current,
      });

      const state = await openTab(locale === 'en' ? 'ru' : 'en').read((row) => row);
      expect(state).toEqual(expected);
      expect(await storedDemo()).toEqual({
        epoch: 'version-two-visitor',
        revision: 9,
        seedTitleRevision: 3,
        state: expected,
      });
      const report = resolveDemoAnalytics(state, {
        scope: 'all',
        period: 'month',
        valuationScope: 'curated',
      });
      expect(report.recent_additions).toContainEqual(
        expect.objectContaining({
          id: sport.id,
          name: sportTitle[locale],
          created_at: sport.created_at,
        }),
      );
    },
  );

  it.each(['custom name', 'relinked', 'deleted'] as const)(
    'leaves the original sports row with a visitor change alone (%s)',
    async (change) => {
      const current = createDemoSeed('en');
      const sport = current.items.find(({ id }) => id === sportSeedId)!;
      sport.name = oldSportTitle.en;
      if (change === 'custom name') sport.name = 'My own sports miniature';
      if (change === 'relinked') sport.catalogue_item_id = current.items[13].catalogue_item_id;
      if (change === 'deleted') sport.deleted_at = sport.updated_at;
      await storedDemo({
        epoch: 'version-two-visitor',
        revision: 8,
        seedTitleRevision: 2,
        state: current,
      });

      expect(await openTab('en').read((state) => state)).toEqual(current);
      expect(await storedDemo()).toEqual({
        epoch: 'version-two-visitor',
        revision: 8,
        seedTitleRevision: 3,
        state: current,
      });
    },
  );
});
