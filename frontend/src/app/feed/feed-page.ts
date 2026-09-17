import { DatePipe } from '@angular/common';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { map, Observable } from 'rxjs';

import { FeedItem, FeedService } from '../core/feed.service';
import { SavedContentService } from '../core/saved-content.service';

@Component({
  imports: [DatePipe, RouterLink],
  selector: 'app-feed-page',
  styleUrl: './feed-page.scss',
  templateUrl: './feed-page.html',
})
export class FeedPage implements OnInit {
  private readonly feed = inject(FeedService);
  private readonly saved = inject(SavedContentService);
  private readonly destroyRef = inject(DestroyRef);
  private requestGeneration = 0;

  protected readonly items = signal<FeedItem[]>([]);
  protected readonly nextCursor = signal<string | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadingMore = signal(false);
  protected readonly error = signal('');
  protected readonly paginationError = signal('');
  protected readonly reactionError = signal('');
  protected readonly savedError = signal('');
  protected readonly pendingReactions = signal<ReadonlySet<string>>(new Set());
  protected readonly pendingSaves = signal<ReadonlySet<string>>(new Set());

  ngOnInit(): void {
    this.loadInitial();
  }

  protected retry(): void {
    this.loadInitial();
  }

  protected loadMore(): void {
    const cursor = this.nextCursor();
    if (!cursor || this.loadingMore()) return;
    this.loadingMore.set(true);
    this.paginationError.set('');
    this.load(cursor, true);
  }

  protected toggleLike(item: FeedItem): void {
    if (this.pendingReactions().has(item.activity_id)) return;
    this.reactionError.set('');
    this.pendingReactions.update((current) => new Set(current).add(item.activity_id));
    const request = item.viewer_liked
      ? this.feed.unlike(item.activity_id)
      : this.feed.like(item.activity_id);
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (result) => {
        this.items.update((items) =>
          items.map((current) =>
            current.activity_id === result.activity_id
              ? {
                  ...current,
                  like_count: result.like_count,
                  viewer_liked: result.viewer_liked,
                }
              : current,
          ),
        );
        this.finishReaction(item.activity_id);
      },
      error: (reason: unknown) => {
        this.reactionError.set(this.feed.reactionErrorMessage(reason));
        this.finishReaction(item.activity_id);
        if (this.feed.reactionUnavailable(reason)) this.loadInitial();
      },
    });
  }

  protected reactionPending(activityId: string): boolean {
    return this.pendingReactions().has(activityId);
  }

  protected toggleSaved(item: FeedItem): void {
    const target = item.save_target;
    if (!target || this.pendingSaves().has(item.activity_id)) return;
    this.savedError.set('');
    this.pendingSaves.update((current) => new Set(current).add(item.activity_id));
    const request: Observable<string | null> | null =
      target.viewer_saved && target.saved_id
        ? this.saved.remove(target.saved_id).pipe(map(() => null))
        : target.kind === 'collection' && target.collection_slug
          ? this.saved
              .saveCollection(item.actor.handle, target.collection_slug)
              .pipe(map((result) => result.saved_id))
          : target.kind === 'item' && target.public_item_id
            ? this.saved
                .saveItem(item.actor.handle, target.public_item_id)
                .pipe(map((result) => result.saved_id))
            : null;
    if (!request) {
      this.finishSave(item.activity_id);
      return;
    }
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (savedId) => {
        this.items.update((items) =>
          items.map((current) => {
            if (current.activity_id !== item.activity_id || !current.save_target) return current;
            return {
              ...current,
              save_target: {
                ...current.save_target,
                viewer_saved: !target.viewer_saved,
                saved_id: savedId,
              },
            };
          }),
        );
        this.finishSave(item.activity_id);
      },
      error: (reason: unknown) => {
        this.savedError.set(this.saved.errorMessage(reason));
        this.finishSave(item.activity_id);
        if (this.saved.targetUnavailable(reason)) this.loadInitial();
      },
    });
  }

  protected savePending(activityId: string): boolean {
    return this.pendingSaves().has(activityId);
  }

  protected granularity(item: FeedItem): string {
    const value = item.subject.catalogue?.primary_image?.prototype_granularity;
    if (value === 'exact_modification') return $localize`:@@exactPrototype:Exact prototype`;
    if (value === 'base_vehicle') return $localize`:@@baseVehicle:Base vehicle`;
    if (value === 'vehicle_family') return $localize`:@@vehicleFamily:Vehicle family`;
    return '';
  }

  private loadInitial(): void {
    this.requestGeneration += 1;
    this.items.set([]);
    this.nextCursor.set(null);
    this.error.set('');
    this.paginationError.set('');
    this.loading.set(true);
    this.loadingMore.set(false);
    this.load(null, false);
  }

  private load(cursor: string | null, append: boolean): void {
    const generation = this.requestGeneration;
    this.feed
      .list(cursor)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (result) => {
          if (generation !== this.requestGeneration) return;
          this.items.update((current) => (append ? [...current, ...result.items] : result.items));
          this.nextCursor.set(result.next_cursor);
          this.loading.set(false);
          this.loadingMore.set(false);
        },
        error: (reason: unknown) => {
          if (generation !== this.requestGeneration) return;
          const message = this.feed.errorMessage(reason);
          if (append) this.paginationError.set(message);
          else this.error.set(message);
          this.loading.set(false);
          this.loadingMore.set(false);
        },
      });
  }

  private finishReaction(activityId: string): void {
    this.pendingReactions.update((current) => {
      const next = new Set(current);
      next.delete(activityId);
      return next;
    });
  }

  private finishSave(activityId: string): void {
    this.pendingSaves.update((current) => {
      const next = new Set(current);
      next.delete(activityId);
      return next;
    });
  }
}
