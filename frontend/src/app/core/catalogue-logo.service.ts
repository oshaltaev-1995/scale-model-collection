import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type CatalogueLogoLocaleScope = 'default' | 'ru' | 'en';
export type CatalogueLogoTargetKind = 'manufacturer' | 'series' | 'manufacturer_group';
export type CatalogueLogoRightsBasis =
  | 'own_work'
  | 'generated'
  | 'licensed'
  | 'rights_holder_permission'
  | 'public_domain'
  | 'statutory_exception';
export type CatalogueLogoOperationStatus =
  | 'awaiting_upload'
  | 'processing'
  | 'activated'
  | 'succeeded'
  | 'succeeded_preview_unavailable'
  | 'failed'
  | 'stale';

export interface CatalogueLogoTarget {
  kind: CatalogueLogoTargetKind;
  key: string;
  label: string;
  parent_label: string | null;
  editorial_state: string | null;
}

export interface CatalogueLogoTargetSearch {
  items: CatalogueLogoTarget[];
  next_cursor: string | null;
  limit: number;
}

export interface CatalogueLogoTechnicalSummary {
  logo_id: string;
  content_sha256: string | null;
  width: number | null;
  height: number | null;
}

export interface CatalogueLogoActive {
  locale_scope: CatalogueLogoLocaleScope;
  id: string;
  status: string;
  original_filename: string;
  rights_basis: CatalogueLogoRightsBasis;
  public_attribution: string | null;
  preview_state: 'available' | 'temporarily_unavailable' | 'unavailable';
  preview_url: string | null;
  preview_expires_at: string | null;
  created_at: string;
  technical: CatalogueLogoTechnicalSummary;
}

export interface CatalogueLogoHistoryItem {
  locale_scope: CatalogueLogoLocaleScope;
  id: string;
  status: string;
  original_filename: string;
  rights_basis: CatalogueLogoRightsBasis;
  public_attribution: string | null;
  actor_label: string;
  result_code: string | null;
  failure_code: string | null;
  created_at: string;
  disabled_at: string | null;
  technical: CatalogueLogoTechnicalSummary;
}

export interface CatalogueLogoOperation {
  locale_scope: CatalogueLogoLocaleScope;
  id: string;
  operation_kind: 'activate' | 'disable' | 'clear';
  target_kind: CatalogueLogoTargetKind;
  target_key: string;
  logo_id: string | null;
  expected_active_logo_id: string | null;
  status: CatalogueLogoOperationStatus;
  result_code: string | null;
  failure_code: string | null;
  retryable: boolean;
  reconciliation_required: boolean;
  activated_at: string | null;
  verified_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CatalogueLogoTargetDetail {
  cleared?: boolean;
  locale_scope: CatalogueLogoLocaleScope;
  target: CatalogueLogoTarget;
  active: CatalogueLogoActive | null;
  history: CatalogueLogoHistoryItem[];
  history_next_cursor: string | null;
  latest_operation: CatalogueLogoOperation | null;
}

export interface CatalogueLogoEvidence {
  locale_scope: CatalogueLogoLocaleScope;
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
  created_at: string;
}

export interface CatalogueLogoUploadIntent {
  logo: CatalogueLogoEvidence;
  operation: CatalogueLogoOperation;
  upload: {
    url: string;
    fields: Record<string, string>;
    expires_at: string;
    maximum_bytes: number;
  } | null;
}

export interface CatalogueLogoUploadResume extends CatalogueLogoUploadIntent {
  expected_content_sha256: string;
}

export interface CatalogueLogoUploadCommand {
  locale_scope: CatalogueLogoLocaleScope;
  target_kind: CatalogueLogoTargetKind;
  target_key: string;
  filename: string;
  media_type: 'image/jpeg' | 'image/png' | 'image/webp';
  rights_basis: CatalogueLogoRightsBasis;
  source_url: string | null;
  rights_holder: string | null;
  author: string | null;
  usage_context: string;
  legal_note: string;
  public_attribution: string | null;
  rights_confirmed: true;
  idempotency_key: string;
  expected_active_logo_id: string | null;
  expected_content_sha256: string;
}

@Injectable({ providedIn: 'root' })
export class CatalogueLogoService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  searchTargets(input: {
    q?: string;
    targetKind?: CatalogueLogoTargetKind;
    limit?: number;
    cursor?: string;
  }): Observable<CatalogueLogoTargetSearch> {
    let params = new HttpParams().set('q', input.q ?? '').set('limit', String(input.limit ?? 20));
    if (input.targetKind) params = params.set('target_kind', input.targetKind);
    if (input.cursor) params = params.set('cursor', input.cursor);
    return this.http.get<CatalogueLogoTargetSearch>(`${this.apiBase}/catalogue/logos/targets`, {
      params,
    });
  }

  getTarget(
    kind: CatalogueLogoTargetKind,
    key: string,
    historyCursor?: string,
    localeScope: CatalogueLogoLocaleScope = 'default',
  ): Observable<CatalogueLogoTargetDetail> {
    let params = new HttpParams().set('history_limit', '10').set('locale_scope', localeScope);
    if (historyCursor) params = params.set('history_cursor', historyCursor);
    return this.http.get<CatalogueLogoTargetDetail>(
      `${this.apiBase}/catalogue/logos/targets/${encodeURIComponent(kind)}/${encodeURIComponent(key)}`,
      { params },
    );
  }

  getOperation(id: string): Observable<CatalogueLogoOperation> {
    return this.http.get<CatalogueLogoOperation>(
      `${this.apiBase}/catalogue/logos/operations/${encodeURIComponent(id)}`,
    );
  }

  createUploadIntent(input: CatalogueLogoUploadCommand): Observable<CatalogueLogoUploadIntent> {
    return this.http.post<CatalogueLogoUploadIntent>(
      `${this.apiBase}/catalogue/logos/upload-intent`,
      input,
    );
  }

  finalizeOperation(id: string): Observable<CatalogueLogoOperation> {
    return this.http.post<CatalogueLogoOperation>(
      `${this.apiBase}/catalogue/logos/operations/${encodeURIComponent(id)}/finalize`,
      {},
    );
  }

  resumeUpload(id: string): Observable<CatalogueLogoUploadResume> {
    return this.http.post<CatalogueLogoUploadResume>(
      `${this.apiBase}/catalogue/logos/operations/${encodeURIComponent(id)}/resume-upload`,
      {},
    );
  }

  retryVerification(id: string): Observable<CatalogueLogoOperation> {
    return this.http.post<CatalogueLogoOperation>(
      `${this.apiBase}/catalogue/logos/operations/${encodeURIComponent(id)}/retry-verification`,
      {},
    );
  }

  clearTarget(
    kind: CatalogueLogoTargetKind,
    key: string,
    command: {
      locale_scope: CatalogueLogoLocaleScope;
      expected_active_logo_id: string | null;
      idempotency_key: string;
    },
  ): Observable<CatalogueLogoOperation> {
    return this.http.post<CatalogueLogoOperation>(
      `${this.apiBase}/catalogue/logos/targets/${encodeURIComponent(kind)}/${encodeURIComponent(key)}/clear`,
      command,
    );
  }

  disable(id: string, idempotencyKey: string): Observable<CatalogueLogoOperation> {
    return this.http.post<CatalogueLogoOperation>(
      `${this.apiBase}/catalogue/logos/${encodeURIComponent(id)}/disable`,
      { idempotency_key: idempotencyKey, expected_active_logo_id: id },
    );
  }
}
