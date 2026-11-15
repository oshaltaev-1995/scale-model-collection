import { describe, expect, it } from 'vitest';

import type { AnalyticsRequest } from '../core/analytics.service';
import { demoPurchaseAmount, resolveDemoAnalytics } from './demo-analytics';
import { catalogueRequest } from './demo-catalogue-api';
import { createDemoSeed, demoCatalogue, newDemoItem } from './demo-seed';

const overview: AnalyticsRequest = { scope: 'all', period: 'month', valuationScope: 'curated' };

describe('demo seed and analytics', () => {
  it('keeps an exact, versioned preview library and two separate physical examples', () => {
    const en = createDemoSeed('en');
    const ru = createDemoSeed('ru');
    const catalogue = demoCatalogue('en');
    expect(en.items).toHaveLength(18);
    expect(en.collections).toHaveLength(3);
    expect(en.collections.filter((entry) => entry.is_default)).toHaveLength(1);
    expect(en.wishlist).toHaveLength(5);
    expect(en.items[1].id).not.toBe(en.items[5].id);
    expect(en.items[1].catalogue_item_id).toBe(en.items[5].catalogue_item_id);
    expect(ru.collections[0].id).toBe(en.collections[0].id);
    expect(ru.collections[0].name).not.toBe(en.collections[0].name);
    expect(new Set(catalogue.flatMap((row) => (row.series ? [row.series.id] : []))).size).toBe(3);
    const illustrated = catalogue.filter((row) => row.primary_image);
    expect(illustrated).toHaveLength(17);
    expect(catalogue).toHaveLength(18);
    for (const row of illustrated) {
      expect(row.primary_image?.url).toMatch(/^\/en\/demo-assets\/v1\/images\/[a-z0-9-]+\.webp$/u);
      expect(row.primary_image?.content_kind).toBe('prototype_illustration');
    }
  });

  it('retains exact numeric precision including zero and separates currencies and missing prices', () => {
    expect(demoPurchaseAmount('001.10000')).toBe('1.1000');
    expect(demoPurchaseAmount('.0075')).toBe('0.0075');
    expect(demoPurchaseAmount('12.5e-2')).toBe('0.1250');
    expect(demoPurchaseAmount('9999999999999999.9999')).toBe('9999999999999999.9999');
    expect(demoPurchaseAmount('0')).toBe('0.0000');
    for (const invalid of ['-2.75', '1.00001', 'NaN', '2e16', '99999999999999999.1']) {
      expect(() => demoPurchaseAmount(invalid)).toThrow(RangeError);
    }
    const result = resolveDemoAnalytics(createDemoSeed('en'), overview);
    expect(result.acquisitions.purchase_spending).toEqual([
      { currency: 'EUR', amount: '60.7500' },
      { currency: 'RUB', amount: '1500.0000' },
      { currency: 'USD', amount: '42.0000' },
    ]);
    expect(result.acquisitions.purchase_spending_by_period).toContainEqual({
      period: '2024-11',
      currency: 'EUR',
      amount: '0.0000',
    });
    expect(result.acquisitions.purchases_without_recorded_price).toBe(1);
    expect(result.acquisitions.undated_purchase_spending).toEqual([
      { currency: 'RUB', amount: '1500.0000' },
      { currency: 'USD', amount: '42.0000' },
    ]);
    expect(result.missing_metadata.no_usable_photo).toBe(18);
  });

  it('recalculates a changed price, physical copies, removal, restoration and empty state', () => {
    const state = createDemoSeed('en');
    const catalogue = demoCatalogue('en');
    const existing = state.items[0];
    const series = catalogue.find((row) => row.id === existing.catalogue_item_id)?.series;
    if (!series) throw new Error('Missing seeded catalogue series');
    const progress = () =>
      catalogueRequest(state, catalogue, {
        method: 'GET',
        path: ['catalogue', 'series', series.id, 'progress'],
        query: new URLSearchParams(),
        body: {},
      });
    const baseline = progress();
    const duplicate = newDemoItem(
      'copy',
      existing.collection_id,
      existing.name,
      existing.created_at,
    );
    duplicate.catalogue_item_id = existing.catalogue_item_id;
    duplicate.holding_role = 'duplicate';
    state.items.push(duplicate);
    state.acquisitions[existing.id].price = '40.3750';
    const changed = resolveDemoAnalytics(state, overview);
    expect(changed.missing_metadata.population_count).toBe(19);
    expect(changed.acquisitions.purchase_spending[0].amount).toBe('62.8750');
    expect(progress()).toEqual(baseline);

    existing.deleted_at = existing.created_at;
    expect(resolveDemoAnalytics(state, overview).missing_metadata.population_count).toBe(18);
    expect(resolveDemoAnalytics(state, overview).acquisitions.purchase_spending[0].amount).toBe(
      '22.5000',
    );
    expect(progress()).toEqual(baseline);

    existing.deleted_at = null;
    expect(resolveDemoAnalytics(state, overview)).toEqual(changed);
    state.items = [];
    const empty = resolveDemoAnalytics(state, overview);
    expect(empty.recent_additions).toEqual([]);
    expect(empty.acquisitions.purchase_spending).toEqual([]);
    expect(empty.missing_metadata.population_count).toBe(0);
    expect(progress()).toMatchObject({ owned_positions: 0, total_positions: 8 });
  });

  it('follows exact date and target wishlist scope rules', () => {
    const state = createDemoSeed('en');
    const basis = resolveDemoAnalytics(state, overview);
    expect(basis.overview.wishlist.active).toBe(5);
    const selected = resolveDemoAnalytics(state, {
      ...overview,
      scope: 'selected',
      collectionIds: [state.collections[2].id, state.collections[1].id],
      period: 'year',
    });
    expect(selected.missing_metadata.population_count).toBe(12);
    expect(selected.overview.wishlist.active).toBe(2);
    expect(selected.acquisitions.purchase_spending_by_period).toContainEqual({
      period: '2024',
      currency: 'USD',
      amount: '42.0000',
    });
    expect(selected.acquisitions.insufficient_date_count).toBe(1);
  });
});
