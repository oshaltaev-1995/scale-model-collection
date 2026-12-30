import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export interface ExportJob {
  id: string;
  scope: 'all' | 'collection';
  output_kind: 'portable_backup' | 'readable_xlsx' | 'account_data';
  locale: 'en' | 'ru';
  collection_id: string | null;
  status: 'queued' | 'running' | 'ready' | 'failed' | 'expired';
  snapshot_at: string | null;
  byte_size: number | null;
  sha256: string | null;
  manifest: Record<string, unknown>;
  warnings: { code: string }[];
  error_code: string | null;
  expires_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface RestoreJob {
  id: string;
  filename: string;
  status:
    | 'awaiting_upload'
    | 'uploaded'
    | 'inspecting'
    | 'ready_to_apply'
    | 'applying'
    | 'completed'
    | 'failed'
    | 'expired';
  source_byte_size: number | null;
  source_sha256: string | null;
  preview: {
    scope?: 'all' | 'collection';
    collections?: { source_id: string; name: string; items: number }[];
    counts?: Record<string, number>;
    photos?: number;
    sections?: Record<'collection' | 'duplicates' | 'archive' | 'trash', number>;
    existing_items?: number;
    already_restored?: boolean;
    warnings?: { code: string; count?: number; id?: string }[];
    publication_policy?: string;
  };
  result: {
    collection_ids?: string[];
    collections_created?: number;
    items_created?: number;
    photos_restored?: number;
    catalogue_links_restored?: number;
    wishlist_rows_restored?: number;
    warnings?: { code: string; count?: number; id?: string }[];
  };
  requested_collection_name: string | null;
  error_code: string | null;
  source_expires_at: string;
  applied_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface RestoreIntent {
  job: RestoreJob;
  upload: {
    url: string;
    fields: Record<string, string>;
    expires_at: string;
    maximum_bytes: number;
  };
}

@Injectable({ providedIn: 'root' })
export class TransferService {
  private readonly http = inject(HttpClient);
  private readonly apiBase = inject(API_BASE_URL);

  listExports(): Observable<ExportJob[]> {
    return this.http.get<ExportJob[]>(`${this.apiBase}/exports`);
  }

  createExport(
    scope: 'all' | 'collection',
    collectionId: string | null,
    outputKind: 'portable_backup' | 'readable_xlsx' | 'account_data',
    locale: 'en' | 'ru',
  ): Observable<ExportJob> {
    return this.http.post<ExportJob>(`${this.apiBase}/exports`, {
      scope,
      collection_id: collectionId,
      output_kind: outputKind,
      locale,
    });
  }

  getExport(id: string): Observable<ExportJob> {
    return this.http.get<ExportJob>(`${this.apiBase}/exports/${id}`);
  }

  downloadGrant(id: string): Observable<{ url: string; expires_at: string; filename: string }> {
    return this.http.post<{ url: string; expires_at: string; filename: string }>(
      `${this.apiBase}/exports/${id}/download-grant`,
      {},
    );
  }

  listRestores(): Observable<RestoreJob[]> {
    return this.http.get<RestoreJob[]>(`${this.apiBase}/restores`);
  }

  getRestore(id: string): Observable<RestoreJob> {
    return this.http.get<RestoreJob>(`${this.apiBase}/restores/${id}`);
  }

  createRestore(filename: string): Observable<RestoreIntent> {
    return this.http.post<RestoreIntent>(`${this.apiBase}/restores`, { filename });
  }

  uploadRestore(intent: RestoreIntent, file: File): Observable<unknown> {
    const body = new FormData();
    for (const [key, value] of Object.entries(intent.upload.fields)) body.append(key, value);
    body.append('file', file, file.name);
    return this.http.post(intent.upload.url, body);
  }

  finalizeRestore(id: string): Observable<RestoreJob> {
    return this.http.post<RestoreJob>(`${this.apiBase}/restores/${id}/finalize`, {});
  }

  applyRestore(
    id: string,
    sourceSha256: string,
    collectionName: string | null,
  ): Observable<RestoreJob> {
    return this.http.post<RestoreJob>(`${this.apiBase}/restores/${id}/apply`, {
      source_sha256: sourceSha256,
      collection_name: collectionName,
    });
  }
}
