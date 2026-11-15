import { inject, Injectable } from '@angular/core';

import { DEMO_WORKSPACE } from './workspace-scope';

const PREFIX = 'oma-verstas.collection-return.v1.';
const MAX_AGE_MS = 24 * 60 * 60 * 1000;
const MAX_CONTEXTS_PER_ACCOUNT = 32;
const KEY_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;

export interface CollectionReturnContext {
  version: 1 | 2;
  userId: string;
  savedAt: number;
  collectionId: string;
  section: 'collection' | 'duplicate' | 'former' | 'archive' | 'deleted';
  view: 'table' | 'gallery';
  page: number;
  pageSize: 24;
  search: string;
  sortBy: string;
  sortDirection: 'asc' | 'desc';
  filters: Record<string, string>;
  tagIds: string[];
  scrollY: number;
  focusItemId: string;
  scope?: { mode: 'selected' | 'all'; collectionIds: string[] };
}

@Injectable({ providedIn: 'root' })
export class CollectionReturnContextService {
  private readonly prefix = inject(DEMO_WORKSPACE, { optional: true })
    ? 'oma-verstas.demo-return.v1.'
    : PREFIX;

  createKey(): string {
    return crypto.randomUUID();
  }

  validKey(value: string | null | undefined): value is string {
    return Boolean(value && KEY_PATTERN.test(value));
  }

  save(key: string, context: CollectionReturnContext): void {
    if (!this.validKey(key) || !validContext(context)) return;
    try {
      sessionStorage.setItem(`${this.prefix}${key}`, JSON.stringify(context));
      this.prune(context.userId);
    } catch {
      // Navigation remains usable when private/session storage is unavailable.
    }
  }

  read(key: string, userId: string): CollectionReturnContext | null {
    if (!this.validKey(key) || !boundedText(userId, 200)) return null;
    try {
      const raw = sessionStorage.getItem(`${this.prefix}${key}`);
      if (!raw) return null;
      const value: unknown = JSON.parse(raw);
      if (
        !validContext(value) ||
        value.userId !== userId ||
        Date.now() - value.savedAt > MAX_AGE_MS
      ) {
        sessionStorage.removeItem(`${this.prefix}${key}`);
        return null;
      }
      return value;
    } catch {
      return null;
    }
  }

  private prune(userId: string): void {
    const matches: { key: string; savedAt: number }[] = [];
    const now = Date.now();
    for (let index = 0; index < sessionStorage.length; index += 1) {
      const key = sessionStorage.key(index);
      if (!key?.startsWith(this.prefix)) continue;
      try {
        const raw = sessionStorage.getItem(key);
        const value: unknown = raw ? JSON.parse(raw) : null;
        if (!validContext(value) || now - value.savedAt > MAX_AGE_MS) {
          sessionStorage.removeItem(key);
          index -= 1;
          continue;
        }
        if (value.userId === userId) matches.push({ key, savedAt: value.savedAt });
      } catch {
        sessionStorage.removeItem(key);
        index -= 1;
      }
    }
    matches
      .sort((left, right) => right.savedAt - left.savedAt || right.key.localeCompare(left.key))
      .slice(MAX_CONTEXTS_PER_ACCOUNT)
      .forEach(({ key }) => sessionStorage.removeItem(key));
  }
}

function validContext(value: unknown): value is CollectionReturnContext {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const row = value as Partial<CollectionReturnContext>;
  const sections = ['collection', 'duplicate', 'former', 'archive', 'deleted'];
  const views = ['table', 'gallery'];
  if (
    ![1, 2].includes(row.version ?? 0) ||
    !boundedText(row.userId, 200) ||
    typeof row.savedAt !== 'number' ||
    !Number.isSafeInteger(row.savedAt) ||
    row.savedAt < 0 ||
    row.savedAt > Date.now() + 5 * 60 * 1000 ||
    !boundedText(row.collectionId, 200) ||
    !sections.includes(row.section ?? '') ||
    !views.includes(row.view ?? '') ||
    typeof row.page !== 'number' ||
    !Number.isSafeInteger(row.page) ||
    row.page < 1 ||
    row.page > 100_000 ||
    row.pageSize !== 24 ||
    !boundedText(row.search ?? '', 500) ||
    ![
      'name',
      'created_at',
      'manufacturer',
      'model_number',
      'production_date',
      'acquisition_date',
      'acquisition_price',
      'seller',
    ].includes(row.sortBy ?? '') ||
    !['asc', 'desc'].includes(row.sortDirection ?? '') ||
    typeof row.scrollY !== 'number' ||
    !Number.isFinite(row.scrollY) ||
    row.scrollY < 0 ||
    row.scrollY > 100_000_000 ||
    !boundedText(row.focusItemId ?? '', 200) ||
    !row.filters ||
    typeof row.filters !== 'object' ||
    Array.isArray(row.filters) ||
    !Array.isArray(row.tagIds) ||
    row.tagIds.length > 100 ||
    row.tagIds.some((id) => !boundedText(id, 200))
  ) {
    return false;
  }
  if (row.version === 2) {
    const scope = row.scope;
    if (
      !scope ||
      !['selected', 'all'].includes(scope.mode) ||
      !Array.isArray(scope.collectionIds) ||
      scope.collectionIds.length > 50 ||
      scope.collectionIds.some((id) => !boundedText(id, 200)) ||
      (scope.mode === 'selected' && scope.collectionIds.length === 0) ||
      (scope.mode === 'all' && scope.collectionIds.length !== 0) ||
      new Set(scope.collectionIds).size !== scope.collectionIds.length ||
      [...scope.collectionIds].sort().some((id, index) => id !== scope.collectionIds[index])
    ) {
      return false;
    }
  }
  const filters = Object.entries(row.filters);
  const filterKeys = new Set([
    'condition',
    'manufacturer',
    'brand',
    'series',
    'scale',
    'vehicleType',
    'categoryId',
    'lifecycle',
    'acquiredFrom',
    'acquiredTo',
    'producedFrom',
    'producedTo',
    'acquisitionDateState',
    'productionDateState',
    'modelNumberExact',
    'issueNumberExact',
    'seller',
    'sellerState',
    'priceMin',
    'priceMax',
    'priceCurrency',
    'priceState',
    'acquisitionState',
  ]);
  return (
    filters.length <= filterKeys.size &&
    filters.every(([key, entry]) => filterKeys.has(key) && boundedText(entry, 500))
  );
}

function boundedText(value: unknown, maximum: number): value is string {
  return (
    typeof value === 'string' &&
    value.length <= maximum &&
    ![...value].some((character) => {
      const code = character.codePointAt(0) ?? 0;
      return code <= 31 || code === 127;
    })
  );
}
