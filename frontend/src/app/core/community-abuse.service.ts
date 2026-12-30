import { formatDate } from '@angular/common';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export interface CommunityPostingRestrictionState {
  restricted: boolean;
  expires_at: string | null;
}

@Injectable({ providedIn: 'root' })
export class CommunityAbuseService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  currentPostingRestriction(): Observable<CommunityPostingRestrictionState> {
    return this.http.get<CommunityPostingRestrictionState>(
      `${this.apiBase}/community/posting-restriction`,
    );
  }
}

export function postingRestrictionDeadline(error: unknown, locale: string): string | null {
  if (!(error instanceof HttpErrorResponse)) return null;
  const detail = error.error?.detail;
  if (detail?.code !== 'COMMUNITY_POSTING_RESTRICTED' || typeof detail.expires_at !== 'string')
    return null;
  const expiresAt = Date.parse(detail.expires_at);
  if (!Number.isFinite(expiresAt)) return null;
  const until = $localize`:@@communityRestrictionActiveUntil:Posting is restricted until`;
  return `${until} ${formatDate(expiresAt, 'medium', locale)}.`;
}
