import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { describe, expect, it, vi } from 'vitest';
import type { LocalCollectionItem } from '../core/local-collection.service';
import { DesktopCatalogue, normalize, pageOf } from './catalogue';
import { localHistory } from './collection';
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
        row({ lifecycleStatus: 'sold', characteristics: { 'oma.deletedAt': '2026-01-30' } }),
      ),
    ).toBe('trash');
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
    expect(pageOf([1, 2, 3], 2, 2)).toEqual({ items: [3], page: 2, page_size: 2, total: 3 });
  });

  it('counts unique active positions and only offers completion for a checked series', async () => {
    const rows = [
      row(),
      row(),
      row({ catalogueItemId: 'two', holdingRole: 'duplicate' }),
      row({ catalogueItemId: 'two', lifecycleStatus: 'sold' }),
      row({ catalogueItemId: 'three', characteristics: { 'oma.deletedAt': '2026-01-30' } }),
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
