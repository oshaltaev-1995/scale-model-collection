import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { describe, expect, it, vi } from 'vitest';
import { LocalCollectionService, type LocalCollectionItem } from '../core/local-collection.service';
import { CatalogueChannel } from './catalogue-channel';
import { DesktopCatalogue, normalize, pageOf } from './catalogue';
import { DesktopCollection, localHistory } from './collection';
import { DesktopWorkspace, sectionOfLocal } from './workspace';

const row = (fields: Partial<LocalCollectionItem> = {}) =>
  ({
    lifecycleStatus: 'owned',
    price: null,
    catalogueItemId: 'one',
    ...fields,
  }) as LocalCollectionItem;

describe('Desktop shelf', () => {
  it('distinguishes stored copies, duplicates, departures and the recycle bin', () => {
    expect(sectionOfLocal(row())).toBe('collection');
    expect(sectionOfLocal(row({ holdingRole: 'duplicate' }))).toBe('duplicates');
    expect(sectionOfLocal(row({ lifecycleStatus: 'sold' }))).toBe('archive');
    expect(
      sectionOfLocal(
        row({
          lifecycleStatus: 'sold',
          characteristics: { 'oma.deletedAt': '2026-01-30' },
        }),
      ),
    ).toBe('trash');
  });

  it("preserves the owner's maker on edits while grouping and filtering by the catalogue line", async () => {
    let copy = row({
      id: 'copy',
      name: 'Moskvich-427',
      modelManufacturer: 'Radon',
      updatedAt: 'initial',
    });
    const catalogue = {
      id: 'one',
      manufacturer: { id: 'maker', name: 'Radon' },
      catalogue_section: { key: 'saratov-lineage' },
    };
    const workspace = {
      active: () => 'local',
      rows: async () => [copy],
      requireItem: async () => copy,
      storage: {
        listPhotos: async () => [],
        saveItem: async (_id: string, value: LocalCollectionItem) => {
          copy = value;
          return copy;
        },
      },
    };
    TestBed.configureTestingModule({
      providers: [
        DesktopCollection,
        { provide: DesktopWorkspace, useValue: workspace },
        {
          provide: DesktopCatalogue,
          useValue: {
            pack: async () => ({ byId: new Map([[catalogue.id, catalogue]]), executions: {} }),
          },
        },
      ],
    });
    const service = TestBed.inject(DesktopCollection);
    await firstValueFrom(
      service.updateItem(copy.id, { model_manufacturer: 'Custom' }, copy.updatedAt),
    );
    const saved = await firstValueFrom(service.getItem(copy.id));
    expect(saved.model_manufacturer).toBe('Custom');
    const list = await firstValueFrom(
      service.shelf(1, 48, 'collection', {
        q: 'Custom',
        manufacturer: 'Saratov line',
        sort: 'catalogue',
      }),
    );
    expect(list.manufacturers).toEqual(['Saratov line']);
    expect(list.items).toMatchObject([
      { id: 'copy', manufacturer: 'Saratov line', manufacturer_id: null },
    ]);
  });

  it('keeps date precision, including a leap February, and leaves unknown purchases unknown', () => {
    expect(localHistory(row()).acquisition).toBeNull();
    for (const [date, precision, start, end] of [
      ['1975', 'year', '1975-01-01', '1975-12-31'],
      ['2024-02', 'month', '2024-02-01', '2024-02-29'],
      ['2023-02', 'month', '2023-02-01', '2023-02-28'],
      ['2018-12-31', 'exact_day', '2018-12-31', '2018-12-31'],
    ]) {
      expect(localHistory(row({ acquisitionDate: date })).acquisition?.date).toMatchObject({
        precision,
        start,
        end,
      });
    }
  });

  it('matches punctuation and ё in local searches and retains page totals', () => {
    expect(normalize('  ЖЁЛТЫЙ — ГАЗ–24  ')).toBe('желтый газ 24');
    expect(pageOf([1, 2, 3], 2, 2)).toEqual({
      items: [3],
      page: 2,
      page_size: 2,
      total: 3,
    });
  });

  it('searches family numbers exactly, includes shared numbers and links matched decorations', async () => {
    const make = (id: string, number: string) => ({
      id,
      name: 'Test',
      aliases: [],
      manufacturer: { name: 'Test' },
      catalogue_section: { key: 'saratov-lineage' },
      guide: { number },
    });
    const data = {
      items: [
        make('one', 'A1'),
        make('ten', 'A10'),
        make('first', 'A15'),
        make('second', 'A15'),
        make('tractor', 'Т-1'),
        make('trailer', 'П1'),
      ],
      executions: {
        one: [{ id: 'taxi', name: 'Такси', name_en: 'Taxi', colours: [] }],
      },
    };
    TestBed.configureTestingModule({
      providers: [
        DesktopCatalogue,
        { provide: CatalogueChannel, useValue: { load: async () => data } },
        {
          provide: DesktopWorkspace,
          useValue: { rows: async () => [], favourites: () => [] },
        },
      ],
    });
    const service = TestBed.inject(DesktopCatalogue);
    const search = (q: string) =>
      firstValueFrom(service.listItems({ q, manufacturerGroup: 'saratov-lineage' }));
    for (const q of ['A1', 'А-01', 'а 1', 'A—1']) {
      expect((await search(q)).items.map((i) => i.id)).toEqual(['one']);
    }
    expect((await search('А15')).total).toBe(2);
    expect((await search('T1')).items[0].id).toBe('tractor');
    expect((await search('P-1')).items[0].id).toBe('trailer');
    expect((await search('Taxi')).items[0].matched_executions).toEqual([
      { id: 'taxi', name: 'Такси' },
    ]);
    expect((await search('А1')).items[0].matched_executions).toBeUndefined();
  });

  it('filters marques across aliases, series, decorations and unbranded rows before pagination', async () => {
    const make = (name: string, aliases: string[] = []) => ({
      id: name,
      name,
      aliases,
      manufacturer: { name: 'Factory' },
      catalogue_section: { key: 'saratov-lineage' },
    });
    const data = {
      items: [
        make('ЛуАЗ-969', ['LuAZ']),
        make('КуАЗ-985'),
        make('УАЗ-469'),
        make('Фургон', ['UAZ-452']),
        { ...make('452В'), brand: { name: 'УАЗ' } },
        make('МАЗ-500'),
        make('КамАЗ-5320'),
        make('ИЖ-2125'),
        make('Рефрижератор'),
        make('ВАЗ-2101'),
        make('VAZ 2107'),
        make('ВАЗ-2108'),
        make('ВАЗ-21099'),
        make('ВАЗ-2121 Нива'),
        make('ВАЗ-21010'),
        make('Запорожец'),
      ],
      executions: { 'ЛуАЗ-969': [{ name: 'Traffic', colours: [] }] },
    };
    TestBed.configureTestingModule({
      providers: [
        DesktopCatalogue,
        { provide: CatalogueChannel, useValue: { load: async () => data } },
        {
          provide: DesktopWorkspace,
          useValue: { rows: async () => [], favourites: () => [] },
        },
      ],
    });
    const service = TestBed.inject(DesktopCatalogue);
    const search = (q: string, page = 1) =>
      firstValueFrom(service.listItems({ q, page, pageSize: 1 }));
    for (const q of ['УАЗ', 'UAZ', 'УAЗ', 'efp', 'гфя']) {
      const pages = await Promise.all([1, 2, 3].map((n) => search(q, n)));
      expect(pages.map((p) => p.total)).toEqual([3, 3, 3]);
      expect(pages.flatMap((p) => p.items.map((r) => r.id)).sort()).toEqual([
        '452В',
        'УАЗ-469',
        'Фургон',
      ]);
    }
    for (const q of ['МАЗ', 'ИЖ', 'LuAZ', 'УАЗ469']) expect((await search(q)).total).toBe(1);
    expect((await search('RAF')).total).toBe(0);
    for (const q of ['Жигули', 'zhiguli', ';buekb', ';BUEKB']) {
      expect((await search(q)).total).toBe(2);
    }
    expect((await search(';buekb 2101')).items[0].id).toBe('ВАЗ-2101');
    expect((await search('pfgjhj;tw')).items[0].id).toBe('Запорожец');
  });

  it('keeps damaged favourites isolated from the catalogue and other libraries', () => {
    TestBed.configureTestingModule({
      providers: [DesktopWorkspace, { provide: LocalCollectionService, useValue: {} }],
    });
    const workspace = TestBed.inject(DesktopWorkspace);
    const prefix = 'oma-desktop-stars.';
    const damaged = 'test-damaged';
    const clean = 'test-clean';
    try {
      localStorage.setItem(prefix + damaged, '{');
      localStorage.setItem(prefix + clean, '["a",null,"a","b",1]');
      workspace.active.set(damaged);
      expect(workspace.favourites()).toEqual([]);
      expect(localStorage.getItem(prefix + damaged)).toBe('{');
      workspace.active.set(clean);
      expect(workspace.favourites()).toEqual(['a', 'b']);
    } finally {
      localStorage.removeItem(prefix + damaged);
      localStorage.removeItem(prefix + clean);
    }
  });

  it('counts unique active positions and only offers completion for a checked series', async () => {
    const rows = [
      row(),
      row(),
      row({ catalogueItemId: 'two', holdingRole: 'duplicate' }),
      row({ catalogueItemId: 'two', lifecycleStatus: 'sold' }),
      row({
        catalogueItemId: 'three',
        characteristics: { 'oma.deletedAt': '2026-01-30' },
      }),
      row({ catalogueItemId: 'missing' }),
    ];
    TestBed.configureTestingModule({
      providers: [
        DesktopCatalogue,
        { provide: DesktopWorkspace, useValue: { rows: async () => rows } },
      ],
    });
    const service = TestBed.inject(DesktopCatalogue);
    const items = ['one', 'two', 'three'].map((id) => ({
      id,
      series: { id: 's' },
      manufacturer: { id: 'm' },
      catalogue_section: { key: 'saratov-lineage' },
    }));
    const series = [
      {
        id: 's',
        release_state: 'completed',
        catalogue_completeness: 'complete',
        expected_item_count: 3,
      },
    ];
    const data = {
      items,
      series,
      byId: new Map(items.map((item) => [item.id, item])),
      groups: [{ key: 'saratov-lineage' }],
    };
    vi.spyOn(service, 'pack').mockResolvedValue(
      data as unknown as Awaited<ReturnType<DesktopCatalogue['pack']>>,
    );
    expect(await firstValueFrom(service.collectionCounts())).toEqual({
      groups: { 'saratov-lineage': 1 },
      manufacturers: { m: 1 },
      series: { s: 1 },
    });
    expect(await firstValueFrom(service.getSeriesProgress('s'))).toMatchObject({
      owned_positions: 1,
      missing_catalogue_item_ids: ['two', 'three'],
    });
    series[0].expected_item_count = 4;
    await expect(firstValueFrom(service.getSeriesProgress('s'))).rejects.toThrow(
      'INCOMPLETE_SERIES',
    );
  });
});
