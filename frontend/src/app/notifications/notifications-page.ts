import { DatePipe, Location } from '@angular/common';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink, UrlTree } from '@angular/router';
import { Subscription } from 'rxjs';

import { AuthService } from '../core/auth.service';
import {
  NotificationEntry,
  NotificationService,
  NotificationType,
} from '../core/notification.service';
import {
  NotificationsReturnContext,
  SocialJourneyContextService,
} from '../core/social-journey-context.service';

@Component({
  imports: [DatePipe, RouterLink],
  selector: 'app-notifications-page',
  styleUrl: './notifications-page.scss',
  templateUrl: './notifications-page.html',
})
export class NotificationsPage implements OnInit {
  private readonly notifications = inject(NotificationService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly location = inject(Location);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly auth = inject(AuthService);
  private readonly returnContexts = inject(SocialJourneyContextService);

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
  private readonly pendingDestinations = new Map<string, UrlTree>();
  private readonly returnKeys = new Map<string, string>();
  private request?: Subscription;
  private generation = 0;
  private visit = 0;
  private accountId = '';
  private restoreContext: NotificationsReturnContext | null = null;
  private restorePages = 1;

  ngOnInit(): void {
    this.accountId = this.auth.user()?.id ?? '';
    this.destroyRef.onDestroy(() => {
      this.generation += 1;
      this.visit += 1;
      this.request?.unsubscribe();
    });
    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((query) => {
      this.generation += 1;
      this.visit += 1;
      this.request?.unsubscribe();
      const key = query.get('socialReturn');
      const context =
        key && this.accountId && this.returnContexts.validKey(key)
          ? this.returnContexts.read(key, this.accountId)
          : null;
      this.restoreContext = context?.source === 'notifications' ? context : null;
      this.restorePages = this.restoreContext?.pagesLoaded ?? 1;
      this.entries.set([]);
      this.total.set(0);
      this.page.set(0);
      this.error.set('');
      this.load(1, false, this.restorePages, this.generation);
    });
  }

  protected hasMore(): boolean {
    return this.entries().length < this.total();
  }

  protected loadMore(): void {
    if (this.loadingMore() || !this.hasMore()) return;
    this.load(this.page() + 1, true);
  }

  protected open(event: MouseEvent, entry: NotificationEntry): void {
    if (entry.kind !== 'notification') return;
    if (!isSameContextNavigation(event)) {
      if (!entry.is_read) this.markRead(entry);
      return;
    }
    event.preventDefault();
    const destination = this.sourceUrl(entry, true);
    if (entry.is_read) {
      void this.router.navigateByUrl(destination);
      return;
    }
    this.markRead(entry, destination);
  }

  protected sourceHref(entry: NotificationEntry): string {
    if (entry.kind !== 'notification') return '';
    return this.location.prepareExternalUrl(this.router.serializeUrl(this.sourceUrl(entry, false)));
  }

  protected retry(): void {
    this.generation += 1;
    this.request?.unsubscribe();
    this.entries.set([]);
    this.total.set(0);
    this.page.set(0);
    this.load(1, false, this.restorePages, this.generation);
  }

  protected markRead(entry: NotificationEntry, destination?: UrlTree): void {
    if (entry.is_read) return;
    if (destination) this.pendingDestinations.set(entry.id, destination);
    if (this.marking().has(entry.id)) return;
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
          this.navigateToPendingDestination(entry.id);
        },
        error: () => {
          this.finishMark(entry.id);
          this.error.set(this.notifications.mutationErrorMessage());
          this.navigateToPendingDestination(entry.id);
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

  protected actionLabel(type: NotificationType): string {
    switch (type) {
      case 'item_comment_created':
        return $localize`:@@notificationItemCommentAction:commented on your item`;
      case 'comment_reply_created':
        return $localize`:@@notificationCommentReplyAction:replied to your comment`;
      case 'mention_created':
        return $localize`:@@notificationMentionAction:mentioned you`;
      case 'community_post_comment_created':
        return $localize`:@@notificationCommunityCommentAction:commented on your Community post`;
      case 'community_comment_reply_created':
        return $localize`:@@notificationCommunityReplyAction:replied to your Community comment`;
    }
  }

  private load(
    page: number,
    append: boolean,
    restoreThrough = page,
    generation = this.generation,
  ): void {
    const visit = this.visit;
    const accountId = this.accountId;
    if (append) this.loadingMore.set(true);
    else this.loading.set(true);
    this.error.set('');
    this.request = this.notifications
      .list(page)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (result) => {
          if (
            generation !== this.generation ||
            visit !== this.visit ||
            accountId !== this.accountId
          )
            return;
          this.entries.update((current) =>
            append ? [...current, ...result.notifications] : result.notifications,
          );
          this.total.set(result.total);
          this.page.set(result.page);
          this.loading.set(false);
          this.loadingMore.set(false);
          this.notifications.loadUnreadCount();
          if (result.page < restoreThrough && this.entries().length < result.total) {
            this.load(result.page + 1, true, restoreThrough, generation);
          } else {
            this.finishReturnRestore(generation, visit, accountId);
          }
        },
        error: (reason: unknown) => {
          if (
            generation !== this.generation ||
            visit !== this.visit ||
            accountId !== this.accountId
          )
            return;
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

  private navigateToPendingDestination(id: string): void {
    const destination = this.pendingDestinations.get(id);
    this.pendingDestinations.delete(id);
    if (destination) void this.router.navigateByUrl(destination);
  }

  private sourceUrl(
    entry: Extract<NotificationEntry, { kind: 'notification' }>,
    remember: boolean,
  ): UrlTree {
    const destination = this.router.parseUrl(entry.source.route);
    if (!remember || !this.accountId) return destination;
    let key = this.returnKeys.get(entry.id);
    if (!key) {
      key = this.returnContexts.createKey();
      this.returnKeys.set(entry.id, key);
    }
    this.returnContexts.save(key, {
      version: 1,
      userId: this.accountId,
      savedAt: Date.now(),
      source: 'notifications',
      pagesLoaded: Math.max(1, Math.min(this.page(), 5)),
      scrollY: window.scrollY,
      focusId: entry.id,
    });
    const origin = this.router.createUrlTree([], {
      relativeTo: this.route,
      queryParams: { socialReturn: key },
      queryParamsHandling: 'merge',
    });
    this.location.replaceState(this.router.serializeUrl(origin));
    destination.queryParams = { ...destination.queryParams, socialReturn: key };
    return destination;
  }

  private finishReturnRestore(generation: number, visit: number, accountId: string): void {
    const context = this.restoreContext;
    this.restoreContext = null;
    if (!context) return;
    requestAnimationFrame(() => {
      if (generation !== this.generation || visit !== this.visit || accountId !== this.accountId)
        return;
      const target = document.querySelector<HTMLElement>(
        `[data-notification="${CSS.escape(context.focusId)}"] .source-link`,
      );
      if (target) {
        target.focus({ preventScroll: true });
        window.scrollTo({ top: context.scrollY, behavior: 'auto' });
      } else {
        document.querySelector<HTMLElement>('#notifications-heading')?.focus();
      }
    });
  }
}

function isSameContextNavigation(event: MouseEvent): boolean {
  return event.button === 0 && !event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey;
}
