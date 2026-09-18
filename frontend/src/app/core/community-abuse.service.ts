import { HttpClient } from '@angular/common/http';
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
