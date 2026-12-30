import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { EMPTY_JSON_REQUEST_OPTIONS } from './json-request-options';
import type { SafePublicCollectionItem, PublicOwnerSummary } from './public-collection.service';
import type { CommunityPost } from './community.service';

export type SavedTargetKind = 'collection' | 'item';
export type SavedFilter = 'all' | SavedTargetKind;

export interface SavedState {
  can_save: boolean;
  viewer_saved: boolean;
  saved_id: string | null;
  reason: 'available' | 'self';
}

export interface SavedMutation {
  saved_id: string;
  target_kind: SavedTargetKind;
  viewer_saved: true;
}

export interface SavedCollectionSummary {
  slug: string;
  name: string;
  description: string | null;
  public_item_count: number;
}

export interface SavedItemSummary extends SafePublicCollectionItem {
  collection: { slug: string; name: string } | null;
}

export interface SavedEntry {
  saved_id: string;
  saved_at: string;
  target_kind: SavedTargetKind;
  available: boolean;
  owner: PublicOwnerSummary | null;
  collection: SavedCollectionSummary | null;
  item: SavedItemSummary | null;
}

export interface SavedPageResponse {
  items: SavedEntry[];
  page: number;
  page_size: number;
  total: number;
}

export type UnifiedSavedFilter = 'all' | 'items' | 'collections' | 'posts';
export type UnifiedSavedSource = 'public_content' | 'post';
export type UnifiedSavedTargetKind = 'collection' | 'physical_item' | 'community_post';

export interface UnifiedSavedEntry {
  source: UnifiedSavedSource;
  saved_id: string;
  saved_at: string;
  target_kind: UnifiedSavedTargetKind;
  available: boolean;
  can_remove: true;
  owner: PublicOwnerSummary | null;
  collection: SavedCollectionSummary | null;
  item: SavedItemSummary | null;
  post: CommunityPost | null;
}

export interface UnifiedSavedPageResponse {
  items: UnifiedSavedEntry[];
  next_cursor: string | null;
  total: number;
  kind: UnifiedSavedFilter;
}

@Injectable({ providedIn: 'root' })
export class SavedContentService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  collectionState(handle: string, slug: string): Observable<SavedState> {
    return this.http.get<SavedState>(
      `${this.apiBase}/saved/collections/${encodeURIComponent(handle)}/${encodeURIComponent(slug)}/state`,
    );
  }

  itemState(handle: string, itemId: string): Observable<SavedState> {
    return this.http.get<SavedState>(
      `${this.apiBase}/saved/items/${encodeURIComponent(handle)}/${encodeURIComponent(itemId)}/state`,
    );
  }

  saveCollection(handle: string, slug: string): Observable<SavedMutation> {
    return this.http.put<SavedMutation>(
      `${this.apiBase}/saved/collections/${encodeURIComponent(handle)}/${encodeURIComponent(slug)}`,
      {},
    );
  }

  saveItem(handle: string, itemId: string): Observable<SavedMutation> {
    return this.http.put<SavedMutation>(
      `${this.apiBase}/saved/items/${encodeURIComponent(handle)}/${encodeURIComponent(itemId)}`,
      {},
    );
  }

  remove(savedId: string): Observable<void> {
    return this.http.delete<void>(
      `${this.apiBase}/saved/${encodeURIComponent(savedId)}`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  list(kind: SavedFilter = 'all', page = 1): Observable<SavedPageResponse> {
    return this.http.get<SavedPageResponse>(`${this.apiBase}/saved`, {
      params: new HttpParams().set('kind', kind).set('page', page).set('page_size', 24),
    });
  }

  listUnified(
    kind: UnifiedSavedFilter = 'all',
    cursor: string | null = null,
    limit = 24,
  ): Observable<UnifiedSavedPageResponse> {
    let params = new HttpParams().set('kind', kind).set('limit', limit);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<UnifiedSavedPageResponse>(`${this.apiBase}/saved/unified`, { params });
  }

  removeUnified(source: UnifiedSavedSource, savedId: string): Observable<void> {
    return this.http.delete<void>(
      `${this.apiBase}/saved/unified/${encodeURIComponent(source)}/${encodeURIComponent(savedId)}`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  errorMessage(error: unknown): string {
    if (
      error instanceof HttpErrorResponse &&
      error.error?.detail?.code === 'SAVED_TARGET_UNAVAILABLE'
    ) {
      return $localize`:@@savedTargetUnavailable:This content is no longer available.`;
    }
    if (
      error instanceof HttpErrorResponse &&
      error.error?.detail?.code === 'AUTH_SESSION_EXPIRED'
    ) {
      return $localize`:@@savedSessionExpired:Sign in again to manage your bookmarks.`;
    }
    if (
      error instanceof HttpErrorResponse &&
      ['SAVED_CURSOR_INVALID', 'SAVED_FILTER_INVALID'].includes(error.error?.detail?.code)
    ) {
      return $localize`:@@savedStateInvalid:This bookmark page is no longer available. Return to the first page.`;
    }
    if (
      error instanceof HttpErrorResponse &&
      error.error?.detail?.code === 'SAVED_READ_UNAVAILABLE'
    ) {
      return $localize`:@@savedReadUnavailable:Bookmarks are temporarily unavailable. Try again.`;
    }
    return $localize`:@@savedActionError:Could not update your bookmarks. Try again.`;
  }

  stateInvalid(error: unknown): boolean {
    return (
      error instanceof HttpErrorResponse &&
      ['SAVED_CURSOR_INVALID', 'SAVED_FILTER_INVALID'].includes(error.error?.detail?.code)
    );
  }

  targetUnavailable(error: unknown): boolean {
    return (
      error instanceof HttpErrorResponse && error.error?.detail?.code === 'SAVED_TARGET_UNAVAILABLE'
    );
  }
}
