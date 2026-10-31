import { Injectable } from '@angular/core';

import type { UnifiedSavedFilter } from './saved-content.service';

const PREFIX = 'oma-verstas.saved-return.v1.';
const PAGE_PREFIX = 'oma-verstas.saved-pages.v1.';
const MAX_AGE_MS = 24 * 60 * 60 * 1000;
const MAX_CONTEXTS_PER_ACCOUNT = 24;
const MAX_PAGE_LINKS_PER_ACCOUNT = 48;
const KEY_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;

export interface SavedReturnContext {
  version: 1;
  userId: string;
  savedAt: number;
  kind: UnifiedSavedFilter;
  cursor: string | null;
  scrollY: number;
  focusEntryKey: string;
}

export interface SavedPagePredecessor {
  cursor: string | null;
}

interface SavedPageLink {
  version: 1;
  savedAt: number;
  kind: UnifiedSavedFilter;
  cursor: string;
  previousCursor: string | null;
}

@Injectable({ providedIn: 'root' })
export class SavedReturnContextService {
  createKey(): string {
    return crypto.randomUUID();
  }

  validKey(value: string | null | undefined): value is string {
    return Boolean(value && KEY_PATTERN.test(value));
  }

  save(key: string, context: SavedReturnContext): void {
    if (!this.validKey(key) || !validContext(context)) return;
    try {
      sessionStorage.setItem(`${PREFIX}${key}`, JSON.stringify(context));
      this.prune(context.userId);
    } catch {
      // Target navigation remains usable when session storage is unavailable.
    }
  }

  read(key: string, userId: string): SavedReturnContext | null {
    if (!this.validKey(key) || !boundedText(userId, 200)) return null;
    try {
      const raw = sessionStorage.getItem(`${PREFIX}${key}`);
      const value: unknown = raw ? JSON.parse(raw) : null;
      if (
        !validContext(value) ||
        value.userId !== userId ||
        Date.now() - value.savedAt > MAX_AGE_MS
      ) {
        sessionStorage.removeItem(`${PREFIX}${key}`);
        return null;
      }
      return value;
    } catch {
      return null;
    }
  }

  rememberPredecessor(
    userId: string,
    kind: UnifiedSavedFilter,
    cursor: string,
    previousCursor: string | null,
  ): void {
    if (!boundedText(userId, 200) || !validFilter(kind) || !validCursor(cursor)) return;
    if (previousCursor !== null && !validCursor(previousCursor)) return;
    const savedAt = Date.now();
    const links = this.readPageLinks(userId).filter(
      (link) => !(link.kind === kind && link.cursor === cursor),
    );
    links.unshift({ version: 1, savedAt, kind, cursor, previousCursor });
    try {
      sessionStorage.setItem(
        `${PAGE_PREFIX}${userId}`,
        JSON.stringify(links.slice(0, MAX_PAGE_LINKS_PER_ACCOUNT)),
      );
    } catch {
      // Pagination remains usable through an honest first-page fallback.
    }
  }

  predecessor(
    userId: string,
    kind: UnifiedSavedFilter,
    cursor: string,
  ): SavedPagePredecessor | null {
    if (!boundedText(userId, 200) || !validFilter(kind) || !validCursor(cursor)) return null;
    const link = this.readPageLinks(userId).find(
      (candidate) => candidate.kind === kind && candidate.cursor === cursor,
    );
    return link ? { cursor: link.previousCursor } : null;
  }

  private prune(userId: string): void {
    const matches: { key: string; savedAt: number }[] = [];
    const now = Date.now();
    for (let index = 0; index < sessionStorage.length; index += 1) {
      const key = sessionStorage.key(index);
      if (!key?.startsWith(PREFIX)) continue;
      try {
        const raw = sessionStorage.getItem(key);
        const value: unknown = raw ? JSON.parse(raw) : null;
        if (!validContext(value) || now - value.savedAt > MAX_AGE_MS) {
          sessionStorage.removeItem(key);
          index -= 1;
        } else if (value.userId === userId) {
          matches.push({ key, savedAt: value.savedAt });
        }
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

  private readPageLinks(userId: string): SavedPageLink[] {
    const storageKey = `${PAGE_PREFIX}${userId}`;
    try {
      const raw = sessionStorage.getItem(storageKey);
      const value: unknown = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(value)) {
        sessionStorage.removeItem(storageKey);
        return [];
      }
      const now = Date.now();
      const links = value
        .filter((row): row is SavedPageLink => validPageLink(row, now))
        .slice(0, MAX_PAGE_LINKS_PER_ACCOUNT);
      if (links.length !== value.length) {
        sessionStorage.setItem(storageKey, JSON.stringify(links));
      }
      return links;
    } catch {
      return [];
    }
  }
}

function validContext(value: unknown): value is SavedReturnContext {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const row = value as Partial<SavedReturnContext>;
  return (
    row.version === 1 &&
    boundedText(row.userId, 200) &&
    typeof row.savedAt === 'number' &&
    Number.isSafeInteger(row.savedAt) &&
    row.savedAt >= 0 &&
    row.savedAt <= Date.now() + 5 * 60 * 1000 &&
    ['all', 'items', 'collections', 'posts'].includes(row.kind ?? '') &&
    (row.cursor === null || boundedText(row.cursor, 768)) &&
    typeof row.scrollY === 'number' &&
    Number.isFinite(row.scrollY) &&
    row.scrollY >= 0 &&
    row.scrollY <= 100_000_000 &&
    boundedText(row.focusEntryKey, 240)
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

function validFilter(value: unknown): value is UnifiedSavedFilter {
  return ['all', 'items', 'collections', 'posts'].includes(value as string);
}

function validCursor(value: unknown): value is string {
  return boundedText(value, 768) && value.length > 0 && /^[A-Za-z0-9_-]+$/u.test(value);
}

function validPageLink(value: unknown, now: number): value is SavedPageLink {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const row = value as Partial<SavedPageLink>;
  return (
    row.version === 1 &&
    typeof row.savedAt === 'number' &&
    Number.isSafeInteger(row.savedAt) &&
    row.savedAt >= 0 &&
    row.savedAt <= now + 5 * 60 * 1000 &&
    now - row.savedAt <= MAX_AGE_MS &&
    validFilter(row.kind) &&
    validCursor(row.cursor) &&
    (row.previousCursor === null || validCursor(row.previousCursor))
  );
}
