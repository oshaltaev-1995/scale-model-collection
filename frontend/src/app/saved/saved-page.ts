import { DatePipe } from '@angular/common';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { catchError, map, of, switchMap, tap } from 'rxjs';

import {
  SavedContentService,
  SavedEntry,
  SavedFilter,
  SavedPageResponse,
} from '../core/saved-content.service';

@Component({
  imports: [DatePipe, RouterLink],
  selector: 'app-saved-page',
  styleUrl: './saved-page.scss',
  templateUrl: './saved-page.html',
})
export class SavedPage implements OnInit {
  private readonly saved = inject(SavedContentService);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly result = signal<SavedPageResponse | null>(null);
  protected readonly filter = signal<SavedFilter>('all');
  protected readonly loading = signal(true);
  protected readonly removing = signal<ReadonlySet<string>>(new Set());
  protected readonly error = signal('');
  protected readonly status = signal('');

  ngOnInit(): void {
    this.route.queryParamMap
      .pipe(
        map((query) => ({
          kind: this.kind(query.get('kind')),
          page: this.page(query.get('page')),
        })),
        tap(({ kind }) => {
          this.filter.set(kind);
          this.loading.set(true);
          this.error.set('');
        }),
        switchMap(({ kind, page }) =>
          this.saved.list(kind, page).pipe(
            map((result) => ({ result, error: null as unknown })),
            catchError((error: unknown) => of({ result: null, error })),
          ),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(({ result, error }) => {
        this.loading.set(false);
        if (result) this.result.set(result);
        else this.error.set(this.saved.errorMessage(error));
      });
  }

  protected remove(entry: SavedEntry): void {
    if (this.removing().has(entry.saved_id)) return;
    this.removing.update((current) => new Set(current).add(entry.saved_id));
    this.error.set('');
    this.status.set('');
    this.saved
      .remove(entry.saved_id)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: () => {
          this.finishRemove(entry.saved_id);
          this.status.set($localize`:@@savedRemoved:The content was removed from Saved.`);
          this.reload();
        },
        error: (error: unknown) => {
          this.finishRemove(entry.saved_id);
          this.error.set(this.saved.errorMessage(error));
        },
      });
  }

  protected image(entry: SavedEntry): string | null {
    return entry.item?.catalogue?.primary_image?.url ?? null;
  }

  protected imageAlt(entry: SavedEntry): string {
    return entry.item?.catalogue?.primary_image?.alt_text ?? entry.item?.name ?? '';
  }

  protected isPrototype(entry: SavedEntry): boolean {
    return entry.item?.catalogue?.primary_image?.content_kind === 'prototype_illustration';
  }

  private reload(): void {
    const page = this.result()?.page ?? 1;
    this.saved
      .list(this.filter(), page)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (result) => this.result.set(result),
        error: (error: unknown) => this.error.set(this.saved.errorMessage(error)),
      });
  }

  private finishRemove(savedId: string): void {
    this.removing.update((current) => {
      const next = new Set(current);
      next.delete(savedId);
      return next;
    });
  }

  private kind(value: string | null): SavedFilter {
    return value === 'collection' || value === 'item' ? value : 'all';
  }

  private page(value: string | null): number {
    const page = Number(value ?? '1');
    return Number.isInteger(page) && page > 0 ? page : 1;
  }
}
