import type {
  AnalyticsPeriod,
  AnalyticsRequest,
  AnalyticsResponse,
  Distribution,
  MoneyTotal,
  NamedCount,
} from '../core/analytics.service';
import type { AcquisitionRecord, HistoricalDate } from '../core/collection.service';
import type { DemoItem, DemoState } from './demo-state';

const amountScale = 10000n;

function amountUnits(amount: string): bigint {
  const parsed = /^([+-])?(?:(\d+)(?:\.(\d*))?|\.(\d+))(?:[eE]([+-]?\d{1,5}))?$/u.exec(
    amount.trim(),
  );
  if (!parsed) throw new RangeError('Invalid demo purchase amount');
  const [, sign, whole, fractional, fractionOnly, exponent] = parsed;
  const fraction = fractional ?? fractionOnly ?? '';
  const coefficient = ((whole ?? '') + fraction).replace(/^0+/u, '');
  if (!coefficient) return 0n;
  if (sign === '-') throw new RangeError('Invalid demo purchase amount');

  const shift = 4 + Number(exponent ?? '0') - fraction.length;
  if (shift >= 0) {
    if (coefficient.length + shift > 20) throw new RangeError('Invalid demo purchase amount');
    return BigInt(coefficient + '0'.repeat(shift));
  }
  const keptLength = coefficient.length + shift;
  if (keptLength < 1 || keptLength > 20 || /[1-9]/u.test(coefficient.slice(keptLength))) {
    throw new RangeError('Invalid demo purchase amount');
  }
  return BigInt(coefficient.slice(0, keptLength));
}

function amountString(units: bigint): string {
  return `${units / amountScale}.${String(units % amountScale).padStart(4, '0')}`;
}

/** Preserve the NUMERIC(20,4) precision used by the acquisition contract. */
export function demoPurchaseAmount(amount: string): string {
  return amountString(amountUnits(amount));
}

function compareText(left: string, right: string): number {
  if (left < right) return -1;
  if (left > right) return 1;
  return 0;
}

function groupCount(keys: readonly string[]): Map<string, number> {
  const result = new Map<string, number>();
  for (const key of keys) {
    result.set(key, (result.get(key) ?? 0) + 1);
  }
  return result;
}

function counts(values: readonly string[]): NamedCount[] {
  return [...groupCount(values)]
    .map(([key, count]) => ({ key, count }))
    .sort((left, right) => right.count - left.count || compareText(left.key, right.key));
}

function textValue(value: string | null): string {
  // PostgreSQL btrim strips the default ASCII space character.
  return value?.replace(/^ +| +$/gu, '') ?? '';
}

function distribution(values: readonly (string | null)[]): Distribution {
  const keys = values.map(textValue).filter((value) => value !== '');
  const top = counts(keys).slice(0, 50);
  return {
    values: top,
    unknown_count: values.length - keys.length,
    other_count: keys.length - top.reduce((sum, row) => sum + row.count, 0),
  };
}

function periodKey(date: HistoricalDate | null, period: AnalyticsPeriod): string | null {
  if (!date?.start) return null;
  if (date.precision === 'exact_day' || date.precision === 'month') {
    return date.start.slice(0, period === 'month' ? 7 : 4);
  }
  if (date.precision === 'year' && period === 'year') {
    return date.start.slice(0, 4);
  }
  return null;
}

function addMoney(totals: Map<string, bigint>, key: string, amount: bigint): void {
  totals.set(key, (totals.get(key) ?? 0n) + amount);
}

function moneyTotals(totals: Map<string, bigint>): MoneyTotal[] {
  return [...totals]
    .sort(([left], [right]) => compareText(left, right))
    .map(([currency, amount]) => ({ currency, amount: amountString(amount) }));
}

function acquisitionReport(
  acquisitions: readonly AcquisitionRecord[],
  period: AnalyticsPeriod,
): AnalyticsResponse['acquisitions'] {
  const dated: string[] = [];
  const totals = new Map<string, bigint>();
  const undatedTotals = new Map<string, bigint>();
  const totalsByPeriod = new Map<string, bigint>();
  let missingPrice = 0;

  for (const record of acquisitions) {
    const bucket = periodKey(record.date, period);
    if (bucket) dated.push(bucket);
    if (record.acquisition_type !== 'purchase') continue;
    if (record.price === null) {
      missingPrice++;
      continue;
    }
    if (record.currency === null) continue;
    const quantity = amountUnits(record.price);
    addMoney(totals, record.currency, quantity);
    if (bucket) {
      addMoney(totalsByPeriod, `${bucket}:${record.currency}`, quantity);
    } else {
      addMoney(undatedTotals, record.currency, quantity);
    }
  }
  const byPeriod = [...groupCount(dated)]
    .sort(([left], [right]) => compareText(right, left))
    .slice(0, 120)
    .reverse()
    .map(([bucket, count]) => ({ period: bucket, count }));
  const purchaseByPeriod = [...totalsByPeriod]
    .map(([key, amount]) => {
      const [bucket, currency] = key.split(':');
      return { period: bucket, currency, amount: amountString(amount) };
    })
    .sort(
      (left, right) =>
        compareText(right.period, left.period) || compareText(left.currency, right.currency),
    )
    .slice(0, 240)
    .reverse();
  return {
    recorded_count: acquisitions.length,
    by_type: counts(acquisitions.map((record) => record.acquisition_type)),
    by_period: byPeriod,
    insufficient_date_count: acquisitions.length - dated.length,
    purchase_spending: moneyTotals(totals),
    purchase_spending_by_period: purchaseByPeriod,
    undated_purchase_spending: moneyTotals(undatedTotals),
    purchases_without_recorded_price: missingPrice,
    sellers: distribution(acquisitions.map((record) => record.seller_name)),
    sources: distribution(acquisitions.map((record) => record.source)),
  };
}

function resolveScope(state: DemoState, request: AnalyticsRequest): AnalyticsResponse['scope'] {
  if (request.scope === 'all') {
    return { kind: 'all', collection_id: null, collection_name: null };
  }
  if (request.scope === 'collection') {
    const collection = state.collections.find((row) => row.id === request.collectionId);
    if (!collection) throw new RangeError('Invalid demo analytics collection');
    return { kind: 'collection', collection_id: collection.id, collection_name: collection.name };
  }
  const ids = [...new Set(request.collectionIds)].sort(compareText);
  if (!ids.length) throw new RangeError('Invalid demo analytics selection');
  const collections = ids.map((id) => {
    const collection = state.collections.find((row) => row.id === id);
    if (!collection) throw new RangeError('Invalid demo analytics selection');
    return { id: collection.id, name: collection.name };
  });
  return { kind: 'selected', collection_id: null, collection_name: null, collections };
}

function composition(state: DemoState, items: DemoItem[]): AnalyticsResponse['composition'] {
  const totals = groupCount(items.map((item) => item.collection_id));
  const collections = state.collections
    .filter((collection) => totals.has(collection.id))
    .map((collection) => ({
      key: collection.name,
      count: totals.get(collection.id) ?? 0,
      id: collection.id,
    }))
    .sort(
      (left, right) =>
        right.count - left.count ||
        compareText(left.key, right.key) ||
        compareText(left.id, right.id),
    )
    .map(({ key, count }) => ({ key, count }));
  const categories = state.collections
    .flatMap((collection) =>
      state.categories
        .filter((category) => category.collection_id === collection.id)
        .map((category) => ({
          collection_id: collection.id,
          collection_name: collection.name,
          category_id: category.id,
          category_name: category.name,
          count: items.filter(
            (item) => item.collection_id === collection.id && item.category_id === category.id,
          ).length,
        })),
    )
    .filter((row) => row.count > 0)
    .sort(
      (left, right) =>
        compareText(left.collection_name, right.collection_name) ||
        right.count - left.count ||
        compareText(left.category_name, right.category_name),
    )
    .slice(0, 200);
  return {
    manufacturers: distribution(items.map((item) => item.model_manufacturer)),
    prototype_brands: distribution(items.map((item) => item.prototype_brand)),
    series: distribution(items.map((item) => item.series)),
    scales: distribution(items.map((item) => item.scale)),
    vehicle_types: distribution(items.map((item) => item.vehicle_type)),
    conditions: distribution(items.map((item) => item.condition)),
    holding_roles: distribution(items.map((item) => item.holding_role)),
    lifecycles: distribution(items.map((item) => item.lifecycle_status)),
    collections,
    categories,
  };
}

export function resolveDemoAnalytics(
  state: DemoState,
  request: AnalyticsRequest,
): AnalyticsResponse {
  const scope = resolveScope(state, request);
  const ids =
    scope.kind === 'collection'
      ? new Set([scope.collection_id])
      : new Set(scope.collections?.map((row) => row.id));
  const inScope = (collectionId: string | null) => scope.kind === 'all' || ids.has(collectionId);
  const items = state.items.filter((item) => !item.deleted_at && inScope(item.collection_id));
  const present = items.filter((item) => item.lifecycle_status === 'owned');
  const wishes = state.wishlist.filter((wish) => inScope(wish.target_collection_id));
  const activeWishes = wishes.filter((wish) => wish.state === 'active');
  const acquisitions = items.flatMap((item) => {
    const record = state.acquisitions[item.id];
    return record ? [record] : [];
  });
  const countLifecycle = (status: DemoItem['lifecycle_status']) =>
    items.filter((item) => item.lifecycle_status === status).length;

  return {
    scope,
    filters: { period: request.period, valuation_scope: request.valuationScope },
    overview: {
      state: {
        curated: present.filter((item) => item.holding_role === 'collection').length,
        duplicates: present.filter((item) => item.holding_role === 'duplicate').length,
        sold: countLifecycle('sold'),
        exchanged: countLifecycle('exchanged'),
        gifted: countLifecycle('gifted'),
        lost: countLifecycle('lost'),
        disposed: countLifecycle('disposed'),
        archived: items.filter((item) => item.archived_at).length,
      },
      wishlist: {
        scope:
          scope.kind === 'collection'
            ? 'target_collection'
            : scope.kind === 'selected'
              ? 'target_collections'
              : 'user',
        active: activeWishes.length,
        high_priority: activeWishes.filter((wish) => wish.priority === 'high').length,
        fulfilled: wishes.filter((wish) => wish.state === 'fulfilled').length,
        dismissed: wishes.filter((wish) => wish.state === 'dismissed').length,
      },
    },
    recent_additions: [...present]
      .sort(
        (left, right) =>
          compareText(right.created_at, left.created_at) || compareText(right.id, left.id),
      )
      .slice(0, 8)
      .map((item) => ({
        id: item.id,
        collection_id: item.collection_id,
        collection_name:
          state.collections.find((collection) => collection.id === item.collection_id)?.name ?? '',
        name: item.name,
        holding_role: item.holding_role,
        created_at: item.created_at,
      })),
    missing_metadata: {
      population_count: present.length,
      missing_manufacturer: present.filter((item) => !textValue(item.model_manufacturer)).length,
      missing_scale: present.filter((item) => !textValue(item.scale)).length,
      no_acquisition: present.filter((item) => !state.acquisitions[item.id]).length,
      // Catalogue images are illustrations of the prototype. The server counts ready personal photos.
      no_usable_photo: present.filter((item) => item.personal_media_summary.ready_count === 0)
        .length,
    },
    acquisitions: acquisitionReport(acquisitions, request.period),
    composition: composition(state, items),
    // These record types have no write surface in the current demo.
    dispositions: {
      recorded_count: 0,
      by_type: [],
      by_period: [],
      insufficient_date_count: 0,
      sale_proceeds: [],
      sale_proceeds_by_period: [],
      undated_sale_proceeds: [],
      sales_without_recorded_proceeds: 0,
    },
    valuations: {
      scope: request.valuationScope,
      current: {
        totals: [],
        valued_item_count: 0,
        valued_items_by_currency: [],
        insufficient_date_current: [],
        insufficient_date_item_count: 0,
      },
      trend: [],
      trend_item_counts: [],
    },
    history: { custom_events_by_type: [] },
  };
}
