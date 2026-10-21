import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type CatalogueLogoTargetKind = 'manufacturer' | 'series' | 'manufacturer_group';
export type CatalogueLogoRightsBasis =
  | 'own_work'
  | 'generated'
  | 'licensed'
  | 'rights_holder_permission'
  | 'public_domain'
  | 'statutory_exception';

export interface CatalogueLogo {
  id: string;
  target_kind: CatalogueLogoTargetKind;
  target_key: string;
  status: string;
  original_filename: string;
  rights_basis: CatalogueLogoRightsBasis;
  source_url: string | null;
  rights_holder: string | null;
  author: string | null;
  usage_context: string;
  legal_note: string;
  public_attribution: string | null;
  content_sha256: string | null;
  width: number | null;
  height: number | null;
  url: string | null;
  url_expires_at: string | null;
  created_at: string;
}

export interface CatalogueLogoUploadIntent {
  logo: CatalogueLogo;
  upload: {
    url: string;
    fields: Record<string, string>;
    expires_at: string;
    maximum_bytes: number;
  };
}

@Injectable({ providedIn: 'root' })
export class CatalogueLogoService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  list(): Observable<CatalogueLogo[]> {
    return this.http.get<CatalogueLogo[]>(`${this.apiBase}/catalogue/logos`);
  }

  createUploadIntent(input: Record<string, unknown>): Observable<CatalogueLogoUploadIntent> {
    return this.http.post<CatalogueLogoUploadIntent>(
      `${this.apiBase}/catalogue/logos/upload-intent`,
      input,
    );
  }

  finalize(id: string): Observable<CatalogueLogo> {
    return this.http.post<CatalogueLogo>(
      `${this.apiBase}/catalogue/logos/${encodeURIComponent(id)}/finalize`,
      {},
    );
  }

  disable(id: string): Observable<CatalogueLogo> {
    return this.http.post<CatalogueLogo>(
      `${this.apiBase}/catalogue/logos/${encodeURIComponent(id)}/disable`,
      {},
    );
  }
}
