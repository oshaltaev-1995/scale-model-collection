import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type CatalogueMediaRightsBasis =
  'own_work' | 'licensed' | 'rights_holder_permission' | 'public_domain' | 'generated';
export type CatalogueMediaSubmissionRightsBasis = Exclude<CatalogueMediaRightsBasis, 'generated'>;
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
  review_reason: string | null;
  reviewed_at: string | null;
  duplicate_of_id: string | null;
  is_primary: boolean;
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

export interface CatalogueMediaUploadIntent {
  submission: CatalogueMediaSubmission;
  upload: {
    url: string;
    fields: Record<string, string>;
    expires_at: string;
    maximum_bytes: number;
  };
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

  createUploadIntent(
    catalogueItemId: string,
    filename: string,
    mediaType: string,
    viewType: string | null,
  ): Observable<CatalogueMediaUploadIntent> {
    return this.http.post<CatalogueMediaUploadIntent>(
      `${this.apiBase}/catalogue/media/items/${catalogueItemId}/upload-intent`,
      { filename, media_type: mediaType, view_type: viewType },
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

  listMine(): Observable<CatalogueMediaPage> {
    return this.http.get<CatalogueMediaPage>(`${this.apiBase}/catalogue/media/submissions`);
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

  approve(row: CatalogueMediaSubmission, reason: string): Observable<CatalogueMediaSubmission> {
    return this.http.post<CatalogueMediaSubmission>(
      `${this.apiBase}/catalogue/review/media/${row.id}/approve`,
      { review_fingerprint: row.review_fingerprint, reason },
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
      CATALOGUE_ILLUSTRATION_CANDIDATE_INACTIVE: $localize`:@@catalogueIllustrationErrorInactive:This prototype candidate is no longer attached to an active Catalogue plan. Reload the review queue.`,
      CATALOGUE_MEDIA_SUBMISSION_LIMIT_REACHED: $localize`:@@catalogueMediaErrorLimit:Too many image submissions are pending for this Catalogue entry.`,
      MEDIA_FILE_TOO_LARGE: $localize`:@@catalogueMediaErrorTooLarge:This image is larger than 20 MiB.`,
      MEDIA_STORAGE_UNAVAILABLE: $localize`:@@catalogueMediaErrorStorage:Image storage is temporarily unavailable.`,
      REQUEST_INVALID: $localize`:@@catalogueMediaErrorInvalid:Check the image and rights evidence, then try again.`,
      CATALOGUE_MEDIA_UNAVAILABLE: $localize`:@@catalogueMediaErrorUnavailable:We could not complete the Catalogue image action. Try again.`,
    };
    return messages[code] ?? messages['CATALOGUE_MEDIA_UNAVAILABLE'];
  }
}
