import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import type { CataloguePrimaryImage } from './catalogue.service';
import type { HistoricalDate } from './collection.service';

export interface PublicOwnerSummary {
  handle: string;
  display_name: string;
}

export interface PublicCatalogueIdentity {
  name: string;
  manufacturer: string;
  brand: string | null;
  series: string | null;
  scale: string | null;
  primary_image: CataloguePrimaryImage | null;
}

export interface SafePublicCollectionItem {
  public_id: string;
  name: string;
  description: string | null;
  vehicle_type: string | null;
  prototype_brand: string | null;
  prototype_model: string | null;
  model_manufacturer: string | null;
  model_number: string | null;
  article_number: string | null;
  series: string | null;
  scale: string | null;
  colour: string | null;
  colour_hex: string | null;
  production_date: HistoricalDate | null;
  condition: string | null;
  catalogue: PublicCatalogueIdentity | null;
}

export interface PublicSelectedPhoto {
  url: string;
  width: number;
  height: number;
}

export interface PublicCollectionItem extends SafePublicCollectionItem {
  selected_photo?: PublicSelectedPhoto | null;
}

export interface PublicCollectionPage {
  slug: string;
  name: string;
  description: string | null;
  owner: PublicOwnerSummary;
  items: PublicCollectionItem[];
  page: number;
  page_size: number;
  total: number;
}

export interface PublicItem extends PublicCollectionItem {
  can_report?: boolean;
  selected_photos?: PublicSelectedPhoto[];
  owner: PublicOwnerSummary;
  collection: { slug: string; name: string } | null;
}

@Injectable({ providedIn: 'root' })
export class PublicCollectionService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  getCollection(handle: string, slug: string, page = 1): Observable<PublicCollectionPage> {
    return this.http.get<PublicCollectionPage>(
      `${this.apiBase}/public-profiles/${encodeURIComponent(handle)}/collections/${encodeURIComponent(slug)}`,
      { params: new HttpParams().set('page', page).set('page_size', 24) },
    );
  }

  getItem(handle: string, publicId: string): Observable<PublicItem> {
    return this.http.get<PublicItem>(
      `${this.apiBase}/public-profiles/${encodeURIComponent(handle)}/items/${encodeURIComponent(publicId)}`,
    );
  }

  isNotFound(error: unknown): boolean {
    return error instanceof HttpErrorResponse && error.status === 404;
  }
}
