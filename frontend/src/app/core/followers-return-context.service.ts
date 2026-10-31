import { Injectable } from '@angular/core';

const PREFIX = 'oma-verstas.followers-return.v1.';
const MAX_AGE_MS = 24 * 60 * 60 * 1000;
const MAX_CONTEXTS = 24;
const KEY_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;
const CURSOR_PATTERN = /^[A-Za-z0-9_-]+$/u;

export interface FollowersReturnContext {
  version: 1;
  userId: string;
  savedAt: number;
  cursor: string | null;
  scrollY: number;
  focusRelationshipId: string;
}

@Injectable({ providedIn: 'root' })
export class FollowersReturnContextService {
  createKey(): string {
    return crypto.randomUUID();
  }

  validKey(value: string | null | undefined): value is string {
    return Boolean(value && KEY_PATTERN.test(value));
  }

  save(key: string, context: FollowersReturnContext): void {
    if (!this.validKey(key) || !validContext(context)) return;
    try {
      sessionStorage.setItem(`${PREFIX}${key}`, JSON.stringify(context));
      this.prune(context.userId);
    } catch {
      // The profile link remains useful when session storage is unavailable.
    }
  }

  read(key: string, userId: string): FollowersReturnContext | null {
    if (!this.validKey(key) || !boundedText(userId, 200) || !userId) return null;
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
    const contexts: { key: string; savedAt: number }[] = [];
    const now = Date.now();
    try {
      for (let index = 0; index < sessionStorage.length; index += 1) {
        const key = sessionStorage.key(index);
        if (!key?.startsWith(PREFIX)) continue;
        const raw = sessionStorage.getItem(key);
        const value: unknown = raw ? JSON.parse(raw) : null;
        if (!validContext(value) || now - value.savedAt > MAX_AGE_MS) {
          sessionStorage.removeItem(key);
          index -= 1;
        } else if (value.userId === userId) {
          contexts.push({ key, savedAt: value.savedAt });
        }
      }
      contexts
        .sort((left, right) => right.savedAt - left.savedAt || right.key.localeCompare(left.key))
        .slice(MAX_CONTEXTS)
        .forEach(({ key }) => sessionStorage.removeItem(key));
    } catch {
      // A storage failure degrades only return-position restoration.
    }
  }
}

function validContext(value: unknown): value is FollowersReturnContext {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const row = value as Partial<FollowersReturnContext>;
  return (
    row.version === 1 &&
    boundedText(row.userId, 200) &&
    row.userId.length > 0 &&
    typeof row.savedAt === 'number' &&
    Number.isSafeInteger(row.savedAt) &&
    row.savedAt >= 0 &&
    row.savedAt <= Date.now() + 5 * 60 * 1000 &&
    (row.cursor === null || validCursor(row.cursor)) &&
    typeof row.scrollY === 'number' &&
    Number.isFinite(row.scrollY) &&
    row.scrollY >= 0 &&
    row.scrollY <= 100_000_000 &&
    boundedText(row.focusRelationshipId, 100) &&
    row.focusRelationshipId.length > 0
  );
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
