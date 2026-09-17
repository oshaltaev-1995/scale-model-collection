import { DatePipe } from '@angular/common';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';

import { NotificationEntry, NotificationService } from '../core/notification.service';

@Component({
  imports: [DatePipe, RouterLink],
  selector: 'app-notifications-page',
  styleUrl: './notifications-page.scss',
  templateUrl: './notifications-page.html',
})
export class NotificationsPage implements OnInit {
  private readonly notifications = inject(NotificationService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly router = inject(Router);

  protected readonly entries = signal<NotificationEntry[]>([]);
  protected readonly total = signal(0);
  protected readonly page = signal(0);
  protected readonly loading = signal(true);
  protected readonly loadingMore = signal(false);
  protected readonly markingAll = signal(false);
  protected readonly marking = signal<ReadonlySet<string>>(new Set());
  protected readonly error = signal('');
  protected readonly status = signal('');
  protected readonly unreadCount = this.notifications.unreadCount;

  ngOnInit(): void {
    this.load(1, false);
  }

  protected hasMore(): boolean {
    return this.entries().length < this.total();
  }

  protected loadMore(): void {
    if (this.loadingMore() || !this.hasMore()) return;
    this.load(this.page() + 1, true);
  }

  protected open(event: MouseEvent, entry: NotificationEntry): void {
    if (entry.kind !== 'notification' || entry.is_read) return;
    event.preventDefault();
    this.markRead(entry, entry.source.route);
  }

  protected markRead(entry: NotificationEntry, destination?: string): void {
    if (entry.is_read || this.marking().has(entry.id)) return;
    this.marking.update((current) => new Set(current).add(entry.id));
    this.error.set('');
    this.notifications
      .markRead(entry.id)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (result) => {
          this.entries.update((current) =>
            current.map((candidate) =>
              candidate.id === entry.id
                ? { ...candidate, is_read: true, read_at: result.read_at }
                : candidate,
            ),
          );
          this.finishMark(entry.id);
          if (destination) void this.router.navigateByUrl(destination);
        },
        error: () => {
          this.finishMark(entry.id);
          this.error.set(this.notifications.mutationErrorMessage());
          if (destination) void this.router.navigateByUrl(destination);
        },
      });
  }

  protected markAllRead(): void {
    if (this.markingAll() || this.unreadCount() === 0) return;
    this.markingAll.set(true);
    this.error.set('');
    this.status.set('');
    this.notifications
      .markAllRead()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          const timestamp = new Date().toISOString();
          this.entries.update((current) =>
            current.map((entry) =>
              entry.kind === 'notification' && !entry.is_read
                ? { ...entry, is_read: true, read_at: timestamp }
                : entry,
            ),
          );
          this.markingAll.set(false);
          this.status.set(
            $localize`:@@notificationsMarkedAll:All available notifications are read.`,
          );
        },
        error: () => {
          this.markingAll.set(false);
          this.error.set(this.notifications.mutationErrorMessage());
        },
      });
  }

  private load(page: number, append: boolean): void {
    if (append) this.loadingMore.set(true);
    else this.loading.set(true);
    this.error.set('');
    this.notifications
      .list(page)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (result) => {
          this.entries.update((current) =>
            append ? [...current, ...result.notifications] : result.notifications,
          );
          this.total.set(result.total);
          this.page.set(result.page);
          this.loading.set(false);
          this.loadingMore.set(false);
          this.notifications.loadUnreadCount();
        },
        error: (reason: unknown) => {
          this.loading.set(false);
          this.loadingMore.set(false);
          this.error.set(this.notifications.errorMessage(reason));
        },
      });
  }

  private finishMark(id: string): void {
    this.marking.update((current) => {
      const next = new Set(current);
      next.delete(id);
      return next;
    });
  }
}
