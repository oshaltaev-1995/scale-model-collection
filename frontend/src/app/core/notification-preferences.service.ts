import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { NotificationType } from './notification.service';

export interface NotificationPreferences {
  item_comment_created: boolean;
  comment_reply_created: boolean;
  mention_created: boolean;
  email_delivery_enabled: boolean;
}

export type NotificationPreferenceKey = NotificationType | 'email_delivery';

@Injectable({ providedIn: 'root' })
export class NotificationPreferencesService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  get(): Observable<NotificationPreferences> {
    return this.http.get<NotificationPreferences>(`${this.apiBase}/notification-preferences`);
  }

  update(type: NotificationPreferenceKey, enabled: boolean): Observable<NotificationPreferences> {
    return this.http.put<NotificationPreferences>(
      `${this.apiBase}/notification-preferences/${encodeURIComponent(type)}`,
      { enabled },
    );
  }

  loadErrorMessage(error: unknown): string {
    if (
      error instanceof HttpErrorResponse &&
      error.error?.detail?.code === 'AUTH_SESSION_EXPIRED'
    ) {
      return $localize`:@@notificationPreferencesSessionExpired:Sign in again to manage notification settings.`;
    }
    return $localize`:@@notificationPreferencesLoadError:Unable to load notification settings.`;
  }

  updateErrorMessage(): string {
    return $localize`:@@notificationPreferencesUpdateError:Unable to save notification settings. Try again.`;
  }
}
