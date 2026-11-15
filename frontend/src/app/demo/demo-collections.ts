import { HttpErrorResponse } from '@angular/common/http';
import type {
  AcquisitionInput,
  Category,
  CollectionItem,
  CollectionSummary,
  HistoricalDate,
  PackagingInput,
  PackagingRecord,
  TagResponse,
  WishlistItem,
} from '../core/collection.service';
import type { CatalogueItemReference } from '../core/catalogue.service';
import type { DemoItem, DemoState } from './demo-state';
import { demoPurchaseAmount } from './demo-analytics';
import { DEMO_AUTOLEGENDS_SERIES } from './demo-seed';

export const demoError = (status: number, detail: string) =>
  new HttpErrorResponse({ status, error: { detail } });
const notFound = () => demoError(404, 'DEMO_NOT_FOUND');
const invalid = () => demoError(422, 'DEMO_INPUT_INVALID');
const conflict = () => demoError(409, 'DEMO_STATE_CHANGED');
export const demoUnsupported = () => demoError(403, 'DEMO_OPERATION_UNAVAILABLE');
const now = () => new Date().toISOString();
const id = () => crypto.randomUUID();
export const normalized = (value: string | null | undefined) =>
  (value ?? '').normalize('NFC').trim().toLocaleLowerCase('ru');
const searchKey = (value: string | null | undefined) =>
  normalized(value)
    .replaceAll('ё', 'е')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();
export function matchesSearch(
  words: string | null,
  ...fields: (string | undefined | null)[]
): boolean {
  const tokens = searchKey(words).split(' ').filter(Boolean);
  const haystack = searchKey(fields.filter(Boolean).join(' '));
  return tokens.every((token) => haystack.includes(token));
}

export interface DemoRequest {
  method: string;
  path: string[];
  query: URLSearchParams;
  body: Record<string, unknown>;
}
function str(value: unknown, max = 100000): string | null {
  const text = typeof value === 'string' ? value.trim() : '';
  if (text.length > max) throw invalid();
  return text || null;
}
function required(value: unknown, max: number): string {
  const text = str(value, max);
  if (!text) throw invalid();
  return text;
}
function option<T extends string>(value: unknown, list: readonly T[]): T {
  if (!list.includes(value as T)) throw invalid();
  return value as T;
}
export function paginate<T>(rows: T[], query: URLSearchParams, defaultSize = 24) {
  const page = Number(query.get('page') ?? 1);
  const pageSize = Number(query.get('page_size') ?? defaultSize);
  if (
    !Number.isSafeInteger(page) ||
    page < 1 ||
    page > 10000 ||
    !Number.isSafeInteger(pageSize) ||
    pageSize < 1 ||
    pageSize > 100
  )
    throw invalid();
  return {
    items: rows.slice((page - 1) * pageSize, page * pageSize),
    total: rows.length,
    page,
    page_size: pageSize,
  };
}
function collection(state: DemoState, key: string): CollectionSummary {
  const row = state.collections.find((x) => x.id === key);
  if (!row) throw notFound();
  return row;
}
export function current(row: DemoItem): boolean {
  return !row.deleted_at && !row.archived_at && row.lifecycle_status === 'owned';
}
function counts(state: DemoState, ids: string[]) {
  const live = state.items.filter((r) => ids.includes(r.collection_id) && current(r));
  return {
    collection_count: live.filter((r) => r.holding_role === 'collection').length,
    duplicate_count: live.filter((r) => r.holding_role === 'duplicate').length,
  };
}
function projectItem(
  state: DemoState,
  catalog: CatalogueItemReference[],
  item: DemoItem,
): CollectionItem {
  const ref = catalog.find((x) => x.id === item.catalogue_item_id);
  const image = ref?.primary_image;
  return {
    ...item,
    collection_name: collection(state, item.collection_id).name,
    display_image: image
      ? { ...image, source: 'catalogue', is_primary: null, url_expires_at: null }
      : null,
    display_delivery_state: image ? 'ready' : 'none',
  };
}
const fields = [
  'vehicle_type',
  'prototype_brand',
  'prototype_model',
  'model_manufacturer',
  'model_number',
  'issue_number',
  'article_number',
  'series',
  'scale',
  'colour',
  'colour_hex',
  'description',
  'private_notes',
] as const;
const conditions = [
  'mint',
  'excellent',
  'good',
  'fair',
  'poor',
  'damaged',
  'unknown',
  'other',
] as const;
function date(value: unknown): HistoricalDate | null {
  if (value == null) return null;
  if (typeof value !== 'object') throw invalid();
  const d = value as Record<string, unknown>;
  const precision = option(d['precision'], [
    'exact_day',
    'month',
    'year',
    'range',
    'approximate',
    'unknown',
  ]);
  const start = str(d['start'], 10);
  const end = str(d['end'], 10);
  const display_text = str(d['display_text'], 160);
  if (precision === 'unknown') return { precision, start: null, end: null, display_text };
  if (!start || !/^\d{4}-\d\d-\d\d$/u.test(start) || Number.isNaN(Date.parse(start)))
    throw invalid();
  if (end && (!/^\d{4}-\d\d-\d\d$/u.test(end) || Number.isNaN(Date.parse(end)) || start > end))
    throw invalid();
  if (precision === 'range' && !end) throw invalid();
  if (precision === 'approximate' && !display_text) throw invalid();
  let normalizedStart = start,
    normalizedEnd = end;
  if (precision === 'month') {
    const [year, month] = start.split('-').map(Number);
    normalizedStart = start.slice(0, 7) + '-01';
    normalizedEnd = start.slice(0, 7) + '-' + new Date(Date.UTC(year, month, 0)).getUTCDate();
  } else if (precision === 'year') {
    normalizedStart = start.slice(0, 4) + '-01-01';
    normalizedEnd = start.slice(0, 4) + '-12-31';
  }
  return { precision, start: normalizedStart, end: normalizedEnd, display_text };
}
function money(value: unknown, currency: unknown): [string | null, string | null] {
  const amount = value == null || value === '' ? null : String(value);
  const code = str(currency, 3)?.toUpperCase() ?? null;
  if (amount === null && code === null) return [null, null];
  if (amount === null || !code || !/^[A-Z]{3}$/u.test(code)) throw invalid();
  try {
    return [demoPurchaseAmount(amount), code];
  } catch {
    throw invalid();
  }
}
export function createDemoItem(
  state: DemoState,
  catalog: CatalogueItemReference[],
  collectionId: string,
  body: Record<string, unknown>,
): DemoItem {
  if (state.items.length >= 500 || collection(state, collectionId).archived_at) throw conflict();
  const name = required(body['name'], 240);
  const link = str(body['catalogue_item_id'], 36);
  if (link && !catalog.some((x) => x.id === link)) throw notFound();
  const time = now();
  const item: DemoItem = {
    id: id(),
    collection_id: collectionId,
    catalogue_item_id: link,
    name,
    lifecycle_status: 'owned',
    holding_role: body['holding_role'] === 'duplicate' ? 'duplicate' : 'collection',
    vehicle_type: null,
    prototype_brand: null,
    prototype_model: null,
    model_manufacturer: null,
    model_number: null,
    issue_number: null,
    article_number: null,
    series: null,
    scale: null,
    colour: null,
    colour_hex: null,
    production_date: null,
    condition: null,
    category_id: null,
    description: null,
    private_notes: null,
    archived_at: null,
    deleted_at: null,
    purge_after: null,
    deletion_generation_id: null,
    created_at: time,
    updated_at: time,
    primary_media_id: null,
    primary_thumbnail_url: null,
    primary_thumbnail_expires_at: null,
    display_image: null,
    display_delivery_state: 'none',
    personal_media_state: 'none',
    personal_media_summary: { ready_count: 0, processing_count: 0, failed_count: 0 },
  };
  state.items.push(item);
  return item;
}
function updated(item: DemoItem) {
  const time = Date.now(),
    previous = Date.parse(item.updated_at);
  item.updated_at = new Date(Math.max(time, previous + 1)).toISOString();
}
function writeAcquisition(state: DemoState, item: DemoItem, v: Record<string, unknown>) {
  const [price, currency] = money(v['price'], v['currency']);
  const row: AcquisitionInput = {
    acquisition_type: option(v['acquisition_type'], [
      'purchase',
      'gift',
      'exchange',
      'inheritance',
      'other',
    ]),
    date: date(v['date']),
    price,
    currency,
    seller_name: str(v['seller_name'], 200),
    source: str(v['source'], 300),
    notes: str(v['notes'], 50000),
  };
  return (state.acquisitions[item.id] = {
    ...row,
    id: state.acquisitions[item.id]?.id ?? id(),
    collection_item_id: item.id,
  });
}
function packagingFields(v: Record<string, unknown>): PackagingInput {
  const [acquisition_price, currency] = money(v['acquisition_price'], v['currency']);
  return {
    presence: option(v['presence'], ['present', 'none', 'unknown']),
    kind: option(v['kind'], ['original', 'replacement', 'unknown']),
    condition: option(v['condition'], ['normal', 'damaged', 'unknown']),
    description: str(v['description'], 50000),
    acquired_date: date(v['acquired_date']),
    seller_name: str(v['seller_name'], 200),
    source: str(v['source'], 300),
    acquisition_price,
    currency,
    notes: str(v['notes'], 50000),
  };
}
function changePackaging(
  state: DemoState,
  item: DemoItem,
  v: Record<string, unknown>,
  method: string,
  key?: string,
  action?: string,
) {
  const events = state.packaging[item.id] ?? (state.packaging[item.id] = []);
  const event = events.find((row) => row.id === key);
  const time = now();
  let selected: PackagingRecord;
  if (method === 'POST' && !key) {
    selected = {
      ...packagingFields(v),
      id: id(),
      collection_item_id: item.id,
      voided_at: null,
      void_reason: null,
      created_at: time,
      updated_at: time,
      is_current: true,
    };
    events.unshift(selected);
  } else if (method === 'PATCH' && !event?.voided_at && event && !action) {
    Object.assign(event, packagingFields(v), { updated_at: time });
    selected = event;
  } else if (method === 'POST' && action === 'void' && event && !event.voided_at) {
    event.void_reason = required(v['reason'], 300);
    event.voided_at = time;
    event.updated_at = time;
    selected = event;
  } else throw notFound();
  const first = events.find((r) => !r.voided_at);
  for (const row of events) row.is_current = first?.id === row.id;
  return selected;
}
function applyItem(
  state: DemoState,
  catalog: CatalogueItemReference[],
  { method, path, body }: DemoRequest,
) {
  const item = state.items.find((row) => row.id === path[1]);
  if (!item) throw notFound();
  const sub = path[2];
  if (method === 'GET') {
    if (path.length === 2) return projectItem(state, catalog, item);
    if (sub === 'acquisition') return state.acquisitions[item.id] ?? null;
    if (sub === 'packaging' && path.length <= 4)
      return path[3] === 'current'
        ? (state.packaging[item.id]?.find((x) => x.is_current) ?? null)
        : (state.packaging[item.id] ?? []);
    if (sub === 'tags')
      return state.tags
        .filter((tag) => state.itemTags[item.id]?.includes(tag.id))
        .map(({ id, name }) => ({ id, name }));
    if (sub === 'catalogue-suggestions')
      return { state: item.catalogue_item_id ? 'linked' : 'unlinked', suggestions: [] };
    if (
      path.length === 3 &&
      [
        'media',
        'characteristics',
        'dispositions',
        'valuations',
        'custom-events',
        'timeline',
      ].includes(sub)
    )
      return [];
    throw demoUnsupported();
  }
  if (sub === 'restore' && method === 'POST') {
    if (
      !item.deleted_at ||
      body['confirmed'] !== true ||
      item.deletion_generation_id !== body['deletion_generation_id'] ||
      item.deleted_at !== body['expected_deleted_at'] ||
      collection(state, item.collection_id).archived_at
    )
      throw conflict();
    item.deleted_at = null;
    item.purge_after = null;
    item.deletion_generation_id = null;
    delete item.deleted_purpose;
    updated(item);
    return projectItem(state, catalog, item);
  }
  if (item.deleted_at || collection(state, item.collection_id).archived_at) throw conflict();
  if (path.length === 2 && method === 'PATCH') {
    if ('name' in body) item.name = required(body['name'], 240);
    for (const field of fields) if (field in body) item[field] = str(body[field]);
    if ('production_date' in body) item.production_date = date(body['production_date']);
    if ('condition' in body)
      item.condition = body['condition'] == null ? null : option(body['condition'], conditions);
    if ('category_id' in body) {
      const category = str(body['category_id'], 36);
      if (
        category &&
        category !== item.category_id &&
        !state.categories.some(
          (x) => x.id === category && x.collection_id === item.collection_id && x.is_active,
        )
      )
        throw invalid();
      item.category_id = category;
    }
  } else if (sub === 'catalogue-link' && method === 'PUT' && path.length === 3) {
    const link = str(body['catalogue_item_id'], 36);
    if (link && !catalog.some((x) => x.id === link)) throw notFound();
    item.catalogue_item_id = link;
  } else if (sub === 'holding-role' && method === 'POST' && path.length === 3) {
    item.holding_role = option(body['holding_role'], ['collection', 'duplicate']);
  } else if (sub === 'soft-delete' && method === 'POST' && path.length === 3) {
    if (
      !current(item) ||
      body['confirmed'] !== true ||
      body['purpose'] !== 'mistaken_entry' ||
      body['expected_previous_deletion_generation_id'] !== item.deletion_generation_id ||
      body['expected_item_updated_at'] !== item.updated_at
    )
      throw conflict();
    item.deleted_at = now();
    item.deleted_purpose = 'mistaken_entry';
    item.purge_after = new Date(Date.now() + 30 * 86400_000).toISOString();
    item.deletion_generation_id = required(body['deletion_generation_id'], 36);
  } else if (sub === 'acquisition' && method === 'PUT' && path.length === 3) {
    return writeAcquisition(state, item, body);
  } else if (sub === 'packaging' && path.length >= 3 && path.length <= 5) {
    return changePackaging(state, item, body, method, path[3], path[4]);
  } else if (sub === 'tags' && method === 'PUT' && path.length === 3) {
    const tags = body['tag_ids'];
    if (!Array.isArray(tags) || tags.some((v) => !state.tags.some((tag) => tag.id === v)))
      throw invalid();
    state.itemTags[item.id] = [...new Set(tags)];
    return state.tags.filter((tag) => tags.includes(tag.id)).map(({ id, name }) => ({ id, name }));
  } else throw demoUnsupported();
  updated(item);
  return projectItem(state, catalog, item);
}

function dateMatch(
  d: HistoricalDate | null | undefined,
  from: string | null,
  to: string | null,
  kind: string | null,
) {
  const known = !!(d?.start && d.precision !== 'unknown');
  return (
    (!from || (known && (d!.end ?? d!.start!) >= from)) &&
    (!to || (known && d!.start! <= to)) &&
    (!kind || (kind === 'known' ? known : kind === 'unknown' ? d?.precision === 'unknown' : !d))
  );
}
function list(
  state: DemoState,
  catalog: CatalogueItemReference[],
  query: URLSearchParams,
  keys: string[],
) {
  const units = (value: string) => {
    try {
      return BigInt(demoPurchaseAmount(value).replace('.', ''));
    } catch {
      throw invalid();
    }
  };
  const priceMin = query.has('price_min') ? units(query.get('price_min')!) : null;
  const priceMax = query.has('price_max') ? units(query.get('price_max')!) : null;
  const view = query.get('view') ?? 'current',
    role = query.get('role');
  if (
    query.has('category_id') &&
    !state.categories.some(
      (c) => keys.includes(c.collection_id) && c.id === query.get('category_id'),
    )
  )
    throw invalid();
  const rows = state.items.filter((item) => {
    if (!keys.includes(item.collection_id)) return false;
    const acq = state.acquisitions[item.id];
    const seller = normalized(acq?.seller_name);
    const present = (key: string, value: unknown) =>
      !query.has(key) || (query.get(key) === 'present' ? value != null : value == null);
    if (view === 'deleted' ? !item.deleted_at : !!item.deleted_at) return false;
    if (
      (view === 'current' && !current(item)) ||
      (view === 'archive' && !item.archived_at) ||
      (view === 'former' && (item.archived_at || item.lifecycle_status === 'owned'))
    )
      return false;
    if (
      (role && item.holding_role !== role) ||
      (query.has('lifecycle') && item.lifecycle_status !== query.get('lifecycle'))
    )
      return false;
    if (
      !matchesSearch(
        query.get('q'),
        item.name,
        item.model_manufacturer,
        item.model_number,
        item.article_number,
        item.issue_number,
        item.prototype_brand,
        item.prototype_model,
        item.series,
        item.scale,
      )
    )
      return false;
    for (const [key, value] of [
      ['manufacturer', item.model_manufacturer],
      ['brand', item.prototype_brand],
      ['series', item.series],
      ['scale', item.scale],
      ['vehicle_type', item.vehicle_type],
      ['condition', item.condition],
      ['model_number_exact', item.model_number],
      ['issue_number_exact', item.issue_number],
      ['category_id', item.category_id],
      ['seller', seller],
    ] as const)
      if (query.has(key) && normalized(value) !== normalized(query.get(key))) return false;
    if (!query.getAll('tag_ids').every((tag) => state.itemTags[item.id]?.includes(tag)))
      return false;
    if (
      !present('acquisition_state', acq) ||
      !present('seller_state', seller || null) ||
      !present('price_state', acq?.price)
    )
      return false;
    if (
      (query.has('price_currency') &&
        acq?.currency !== query.get('price_currency')?.toUpperCase()) ||
      (priceMin !== null && (acq?.price == null || units(acq.price) < priceMin)) ||
      (priceMax !== null && (acq?.price == null || units(acq.price) > priceMax))
    )
      return false;
    if (query.has('disposition_type') || query.get('has_valuation') === 'true') return false;
    return (
      dateMatch(
        acq?.date,
        query.get('acquired_from'),
        query.get('acquired_to'),
        query.get('acquisition_date_state'),
      ) &&
      dateMatch(
        item.production_date,
        query.get('produced_from'),
        query.get('produced_to'),
        query.get('production_date_state'),
      )
    );
  });
  const sort = query.get('sort_by') ?? 'name';
  function field(r: DemoItem): string | bigint | null {
    const acq = state.acquisitions[r.id];
    if (sort === 'updated_at') return r.updated_at;
    if (sort === 'created_at') return r.created_at;
    if (sort === 'manufacturer') return r.model_manufacturer;
    if (sort === 'model_number') return r.model_number;
    if (sort === 'production_date') return r.production_date?.start ?? null;
    if (sort === 'acquisition_date') return acq?.date?.start ?? null;
    if (sort === 'acquisition_price') return acq?.price == null ? null : units(acq.price);
    if (sort === 'seller') return acq?.seller_name ?? null;
    return r.name;
  }
  const collator = new Intl.Collator(undefined, {
    numeric: sort === 'model_number',
    sensitivity: 'base',
  });
  rows.sort((a, b) => {
    const x = field(a),
      y = field(b);
    if (x == null || y == null) return +(x == null) - +(y == null) || a.id.localeCompare(b.id);
    const cmp =
      typeof x === 'bigint' && typeof y === 'bigint'
        ? x < y
          ? -1
          : x > y
            ? 1
            : 0
        : collator.compare(String(x), String(y));
    return cmp * (query.get('sort_direction') === 'desc' ? -1 : 1) || a.id.localeCompare(b.id);
  });
  const page = paginate(rows, query);
  return {
    ...page,
    ...counts(state, keys),
    items: page.items.map((r) => projectItem(state, catalog, r)),
  };
}
function tagSummary(state: DemoState, t: TagResponse) {
  return {
    ...t,
    usage_count: state.items.filter((i) => !i.deleted_at && state.itemTags[i.id]?.includes(t.id))
      .length,
  };
}
function tags(state: DemoState, { method, path, body }: DemoRequest) {
  if (method === 'GET' && path.length === 1)
    return state.tags.map((t) => tagSummary(state, t)).sort((a, b) => a.name.localeCompare(b.name));
  if ((method === 'POST' && path.length === 1) || (method === 'PATCH' && path.length === 2)) {
    const name = required(body['name'], 100);
    if (state.tags.some((t) => t.id !== path[1] && normalized(t.name) === normalized(name)))
      throw demoError(409, 'TAG_NAME_EXISTS');
    let tag = state.tags.find((t) => t.id === path[1]);
    const time = now();
    if (method === 'POST') {
      tag = { id: id(), name, created_at: time, updated_at: time, usage_count: 0 };
      state.tags.push(tag);
    } else if (!tag) throw notFound();
    else Object.assign(tag, { name, updated_at: time });
    return tagSummary(state, tag!);
  }
  if (method === 'DELETE' && path.length === 2) {
    state.tags = state.tags.filter((t) => t.id !== path[1]);
    for (const item of Object.keys(state.itemTags))
      state.itemTags[item] = state.itemTags[item].filter((t) => t !== path[1]);
    return null;
  }
  throw demoUnsupported();
}
function wishlistCatalogueSeries(
  wish: WishlistItem,
  ref: CatalogueItemReference | undefined,
): string | null {
  const series = ref?.series;
  if (series?.id !== DEMO_AUTOLEGENDS_SERIES.id) return null;
  // The card can localize a known Catalogue label while the editor keeps the saved value.
  return wish.series === DEMO_AUTOLEGENDS_SERIES.en || wish.series === DEMO_AUTOLEGENDS_SERIES.ru
    ? series.name
    : null;
}
function wishlist(
  state: DemoState,
  catalog: CatalogueItemReference[],
  { method, path, body, query }: DemoRequest,
) {
  if (method === 'GET' && path.length === 1) {
    const catalogueById = new Map(catalog.map((item) => [item.id, item]));
    const reference = (wish: WishlistItem) =>
      wish.catalogue_item_id ? catalogueById.get(wish.catalogue_item_id) : undefined;
    const page = paginate(
      state.wishlist
        .filter(
          (w) =>
            w.state === (query.get('state') ?? 'active') &&
            ['priority', 'target_collection_id', 'scale'].every(
              (k) => !query.has(k) || String(w[k as keyof WishlistItem]) === query.get(k),
            ) &&
            matchesSearch(
              query.get('q'),
              w.name,
              w.manufacturer,
              w.model_number,
              w.series,
              wishlistCatalogueSeries(w, reference(w)),
              w.article_number,
            ),
        )
        .sort((a, b) => b.created_at.localeCompare(a.created_at) || a.id.localeCompare(b.id)),
      query,
    );
    return {
      ...page,
      items: page.items.map((wish) => {
        const ref = reference(wish);
        return {
          ...wish,
          catalogue_preview: ref
            ? {
                issue_number: ref.issue_number,
                image: ref.primary_image ?? null,
                series_name: wishlistCatalogueSeries(wish, ref),
              }
            : null,
        };
      }),
    };
  }
  const time = now();
  const isCatalogue = method === 'PUT' && path[1] === 'catalogue' && path.length === 3;
  const ref = isCatalogue ? catalog.find((x) => x.id === path[2]) : undefined;
  if (isCatalogue && !ref) throw notFound();
  let existing = state.wishlist.find((x) =>
    isCatalogue ? x.catalogue_item_id === ref?.id && x.state === 'active' : x.id === path[1],
  );
  if (
    (method === 'POST' && path.length === 1) ||
    isCatalogue ||
    (method === 'PATCH' && path.length === 2)
  ) {
    if (existing?.state === 'fulfilled' && !isCatalogue) throw conflict();
    if (existing?.state === 'active' && isCatalogue) return existing;
    if (!existing && method === 'PATCH') throw notFound();
    if (!existing) {
      const [maximum_price, currency] = money(body['maximum_price'], body['currency']);
      existing = {
        id: id(),
        name: ref?.name ?? required(body['name'], 240),
        manufacturer: ref?.manufacturer.display_name ?? ref?.manufacturer.name ?? null,
        model_number: null,
        article_number: ref?.article_number ?? null,
        series: ref?.series?.display_name ?? ref?.series?.name ?? null,
        scale: ref?.scale?.display_name ?? null,
        desired_variant: null,
        desired_condition: null,
        maximum_price,
        currency,
        priority: 'normal',
        notes: null,
        target_collection_id: null,
        catalogue_item_id: ref?.id ?? null,
        state: 'active',
        fulfilled_at: null,
        fulfilled_collection_item_id: null,
        dismissed_at: null,
        created_at: time,
        updated_at: time,
      };
      state.wishlist.push(existing);
    }
    if (!isCatalogue) existing.name = required(body['name'] ?? existing.name, 240);
    for (const field of [
      'manufacturer',
      'model_number',
      'article_number',
      'series',
      'scale',
      'desired_variant',
      'desired_condition',
      'notes',
    ] as const) {
      if (field in body) existing[field] = str(body[field]);
    }
    if ('maximum_price' in body || 'currency' in body)
      [existing.maximum_price, existing.currency] = money(body['maximum_price'], body['currency']);
    if ('target_collection_id' in body) {
      const target = str(body['target_collection_id'], 36);
      if (target && collection(state, target).archived_at) throw invalid();
      existing.target_collection_id = target;
    }
    if ('priority' in body) existing.priority = option(body['priority'], ['low', 'normal', 'high']);
    existing.updated_at = time;
    return existing;
  }
  if (!existing) throw notFound();
  if (method === 'DELETE' && path.length === 2) {
    state.wishlist = state.wishlist.filter((w) => w.id !== existing?.id);
    return null;
  }
  if (method !== 'POST' || path.length !== 3) throw demoUnsupported();
  if (path[2] === 'dismiss' || path[2] === 'reactivate') {
    if (existing.state === 'fulfilled') throw conflict();
    existing.state = path[2] === 'dismiss' ? 'dismissed' : 'active';
    existing.dismissed_at = path[2] === 'dismiss' ? time : null;
    existing.updated_at = time;
    return existing;
  }
  if (path[2] !== 'convert') throw demoUnsupported();
  const prior = state.items.find((i) => i.id === existing?.fulfilled_collection_item_id);
  if (existing.state === 'fulfilled' && prior)
    return {
      wishlist: existing,
      collection_item: projectItem(state, catalog, prior),
      already_fulfilled: true,
    };
  if (existing.state !== 'active') throw conflict();
  let copy: DemoItem;
  if (body['existing_collection_item_id']) {
    const candidate = state.items.find(
      (r) => r.id === body['existing_collection_item_id'] && current(r),
    );
    if (
      !candidate ||
      (existing.catalogue_item_id &&
        candidate.catalogue_item_id &&
        existing.catalogue_item_id !== candidate.catalogue_item_id)
    )
      throw conflict();
    copy = candidate;
    if (existing.catalogue_item_id && !copy.catalogue_item_id) {
      copy.catalogue_item_id = existing.catalogue_item_id;
      copy.updated_at = time;
    }
  } else {
    const target = required(body['target_collection_id'], 36);
    copy = createDemoItem(state, catalog, target, {
      name: existing.name,
      catalogue_item_id: existing.catalogue_item_id,
      holding_role: body['holding_role'],
    });
    copy.model_manufacturer = existing.manufacturer;
    copy.model_number = existing.model_number;
    copy.article_number = existing.article_number;
    copy.series = existing.series;
    copy.scale = existing.scale;
    if (body['condition']) copy.condition = option(body['condition'], conditions);
    const acq = body['acquisition'];
    if (typeof acq === 'object' && acq)
      writeAcquisition(state, copy, acq as Record<string, unknown>);
  }
  existing.state = 'fulfilled';
  existing.fulfilled_at = time;
  existing.updated_at = time;
  existing.fulfilled_collection_item_id = copy.id;
  return {
    wishlist: existing,
    collection_item: projectItem(state, catalog, copy),
    already_fulfilled: false,
  };
}
export function collectionRequest(
  state: DemoState,
  catalog: CatalogueItemReference[],
  req: DemoRequest,
): unknown {
  const { path, method, body, query } = req;
  if (path[0] === 'items') return applyItem(state, catalog, req);
  if (path[0] === 'tags') return tags(state, req);
  if (path[0] === 'wishlist') return wishlist(state, catalog, req);
  if (
    method === 'GET' &&
    (path.join('/') === 'search/items' || path.join('/') === 'collection-categories')
  ) {
    const scope = query.get('scope') ?? 'all';
    const requested = query.getAll('collection_id');
    const selected = [...new Set(requested)].sort();
    if (
      (scope !== 'all' && scope !== 'selected') ||
      (scope === 'all' && requested.length > 0) ||
      (scope === 'selected' &&
        (!selected.length ||
          selected.length > 50 ||
          requested.length > 100 ||
          selected.some((key) => !state.collections.some((c) => c.id === key))))
    )
      throw invalid();
    const keys = scope === 'selected' ? selected : state.collections.map((c) => c.id);
    return path[0] === 'search'
      ? list(state, catalog, query, keys)
      : state.categories.filter((c) => keys.includes(c.collection_id));
  }
  if (path[0] !== 'collections') throw demoUnsupported();
  if (path.length === 1 && method === 'GET')
    return state.collections.map((c) => {
      const t = counts(state, [c.id]);
      return { ...c, item_count: t.collection_count, duplicate_count: t.duplicate_count };
    });
  if (path.length === 1) throw demoUnsupported();
  const owner = collection(state, path[1]);
  if (path.length === 3 && path[2] === 'items' && method === 'POST')
    return projectItem(state, catalog, createDemoItem(state, catalog, owner.id, body));
  if (path.length === 3 && path[2] === 'items' && method === 'GET')
    return list(state, catalog, query, [owner.id]);
  if (path.length === 3 && path[2] === 'categories' && method === 'GET')
    return state.categories.filter((r) => r.collection_id === owner.id) satisfies Category[];
  if (path.length === 3 && path[2] === 'characteristics' && method === 'GET') return [];
  throw demoUnsupported();
}
