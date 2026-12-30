import { HttpClient, HttpContext, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable, signal } from '@angular/core';
import { catchError, Observable, of, tap } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { IGNORE_SESSION_EXPIRY } from './auth-session.interceptor';

export type NotificationType =
  | 'item_comment_created'
  | 'comment_reply_created'
  | 'mention_created'
  | 'community_post_comment_created'
  | 'community_comment_reply_created';

export interface NotificationActor {
  handle: string;
  display_name: string;
}

export interface NotificationSource {
  item_name: string | null;
  post_id: string | null;
  route: string;
}

export interface AvailableNotification {
  kind: 'notification';
  id: string;
  notification_type: NotificationType;
  actor: NotificationActor;
  source: NotificationSource;
  created_at: string;
  read_at: string | null;
  is_read: boolean;
}

export interface UnavailableNotification {
  kind: 'unavailable';
  id: string;
  created_at: string;
  read_at: string | null;
  is_read: boolean;
}

export type NotificationEntry = AvailableNotification | UnavailableNotification;

export interface NotificationPageResponse {
  notifications: NotificationEntry[];
  page: number;
  page_size: number;
  total: number;
}

interface UnreadCountResponse {
  unread_count: number;
}

interface MarkReadResponse {
  notification_id: string;
  is_read: true;
  read_at: string;
}

interface MarkAllReadResponse {
  marked_read: number;
  unread_count: 0;
}

@Injectable({ providedIn: 'root' })
export class NotificationService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);
  readonly unreadCount = signal(0);

  list(page = 1): Observable<NotificationPageResponse> {
    return this.http.get<NotificationPageResponse>(`${this.apiBase}/notifications`, {
      params: new HttpParams().set('page', page).set('page_size', 20),
    });
  }

  private badgeRequest = 0;
  loadUnreadCount(): void {
    const current = ++this.badgeRequest;
    this.http
      .get<UnreadCountResponse>(`${this.apiBase}/notifications/unread-count`, {
        context: new HttpContext().set(IGNORE_SESSION_EXPIRY, true),
      })
      .pipe(catchError(() => of({ unread_count: 0 })))
      .subscribe((response) => {
        if (current === this.badgeRequest) this.unreadCount.set(response.unread_count);
      });
  }

  reset(): void {
    ++this.badgeRequest;
    this.unreadCount.set(0);
  }

  markRead(notificationId: string): Observable<MarkReadResponse> {
    return this.http
      .put<MarkReadResponse>(
        `${this.apiBase}/notifications/${encodeURIComponent(notificationId)}/read`,
        {},
      )
      .pipe(tap(() => this.unreadCount.update((count) => Math.max(0, count - 1))));
  }

  markAllRead(): Observable<MarkAllReadResponse> {
    return this.http
      .put<MarkAllReadResponse>(`${this.apiBase}/notifications/read-all`, {})
      .pipe(tap(() => this.unreadCount.set(0)));
  }

  errorMessage(error: unknown): string {
    if (
      error instanceof HttpErrorResponse &&
      error.error?.detail?.code === 'AUTH_SESSION_EXPIRED'
    ) {
      return $localize`:@@notificationsSessionExpired:Sign in again to view notifications.`;
    }
    return $localize`:@@notificationsLoadError:Unable to load notifications.`;
  }

  mutationErrorMessage(): string {
    return $localize`:@@notificationsUpdateError:Unable to update notifications. Try again.`;
  }
}
