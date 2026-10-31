import { Injectable } from '@angular/core';

import type { CommunityFeedSource } from './community.service';

const PREFIX = 'oma-verstas.social-return.v1.';
const MAX_AGE_MS = 24 * 60 * 60 * 1000;
const MAX_CONTEXTS_PER_ACCOUNT = 24;
const MAX_PAGE_CURSORS = 5;
const KEY_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;
const CURSOR_PATTERN = /^[A-Za-z0-9_-]+$/u;
const HANDLE_PATTERN = /^[a-z0-9](?:[a-z0-9_-]{0,38}[a-z0-9])?$/iu;

interface SocialReturnBase {
  version: 1;
  userId: string;
  savedAt: number;
  scrollY: number;
  focusId: string;
}

export interface CommunityReturnContext extends SocialReturnBase {
  source: 'community';
  feed: CommunityFeedSource;
  pageCursors: string[];
}

export interface ProfileReturnContext extends SocialReturnBase {
  source: 'profile';
  handle: string;
  collectionsPage: number;
  itemsPage: number;
  pageCursors: string[];
}

export interface NotificationsReturnContext extends SocialReturnBase {
  source: 'notifications';
  pagesLoaded: number;
}

export type SocialReturnContext =
  CommunityReturnContext | ProfileReturnContext | NotificationsReturnContext;

@Injectable({ providedIn: 'root' })
export class SocialJourneyContextService {
  createKey(): string {
    return crypto.randomUUID();
  }

  validKey(value: string | null | undefined): value is string {
    return Boolean(value && KEY_PATTERN.test(value));
  }

  save(key: string, context: SocialReturnContext): void {
    if (!this.validKey(key) || !validContext(context)) return;
    try {
      sessionStorage.setItem(`${PREFIX}${key}`, JSON.stringify(context));
      this.prune(context.userId);
    } catch {
      // The canonical destination remains usable without return restoration.
    }
  }

  read(key: string, userId: string): SocialReturnContext | null {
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
    const matches: { key: string; savedAt: number }[] = [];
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
          matches.push({ key, savedAt: value.savedAt });
        }
      }
      matches
        .sort((left, right) => right.savedAt - left.savedAt || right.key.localeCompare(left.key))
        .slice(MAX_CONTEXTS_PER_ACCOUNT)
        .forEach(({ key }) => sessionStorage.removeItem(key));
    } catch {
      // A storage failure degrades only return restoration.
    }
  }
}

function validContext(value: unknown): value is SocialReturnContext {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const row = value as Partial<SocialReturnContext>;
  if (
    row.version !== 1 ||
    !boundedText(row.userId, 200) ||
    !row.userId ||
    typeof row.savedAt !== 'number' ||
    !Number.isSafeInteger(row.savedAt) ||
    row.savedAt < 0 ||
    row.savedAt > Date.now() + 5 * 60 * 1000 ||
    typeof row.scrollY !== 'number' ||
    !Number.isFinite(row.scrollY) ||
    row.scrollY < 0 ||
    row.scrollY > 100_000_000 ||
    !boundedText(row.focusId, 200) ||
    !row.focusId
  ) {
    return false;
  }
  if (row.source === 'community') {
    return validFeed(row.feed) && validCursors(row.pageCursors);
  }
  if (row.source === 'profile') {
    return (
      boundedText(row.handle, 40) &&
      HANDLE_PATTERN.test(row.handle) &&
      validPage(row.collectionsPage) &&
      validPage(row.itemsPage) &&
      validCursors(row.pageCursors)
    );
  }
  return row.source === 'notifications' && validPage(row.pagesLoaded) && row.pagesLoaded <= 5;
}

function validFeed(value: unknown): value is CommunityFeedSource {
  return value === 'for_you' || value === 'latest' || value === 'following';
}

function validCursors(value: unknown): value is string[] {
  return (
    Array.isArray(value) &&
    value.length <= MAX_PAGE_CURSORS &&
    value.every(
      (cursor) => boundedText(cursor, 768) && cursor.length > 0 && CURSOR_PATTERN.test(cursor),
    )
  );
}

function validPage(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 1 && value <= 100_000;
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
