import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { EMPTY_JSON_REQUEST_OPTIONS } from './json-request-options';
import type { PublicCatalogueIdentity } from './public-collection.service';

export type FeedActivityType =
  'collection_published' | 'item_published' | 'catalogue_contribution_published';

export interface FeedItem {
  activity_id: string;
  activity_type: FeedActivityType;
  created_at: string;
  like_count: number;
  viewer_liked: boolean;
  save_target: {
    kind: 'collection' | 'item';
    collection_slug: string | null;
    public_item_id: string | null;
    viewer_saved: boolean;
    saved_id: string | null;
  } | null;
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

export interface ActivityLikeResponse {
  activity_id: string;
  like_count: number;
  viewer_liked: boolean;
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

  like(activityId: string): Observable<ActivityLikeResponse> {
    return this.http.put<ActivityLikeResponse>(
      `${this.apiBase}/social/activities/${activityId}/like`,
      {},
    );
  }

  unlike(activityId: string): Observable<ActivityLikeResponse> {
    return this.http.delete<ActivityLikeResponse>(
      `${this.apiBase}/social/activities/${activityId}/like`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  reactionUnavailable(error: unknown): boolean {
    return (
      error instanceof HttpErrorResponse &&
      error.error?.detail?.code === 'SOCIAL_ACTIVITY_UNAVAILABLE'
    );
  }

  reactionErrorMessage(error: unknown): string {
    if (this.reactionUnavailable(error)) {
      return $localize`:@@feedReactionUnavailable:This activity is no longer available. Your feed has been refreshed.`;
    }
    if (
      error instanceof HttpErrorResponse &&
      error.error?.detail?.code === 'AUTH_SESSION_EXPIRED'
    ) {
      return $localize`:@@feedReactionSessionExpired:Sign in again to update your Like.`;
    }
    return $localize`:@@feedReactionError:Your Like could not be updated. Try again.`;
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
