import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import type { PublicCatalogueIdentity } from './public-collection.service';

export type FeedActivityType =
  'collection_published' | 'item_published' | 'catalogue_contribution_published';

export interface FeedItem {
  activity_id: string;
  activity_type: FeedActivityType;
  created_at: string;
  actor: {
    handle: string;
    display_name: string;
  };
  subject: {
    kind: 'collection' | 'item' | 'catalogue_contribution';
    title: string;
    route: string | null;
    context: 'missing_item' | 'correction' | null;
    catalogue: PublicCatalogueIdentity | null;
  };
}

export interface FeedResponse {
  items: FeedItem[];
  next_cursor: string | null;
}

@Injectable({ providedIn: 'root' })
export class FeedService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  list(cursor: string | null = null, limit = 20): Observable<FeedResponse> {
    let params = new HttpParams().set('limit', limit);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<FeedResponse>(`${this.apiBase}/feed`, { params });
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'FEED_UNAVAILABLE';
    if (code === 'AUTH_SESSION_EXPIRED') {
      return $localize`:@@feedSessionExpired:Sign in again to view your feed.`;
    }
    return $localize`:@@feedLoadError:Your feed could not be loaded. Try again.`;
  }
}
