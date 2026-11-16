import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import type { CatalogueRecordStatus } from './catalogue-authoring.service';

export type CatalogueIllustrationReviewState =
  'requires_review' | 'suitable' | 'replacement_required' | 'no_image';
export type CatalogueIllustrationPublicState = 'published' | 'withheld';
export type CatalogueIllustrationQueueState =
  'no_image' | 'processing' | 'needs_review' | 'ready' | 'published' | 'replacement';
export type CatalogueIllustrationImageState = CatalogueIllustrationQueueState | 'failed';
export type CatalogueIllustrationCandidateSource = 'manual_upload' | 'factory' | 'migration';
export type CatalogueIllustrationQueuePublicationState =
  'unpublished' | 'legacy_cohort' | 'active' | 'replacement_staged' | 'update_required' | 'revoked';

export interface CatalogueIllustrationSelection {
  media_id: string;
  attempt_id: string | null;
  content_sha256: string;
  selection_fingerprint: string;
  processing_status: string;
  thumbnail_url: string | null;
  detail_url: string | null;
}

export interface CatalogueIllustrationDecision {
  id: string;
  decision: Exclude<CatalogueIllustrationReviewState, 'requires_review' | 'no_image'>;
  comment: string | null;
  decision_source: string;
  reviewer_user_id: string | null;
  source_ref: string | null;
  selection_fingerprint: string;
}

export interface CatalogueIllustrationReviewItem {
  id: string;
  name: string;
  display_name_ru: string | null;
  editorial_state: CatalogueRecordStatus;
  issue_number: string | null;
  article_number: string | null;
  manufacturer_id: string;
  manufacturer_name: string;
  series_id: string | null;
  series_name: string | null;
  presentation_group: string | null;
  review_state: CatalogueIllustrationReviewState;
  selection: CatalogueIllustrationSelection | null;
  decision: CatalogueIllustrationDecision | null;
  public_state: CatalogueIllustrationPublicState;
  public_reason: string;
  item_lock_version: number;
  image_state: CatalogueIllustrationImageState;
  owner_action_required: boolean;
  candidate_media_id: string | null;
  candidate_status: string | null;
  candidate_thumbnail_url: string | null;
  candidate_source: CatalogueIllustrationCandidateSource | null;
  candidate_count: number;
  publication_ready: boolean;
  publication_blockers: string[];
  publication_state: CatalogueIllustrationQueuePublicationState;
}

export interface CatalogueIllustrationReviewPage {
  items: CatalogueIllustrationReviewItem[];
  page: number;
  page_size: number;
  total: number;
  summary: CatalogueIllustrationReviewSummary;
  cohort: CatalogueIllustrationCohort | null;
}

export interface CatalogueIllustrationMediaHistoryEntry {
  source: 'catalogue_media' | 'illustration_attempt';
  id: string;
  status?: CatalogueMediaStatus;
  content_sha256?: string | null;
  is_primary?: boolean;
  url?: string | null;
  created_at?: string;
  qa_recommendation?: string;
  attempt_number?: number;
  illustration_job_id?: string;
}

export interface CatalogueIllustrationReviewSummary {
  scope_kind: 'catalogue' | 'manufacturer' | 'series' | 'presentation_group';
  scope_key: string | null;
  search_applied: boolean;
  item_count: number;
  suitable_count: number;
  requires_review_count: number;
  replacement_required_count: number;
  no_image_count: number;
  published_count: number;
}

export interface CatalogueIllustrationReviewDetail extends CatalogueIllustrationReviewItem {
  media_history: CatalogueIllustrationMediaHistoryEntry[];
  decision_history: CatalogueIllustrationDecision[];
  related_releases: {
    catalogue_item_id: string;
    name: string;
    illustration_job_id: string;
  }[];
}

export interface CatalogueIllustrationReviewQuery {
  q?: string;
  manufacturerId?: string;
  manufacturerGroup?: string;
  seriesId?: string;
  presentationGroup?: string;
  reviewState?: CatalogueIllustrationReviewState;
  queueState?: CatalogueIllustrationQueueState;
  openWorkOnly?: boolean;
  candidateSource?: CatalogueIllustrationCandidateSource;
  page?: number;
  pageSize?: number;
}

export interface CatalogueIllustrationBatchPreviewItem {
  item_id: string;
  name: string;
  manufacturer_name: string;
  ready: boolean;
  blockers: string[];
  readiness_fingerprint: string;
  selected_media_id: string | null;
  published_media_id: string | null;
  publication_state: CatalogueIllustrationQueuePublicationState;
  public_projection_available: boolean;
  effect: 'new' | 'replacement' | 'unchanged' | 'withheld';
}

export interface CatalogueIllustrationBatchPreview {
  total: number;
  ready: number;
  blocked: number;
  replacements: number;
  unchanged: number;
  items: CatalogueIllustrationBatchPreviewItem[];
}

export type CatalogueBatchPublicationResult =
  'success' | 'skipped' | 'stale' | 'blocked' | 'failed';

export interface CatalogueBatchPublicationItem {
  item_id: string;
  ordinal: number;
  name: string;
  manufacturer_name: string;
  execution_state: 'queued' | 'running' | 'verifying' | 'completed';
  result: CatalogueBatchPublicationResult | null;
  outcome_code: string | null;
  blockers: string[];
  attempt_count: number;
  publication_id: string | null;
  verified: boolean;
}

export interface CatalogueBatchPublication {
  id: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  item_count: number;
  completed_items: number;
  success: number;
  skipped: number;
  stale: number;
  blocked: number;
  failed: number;
  failure_code: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  items: CatalogueBatchPublicationItem[];
}

export interface CatalogueBatchPublicationHistory {
  items: CatalogueBatchPublication[];
  page: number;
  page_size: number;
  total: number;
}

export interface CatalogueIllustrationCohort {
  scope_kind: 'manufacturer' | 'series' | 'presentation_group';
  scope_key: string;
  item_count: number;
  ready_count: number;
  missing_count: number;
  requires_review_count: number;
  replacement_required_count: number;
  readiness_fingerprint: string;
  ready: boolean;
  published: boolean;
  publication_state: 'unpublished' | 'active' | 'update_required' | 'revoked';
}

export type CatalogueIllustrationItemPublicationState =
  'unpublished' | 'legacy_cohort' | 'active' | 'replacement_staged' | 'update_required' | 'revoked';

export interface CatalogueIllustrationItemPublication {
  item_id: string;
  ready: boolean;
  blockers: string[];
  readiness_fingerprint: string;
  selected_media_id: string | null;
  published_media_id: string | null;
  latest_event_number: number | null;
  publication_state: CatalogueIllustrationItemPublicationState;
  public_projection_available: boolean;
}

export type CatalogueMediaRightsBasis =
  'own_work' | 'licensed' | 'rights_holder_permission' | 'public_domain' | 'generated';
export type CatalogueMediaSubmissionRightsBasis = CatalogueMediaRightsBasis;
export type CatalogueMediaContentKind = 'photograph' | 'prototype_illustration';
export type CatalogueMediaPrototypeGranularity =
  'exact_modification' | 'base_vehicle' | 'vehicle_family';
export type CatalogueMediaStatus =
  | 'awaiting_upload'
  | 'quarantined'
  | 'processing'
  | 'pending_review'
  | 'approved'
  | 'rejected'
  | 'withdrawn'
  | 'hidden'
  | 'duplicate'
  | 'failed';

export type R7ReviewQueueState = 'pending' | 'decided' | 'all';
export type R7RecommendationOutcome =
  'recommend_approve' | 'recommend_reject' | 'needs_owner_review';

export interface R7ReviewerRecommendation {
  id: string;
  outcome: R7RecommendationOutcome;
  reason: string;
  created_at: string;
  current_for_context: boolean;
}

export interface R7ReviewQueueItem {
  registration_id: string;
  catalogue_media_id: string;
  catalogue_item_id: string;
  manufacturer: string;
  name: string;
  media_status: string;
  content_kind: string;
  created_at: string;
  actionable: boolean;
  blocker: string | null;
  preview_url: string | null;
  recommendation: R7ReviewerRecommendation | null;
}

export interface R7ReviewQueuePage {
  items: R7ReviewQueueItem[];
  next_cursor: string | null;
  page_size: number;
  total: number;
}

export interface R7OwnerDecision {
  outcome: 'approved' | 'rejected';
  reason: string | null;
  created_at: string;
}

export interface R7ReviewDetail extends R7ReviewQueueItem {
  review_fingerprint: string | null;
  byte_size: number;
  width: number;
  height: number;
  attribution_required: boolean;
  public_attribution: string | null;
  technical_qa: string;
  factual_visual_qa: string;
  reference_count: number;
  recommendation_allowed: boolean;
  owner_decision_allowed: boolean;
  history: R7ReviewerRecommendation[];
  owner_decision: R7OwnerDecision | null;
}

export interface R7RecommendationWriteResult {
  recommendation: R7ReviewerRecommendation;
  replayed: boolean;
}

export interface CatalogueMediaDerivative {
  kind: 'thumbnail' | 'gallery' | 'detail';
  media_type: string;
  byte_size: number;
  width: number;
  height: number;
  url: string;
  url_expires_at: string;
}

export interface CatalogueMediaSubmission {
  id: string;
  target: { id: string; manufacturer: string; name: string; merged_from_id: string | null };
  original_target_catalogue_item_id: string;
  status: CatalogueMediaStatus;
  error_code: string | null;
  view_type: string | null;
  content_kind: 'photograph' | 'prototype_illustration';
  prototype_granularity: 'exact_modification' | 'base_vehicle' | 'vehicle_family' | null;
  caption: string | null;
  detected_media_type: string | null;
  byte_size: number | null;
  width: number | null;
  height: number | null;
  checksum_sha256: string | null;
  rights_basis: CatalogueMediaRightsBasis | null;
  rights_declaration_version: string | null;
  rights_declared_at: string | null;
  source_url: string | null;
  licence_name: string | null;
  licence_url: string | null;
  permission_reference: string | null;
  evidence_note: string | null;
  attribution_required: boolean;
  public_attribution: string | null;
  review_fingerprint: string | null;
  technical_recheck_required?: boolean;
  technical_recheck_fingerprint?: string | null;
  review_reason: string | null;
  reviewed_at: string | null;
  duplicate_of_id: string | null;
  is_primary: boolean;
  is_selected?: boolean | null;
  upload_expires_at: string;
  created_at: string;
  derivatives: CatalogueMediaDerivative[];
  submitter_email: string | null;
  illustration_evidence: {
    prototype_key: string;
    canonical_name: string;
    display_name?: string;
    display_names?: { ru: string; en: string };
    identity_confidence: string;
    granularity: string;
    workflow_status: string;
    catalogue_item_count: number;
    catalogue_items: {
      id: string;
      manufacturer: string;
      name: string;
    }[];
    selected_attempt_number: number;
    retry_count: number;
    template_version: string;
    final_qa_result: 'pass' | 'review' | 'fail';
    final_qa_score: number | null;
    qa_warnings: string[];
    correction_reason?: string | null;
    correction_kind?: string | null;
    orientation?: Record<string, unknown> | null;
    selected_references: {
      source_system: string;
      source_page_url: string;
      creator: string;
      licence_identifier: string;
      licence_name: string;
      licence_url: string;
      attribution_text: string | null;
      visual_qa: Record<string, unknown> | null;
    }[];
    attempts: {
      attempt_number: number;
      provider: string;
      model: string;
      template_version: string;
      correction_instructions: unknown[];
      qa: Record<string, unknown>;
      qa_recommendation: 'pass' | 'review' | 'fail';
    }[];
    warnings: string[];
  } | null;
}

export interface CatalogueMediaPage {
  items: CatalogueMediaSubmission[];
  page: number;
  page_size: number;
  total: number;
}

export interface CatalogueMediaReviewFilters {
  granularity?: 'exact_modification' | 'base_vehicle' | 'vehicle_family';
  hasQaWarning?: boolean;
  retryUsed?: boolean;
}

export type CatalogueMediaAuditView = 'images' | 'attention';
export type CatalogueMediaAuditLineage = 'manual_upload' | 'factory' | 'migration' | 'unknown';
export type CatalogueMediaAuditAttentionReason =
  | 'processing_failed'
  | 'rights_incomplete'
  | 'review_needed'
  | 'missing_active_selection'
  | 'stale_suitability'
  | 'rejected_replacement'
  | 'stale_publication'
  | 'quick_publish_pending'
  | 'quick_publish_failed'
  | 'batch_pending'
  | 'batch_failed';

export interface CatalogueMediaAuditModelContext {
  id: string;
  name: string;
  manufacturer_id: string;
  manufacturer_name: string;
  series_id: string | null;
  series_name: string | null;
  editorial_state: string;
  is_tombstone: boolean;
  survivor_item_id: string | null;
}

export interface CatalogueMediaAuditItem {
  media_id: string;
  current_item: CatalogueMediaAuditModelContext;
  original_item: {
    id: string;
    name: string;
    is_tombstone: boolean;
    survivor_item_id: string | null;
  };
  moved_after_merge: boolean;
  created_at: string;
  updated_at: string;
  technical_state: string;
  error_code: string | null;
  content_kind: string;
  media_type: string | null;
  width: number | null;
  height: number | null;
  duplicate_of_id: string | null;
  lineage: CatalogueMediaAuditLineage;
  rights_state: 'complete' | 'incomplete';
  relationship: {
    selection_state: 'active' | 'historical' | 'unselected';
    selection_id: string | null;
    suitability_state: 'suitable' | 'replacement_required' | 'stale' | 'none';
    decision_id: string | null;
    publication_state: 'current' | 'historical' | 'stale' | 'revoked' | 'never';
    publication_id: string | null;
    currently_public: boolean;
    quick_publish_state: string | null;
    batch_state: string | null;
    batch_result: string | null;
  };
  attention_reasons: CatalogueMediaAuditAttentionReason[];
  preview: { state: 'available' | 'missing'; url: string | null };
}

export interface CatalogueMediaAuditPage {
  view: CatalogueMediaAuditView;
  items: CatalogueMediaAuditItem[];
  next_cursor: string | null;
  returned_count: number;
}

export interface CatalogueMediaAuditHistoryItem {
  event_id: string;
  event_type: string;
  occurred_at: string;
  catalogue_item: CatalogueMediaAuditModelContext;
  media_id: string | null;
  source_kind: string;
  source_id: string;
  outcome: string | null;
  actor_label: string | null;
  actor_relationship: 'performed_by' | 'authorized_by';
  legacy_review_basis: 'legacy_current_state' | 'legacy_unmoved_audit' | null;
  preview: { state: 'available' | 'missing'; url: string | null } | null;
}

export interface CatalogueMediaAuditHistoryPage {
  items: CatalogueMediaAuditHistoryItem[];
  next_cursor: string | null;
  returned_count: number;
}

export interface CatalogueMediaAuditFilters {
  view?: CatalogueMediaAuditView;
  cursor?: string;
  limit?: number;
  q?: string;
  manufacturerId?: string;
  seriesId?: string;
  itemId?: string;
  mediaId?: string;
  source?: CatalogueMediaAuditLineage;
  technicalState?: string;
  rights?: 'complete' | 'incomplete';
  selected?: 'active' | 'historical' | 'unselected';
  suitability?: 'suitable' | 'replacement_required' | 'stale' | 'none';
  publication?: 'current' | 'historical' | 'stale' | 'revoked' | 'never';
  attentionReason?: CatalogueMediaAuditAttentionReason;
  orchestration?: string;
  dateFrom?: string;
  dateTo?: string;
  eventTypes?: string[];
}

export interface CatalogueMediaUploadIntent {
  submission: CatalogueMediaSubmission;
  upload: {
    url: string;
    fields: Record<string, string>;
    expires_at: string;
    maximum_bytes: number;
  };
}

export type CatalogueQuickPublishStatus =
  | 'awaiting_upload'
  | 'processing'
  | 'advancing'
  | 'stale'
  | 'blocked'
  | 'failed'
  | 'verification_failed'
  | 'published';

export interface CatalogueQuickPublishStep {
  step_name: string;
  attempt_number: number;
  status: string;
  outcome_code: string;
  domain_resource_type: string | null;
  domain_resource_id: string | null;
  created_at: string;
}

export interface CatalogueQuickPublishIntent {
  id: string;
  catalogue_item_id: string;
  catalogue_media_id: string;
  status: CatalogueQuickPublishStatus;
  current_step: string;
  error_code: string | null;
  initial_editorial_state: 'draft' | 'published';
  authorize_record_publication: boolean;
  publication_id: string | null;
  public_derivative_id: string | null;
  finalized_at: string | null;
  verified_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  can_retry_verification: boolean;
  steps: CatalogueQuickPublishStep[];
}

export interface CatalogueQuickPublishUploadIntent {
  submission: CatalogueMediaSubmission;
  upload: CatalogueMediaUploadIntent['upload'] | null;
  intent: CatalogueQuickPublishIntent;
}

export interface CatalogueMediaDeclaration {
  rights_basis: CatalogueMediaSubmissionRightsBasis;
  rights_confirmed: boolean;
  source_url?: string;
  licence_name?: string;
  licence_url?: string;
  permission_reference?: string;
  evidence_note?: string;
  attribution_required?: boolean;
  public_attribution?: string;
  caption?: string;
}

@Injectable({ providedIn: 'root' })
export class CatalogueMediaService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  listIllustrationReviewItems(
    query: CatalogueIllustrationReviewQuery = {},
  ): Observable<CatalogueIllustrationReviewPage> {
    return this.http.get<CatalogueIllustrationReviewPage>(
      `${this.apiBase}/catalogue/review/illustrations/items`,
      {
        params: {
          page: query.page ?? 1,
          page_size: query.pageSize ?? 24,
          ...(query.q?.trim() ? { q: query.q.trim() } : {}),
          ...(query.manufacturerId ? { manufacturer_id: query.manufacturerId } : {}),
          ...(query.manufacturerGroup ? { manufacturer_group: query.manufacturerGroup } : {}),
          ...(query.seriesId ? { series_id: query.seriesId } : {}),
          ...(query.presentationGroup ? { presentation_group: query.presentationGroup } : {}),
          ...(query.reviewState ? { review_state: query.reviewState } : {}),
          ...(query.queueState ? { queue_state: query.queueState } : {}),
          ...(query.openWorkOnly ? { open_work_only: true } : {}),
          ...(query.candidateSource ? { candidate_source: query.candidateSource } : {}),
        },
      },
    );
  }

  previewIllustrationBatch(itemIds: string[]): Observable<CatalogueIllustrationBatchPreview> {
    return this.http.post<CatalogueIllustrationBatchPreview>(
      `${this.apiBase}/catalogue/review/illustrations/items/batch-preview`,
      { item_ids: itemIds },
    );
  }

  createIllustrationBatchPublication(
    preview: CatalogueIllustrationBatchPreview,
    idempotencyKey: string,
  ): Observable<CatalogueBatchPublication> {
    return this.http.post<CatalogueBatchPublication>(
      `${this.apiBase}/catalogue/review/illustrations/items/batch-publications`,
      {
        idempotency_key: idempotencyKey,
        items: preview.items.map((item) => ({
          item_id: item.item_id,
          expected_publication_fingerprint: item.readiness_fingerprint,
        })),
      },
    );
  }

  getIllustrationBatchPublication(id: string): Observable<CatalogueBatchPublication> {
    return this.http.get<CatalogueBatchPublication>(
      `${this.apiBase}/catalogue/review/illustrations/items/batch-publications/${encodeURIComponent(id)}`,
    );
  }

  listIllustrationBatchPublications(
    page = 1,
    pageSize = 10,
  ): Observable<CatalogueBatchPublicationHistory> {
    return this.http.get<CatalogueBatchPublicationHistory>(
      `${this.apiBase}/catalogue/review/illustrations/items/batch-publications`,
      { params: { page, page_size: pageSize } },
    );
  }

  getIllustrationReviewItem(id: string): Observable<CatalogueIllustrationReviewDetail> {
    return this.http.get<CatalogueIllustrationReviewDetail>(
      `${this.apiBase}/catalogue/review/illustrations/items/${encodeURIComponent(id)}`,
    );
  }

  decideIllustration(
    item: CatalogueIllustrationReviewItem,
    decision: 'suitable' | 'replacement_required',
    comment: string,
  ): Observable<CatalogueIllustrationDecision> {
    if (!item.selection) {
      throw new Error('CATALOGUE_ILLUSTRATION_SELECTED_MEDIA_REQUIRED');
    }
    return this.http.put<CatalogueIllustrationDecision>(
      `${this.apiBase}/catalogue/review/illustrations/items/${encodeURIComponent(item.id)}/decision`,
      {
        expected_selection_fingerprint: item.selection.selection_fingerprint,
        expected_item_lock_version: item.item_lock_version,
        decision,
        comment,
      },
    );
  }

  getIllustrationCohort(
    scopeKind: CatalogueIllustrationCohort['scope_kind'],
    scopeKey: string,
  ): Observable<CatalogueIllustrationCohort> {
    return this.http.get<CatalogueIllustrationCohort>(
      `${this.apiBase}/catalogue/review/illustrations/cohorts/${scopeKind}/${encodeURIComponent(scopeKey)}`,
    );
  }

  publishIllustrationCohort(
    scopeKind: CatalogueIllustrationCohort['scope_kind'],
    scopeKey: string,
    expectedReadinessFingerprint: string,
  ): Observable<CatalogueIllustrationCohort> {
    return this.http.post<CatalogueIllustrationCohort>(
      `${this.apiBase}/catalogue/review/illustrations/cohorts/${scopeKind}/${encodeURIComponent(scopeKey)}/publish`,
      { expected_readiness_fingerprint: expectedReadinessFingerprint },
    );
  }

  unpublishIllustrationCohort(
    scopeKind: CatalogueIllustrationCohort['scope_kind'],
    scopeKey: string,
    reason: string,
  ): Observable<CatalogueIllustrationCohort> {
    return this.http.post<CatalogueIllustrationCohort>(
      `${this.apiBase}/catalogue/review/illustrations/cohorts/${scopeKind}/${encodeURIComponent(scopeKey)}/unpublish`,
      { reason },
    );
  }

  getItemPublication(itemId: string): Observable<CatalogueIllustrationItemPublication> {
    return this.http.get<CatalogueIllustrationItemPublication>(
      `${this.apiBase}/catalogue/review/illustrations/items/${encodeURIComponent(itemId)}/publication`,
    );
  }

  publishItem(
    itemId: string,
    expectedReadinessFingerprint: string,
  ): Observable<CatalogueIllustrationItemPublication> {
    return this.http.post<CatalogueIllustrationItemPublication>(
      `${this.apiBase}/catalogue/review/illustrations/items/${encodeURIComponent(itemId)}/publication/publish`,
      { expected_readiness_fingerprint: expectedReadinessFingerprint },
    );
  }

  revokeItem(itemId: string, reason: string): Observable<CatalogueIllustrationItemPublication> {
    return this.http.post<CatalogueIllustrationItemPublication>(
      `${this.apiBase}/catalogue/review/illustrations/items/${encodeURIComponent(itemId)}/publication/revoke`,
      { reason },
    );
  }

  createUploadIntent(
    catalogueItemId: string,
    filename: string,
    mediaType: string,
    viewType: string | null,
    options: {
      contentKind?: CatalogueMediaContentKind;
      prototypeGranularity?: CatalogueMediaPrototypeGranularity | null;
      clientRequestId?: string | null;
    } = {},
  ): Observable<CatalogueMediaUploadIntent> {
    return this.http.post<CatalogueMediaUploadIntent>(
      `${this.apiBase}/catalogue/media/items/${catalogueItemId}/upload-intent`,
      {
        filename,
        media_type: mediaType,
        view_type: viewType,
        content_kind: options.contentKind ?? 'photograph',
        prototype_granularity: options.prototypeGranularity ?? null,
        client_request_id: options.clientRequestId ?? null,
      },
    );
  }

  createQuickPublishIntent(
    catalogueItemId: string,
    filename: string,
    mediaType: string,
    declaration: CatalogueMediaDeclaration,
    options: {
      expectedItemLockVersion: number;
      authorizeRecordPublication: boolean;
      idempotencyKey: string;
      contentKind?: CatalogueMediaContentKind;
      prototypeGranularity?: CatalogueMediaPrototypeGranularity | null;
      viewType?: string | null;
    },
  ): Observable<CatalogueQuickPublishUploadIntent> {
    return this.http.post<CatalogueQuickPublishUploadIntent>(
      `${this.apiBase}/catalogue/media/items/${encodeURIComponent(catalogueItemId)}/quick-publish-intents`,
      {
        upload: {
          filename,
          media_type: mediaType,
          view_type: options.viewType ?? null,
          content_kind: options.contentKind ?? 'photograph',
          prototype_granularity: options.prototypeGranularity ?? null,
          client_request_id: options.idempotencyKey,
        },
        declaration,
        expected_item_lock_version: options.expectedItemLockVersion,
        authorize_record_publication: options.authorizeRecordPublication,
        idempotency_key: options.idempotencyKey,
      },
    );
  }

  getLatestQuickPublishIntent(itemId: string): Observable<CatalogueQuickPublishIntent> {
    return this.http.get<CatalogueQuickPublishIntent>(
      `${this.apiBase}/catalogue/media/items/${encodeURIComponent(itemId)}/quick-publish-intent`,
    );
  }

  getQuickPublishIntent(intentId: string): Observable<CatalogueQuickPublishIntent> {
    return this.http.get<CatalogueQuickPublishIntent>(
      `${this.apiBase}/catalogue/media/quick-publish-intents/${encodeURIComponent(intentId)}`,
    );
  }

  retryQuickPublishVerification(intentId: string): Observable<CatalogueQuickPublishIntent> {
    return this.http.post<CatalogueQuickPublishIntent>(
      `${this.apiBase}/catalogue/media/quick-publish-intents/${encodeURIComponent(intentId)}/retry-verification`,
      { idempotency_key: crypto.randomUUID() },
    );
  }

  finalize(
    id: string,
    declaration: CatalogueMediaDeclaration,
  ): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/media/${id}/finalize`,
      declaration,
    );
  }

  listMine(page = 1, catalogueItemId = ''): Observable<CatalogueMediaPage> {
    return this.http.get<CatalogueMediaPage>(`${this.apiBase}/catalogue/media/submissions`, {
      params: {
        page,
        page_size: 12,
        ...(catalogueItemId ? { catalogue_item_id: catalogueItemId } : {}),
      },
    });
  }

  getSubmission(id: string): Observable<CatalogueMediaSubmission> {
    return this.http.get<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/media/submissions/${encodeURIComponent(id)}`,
    );
  }

  withdraw(id: string): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/media/submissions/${id}/withdraw`,
      {},
    );
  }

  listReviewQueue(
    view: 'review' | 'approved' | 'hidden' = 'review',
    page = 1,
    pageSize = 50,
    filters: CatalogueMediaReviewFilters = {},
  ): Observable<CatalogueMediaPage> {
    return this.http.get<CatalogueMediaPage>(`${this.apiBase}/catalogue/review/media/queue`, {
      params: {
        view,
        page,
        page_size: pageSize,
        ...(filters.granularity ? { granularity: filters.granularity } : {}),
        ...(filters.hasQaWarning ? { has_qa_warning: true } : {}),
        ...(filters.retryUsed ? { retry_used: true } : {}),
      },
    });
  }

  listR7ReviewCandidates(
    state: R7ReviewQueueState = 'pending',
    cursor?: string,
    pageSize = 24,
  ): Observable<R7ReviewQueuePage> {
    return this.http.get<R7ReviewQueuePage>(`${this.apiBase}/catalogue/review/r7-candidates`, {
      params: {
        state,
        page_size: pageSize,
        ...(cursor ? { cursor } : {}),
      },
    });
  }

  getR7ReviewCandidate(registrationId: string): Observable<R7ReviewDetail> {
    return this.http.get<R7ReviewDetail>(
      `${this.apiBase}/catalogue/review/r7-candidates/${encodeURIComponent(registrationId)}`,
    );
  }

  recommendR7Candidate(
    registrationId: string,
    reviewFingerprint: string,
    outcome: R7RecommendationOutcome,
    reason: string,
  ): Observable<R7RecommendationWriteResult> {
    return this.http.post<R7RecommendationWriteResult>(
      `${this.apiBase}/catalogue/review/r7-candidates/${encodeURIComponent(registrationId)}/recommendations`,
      {
        review_fingerprint: reviewFingerprint,
        outcome,
        reason,
      },
    );
  }

  approveR7Candidate(
    mediaId: string,
    reviewFingerprint: string,
    reason: string,
  ): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${encodeURIComponent(mediaId)}/approve`,
      { review_fingerprint: reviewFingerprint, reason },
    );
  }

  rejectR7Candidate(
    mediaId: string,
    reviewFingerprint: string,
    reason: string,
  ): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${encodeURIComponent(mediaId)}/reject`,
      { review_fingerprint: reviewFingerprint, reason },
    );
  }

  listMediaAudit(filters: CatalogueMediaAuditFilters = {}): Observable<CatalogueMediaAuditPage> {
    return this.http.get<CatalogueMediaAuditPage>(`${this.apiBase}/catalogue/review/media/audit`, {
      params: this.mediaAuditParams(filters, true),
    });
  }

  listMediaAuditHistory(
    filters: CatalogueMediaAuditFilters = {},
  ): Observable<CatalogueMediaAuditHistoryPage> {
    return this.http.get<CatalogueMediaAuditHistoryPage>(
      `${this.apiBase}/catalogue/review/media/audit/history`,
      { params: this.mediaAuditParams(filters, false) },
    );
  }

  getForReview(id: string): Observable<CatalogueMediaSubmission> {
    return this.http.get<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${encodeURIComponent(id)}`,
    );
  }

  approve(row: CatalogueMediaSubmission, reason: string): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${row.id}/approve`,
      { review_fingerprint: row.review_fingerprint, reason },
    );
  }

  recheckTechnicalReview(id: string, fingerprint: string): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${id}/technical-recheck`,
      { review_fingerprint: fingerprint },
    );
  }

  reject(row: CatalogueMediaSubmission, reason: string): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${row.id}/reject`,
      { review_fingerprint: row.review_fingerprint, reason },
    );
  }

  hide(id: string, reason: string): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${id}/hide`,
      { reason },
    );
  }

  unhide(id: string): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${id}/unhide`,
      {},
    );
  }

  setPrimary(id: string): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${id}/primary`,
      {},
    );
  }

  selectCandidate(id: string): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${id}/select`,
      {},
    );
  }

  illustrationAction(
    row: CatalogueMediaSubmission,
    action: 'regenerate' | 'identity_review' | 'reference_review' | 'leave_missing',
    reason: string,
  ): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${row.id}/illustration-action`,
      { action, reason, review_fingerprint: row.review_fingerprint },
    );
  }

  private mediaAuditParams(
    filters: CatalogueMediaAuditFilters,
    includeCandidateFilters: boolean,
  ): Record<string, string | number | readonly string[]> {
    const params: Record<string, string | number | readonly string[]> = {
      limit: filters.limit ?? 25,
    };
    const add = (key: string, value: string | undefined): void => {
      if (value) params[key] = value;
    };
    if (includeCandidateFilters) add('view', filters.view);
    add('cursor', filters.cursor);
    add('q', filters.q);
    add('manufacturer_id', filters.manufacturerId);
    add('series_id', filters.seriesId);
    add('item_id', filters.itemId);
    add('media_id', filters.mediaId);
    add('source', filters.source);
    add('date_from', filters.dateFrom);
    add('date_to', filters.dateTo);
    if (includeCandidateFilters) {
      add('technical_state', filters.technicalState);
      add('rights', filters.rights);
      add('selected', filters.selected);
      add('suitability', filters.suitability);
      add('publication', filters.publication);
      add('attention_reason', filters.attentionReason);
      add('orchestration', filters.orchestration);
    } else if (filters.eventTypes?.length) {
      params['event_type'] = filters.eventTypes;
    }
    return params;
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'CATALOGUE_MEDIA_UNAVAILABLE';
    const messages: Record<string, string> = {
      CATALOGUE_MEDIA_RIGHTS_CONFIRMATION_REQUIRED: $localize`:@@catalogueMediaErrorConfirmation:Confirm that you have the right to submit this image to the shared Catalogue.`,
      CATALOGUE_MEDIA_LICENCE_EVIDENCE_REQUIRED: $localize`:@@catalogueMediaErrorLicence:Provide the source, licence name, and licence URL.`,
      CATALOGUE_MEDIA_PERMISSION_EVIDENCE_REQUIRED: $localize`:@@catalogueMediaErrorPermission:Provide the rights-holder permission reference.`,
      CATALOGUE_MEDIA_PUBLIC_DOMAIN_EVIDENCE_REQUIRED: $localize`:@@catalogueMediaErrorPublicDomain:Provide the source and the basis for the public-domain claim.`,
      CATALOGUE_MEDIA_ATTRIBUTION_REQUIRED: $localize`:@@catalogueMediaErrorAttribution:Provide the public attribution required by the licence.`,
      CATALOGUE_MEDIA_EXACT_DUPLICATE: $localize`:@@catalogueMediaErrorDuplicate:These exact image bytes are already associated with this Catalogue entry.`,
      CATALOGUE_MEDIA_REVIEW_STALE: $localize`:@@catalogueMediaErrorStale:The image or evidence changed. Reload before reviewing.`,
      CATALOGUE_MEDIA_REVIEW_FORBIDDEN: $localize`:@@r7ReviewErrorForbidden:Your current role does not allow this review action.`,
      R7_REVIEW_STALE: $localize`:@@r7ReviewErrorStale:The candidate or its evidence changed. Reload and review the current version.`,
      R7_REVIEW_CONFLICT: $localize`:@@r7ReviewErrorConflict:Another review was recorded first. Reload the current recommendation.`,
      R7_REVIEW_FORBIDDEN: $localize`:@@r7ReviewErrorForbidden:Your current role does not allow this review action.`,
      R7_REVIEW_INPUT_INVALID: $localize`:@@r7ReviewErrorInvalid:Check the recommendation and reason, then try again.`,
      CATALOGUE_ILLUSTRATION_REVIEW_STALE: $localize`:@@catalogueIllustrationDecisionStale:The selected illustration changed. Reload this item before deciding.`,
      CATALOGUE_ILLUSTRATION_ITEM_CHANGED: $localize`:@@catalogueIllustrationDecisionFactsStale:The Catalogue facts changed. Reload and inspect the item again before deciding.`,
      CATALOGUE_ILLUSTRATION_COHORT_INCOMPLETE: $localize`:@@catalogueIllustrationCohortIncomplete:The complete series is not ready for publication yet.`,
      CATALOGUE_ILLUSTRATION_COHORT_NOT_READY: $localize`:@@catalogueIllustrationCohortNotReady:The cohort is not ready for publication yet.`,
      CATALOGUE_ILLUSTRATION_COHORT_STALE: $localize`:@@catalogueIllustrationCohortStale:The cohort changed. Reload its current readiness before publishing.`,
      CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE: $localize`:@@catalogueIllustrationItemPublicationStale:This model changed after you reviewed it. The current state has been reloaded; inspect it before publishing.`,
      CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED: $localize`:@@catalogueQuickPublishItemChanged:The model details changed after you chose “Save and publish”. Review them and start again.`,
      CATALOGUE_QUICK_PUBLISH_SELECTION_CHANGED: $localize`:@@catalogueQuickPublishSelectionChanged:The selected image changed during publishing. Review the current image before trying again.`,
      CATALOGUE_QUICK_PUBLISH_PUBLICATION_CHANGED: $localize`:@@catalogueQuickPublishPublicationChanged:The public image changed during publishing. Review the current result before trying again.`,
      CATALOGUE_QUICK_PUBLISH_VERIFICATION_FAILED: $localize`:@@catalogueQuickPublishVerificationFailed:The image was published, but we could not confirm that it loads in the Catalogue. Check it again after image storage is available.`,
      CATALOGUE_ILLUSTRATION_ITEM_NOT_READY: $localize`:@@catalogueIllustrationItemNotReady:This model is not ready for image publication. Review the blocking reason first.`,
      CATALOGUE_ILLUSTRATION_PUBLISH_FORBIDDEN: $localize`:@@catalogueIllustrationPublishForbidden:Only an Owner/Admin can change public Catalogue availability.`,
      CATALOGUE_ILLUSTRATION_CANDIDATE_INACTIVE: $localize`:@@catalogueIllustrationErrorInactive:This prototype candidate is no longer attached to an active Catalogue plan. Reload the review queue.`,
      CATALOGUE_MEDIA_SUBMISSION_LIMIT_REACHED: $localize`:@@catalogueMediaErrorLegacyLimit:This account has reached the Catalogue upload limit.`,
      CATALOGUE_MEDIA_ACTIVE_CANDIDATE_LIMIT_REACHED: $localize`:@@catalogueMediaErrorLimit:Too many image submissions are pending for this Catalogue entry.`,
      CATALOGUE_MEDIA_UPLOAD_ALREADY_FINALIZED: $localize`:@@catalogueMediaErrorAlreadyFinalized:The file was already submitted. Refresh to see the current candidate.`,
      CATALOGUE_MEDIA_UPLOAD_IDEMPOTENCY_CONFLICT: $localize`:@@catalogueMediaErrorUploadChanged:This upload was started with different file details. Choose the file again to start a different upload.`,
      CATALOGUE_MEDIA_TECHNICAL_RECHECK_R7_REQUIRED: $localize`:@@catalogueMediaErrorRecheckR7:Use the controlled recovery review for this candidate.`,
      CATALOGUE_MEDIA_TECHNICAL_RECHECK_PUBLICATION_CONFLICT: $localize`:@@catalogueMediaErrorRecheckLegacy:This image is linked to an earlier publication. Prepare a fresh candidate for a separate publication.`,
      CATALOGUE_MEDIA_TECHNICAL_RECHECK_FILE_MISMATCH: $localize`:@@catalogueMediaErrorRecheckFile:The stored image or previews could not be verified. Upload the checked file as a new candidate.`,
      MEDIA_FILE_TOO_LARGE: $localize`:@@catalogueMediaErrorTooLarge:This image is larger than 20 MiB.`,
      MEDIA_STORAGE_UNAVAILABLE: $localize`:@@catalogueMediaErrorStorage:Image storage is temporarily unavailable.`,
      REQUEST_INVALID: $localize`:@@catalogueMediaErrorInvalid:Check the image and rights evidence, then try again.`,
      CATALOGUE_MEDIA_UNAVAILABLE: $localize`:@@catalogueMediaErrorUnavailable:We could not complete the Catalogue image action. Try again.`,
    };
    return messages[code] ?? messages['CATALOGUE_MEDIA_UNAVAILABLE'];
  }
}
