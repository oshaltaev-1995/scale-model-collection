import { DatePipe } from '@angular/common';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';

import { FeedItem, FeedService } from '../core/feed.service';

@Component({
  imports: [DatePipe, RouterLink],
  selector: 'app-feed-page',
  styleUrl: './feed-page.scss',
  templateUrl: './feed-page.html',
})
export class FeedPage implements OnInit {
  private readonly feed = inject(FeedService);
  private readonly destroyRef = inject(DestroyRef);
  private requestGeneration = 0;

  protected readonly items = signal<FeedItem[]>([]);
  protected readonly nextCursor = signal<string | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadingMore = signal(false);
  protected readonly error = signal('');
  protected readonly paginationError = signal('');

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
}
