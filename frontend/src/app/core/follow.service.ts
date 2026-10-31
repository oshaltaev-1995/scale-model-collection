import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export interface FollowState {
  is_following: boolean;
  may_follow: boolean;
  reason: 'available' | 'self' | 'unavailable';
}

export interface FollowedProfileSummary {
  handle: string;
  display_name: string;
  bio: string | null;
  location: string | null;
}

export interface FollowingEntry {
  relationship_id: string;
  followed_at: string;
  available: boolean;
  profile: FollowedProfileSummary | null;
}

export interface FollowingPageResponse {
  items: FollowingEntry[];
  page: number;
  page_size: number;
  total: number;
}

export interface IncomingFollowerEntry {
  relationship_id: string;
  followed_at: string;
  available: boolean;
  profile: {
    handle: string;
    display_name: string;
    profile_path: string;
  } | null;
}

export interface IncomingFollowersPageResponse {
  items: IncomingFollowerEntry[];
  total: number;
  next_cursor: string | null;
}

@Injectable({ providedIn: 'root' })
export class FollowService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  state(handle: string): Observable<FollowState> {
    return this.http.get<FollowState>(
      `${this.apiBase}/follows/profiles/${encodeURIComponent(handle)}/state`,
    );
  }

  follow(handle: string): Observable<FollowState> {
    return this.http.post<FollowState>(
      `${this.apiBase}/follows/profiles/${encodeURIComponent(handle)}`,
      {},
    );
  }

  unfollow(handle: string): Observable<FollowState> {
    return this.http.delete<FollowState>(
      `${this.apiBase}/follows/profiles/${encodeURIComponent(handle)}`,
      { body: {} },
    );
  }

  list(page = 1, pageSize = 24): Observable<FollowingPageResponse> {
    return this.http.get<FollowingPageResponse>(`${this.apiBase}/follows`, {
      params: new HttpParams().set('page', page).set('page_size', pageSize),
    });
  }

  removeRelationship(relationshipId: string): Observable<void> {
    return this.http.delete<void>(`${this.apiBase}/follows/${encodeURIComponent(relationshipId)}`, {
      body: {},
    });
  }

  listIncoming(cursor?: string, pageSize = 24): Observable<IncomingFollowersPageResponse> {
    let params = new HttpParams().set('page_size', pageSize);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<IncomingFollowersPageResponse>(`${this.apiBase}/follows/incoming`, {
      params,
    });
  }

  removeIncomingRelationship(relationshipId: string): Observable<void> {
    return this.http.delete<void>(
      `${this.apiBase}/follows/incoming/${encodeURIComponent(relationshipId)}`,
      { body: {} },
    );
  }

  isIncomingCursorInvalid(error: unknown): boolean {
    return (
      error instanceof HttpErrorResponse && error.error?.detail?.code === 'FOLLOWERS_CURSOR_INVALID'
    );
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'FOLLOW_UNAVAILABLE';
    const messages: Record<string, string> = {
      FOLLOW_SELF_FORBIDDEN: $localize`:@@followErrorSelf:You cannot follow your own public profile.`,
      FOLLOW_TARGET_NOT_FOUND: $localize`:@@followErrorTargetUnavailable:This public profile is no longer available.`,
      FOLLOWERS_CURSOR_INVALID: $localize`:@@followersCursorInvalid:This followers page link is no longer valid. Return to the first page.`,
      AUTH_SESSION_EXPIRED: $localize`:@@followErrorSession:Sign in again to manage who you follow.`,
      FOLLOW_UNAVAILABLE: $localize`:@@followErrorUnavailable:We could not update this follow. Try again.`,
    };
    return messages[code] ?? messages['FOLLOW_UNAVAILABLE'];
  }
}
