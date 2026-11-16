import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type ImportSourceFormat = 'xlsx' | 'csv' | 'docx';
export type CsvDelimiterMode = 'auto' | 'comma' | 'semicolon' | 'tab';
export type CsvDelimiter = Exclude<CsvDelimiterMode, 'auto'>;

export interface ImportMappingColumn {
  column: number;
  target: string;
}

export interface ImportCategoryChoice {
  category_id?: string;
  new_name?: string;
}

export interface ImportNewCharacteristic {
  key: string;
  name: string;
  value_type: 'text' | 'number' | 'boolean' | 'date' | 'select' | 'multi_select';
  options: string[] | null;
}

export interface ImportMappingRequest {
  sheet_name: string;
  header_row: number;
  columns: ImportMappingColumn[];
  category_values: Record<string, ImportCategoryChoice>;
  new_characteristics: ImportNewCharacteristic[];
  default_currency: string | null;
  default_acquisition_type: 'purchase' | 'gift' | 'exchange' | 'inheritance' | 'other';
  default_packaging_status: 'present' | 'none' | 'unknown' | null;
  skip_invalid_rows: boolean;
  catalogue_mode?: 'auto' | 'unlinked';
  catalogue_decisions: {
    source_row_number: number;
    action: 'auto' | 'link' | 'unlinked' | 'exclude';
    catalogue_item_id?: string;
  }[];
  row_overrides?: {
    source_row_number: number;
    target: string;
    value: string | number | boolean | null;
  }[];
}

export type ImportPersistedMapping = Partial<
  Omit<ImportMappingRequest, 'sheet_name' | 'header_row'>
> & {
  source_format?: ImportSourceFormat;
  csv_encoding?: string | null;
  csv_delimiter_mode?: CsvDelimiterMode | null;
  csv_delimiter?: CsvDelimiter | null;
  custom_types?: Record<string, { value_type: string; options: string[] | null }>;
};

export interface ImportSheet {
  source_format: ImportSourceFormat;
  encoding?: string;
  delimiter_mode?: CsvDelimiterMode;
  delimiter?: CsvDelimiter;
  name: string;
  visibility: string;
  type: string;
  rows: number;
  columns: number;
  formula_cells: number;
  suggested_header_row: number;
  context: { value: unknown; formula: boolean }[][];
}

export interface ImportTagDecision {
  display_name: string;
  normalized_name?: string;
  tag_id?: string;
  source_rows: number[];
}

export interface ImportTagDecisionSummary {
  existing: ImportTagDecision[];
  planned_new: ImportTagDecision[];
  invalid: ImportTagDecision[];
  normalized_duplicates: ImportTagDecision[];
  existing_count: number;
  planned_new_count: number;
  invalid_count: number;
  normalized_duplicate_count: number;
}

export interface ImportSummary extends Record<string, unknown> {
  tag_decisions?: ImportTagDecisionSummary;
  tags_created?: number;
  tags_reused?: number;
  tag_assignments_created?: number;
}

export interface ImportJob {
  id: string;
  target_collection_id: string;
  filename: string;
  status: string;
  source_byte_size: number | null;
  source_format: ImportSourceFormat;
  encoding: string | null;
  delimiter_mode: CsvDelimiterMode | null;
  delimiter: CsvDelimiter | null;
  sheets: ImportSheet[];
  selected_sheet: string | null;
  header_row: number | null;
  mapping?: ImportPersistedMapping;
  mapping_revision: number;
  approved_at: string | null;
  applied_at: string | null;
  summary: ImportSummary;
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
  issues: ImportRowIssue[];
}

export interface ImportCatalogueCandidate {
  id: string;
  name: string;
  manufacturer: string;
  series: string | null;
  article_number: string | null;
  issue_number: string | null;
  score: number;
  reasons: string[];
}

export interface ImportCatalogueMatch {
  state: 'linked' | 'unlinked' | 'review_required' | 'excluded' | 'invalid';
  selected?: ImportCatalogueCandidate;
  candidates?: ImportCatalogueCandidate[];
  selection?: 'explicit' | 'automatic_strong' | 'automatic_none';
}

export interface ImportRowIssue {
  code: string;
  field?: string;
  blocking: boolean;
  source_rows?: number[];
  display_name?: string;
  normalized_name?: string;
}

export interface ImportRowTagDecision {
  state: 'existing' | 'planned_new';
  display_name: string;
  normalized_name: string;
  tag_id?: string;
}

export interface ImportSourceCell {
  column: number;
  header: string;
  value: unknown;
  formula: boolean;
  target: string;
  override_value?: unknown;
}

export type ImportPreviewFilter =
  'all' | 'attention' | 'errors' | 'warnings' | 'ready' | 'unlinked' | 'excluded';

export interface ImportPreviewPage {
  rows: ImportPreviewRow[];
  page: number;
  page_size: number;
  total: number;
  counts: Record<ImportPreviewFilter, number>;
  details_retained?: boolean;
}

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

  listImports(): Observable<ImportJob[]> {
    return this.http.get<ImportJob[]>(`${this.apiBase}/imports`);
  }

  getImport(id: string): Observable<ImportJob> {
    return this.http.get<ImportJob>(`${this.apiBase}/imports/${id}`);
  }

  createImport(
    collectionId: string,
    filename: string,
    delimiterMode: CsvDelimiterMode = 'auto',
  ): Observable<ImportIntent> {
    return this.http.post<ImportIntent>(`${this.apiBase}/imports`, {
      target_collection_id: collectionId,
      filename,
      delimiter_mode: delimiterMode,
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

  mapImport(id: string, input: ImportMappingRequest): Observable<ImportJob> {
    return this.http.put<ImportJob>(`${this.apiBase}/imports/${id}/mapping`, input);
  }

  previewImport(
    id: string,
    page = 1,
    pageSize = 25,
    filter: ImportPreviewFilter = 'all',
  ): Observable<ImportPreviewPage> {
    return this.http.get<ImportPreviewPage>(`${this.apiBase}/imports/${id}/preview`, {
      params: { page, page_size: pageSize, filter },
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
