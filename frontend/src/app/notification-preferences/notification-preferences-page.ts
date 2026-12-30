import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import {
  NotificationPreferences,
  NotificationPreferenceKey,
  NotificationPreferencesService,
} from '../core/notification-preferences.service';

import { AccountNav } from '../ui/account-nav';
import { InfoDisclosure } from '../ui/info-disclosure';

@Component({
  imports: [AccountNav, InfoDisclosure],
  selector: 'app-notification-preferences-page',
  styleUrl: './notification-preferences-page.scss',
  templateUrl: './notification-preferences-page.html',
})
export class NotificationPreferencesPage implements OnInit {
  private readonly api = inject(NotificationPreferencesService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly preferences = signal<NotificationPreferences | null>(null);
  protected readonly loading = signal(true);
  protected readonly pending = signal<NotificationPreferenceKey | null>(null);
  protected readonly error = signal('');
  protected readonly status = signal('');

  ngOnInit(): void {
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.error.set('');
    this.api
      .get()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (preferences) => {
          this.preferences.set(preferences);
          this.loading.set(false);
        },
        error: (reason: unknown) => {
          this.loading.set(false);
          this.error.set(this.api.loadErrorMessage(reason));
        },
      });
  }

  protected setPreference(type: NotificationPreferenceKey, event: Event): void {
    if (this.pending() !== null) return;
    const control = event.target as HTMLInputElement;
    const enabled = control.checked;
    this.pending.set(type);
    this.error.set('');
    this.status.set('');
    this.api
      .update(type, enabled)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (preferences) => {
          this.preferences.set(preferences);
          this.pending.set(null);
          this.status.set($localize`:@@notificationPreferencesSaved:Notification settings saved.`);
        },
        error: () => {
          this.pending.set(null);
          control.checked = !enabled;
          this.error.set(this.api.updateErrorMessage());
        },
      });
  }
}
