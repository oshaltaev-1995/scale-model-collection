import { Title } from '@angular/platform-browser';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { finalize, map, Observable, of, switchMap } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { localizedCountNoun } from '../core/localized-count';
import {
  PublicCollectionItem,
  PublicCollectionPage as PublicCollectionProjection,
  PublicCollectionService,
} from '../core/public-collection.service';
import { SavedContentService, SavedState } from '../core/saved-content.service';
import { SavedReturnLink } from '../ui/saved-return-link';

@Component({
  imports: [RouterLink, SavedReturnLink],
  selector: 'app-public-collection-page',
  styleUrl: './public-collection-page.scss',
  templateUrl: './public-collection-page.html',
})
export class PublicCollectionPage implements OnInit {
  private readonly api = inject(PublicCollectionService);
  private readonly route = inject(ActivatedRoute);
  private readonly title = inject(Title);
  private readonly auth = inject(AuthService);
  private readonly saved = inject(SavedContentService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly collection = signal<PublicCollectionProjection | null>(null);
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');
  protected readonly savedState = signal<SavedState | null>(null);
  protected readonly savePending = signal(false);
  protected readonly saveMessage = signal('');

  protected itemCountNoun(count: number): string {
    return localizedCountNoun(count, 'item');
  }

  ngOnInit(): void {
    this.route.queryParamMap.subscribe((params) => this.load(Number(params.get('page') ?? '1')));
  }

  protected load(page: number): void {
    const handle = this.route.snapshot.paramMap.get('handle') ?? '';
    const slug = this.route.snapshot.paramMap.get('collectionSlug') ?? '';
    this.loading.set(true);
    this.notFound.set(false);
    this.error.set('');
    this.api
      .getCollection(handle, slug, Number.isFinite(page) && page > 0 ? page : 1)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (collection) => {
          this.collection.set(collection);
          this.title.setTitle(`${collection.name} — ${collection.owner.display_name}`);
          this.loadSavedState(collection);
        },
        error: (reason) => {
          if (this.api.isNotFound(reason)) this.notFound.set(true);
          else
            this.error.set(
              $localize`:@@publicCollectionLoadError:This public collection could not be loaded.`,
            );
        },
      });
  }

  protected toggleSaved(): void {
    const current = this.collection();
    const state = this.savedState();
    if (!current || !state?.can_save || this.savePending()) return;
    this.savePending.set(true);
    this.saveMessage.set('');
    const request: Observable<string | null> =
      state.viewer_saved && state.saved_id
        ? this.saved.remove(state.saved_id).pipe(map(() => null))
        : this.saved
            .saveCollection(current.owner.handle, current.slug)
            .pipe(map((result) => result.saved_id));
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (savedId) => {
        this.savedState.set({
          can_save: true,
          viewer_saved: !state.viewer_saved,
          saved_id: savedId,
          reason: 'available',
        });
        this.savePending.set(false);
      },
      error: (reason: unknown) => {
        this.saveMessage.set(this.saved.errorMessage(reason));
        this.savePending.set(false);
      },
    });
  }

  private loadSavedState(collection: PublicCollectionProjection): void {
    this.auth
      .ensureInitialized()
      .pipe(
        switchMap((user) =>
          user ? this.saved.collectionState(collection.owner.handle, collection.slug) : of(null),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (state) => this.savedState.set(state),
        error: () => this.savedState.set(null),
      });
  }

  protected image(item: PublicCollectionItem): string | null {
    return item.catalogue?.primary_image?.url ?? null;
  }

  protected imageAlt(item: PublicCollectionItem): string {
    return item.catalogue?.primary_image?.alt_text ?? item.name;
  }

  protected isPrototype(item: PublicCollectionItem): boolean {
    return item.catalogue?.primary_image?.content_kind === 'prototype_illustration';
  }

  protected granularity(item: PublicCollectionItem): string {
    const value = item.catalogue?.primary_image?.prototype_granularity;
    if (value === 'exact_modification') return $localize`:@@exactPrototype:Exact prototype`;
    if (value === 'base_vehicle') return $localize`:@@baseVehicle:Base vehicle`;
    if (value === 'vehicle_family') return $localize`:@@vehicleFamily:Vehicle family`;
    return '';
  }

  protected subtitle(item: PublicCollectionItem): string {
    return [item.model_manufacturer, item.series, item.scale].filter(Boolean).join(' · ');
  }
}
