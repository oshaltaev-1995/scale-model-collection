import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import type { CatalogueRecordStatus } from './catalogue-authoring.service';

export type CatalogueTimelineFamily =
  'record' | 'provenance' | 'media' | 'publication' | 'automation' | 'merge';

export interface CatalogueTimelineMessageParameters {
  state: string | null;
  fact: string | null;
  origin: string | null;
  decision: string | null;
  source: string | null;
  action: string | null;
  step: string | null;
  result: string | null;
  scope_kind: string | null;
  scope_key: string | null;
  role: string | null;
  outcome: string | null;
  review_basis: 'legacy_current_state' | 'legacy_unmoved_audit' | null;
}

export interface CatalogueTimelineRelated {
  media_id: string | null;
  selection_id: string | null;
  decision_id: string | null;
  publication_id: string | null;
  intent_id: string | null;
  batch_id: string | null;
  merge_id: string | null;
  original_catalogue_item_id: string | null;
  survivor_catalogue_item_id: string | null;
  duplicate_catalogue_item_id: string | null;
}

export interface CatalogueTimelineTechnicalDetails {
  state_code: string | null;
  action_code: string | null;
  source_id: string | null;
  source_record_id: string | null;
  source_link_id: string | null;
  fact_key: string | null;
  evidence_origin: string | null;
  evidence_status: string | null;
  content_kind: string | null;
  media_type: string | null;
  rights_basis: string | null;
  rights_complete: boolean | null;
  decision: string | null;
  decision_source: string | null;
  selection_source: string | null;
  superseded: boolean | null;
  event_number: number | null;
  policy_version: string | null;
  scope_kind: string | null;
  scope_key: string | null;
  step_name: string | null;
  step_status: string | null;
  outcome_code: string | null;
  ordinal: number | null;
  result: string | null;
  initial_editorial_state: string | null;
  authorize_record_publication: boolean | null;
  viewed_merge_role: string | null;
  current_status: string | null;
  lock_version: number | null;
  review_basis: 'legacy_current_state' | 'legacy_unmoved_audit' | null;
}

export interface CatalogueTimelineEvent {
  event_id: string;
  catalogue_item_id: string;
  event_type: string;
  family: CatalogueTimelineFamily;
  occurred_at: string;
  message_code: string;
  parameters: CatalogueTimelineMessageParameters;
  actor_label: string | null;
  actor_relationship: 'performed_by' | 'authorized_by';
  source: { kind: string; id: string };
  related: CatalogueTimelineRelated;
  technical_details: CatalogueTimelineTechnicalDetails;
  preview: { state: 'available' | 'missing' | 'unavailable'; url: string | null } | null;
}

export interface CatalogueTimelineItemContext {
  id: string;
  name: string;
  editorial_state: CatalogueRecordStatus;
  is_tombstone: boolean;
  survivor_item_id: string | null;
  survivor_name: string | null;
}

export interface CatalogueTimelinePage {
  item: CatalogueTimelineItemContext;
  items: CatalogueTimelineEvent[];
  next_cursor: string | null;
}

@Injectable({ providedIn: 'root' })
export class CatalogueTimelineService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  get(
    itemId: string,
    options: {
      limit?: number;
      cursor?: string | null;
      families?: CatalogueTimelineFamily[];
    } = {},
  ): Observable<CatalogueTimelinePage> {
    let params = new HttpParams().set('limit', String(options.limit ?? 25));
    if (options.cursor) params = params.set('cursor', options.cursor);
    for (const family of options.families ?? []) params = params.append('family', family);
    return this.http.get<CatalogueTimelinePage>(
      `${this.apiBase}/catalogue/review/items/${encodeURIComponent(itemId)}/timeline`,
      { params },
    );
  }
}
