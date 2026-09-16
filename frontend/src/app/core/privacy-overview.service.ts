import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import type { VisibilityState } from './collection.service';

export type PrivacyReason = VisibilityState['reason'];

export interface PrivacyProfileSummary {
  exists: boolean;
  status: 'active' | 'inactive' | null;
  handle: string | null;
  display_name: string | null;
}

export interface PrivacyCollectionSummary {
  id: string;
  name: string;
  slug: string;
  visibility: 'public';
  effectively_public: boolean;
  reason: PrivacyReason;
  updated_at: string;
  archived_at: string | null;
  public_item_count: number;
  active_share_link: boolean;
}

export interface PrivacyItemSummary {
  id: string;
  name: string;
  visibility: 'public';
  effectively_public: boolean;
  reason: PrivacyReason;
  updated_at: string;
  archived_at: string | null;
  collection_id: string;
  collection_name: string;
  collection_visibility: 'private' | 'public';
  active_share_link: boolean;
}

export interface PrivacyShareLinkSummary {
  target_type: 'collection' | 'item';
  target_id: string;
  target_name: string;
  target_visibility: 'private' | 'public';
  accessible: boolean;
  access_reason: 'available' | 'account_inactive' | 'target_archived' | 'target_deleted';
  token_hint: string;
  created_at: string;
  updated_at: string;
}

export interface PrivacyOverview {
  profile: PrivacyProfileSummary;
  public_collection_count: number;
  public_item_count: number;
  active_share_link_count: number;
  wishlist: VisibilityState;
  public_collections: PrivacyCollectionSummary[];
  collections_page: number;
  collections_page_size: number;
  public_items: PrivacyItemSummary[];
  items_page: number;
  items_page_size: number;
  active_share_links: PrivacyShareLinkSummary[];
  share_links_page: number;
  share_links_page_size: number;
}

@Injectable({ providedIn: 'root' })
export class PrivacyOverviewService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  getOverview(collectionsPage = 1, itemsPage = 1, shareLinksPage = 1): Observable<PrivacyOverview> {
    const params = new HttpParams()
      .set('collections_page', collectionsPage)
      .set('collections_page_size', 8)
      .set('items_page', itemsPage)
      .set('items_page_size', 12)
      .set('share_links_page', shareLinksPage)
      .set('share_links_page_size', 12);
    return this.http.get<PrivacyOverview>(`${this.apiBase}/privacy/overview`, { params });
  }
}
