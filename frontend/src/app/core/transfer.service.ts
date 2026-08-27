import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export interface ImportSheet {
  name: string;
  visibility: string;
  type: string;
  rows: number;
  columns: number;
  formula_cells: number;
  suggested_header_row: number;
  context: { value: unknown; formula: boolean }[][];
}

export interface ImportJob {
  id: string;
  target_collection_id: string;
  filename: string;
  status: string;
  source_byte_size: number | null;
  sheets: ImportSheet[];
  selected_sheet: string | null;
  header_row: number | null;
  mapping_revision: number;
  approved_at: string | null;
  applied_at: string | null;
  summary: Record<string, unknown>;
  error_code: string | null;
  source_expires_at: string;
  created_at: string;
  updated_at: string;
}

export interface ImportIntent {
  job: ImportJob;
  upload: {
    url: string;
    fields: Record<string, string>;
    expires_at: string;
    maximum_bytes: number;
  };
}

export interface ImportPreviewRow {
  source_row_number: number;
  status: 'ready' | 'warning' | 'error' | 'skipped';
  source: { cells?: ImportSourceCell[] };
  normalized: Record<string, unknown>;
  issues: { code: string; field?: string; blocking: boolean }[];
}

export interface ImportSourceCell {
  column: number;
  header: string;
  value: unknown;
  formula: boolean;
  target: string;
}

export interface ImportPreviewPage {
  rows: ImportPreviewRow[];
  page: number;
  page_size: number;
  total: number;
}

export interface ExportJob {
  id: string;
  scope: 'all' | 'collection';
  output_kind: 'portable_backup' | 'readable_xlsx';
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

@Injectable({ providedIn: 'root' })
export class TransferService {
  private readonly http = inject(HttpClient);
  private readonly apiBase = inject(API_BASE_URL);

  listImports(): Observable<ImportJob[]> {
    return this.http.get<ImportJob[]>(`${this.apiBase}/imports`);
  }

  getImport(id: string): Observable<ImportJob> {
    return this.http.get<ImportJob>(`${this.apiBase}/imports/${id}`);
  }

  createImport(collectionId: string, filename: string): Observable<ImportIntent> {
    return this.http.post<ImportIntent>(`${this.apiBase}/imports`, {
      target_collection_id: collectionId,
      filename,
    });
  }

  uploadWorkbook(intent: ImportIntent, file: File): Observable<unknown> {
    const body = new FormData();
    for (const [key, value] of Object.entries(intent.upload.fields)) body.append(key, value);
    body.append('file', file, file.name);
    return this.http.post(intent.upload.url, body);
  }

  finalizeImport(id: string): Observable<ImportJob> {
    return this.http.post<ImportJob>(`${this.apiBase}/imports/${id}/finalize`, {});
  }

  mapImport(id: string, input: Record<string, unknown>): Observable<ImportJob> {
    return this.http.put<ImportJob>(`${this.apiBase}/imports/${id}/mapping`, input);
  }

  previewImport(id: string): Observable<ImportPreviewPage> {
    return this.http.get<ImportPreviewPage>(`${this.apiBase}/imports/${id}/preview`, {
      params: { page_size: 200 },
    });
  }

  approveImport(id: string, previewHash: string): Observable<ImportJob> {
    return this.http.post<ImportJob>(`${this.apiBase}/imports/${id}/approve`, {
      preview_hash: previewHash,
    });
  }

  applyImport(id: string, previewHash: string): Observable<ImportJob> {
    return this.http.post<ImportJob>(`${this.apiBase}/imports/${id}/apply`, {
      preview_hash: previewHash,
    });
  }

  listExports(): Observable<ExportJob[]> {
    return this.http.get<ExportJob[]>(`${this.apiBase}/exports`);
  }

  createExport(
    scope: 'all' | 'collection',
    collectionId: string | null,
    outputKind: 'portable_backup' | 'readable_xlsx',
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
}
