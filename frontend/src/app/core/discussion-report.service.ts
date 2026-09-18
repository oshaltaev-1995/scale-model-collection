import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type DiscussionReportReason =
  | 'spam'
  | 'harassment_or_abuse'
  | 'hate_or_discrimination'
  | 'privacy_or_personal_information'
  | 'other';

export interface DiscussionReportState {
  reported_comment_ids: string[];
}

export interface DiscussionReportResult {
  reported: true;
}

@Injectable({ providedIn: 'root' })
export class DiscussionReportService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  state(commentIds: string[]): Observable<DiscussionReportState> {
    let params = new HttpParams();
    for (const commentId of commentIds) params = params.append('comment_ids', commentId);
    return this.http.get<DiscussionReportState>(`${this.apiBase}/discussion-reports/state`, {
      params,
    });
  }

  create(
    commentId: string,
    reason: DiscussionReportReason,
    details: string | null,
  ): Observable<DiscussionReportResult> {
    return this.http.post<DiscussionReportResult>(
      `${this.apiBase}/comments/${encodeURIComponent(commentId)}/reports`,
      { reason, details },
    );
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : 'DISCUSSION_REPORT_UNAVAILABLE';
    const messages: Record<string, string> = {
      DISCUSSION_REPORT_INVALID: $localize`:@@reportInvalid:Check the report details and try again.`,
      DISCUSSION_REPORT_SELF_NOT_ALLOWED: $localize`:@@reportSelfNotAllowed:You cannot report your own comment.`,
      AUTH_SESSION_EXPIRED: $localize`:@@reportSessionExpired:Your session expired. Sign in and try again.`,
      AUTH_CSRF_INVALID: $localize`:@@errorCsrf:Your security token expired. Refresh and try again.`,
      PUBLIC_RESOURCE_NOT_FOUND: $localize`:@@reportTargetUnavailable:This comment is no longer available to report.`,
      RATE_LIMITED: $localize`:@@reportRateLimited:Too many recent reports. Wait a little and try again.`,
      DISCUSSION_REPORT_UNAVAILABLE: $localize`:@@reportSubmitError:Unable to submit report. Try again.`,
    };
    return messages[code] ?? messages['DISCUSSION_REPORT_UNAVAILABLE'];
  }
}
