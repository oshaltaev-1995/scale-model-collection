import { HttpClient, HttpContext, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable, signal } from '@angular/core';
import { catchError, Observable, of, tap } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { IGNORE_SESSION_EXPIRY } from './auth-session.interceptor';
import { DiscussionReportReason } from './discussion-report.service';

export type ModerationQueueStatus = 'open' | 'resolved' | 'all';
export type ModerationOutcome = 'no_action' | 'content_removed';

export interface ModerationCapabilities {
  can_moderate_community: boolean;
}

export interface ModerationAuthor {
  handle: string;
  display_name: string;
}

export interface ModerationCurrentTarget {
  state: 'available' | 'unavailable' | 'moderation_removed';
  kind: 'root' | 'reply' | null;
  body: string | null;
  edited_at: string | null;
  author: ModerationAuthor | null;
  item_name: string | null;
  item_route: string | null;
}

export interface ModerationResolution {
  outcome: ModerationOutcome;
  note: string | null;
  created_at: string;
}

export interface ModerationReport {
  id: string;
  reason: DiscussionReportReason;
  details: string | null;
  reported_body_snapshot: string;
  reported_at: string;
  reporter_present: boolean;
  current_target: ModerationCurrentTarget;
  resolution: ModerationResolution | null;
  can_remove_content: boolean;
}

export interface ModerationReportPage {
  reports: ModerationReport[];
  page: number;
  page_size: number;
  total: number;
}

@Injectable({ providedIn: 'root' })
export class ModerationService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);
  readonly canModerate = signal(false);

  loadCapabilities(): Observable<ModerationCapabilities> {
    return this.http
      .get<ModerationCapabilities>(`${this.apiBase}/moderation/capabilities`, {
        context: new HttpContext().set(IGNORE_SESSION_EXPIRY, true),
      })
      .pipe(tap((value) => this.canModerate.set(value.can_moderate_community)));
  }

  refreshCapabilities(): void {
    this.loadCapabilities()
      .pipe(catchError(() => of({ can_moderate_community: false })))
      .subscribe((value) => this.canModerate.set(value.can_moderate_community));
  }

  reset(): void {
    this.canModerate.set(false);
  }

  list(status: ModerationQueueStatus, page = 1): Observable<ModerationReportPage> {
    return this.http.get<ModerationReportPage>(`${this.apiBase}/moderation/reports`, {
      params: new HttpParams().set('status', status).set('page', page).set('page_size', 25),
    });
  }

  detail(reportId: string): Observable<ModerationReport> {
    return this.http.get<ModerationReport>(
      `${this.apiBase}/moderation/reports/${encodeURIComponent(reportId)}`,
    );
  }

  resolve(
    reportId: string,
    outcome: ModerationOutcome,
    note: string | null,
  ): Observable<ModerationReport> {
    return this.http.post<ModerationReport>(
      `${this.apiBase}/moderation/reports/${encodeURIComponent(reportId)}/resolve`,
      { outcome, note },
    );
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : '';
    if (code === 'MODERATION_TARGET_NOT_ACTIONABLE') {
      return $localize`:@@moderationTargetNotActionable:The current content is no longer available for removal. Refresh the report and choose No action.`;
    }
    if (code === 'COMMUNITY_MODERATION_FORBIDDEN') {
      return $localize`:@@moderationForbidden:Moderation access is unavailable.`;
    }
    return $localize`:@@moderationRequestError:Unable to load or update moderation reports.`;
  }
}
