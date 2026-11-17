import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import type { SafePublicCollectionItem, PublicOwnerSummary } from './public-collection.service';

export type ShareTarget = 'collections' | 'items';

export interface ShareLinkState {
  target_type: 'collection' | 'item';
  active: boolean;
  token_hint: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface ShareLinkCreated extends ShareLinkState {
  share_path: string;
}

export type SharedItem = Omit<SafePublicCollectionItem, 'public_id'>;

export interface SharedCollection {
  name: string;
  description: string | null;
  items: SharedItem[];
  page: number;
  page_size: number;
  total: number;
}

export interface SharedStandaloneItem extends SharedItem {
  collection: { slug: string; name: string } | null;
}

export interface SharedResource {
  target_type: 'collection' | 'item';
  owner: PublicOwnerSummary | null;
  collection: SharedCollection | null;
  item: SharedStandaloneItem | null;
}

@Injectable({ providedIn: 'root' })
export class ShareLinkService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  resolve(token: string, page = 1): Observable<SharedResource> {
    return this.http.get<SharedResource>(`${this.apiBase}/shared/${encodeURIComponent(token)}`, {
      params: new HttpParams().set('page', page).set('page_size', 24),
    });
  }

  isNotFound(error: unknown): boolean {
    return error instanceof HttpErrorResponse && error.status === 404;
  }
}
