import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import {
  CollectionService,
  CollectionSummary,
  PersonalSearchResult,
  TagResponse,
  actualDefaultCollection,
} from '../core/collection.service';
import { AuthService } from '../core/auth.service';
import { OnboardingService } from '../core/onboarding.service';

@Component({
  imports: [FormsModule, RouterLink],
  selector: 'app-home-page',
  styleUrl: './home-page.scss',
  templateUrl: './home-page.html',
})
export class HomePage implements OnInit, OnDestroy {
  private readonly api = inject(CollectionService);
  private readonly auth = inject(AuthService);
  private readonly onboarding = inject(OnboardingService);
  private searchRequest?: Subscription;
  private searchRequestGeneration = 0;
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
  protected readonly pageSize = 12;
  protected query = '';
  protected appliedQuery = '';
  protected selectedTagIds: string[] = [];
  protected appliedTagIds: string[] = [];

  ngOnInit(): void {
    this.loadCollections();
    this.loadTags();
    this.loadSearch();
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

  ngOnDestroy(): void {
    this.searchRequestGeneration += 1;
    this.searchRequest?.unsubscribe();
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
}
