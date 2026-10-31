import { Injectable } from '@angular/core';

import type { UnifiedSavedFilter } from './saved-content.service';

const PREFIX = 'oma-verstas.saved-return.v1.';
const MAX_AGE_MS = 24 * 60 * 60 * 1000;
const MAX_CONTEXTS_PER_ACCOUNT = 24;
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
