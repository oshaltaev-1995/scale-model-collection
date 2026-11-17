import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export interface CollectorDirectoryEntry {
  handle: string;
  display_name: string;
  profile_path: string;
}

export interface CollectorDirectoryPage {
  query: string;
  items: CollectorDirectoryEntry[];
  next_cursor: string | null;
}

@Injectable({ providedIn: 'root' })
export class CollectorDirectoryService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  search(query: string, cursor: string | null): Observable<CollectorDirectoryPage> {
    let params = new HttpParams().set('q', query).set('page_size', 12);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<CollectorDirectoryPage>(`${this.apiBase}/collectors`, { params });
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'COLLECTOR_DIRECTORY_UNAVAILABLE';
    const messages: Record<string, string> = {
      COLLECTOR_DIRECTORY_QUERY_INVALID: $localize`:@@collectorDirectoryQueryInvalid:Enter at least 2 characters and no more than 80.`,
      COLLECTOR_DIRECTORY_CURSOR_INVALID: $localize`:@@collectorDirectoryPageInvalid:This result page is no longer valid. Return to the first page.`,
      LEGAL_ACCEPTANCE_REQUIRED: $localize`:@@collectorDirectoryLegalRequired:Accept the current Terms and Privacy Notice before using collector search.`,
      RESOURCE_NOT_FOUND: $localize`:@@collectorDirectoryNotEligible:Collector search requires an active account with access to social features.`,
      COLLECTOR_DIRECTORY_UNAVAILABLE: $localize`:@@collectorDirectoryUnavailable:Collector search is temporarily unavailable. Try again.`,
    };
    return messages[code] ?? messages['COLLECTOR_DIRECTORY_UNAVAILABLE'];
  }
}
