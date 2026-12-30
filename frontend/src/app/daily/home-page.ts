import { CataloguePreview } from '../ui/catalogue-preview';
import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { catchError, finalize, forkJoin, of, Subscription } from 'rxjs';

import {
  CatalogueItemReference,
  CatalogueProgress,
  CatalogueService,
} from '../core/catalogue.service';

import {
  CollectionService,
  CollectionSummary,
  PersonalSearchResult,
  TagResponse,
  actualDefaultCollection,
} from '../core/collection.service';
import { AuthService } from '../core/auth.service';
import { FeedItem, FeedService } from '../core/feed.service';
import { OnboardingService } from '../core/onboarding.service';

type DashboardList = 'recent' | 'series' | 'catalogue';
type ImageOccurrence = 'recent' | 'results';

@Component({
  imports: [CataloguePreview, FormsModule, RouterLink],
  selector: 'app-home-page',
  styleUrl: './home-page.scss',
  templateUrl: './home-page.html',
})
export class HomePage implements OnInit, OnDestroy {
  private readonly api = inject(CollectionService);
  private readonly auth = inject(AuthService);
  private readonly catalogue = inject(CatalogueService);
  private readonly feed = inject(FeedService);
  private readonly onboarding = inject(OnboardingService);
  private searchRequest?: Subscription;
  private searchRequestGeneration = 0;
  private dashboardRequestGeneration = 0;
  private readonly imageRecoveryStates = new Map<string, 'in-flight' | 'completed' | 'exhausted'>();
  private onboardingChecked = false;
  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly collectionsLoading = signal(true);
  protected readonly collectionsError = signal('');
  protected readonly results = signal<PersonalSearchResult[]>([]);
  protected readonly tags = signal<TagResponse[]>([]);
  protected readonly tagsLoading = signal(true);
  protected readonly tagsError = signal('');
  protected readonly error = signal('');
  protected readonly searchError = signal('');
  protected readonly searchLoading = signal(false);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly showIntroduction = signal(false);
  protected readonly recentItems = signal<PersonalSearchResult[]>([]);
  protected readonly failedImages = signal<Record<string, true>>({});
  protected readonly seriesProgress = signal<CatalogueProgress[]>([]);
  protected readonly catalogueNews = signal<CatalogueItemReference[]>([]);
  protected readonly communityItems = signal<FeedItem[]>([]);
  protected readonly expandedLists = signal<ReadonlySet<DashboardList>>(new Set());
  protected readonly dashboardLimit = 4;
  protected readonly dashboardLoading = signal(true);
  protected readonly pageSize = 12;
  protected query = '';
  protected appliedQuery = '';
  protected selectedTagIds: string[] = [];
  protected appliedTagIds: string[] = [];

  protected toggleDashboardList(list: DashboardList): void {
    this.expandedLists.update((current) => {
      const next = new Set(current);
      if (next.has(list)) next.delete(list);
      else next.add(list);
      return next;
    });
  }

  ngOnInit(): void {
    this.loadCollections();
    this.loadTags();
    this.loadSearch();
    this.loadDashboard();
  }

  protected loadCollections(): void {
    this.collectionsLoading.set(true);
    this.collectionsError.set('');
    this.error.set('');
    this.api
      .listCollections()
      .pipe(finalize(() => this.collectionsLoading.set(false)))
      .subscribe({
        next: (rows) => {
          this.collections.set(rows);
          const defaultCollection = actualDefaultCollection(rows);
          if (!this.onboardingChecked) {
            this.onboardingChecked = true;
            const userId = this.auth.user()?.id;
            const itemCount = rows.reduce(
              (total, collection) => total + collection.item_count + collection.duplicate_count,
              0,
            );
            if (userId && defaultCollection && itemCount === 0) {
              this.onboarding
                .loadState(userId)
                .subscribe((state) => this.showIntroduction.set(state === null));
            }
          }
          if (!defaultCollection) {
            this.error.set(
              $localize`:@@defaultCollectionInvariantError:No valid default collection is configured. Collection targets are unavailable until this is corrected.`,
            );
          }
        },
        error: () =>
          this.collectionsError.set(
            $localize`:@@dailyCollectionsError:Could not load collections.`,
          ),
      });
  }

  protected dismissIntroduction(): void {
    const userId = this.auth.user()?.id;
    if (userId) this.onboarding.dismiss(userId);
    this.showIntroduction.set(false);
  }

  protected loadDashboard(): void {
    const dashboardGeneration = ++this.dashboardRequestGeneration;
    const recentPageSize = this.dashboardLimit * 2;
    this.clearImageFailures('recent');
    this.dashboardLoading.set(true);
    forkJoin({
      recent: this.api
        .personalSearch({ page: 1, page_size: recentPageSize, sort: 'created' })
        .pipe(catchError(() => of({ items: [], page: 1, page_size: recentPageSize, total: 0 }))),
      progress: this.catalogue
        .listProgress()
        .pipe(catchError(() => of({ items: [] as CatalogueProgress[] }))),
      catalogue: this.catalogue
        .listItems({ sort: 'newest', pageSize: 6 })
        .pipe(catchError(() => of({ items: [], page: 1, page_size: 6, total: 0 }))),
      community: this.feed
        .list(null, 4)
        .pipe(catchError(() => of({ items: [], next_cursor: null }))),
    })
      .pipe(finalize(() => this.dashboardLoading.set(false)))
      .subscribe(({ recent, progress, catalogue, community }) => {
        if (dashboardGeneration !== this.dashboardRequestGeneration) return;
        this.recentItems.set(recent.items);
        this.seriesProgress.set(progress.items);
        this.catalogueNews.set(catalogue.items);
        this.communityItems.set(community.items);
      });
  }

  ngOnDestroy(): void {
    this.searchRequestGeneration += 1;
    this.dashboardRequestGeneration += 1;
    this.searchRequest?.unsubscribe();
    this.imageRecoveryStates.clear();
  }

  protected applySearch(): void {
    this.appliedQuery = this.query.trim();
    this.appliedTagIds = [...this.selectedTagIds];
    this.page.set(1);
    this.loadSearch();
  }

  protected loadTags(): void {
    this.tagsLoading.set(true);
    this.tagsError.set('');
    this.api
      .listTags()
      .pipe(finalize(() => this.tagsLoading.set(false)))
      .subscribe({
        next: (rows) => this.tags.set(rows),
        error: () => this.tagsError.set($localize`:@@tagsLoadError:Could not load Tags.`),
      });
  }

  protected tagFilterChecked(tagId: string): boolean {
    return this.selectedTagIds.includes(tagId);
  }

  protected setTagFilter(tagId: string, checked: boolean): void {
    this.selectedTagIds = checked
      ? [...this.selectedTagIds, tagId]
      : this.selectedTagIds.filter((id) => id !== tagId);
  }

  protected clearTagFilters(): void {
    this.selectedTagIds = [];
    this.appliedTagIds = [];
    this.page.set(1);
    this.loadSearch();
  }

  protected clearSearch(): void {
    this.query = '';
    this.appliedQuery = '';
    this.page.set(1);
    this.loadSearch();
  }

  protected loadSearch(): void {
    const requestGeneration = ++this.searchRequestGeneration;
    this.clearImageFailures('results');
    this.searchRequest?.unsubscribe();
    this.results.set([]);
    this.total.set(0);
    this.searchError.set('');
    this.searchLoading.set(true);
    this.searchRequest = this.api
      .personalSearch({
        q: this.appliedQuery,
        ...(this.appliedTagIds.length ? { tag_ids: this.appliedTagIds } : {}),
        page: this.page(),
        page_size: this.pageSize,
      })
      .pipe(
        finalize(() => {
          if (requestGeneration === this.searchRequestGeneration) this.searchLoading.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (requestGeneration !== this.searchRequestGeneration) return;
          this.results.set(result.items);
          this.page.set(result.page);
          this.total.set(result.total);
          this.searchError.set('');
        },
        error: () => {
          if (requestGeneration !== this.searchRequestGeneration) return;
          this.searchError.set($localize`:@@personalSearchError:Could not search your items.`);
        },
      });
  }

  protected previousSearchPage(): void {
    if (this.page() <= 1) return;
    this.page.update((value) => value - 1);
    this.loadSearch();
  }

  protected nextSearchPage(): void {
    if (this.page() * this.pageSize >= this.total()) return;
    this.page.update((value) => value + 1);
    this.loadSearch();
  }

  protected resultCountLabel(): string {
    return $localize`:@@personalResultCount:Results: ${this.total()}:RESULT_COUNT:`;
  }

  protected defaultCollection(): CollectionSummary | undefined {
    return actualDefaultCollection(this.collections());
  }

  protected hasMeaningfulCollection(): boolean {
    return this.collections().some(
      (collection) => collection.item_count > 0 || collection.duplicate_count > 0,
    );
  }

  protected context(result: PersonalSearchResult): string {
    if (result.archived_at) return $localize`:@@archiveTab:Archive`;
    if (result.lifecycle_status !== 'owned') return $localize`:@@formerItems:Former Items`;
    if (result.holding_role === 'duplicate') return $localize`:@@duplicates:Duplicates`;
    return $localize`:@@currentCollection:Collection`;
  }

  protected imageUrl(item: PersonalSearchResult, target: ImageOccurrence): string | null {
    const image = item.display_image;
    if (!image?.url || item.display_delivery_state !== 'ready') return null;
    return this.failedImages()[this.imageFailureKey(item, target)] ? null : image.url;
  }

  protected imageLabel(item: PersonalSearchResult, target: ImageOccurrence): string {
    if (
      item.display_image &&
      (item.display_delivery_state === 'unavailable' ||
        Boolean(this.failedImages()[this.imageFailureKey(item, target)]))
    ) {
      return $localize`:@@ownerImageUnavailable:Image unavailable`;
    }
    const kind = item.display_image?.content_kind;
    if (kind === 'personal_photo') return $localize`:@@ownerImagePersonalPhoto:Your photo`;
    if (kind === 'photograph') return $localize`:@@ownerImageCataloguePhoto:Catalogue photograph`;
    if (kind === 'prototype_illustration') {
      return $localize`:@@ownerImageCatalogueIllustration:Catalogue illustration`;
    }
    if (item.display_image) return $localize`:@@ownerImageUnavailable:Image unavailable`;
    return $localize`:@@noPhoto:No photo`;
  }

  protected imageAttribution(item: PersonalSearchResult): string | null {
    const image = item.display_image;
    return image?.source === 'catalogue' && image.attribution_required && image.public_attribution
      ? image.public_attribution
      : null;
  }

  protected imageUnavailable(item: PersonalSearchResult, target: ImageOccurrence): boolean {
    return Boolean(
      item.display_image &&
      (item.display_delivery_state === 'unavailable' ||
        this.failedImages()[this.imageFailureKey(item, target)]),
    );
  }

  protected recoverImage(item: PersonalSearchResult, target: ImageOccurrence): void {
    const identityKey = this.imageIdentityKey(item);
    const dashboardOccurrence = this.recentItems().find(
      (row) => this.imageIdentityKey(row) === identityKey,
    );
    const searchOccurrence = this.results().find(
      (row) => this.imageIdentityKey(row) === identityKey,
    );
    const expectedDashboardTransport = dashboardOccurrence
      ? this.imageTransportKey(dashboardOccurrence)
      : null;
    const expectedSearchTransport = searchOccurrence
      ? this.imageTransportKey(searchOccurrence)
      : null;
    const state = this.imageRecoveryStates.get(identityKey);
    if (state === 'in-flight') return;
    if (state === 'completed' || state === 'exhausted') {
      const failureKey = this.imageFailureKey(item, target);
      this.failedImages.update((failures) => ({ ...failures, [failureKey]: true }));
      return;
    }
    this.imageRecoveryStates.set(identityKey, 'in-flight');
    const dashboardGeneration = this.dashboardRequestGeneration;
    const searchGeneration = this.searchRequestGeneration;
    const catalogueItemId = item.catalogue_item_id;
    const mediaId = item.display_image?.media_id ?? null;
    this.api.getItem(item.id, 'thumbnail').subscribe({
      next: (updated) => {
        let applied = false;
        const appliedFailureKeys = new Set<string>();
        const apply = (
          rows: PersonalSearchResult[],
          occurrence: ImageOccurrence,
          currentGeneration: number,
          expectedGeneration: number,
          expectedTransport: string | null,
        ): PersonalSearchResult[] =>
          rows.map((row) => {
            if (
              currentGeneration !== expectedGeneration ||
              row.id !== item.id ||
              row.catalogue_item_id !== catalogueItemId ||
              (row.display_image?.media_id ?? null) !== mediaId ||
              this.imageIdentityKey(row) !== identityKey ||
              expectedTransport === null ||
              this.imageTransportKey(row) !== expectedTransport
            ) {
              return row;
            }
            applied = true;
            appliedFailureKeys.add(this.imageFailureKey(row, occurrence));
            return {
              ...row,
              display_image: updated.display_image,
              display_delivery_state: updated.display_delivery_state,
              personal_media_state: updated.personal_media_state,
              personal_media_summary: updated.personal_media_summary,
              primary_thumbnail_url: updated.primary_thumbnail_url,
              primary_thumbnail_expires_at: updated.primary_thumbnail_expires_at,
            };
          });
        this.recentItems.update((rows) =>
          apply(
            rows,
            'recent',
            this.dashboardRequestGeneration,
            dashboardGeneration,
            expectedDashboardTransport,
          ),
        );
        this.results.update((rows) =>
          apply(
            rows,
            'results',
            this.searchRequestGeneration,
            searchGeneration,
            expectedSearchTransport,
          ),
        );
        if (!applied) {
          this.imageRecoveryStates.delete(identityKey);
          return;
        }
        this.imageRecoveryStates.set(identityKey, 'completed');
        this.failedImages.update((failures) => {
          const next = { ...failures };
          for (const failureKey of appliedFailureKeys) delete next[failureKey];
          return next;
        });
      },
      error: () => {
        const dashboardStillCurrent =
          dashboardGeneration === this.dashboardRequestGeneration &&
          this.recentItems().some(
            (row) =>
              this.imageIdentityKey(row) === identityKey &&
              expectedDashboardTransport !== null &&
              this.imageTransportKey(row) === expectedDashboardTransport,
          );
        const searchStillCurrent =
          searchGeneration === this.searchRequestGeneration &&
          this.results().some(
            (row) =>
              this.imageIdentityKey(row) === identityKey &&
              expectedSearchTransport !== null &&
              this.imageTransportKey(row) === expectedSearchTransport,
          );
        if (!dashboardStillCurrent && !searchStillCurrent) {
          this.imageRecoveryStates.delete(identityKey);
          return;
        }
        this.imageRecoveryStates.set(identityKey, 'exhausted');
        this.failedImages.update((failures) => {
          const next = { ...failures };
          if (dashboardStillCurrent && dashboardOccurrence) {
            next[this.imageFailureKey(dashboardOccurrence, 'recent')] = true;
          }
          if (searchStillCurrent && searchOccurrence) {
            next[this.imageFailureKey(searchOccurrence, 'results')] = true;
          }
          return next;
        });
      },
    });
  }

  protected retryImage(item: PersonalSearchResult, target: ImageOccurrence): void {
    const identityKey = this.imageIdentityKey(item);
    const failureKey = this.imageFailureKey(item, target);
    this.imageRecoveryStates.delete(identityKey);
    this.failedImages.update((failures) => {
      const next = { ...failures };
      delete next[failureKey];
      return next;
    });
    this.recoverImage(item, target);
  }

  private clearImageFailures(target: ImageOccurrence): void {
    const prefix = `${target}:`;
    this.failedImages.update((failures) => {
      const matchingKeys = Object.keys(failures).filter((key) => key.startsWith(prefix));
      if (!matchingKeys.length) return failures;
      const next = { ...failures };
      for (const key of matchingKeys) delete next[key];
      return next;
    });
  }

  private imageFailureKey(item: PersonalSearchResult, target: ImageOccurrence): string {
    return `${target}:${this.imageTransportKey(item)}`;
  }

  private imageIdentityKey(item: PersonalSearchResult): string {
    return `${item.id}:${item.catalogue_item_id ?? 'unlinked'}:${item.display_image?.source ?? 'none'}:${item.display_image?.media_id ?? 'none'}`;
  }

  private imageTransportKey(item: PersonalSearchResult): string {
    return `${item.id}:${item.catalogue_item_id ?? 'unlinked'}:${item.display_image?.source ?? 'none'}:${item.display_image?.media_id ?? 'none'}:${item.display_image?.url ?? 'none'}:${item.display_image?.url_expires_at ?? 'none'}`;
  }
}
