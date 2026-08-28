import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import {
  CollectionService,
  CollectionSummary,
  PersonalSearchResult,
  actualDefaultCollection,
} from '../core/collection.service';

@Component({
  imports: [FormsModule, RouterLink],
  selector: 'app-home-page',
  styleUrl: './home-page.scss',
  templateUrl: './home-page.html',
})
export class HomePage implements OnInit, OnDestroy {
  private readonly api = inject(CollectionService);
  private searchRequest?: Subscription;
  private searchRequestGeneration = 0;
  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly results = signal<PersonalSearchResult[]>([]);
  protected readonly error = signal('');
  protected readonly searchError = signal('');
  protected readonly searchLoading = signal(false);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly pageSize = 12;
  protected query = '';
  protected appliedQuery = '';

  ngOnInit(): void {
    this.api.listCollections().subscribe({
      next: (rows) => {
        this.collections.set(rows);
        if (!actualDefaultCollection(rows)) {
          this.error.set(
            $localize`:@@defaultCollectionInvariantError:No valid default collection is configured. Collection targets are unavailable until this is corrected.`,
          );
        }
      },
      error: () => this.error.set($localize`:@@dailyCollectionsError:Could not load collections.`),
    });
    this.loadSearch();
  }

  ngOnDestroy(): void {
    this.searchRequestGeneration += 1;
    this.searchRequest?.unsubscribe();
  }

  protected applySearch(): void {
    this.appliedQuery = this.query.trim();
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

  protected context(result: PersonalSearchResult): string {
    if (result.archived_at) return $localize`:@@archiveTab:Archive`;
    if (result.lifecycle_status !== 'owned') return $localize`:@@formerItems:Former Items`;
    if (result.holding_role === 'duplicate') return $localize`:@@duplicates:Duplicates`;
    return $localize`:@@currentCollection:Collection`;
  }
}
