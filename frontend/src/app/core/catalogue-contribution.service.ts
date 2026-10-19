import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type CatalogueContributionType = 'missing_item' | 'missing_series' | 'correction';
export type CatalogueContributionStatus = 'pending' | 'approved' | 'rejected' | 'withdrawn';

export interface LikelyCatalogueMatch {
  id: string;
  manufacturer: string;
  name: string;
  scale: string | null;
  article_number: string | null;
  issue_number: string | null;
}

export interface CatalogueContribution {
  id: string;
  contributor_user_id: string;
  contribution_type: CatalogueContributionType;
  target_catalogue_item_id: string | null;
  proposed: Record<string, unknown>;
  target_snapshot: Record<string, unknown> | null;
  explanation: string;
  evidence_url: string | null;
  evidence_reference: string | null;
  status: CatalogueContributionStatus;
  reviewer_user_id: string | null;
  reviewed_at: string | null;
  review_note: string | null;
  resulting_catalogue_item_id: string | null;
  created_at: string;
  updated_at: string;
  likely_matches: LikelyCatalogueMatch[];
}

export interface CatalogueContributionPage {
  items: CatalogueContribution[];
  page: number;
  page_size: number;
  total: number;
}

export interface MissingItemContributionInput {
  contribution_type: 'missing_item';
  proposed: {
    manufacturer_name: string;
    name: string;
    brand_name?: string;
    series_name?: string;
    scale_denominator?: number;
    article_number?: string;
    issue_number?: string;
    prototype_model?: string;
    colour_name?: string;
    release_date?: string;
    alias?: string;
    variant_description?: string;
  };
  explanation: string;
  evidence_url?: string;
  evidence_reference?: string;
}

export interface CorrectionContributionInput {
  contribution_type: 'correction';
  target_catalogue_item_id: string;
  proposed: Record<string, string | number>;
  explanation: string;
  evidence_url?: string;
  evidence_reference?: string;
}

export interface MissingSeriesContributionInput {
  contribution_type: 'missing_series';
  proposed: {
    manufacturer_name: string;
    series_name: string;
  };
  explanation: string;
  evidence_url?: string;
  evidence_reference?: string;
}

@Injectable({ providedIn: 'root' })
export class CatalogueContributionService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  create(
    input:
      MissingItemContributionInput | MissingSeriesContributionInput | CorrectionContributionInput,
  ): Observable<CatalogueContribution> {
    return this.http.post<CatalogueContribution>(`${this.apiBase}/catalogue-contributions`, input);
  }

  listMine(): Observable<CatalogueContributionPage> {
    return this.http.get<CatalogueContributionPage>(`${this.apiBase}/catalogue-contributions`);
  }

  withdraw(id: string): Observable<CatalogueContribution> {
    return this.http.post<CatalogueContribution>(
      `${this.apiBase}/catalogue-contributions/${id}/withdraw`,
      {},
    );
  }

  listPending(): Observable<CatalogueContributionPage> {
    return this.http.get<CatalogueContributionPage>(
      `${this.apiBase}/catalogue-contribution-reviews`,
    );
  }

  getForReview(id: string): Observable<CatalogueContribution> {
    return this.http.get<CatalogueContribution>(
      `${this.apiBase}/catalogue-contribution-reviews/${id}`,
    );
  }

  approve(id: string, reviewNote?: string): Observable<CatalogueContribution> {
    return this.http.post<CatalogueContribution>(
      `${this.apiBase}/catalogue-contribution-reviews/${id}/approve`,
      { review_note: reviewNote || null },
    );
  }

  reject(id: string, reviewNote: string): Observable<CatalogueContribution> {
    return this.http.post<CatalogueContribution>(
      `${this.apiBase}/catalogue-contribution-reviews/${id}/reject`,
      { review_note: reviewNote },
    );
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'CATALOGUE_CONTRIBUTION_UNAVAILABLE';
    const messages: Record<string, string> = {
      CATALOGUE_CONTRIBUTION_STALE: $localize`:@@contributionErrorStale:The Catalogue entry changed after this proposal was submitted. Review it again before approval.`,
      CATALOGUE_CONTRIBUTION_DUPLICATE: $localize`:@@contributionErrorDuplicate:An identical Catalogue entry already exists.`,
      CATALOGUE_CONTRIBUTION_NOT_PENDING: $localize`:@@contributionErrorNotPending:This proposal is no longer pending.`,
      CATALOGUE_CONTRIBUTION_SERIES_REQUIRED: $localize`:@@contributionErrorSeriesRequired:Choose a Series when changing the manufacturer of an entry that belongs to a Series.`,
      CATALOGUE_CONTRIBUTION_TARGET_MERGED: $localize`:@@contributionErrorTargetMerged:This Catalogue record was consolidated. Review the proposal against the canonical record before approving it.`,
      CATALOGUE_REVIEW_FORBIDDEN: $localize`:@@contributionErrorForbidden:You do not have permission to review Catalogue proposals.`,
      REQUEST_INVALID: $localize`:@@contributionErrorInvalid:Check the proposed fields and evidence, then try again.`,
      CATALOGUE_CONTRIBUTION_UNAVAILABLE: $localize`:@@contributionErrorUnavailable:We could not complete the Catalogue proposal action. Try again.`,
    };
    return messages[code] ?? messages['CATALOGUE_CONTRIBUTION_UNAVAILABLE'];
  }
}
