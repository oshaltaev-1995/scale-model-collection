import { Injectable } from '@angular/core';

const CONTEXT_PREFIX = 'oma-verstas.collector-directory-return.v1.';
const PAGE_PREFIX = 'oma-verstas.collector-directory-pages.v1.';
const MAX_AGE_MS = 24 * 60 * 60 * 1000;
const MAX_CONTEXTS = 24;
const MAX_PAGE_LINKS = 48;
const KEY_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;
const CURSOR_PATTERN = /^[A-Za-z0-9_-]+$/u;

export interface CollectorDirectoryReturnContext {
  version: 1;
  userId: string;
  savedAt: number;
  query: string;
  cursor: string | null;
  scrollY: number;
  focusHandle: string;
}

interface PageLink {
  version: 1;
  savedAt: number;
  query: string;
  cursor: string;
  previousCursor: string | null;
}

@Injectable({ providedIn: 'root' })
export class CollectorDirectoryContextService {
  createKey(): string {
    return crypto.randomUUID();
  }

  validKey(value: string | null | undefined): value is string {
    return Boolean(value && KEY_PATTERN.test(value));
  }

  save(key: string, context: CollectorDirectoryReturnContext): void {
    if (!this.validKey(key) || !validContext(context)) return;
    try {
      sessionStorage.setItem(`${CONTEXT_PREFIX}${key}`, JSON.stringify(context));
      this.pruneContexts(context.userId);
    } catch {
      // The profile link remains useful when session storage is unavailable.
    }
  }

  read(key: string, userId: string): CollectorDirectoryReturnContext | null {
    if (!this.validKey(key) || !boundedText(userId, 200) || !userId) return null;
    try {
      const raw = sessionStorage.getItem(`${CONTEXT_PREFIX}${key}`);
      const value: unknown = raw ? JSON.parse(raw) : null;
      if (
        !validContext(value) ||
        value.userId !== userId ||
        Date.now() - value.savedAt > MAX_AGE_MS
      ) {
        sessionStorage.removeItem(`${CONTEXT_PREFIX}${key}`);
        return null;
      }
      return value;
    } catch {
      return null;
    }
  }

  rememberPredecessor(
    userId: string,
    query: string,
    cursor: string,
    previousCursor: string | null,
  ): void {
    if (!boundedText(userId, 200) || !userId || !validQuery(query) || !validCursor(cursor)) return;
    if (previousCursor !== null && !validCursor(previousCursor)) return;
    const links = this.readPageLinks(userId).filter(
      (link) => !(link.query === query && link.cursor === cursor),
    );
    links.unshift({ version: 1, savedAt: Date.now(), query, cursor, previousCursor });
    try {
      sessionStorage.setItem(
        `${PAGE_PREFIX}${userId}`,
        JSON.stringify(links.slice(0, MAX_PAGE_LINKS)),
      );
    } catch {
      // Unknown pages fall back to the first page of the same query.
    }
  }

  predecessor(userId: string, query: string, cursor: string): string | null {
    if (!boundedText(userId, 200) || !userId || !validQuery(query) || !validCursor(cursor))
      return null;
    const link = this.readPageLinks(userId).find(
      (candidate) => candidate.query === query && candidate.cursor === cursor,
    );
    return link?.previousCursor ?? null;
  }

  private pruneContexts(userId: string): void {
    const matches: { key: string; savedAt: number }[] = [];
    const now = Date.now();
    for (let index = 0; index < sessionStorage.length; index += 1) {
      const key = sessionStorage.key(index);
      if (!key?.startsWith(CONTEXT_PREFIX)) continue;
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
      .slice(MAX_CONTEXTS)
      .forEach(({ key }) => sessionStorage.removeItem(key));
  }

  private readPageLinks(userId: string): PageLink[] {
    const storageKey = `${PAGE_PREFIX}${userId}`;
    try {
      const raw = sessionStorage.getItem(storageKey);
      const value: unknown = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(value)) return [];
      const now = Date.now();
      return value
        .filter((row): row is PageLink => validPageLink(row, now))
        .slice(0, MAX_PAGE_LINKS);
    } catch {
      return [];
    }
  }
}

function validContext(value: unknown): value is CollectorDirectoryReturnContext {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const row = value as Partial<CollectorDirectoryReturnContext>;
  return (
    row.version === 1 &&
    boundedText(row.userId, 200) &&
    row.userId.length > 0 &&
    typeof row.savedAt === 'number' &&
    Number.isSafeInteger(row.savedAt) &&
    row.savedAt >= 0 &&
    row.savedAt <= Date.now() + 5 * 60 * 1000 &&
    validQuery(row.query) &&
    (row.cursor === null || validCursor(row.cursor)) &&
    typeof row.scrollY === 'number' &&
    Number.isFinite(row.scrollY) &&
    row.scrollY >= 0 &&
    row.scrollY <= 100_000_000 &&
    boundedText(row.focusHandle, 32)
  );
}

function validPageLink(value: unknown, now: number): value is PageLink {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const row = value as Partial<PageLink>;
  return (
    row.version === 1 &&
    typeof row.savedAt === 'number' &&
    Number.isSafeInteger(row.savedAt) &&
    row.savedAt >= 0 &&
    row.savedAt <= now + 5 * 60 * 1000 &&
    now - row.savedAt <= MAX_AGE_MS &&
    validQuery(row.query) &&
    validCursor(row.cursor) &&
    (row.previousCursor === null || validCursor(row.previousCursor))
  );
}

function validQuery(value: unknown): value is string {
  return boundedText(value, 80) && value.length >= 2;
}

function validCursor(value: unknown): value is string {
  return boundedText(value, 512) && value.length > 0 && CURSOR_PATTERN.test(value);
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
