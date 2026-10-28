import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export interface CatalogueMergeItem {
  id: string;
  manufacturer: string;
  brand: string | null;
  series: string | null;
  scale: string | null;
  name: string;
  article_number: string | null;
  issue_number: string | null;
  prototype_model: string | null;
  colour_name: string | null;
  release_date: string | null;
  aliases: string[];
  merged_into_id: string | null;
}

export interface CatalogueMergeCandidate {
  item: CatalogueMergeItem;
  signals: string[];
}

export interface CatalogueMergeDifference {
  field: string;
  survivor: unknown;
  duplicate: unknown;
}

export interface CatalogueMergeConflict {
  field: string;
  code: string;
}

export interface CatalogueMergeMediaSide {
  catalogue_media_count: number;
  selection_history_count: number;
  decision_history_count: number;
  item_publication_history_count: number;
  cohort_publication_history_count: number;
  quick_publish_history_count: number;
  batch_publication_history_count: number;
  active_selection_id: string | null;
  active_selection_media_id: string | null;
  active_decision_id: string | null;
  latest_item_publication_id: string | null;
  latest_item_publication_event: string | null;
  current_public_media_id: string | null;
  preview_media_id: string | null;
  preview_thumbnail_url: string | null;
  public_image_available: boolean;
  active_quick_publish_count: number;
  active_batch_publication_count: number;
}

export interface CatalogueMergeMediaSummary {
  survivor: CatalogueMergeMediaSide;
  duplicate: CatalogueMergeMediaSide;
  survivor_public_image_outcome: 'preserved' | 'remains_unpublished';
  duplicate_public_image_outcome: 'not_transferred' | 'none';
  moved_duplicate_media_count: number;
  moved_media_requires_new_selection: boolean;
  moved_media_requires_new_suitability: boolean;
  moved_media_requires_new_publication: boolean;
  history_policy: 'retained_on_original_item_ids';
  active_quick_publish_count: number;
  active_batch_publication_count: number;
}

export interface CatalogueMergePreview {
  survivor: CatalogueMergeItem;
  duplicate: CatalogueMergeItem;
  differences: CatalogueMergeDifference[];
  conflicts: CatalogueMergeConflict[];
  affected: Record<string, number>;
  actions: Record<string, number>;
  media: CatalogueMergeMediaSummary;
  preview_sha256: string;
  executable: boolean;
}

export interface CatalogueMergeResult extends CatalogueMergePreview {
  merge_id: string;
  reviewer_user_id: string;
  merged_at: string;
  reason: string;
  canonical_survivor_id: string;
  already_merged: boolean;
}

@Injectable({ providedIn: 'root' })
export class CatalogueMergeService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  candidates(itemId: string): Observable<CatalogueMergeCandidate[]> {
    return this.http.get<CatalogueMergeCandidate[]>(
      `${this.apiBase}/catalogue-merge-reviews/candidates/${itemId}`,
    );
  }

  item(itemId: string): Observable<CatalogueMergeCandidate> {
    return this.http.get<CatalogueMergeCandidate>(
      `${this.apiBase}/catalogue-merge-reviews/items/${itemId}`,
    );
  }

  search(query: string): Observable<CatalogueMergeCandidate[]> {
    return this.http.get<CatalogueMergeCandidate[]>(
      `${this.apiBase}/catalogue-merge-reviews/search`,
      { params: { q: query } },
    );
  }

  preview(survivorItemId: string, duplicateItemId: string): Observable<CatalogueMergePreview> {
    return this.http.post<CatalogueMergePreview>(
      `${this.apiBase}/catalogue-merge-reviews/preview`,
      { survivor_item_id: survivorItemId, duplicate_item_id: duplicateItemId },
    );
  }

  execute(preview: CatalogueMergePreview, reason: string): Observable<CatalogueMergeResult> {
    return this.http.post<CatalogueMergeResult>(`${this.apiBase}/catalogue-merge-reviews/execute`, {
      survivor_item_id: preview.survivor.id,
      duplicate_item_id: preview.duplicate.id,
      preview_sha256: preview.preview_sha256,
      reason,
      confirmed: true,
    });
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'CATALOGUE_MERGE_UNAVAILABLE';
    const messages: Record<string, string> = {
      CATALOGUE_MERGE_PREVIEW_STALE: $localize`:@@catalogueMergeErrorStale:The Catalogue changed after this preview. Build and review a new preview before merging.`,
      CATALOGUE_MERGE_CONFLICT: $localize`:@@catalogueMergeErrorConflict:These records have identity conflicts and cannot be merged.`,
      CATALOGUE_MERGE_ITEM_ALREADY_MERGED: $localize`:@@catalogueMergeErrorAlreadyMerged:One of these records was already consolidated. Reload the canonical record.`,
      CATALOGUE_MERGE_ITEM_UNAVAILABLE: $localize`:@@catalogueMergeErrorUnavailableItem:This Catalogue record is unavailable.`,
      CATALOGUE_MERGE_SELF: $localize`:@@catalogueMergeErrorSelf:Choose two different Catalogue records.`,
      CATALOGUE_QUERY_INVALID: $localize`:@@catalogueMergeErrorQuery:Enter at least two searchable characters.`,
      CATALOGUE_MERGE_ACTIVE_QUICK_PUBLISH: $localize`:@@catalogueMergeErrorActiveQuick:A Quick Publish operation is still active for one of these records. Wait for it to finish or resolve it before merging.`,
      CATALOGUE_MERGE_ACTIVE_BATCH_PUBLICATION: $localize`:@@catalogueMergeErrorActiveBatch:A batch publication is still active for one of these records. Wait for its item result before merging.`,
      CATALOGUE_REVIEW_FORBIDDEN: $localize`:@@catalogueMergeErrorForbidden:You do not have permission to review Catalogue duplicates.`,
      REQUEST_INVALID: $localize`:@@catalogueMergeErrorInvalid:Check the selected records and confirmation details.`,
      CATALOGUE_MERGE_UNAVAILABLE: $localize`:@@catalogueMergeErrorUnavailable:The Catalogue merge could not be completed. Try again.`,
    };
    return messages[code] ?? messages['CATALOGUE_MERGE_UNAVAILABLE'];
  }
}
