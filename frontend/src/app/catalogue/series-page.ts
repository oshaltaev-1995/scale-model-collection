import { Component, inject, OnDestroy, OnInit, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catalogueShelfQuery } from './catalogue-shelf-query';
import {
  BehaviorSubject,
  catchError,
  EMPTY,
  combineLatest,
  finalize,
  forkJoin,
  map,
  of,
  Subscription,
  switchMap,
  tap,
} from 'rxjs';

import {
  CatalogueItemQuery,
  CatalogueItemReference,
  CatalogueProgress,
  CatalogueSeriesDetail,
  catalogueSectionKey,
  CatalogueService,
} from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { canAdministerSite } from '../core/catalogue-access';
import { CatalogueFilterOptionsService } from '../core/catalogue-filter-options.service';
import { SearchablePickerOption } from '../ui/searchable-picker';
import { CatalogueFilterToolbar } from './catalogue-filter-toolbar';
import { localizedCountNoun } from '../core/localized-count';
import { CatalogueCard } from './catalogue-card';
import { injectCatalogueGrid } from './catalogue-grid';
import { CataloguePagination } from './catalogue-pagination';
import { CatalogueSectionActions } from './catalogue-section-actions';
import { CatalogueEditLink } from './catalogue-edit-link';
import { CatalogueSectionHeader } from './catalogue-section-header';

import { ReleaseFeatures } from '../core/release-features';

import { CatalogueCount, CatalogueHoldings, hasCompleteRun } from './catalogue-count';

@Component({
  providers: [CatalogueHoldings],
  imports: [
    CatalogueCount,
    CatalogueCard,
    CatalogueEditLink,
    CatalogueFilterToolbar,
    CataloguePagination,
    CatalogueSectionActions,
    CatalogueSectionHeader,
    FormsModule,
    RouterLink,
  ],
  selector: 'app-catalogue-series-page',
  styleUrl: './taxonomy-page.scss',
  templateUrl: './series-page.html',
})
export class CatalogueSeriesPage implements OnInit, OnDestroy {
  protected readonly canAdministerSite = canAdministerSite;
  protected readonly release = inject(ReleaseFeatures);
  private readonly api = inject(CatalogueService);
  private readonly filterOptions = inject(CatalogueFilterOptionsService);
  protected readonly auth = inject(AuthService);
  protected readonly count = viewChild(CatalogueCount);
  private readonly route = inject(ActivatedRoute);
  protected readonly shelfQuery = catalogueShelfQuery(this.route);
  private readonly router = inject(Router);
  private request?: Subscription;
  private authRequest?: Subscription;
  private filtersRequest?: Subscription;
  private progressRefresh?: Subscription;
  private readonly reload = new BehaviorSubject(0);
  protected readonly series = signal<CatalogueSeriesDetail | null>(null);
  protected readonly items = signal<CatalogueItemReference[]>([]);
  protected readonly itemsQuery = signal<CatalogueItemQuery>({});
  protected readonly progress = signal<CatalogueProgress | null>(null);
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly page = signal(1);
  protected readonly total = signal(0);
  private readonly grid = injectCatalogueGrid(() => this.retry());
  protected readonly brandOptions = signal<SearchablePickerOption[]>([]);
  protected readonly filtersLoading = signal(false);
  protected readonly filtersError = signal('');
  protected readonly filtersExpanded = signal(false);
  protected readonly parentContextQuery = signal<Record<string, string | null>>({});
  private readonly returnQuery = signal<Record<string, string[]>>({});
  protected brandId = '';
  protected search = '';
  protected sort: 'catalogue' | 'title' | 'article' = 'catalogue';
  protected ownership: 'all' | 'owned' | 'missing' = 'all';

  ngOnInit(): void {
    this.retryFilters();
    this.authRequest = this.auth.ensureInitialized().subscribe(() => this.initializePage());
  }

  private initializePage(): void {
    this.request = combineLatest([this.route.paramMap, this.route.queryParamMap, this.reload])
      .pipe(
        tap(() => {
          this.progressRefresh?.unsubscribe();
          this.loading.set(true);
          this.error.set('');
        }),
        switchMap(([params, query]) => {
          this.returnQuery.set(
            Object.fromEntries(
              query.keys
                .filter(
                  (key) =>
                    this.release.personalCollectionsEnabled ||
                    !['addToCollection', 'ownership'].includes(key),
                )
                .map((key) => [key, query.getAll(key)]),
            ),
          );
          const parentKey = catalogueSectionKey(query.get('fromGroup'));
          this.parentContextQuery.set({
            ...this.shelfQuery(),
            fromGroup: parentKey ?? null,
            groupPage: parentKey ? query.get('groupPage') : null,
            addToCollection: this.release.personalCollectionsEnabled
              ? query.get('addToCollection')
              : null,
          });
          const requestedPage = this.validPage(query.get('page'));
          this.search = query.get('q') ?? '';
          this.brandId = query.get('brand') ?? '';
          const requestedSort = query.get('sort');
          this.sort =
            requestedSort === 'title' || requestedSort === 'article' ? requestedSort : 'catalogue';
          const requestedOwnership = query.get('ownership');

          return this.api.getSeries(params.get('seriesId') ?? '').pipe(
            switchMap((series) => {
              this.ownership = 'all';
              if (this.auth.user()) {
                if (
                  this.release.personalCollectionsEnabled &&
                  (requestedOwnership === 'missing' || requestedOwnership === 'owned')
                ) {
                  this.ownership = requestedOwnership;
                } else if (
                  requestedOwnership === 'missing' &&
                  hasCompleteRun(series.series, series.item_count)
                ) {
                  this.ownership = 'missing';
                }
              }
              const query: CatalogueItemQuery = {
                seriesId: series.series.id,
                q: this.search,
                ...(this.brandId ? { brandId: this.brandId } : {}),
                sort: this.sort,
                ownership:
                  !this.release.personalCollectionsEnabled && this.ownership === 'missing'
                    ? 'missing_from_collection'
                    : this.ownership,
                page: requestedPage,
                pageSize: this.grid.pageSize(),
              };
              return forkJoin({
                items: this.api.listItems(query),
                progress:
                  this.release.personalCollectionsEnabled && this.auth.user()
                    ? this.api.getSeriesProgress(series.series.id).pipe(catchError(() => of(null)))
                    : of(null),
              }).pipe(map(({ items, progress }) => ({ items, progress, series, query })));
            }),
            catchError((error) => {
              this.error.set(this.api.errorMessage(error));
              this.loading.set(false);
              return EMPTY;
            }),
          );
        }),
        finalize(() => this.loading.set(false)),
      )
      .subscribe({
        next: ({ items, progress, series, query }) => {
          if (query.ownership === 'missing_from_collection' && !items.items.length) {
            const complete = items.total === 0 && !query.q?.trim() && !query.brandId;
            const last = Math.max(1, Math.ceil(items.total / this.grid.pageSize()));
            if (complete || items.page > last) {
              void this.router.navigate([], {
                relativeTo: this.route,
                queryParamsHandling: 'merge',
                queryParams: complete
                  ? { ownership: null, page: null }
                  : { page: last === 1 ? null : last },
                replaceUrl: true,
              });
              return;
            }
          }
          this.series.set(series);
          this.progress.set(progress);
          this.itemsQuery.set(query);
          this.items.set(items.items);
          this.page.set(items.page);
          this.total.set(items.total);
          this.loading.set(false);
        },
        error: (error) => {
          this.error.set(this.api.errorMessage(error));
          this.loading.set(false);
        },
      });
  }

  protected retry(): void {
    this.reload.next(this.reload.value + 1);
  }

  protected toggleMissing(): void {
    this.ownership = this.ownership === 'missing' ? 'all' : 'missing';
    this.applyFilters();
  }

  protected refreshAfterCollectionChange(): void {
    this.count()?.refresh();
    if (this.ownership === 'missing') {
      this.retry();
      return;
    }
    if (!this.release.personalCollectionsEnabled) return;
    const seriesId = this.series()?.series.id;
    const viewerId = this.auth.user()?.id;
    if (!seriesId || !viewerId) return;
    this.progressRefresh?.unsubscribe();
    this.progressRefresh = this.api
      .getSeriesProgress(seriesId)
      .pipe(catchError(() => of(null)))
      .subscribe((progress) => {
        if (this.series()?.series.id === seriesId && this.auth.user()?.id === viewerId) {
          this.progress.set(progress);
        }
      });
  }

  protected pageCount(): number {
    return Math.max(1, Math.ceil(this.total() / this.grid.pageSize()));
  }

  protected retryFilters(): void {
    this.filtersRequest?.unsubscribe();
    this.filtersLoading.set(true);
    this.filtersError.set('');
    this.filtersRequest = this.filterOptions
      .brands()
      .pipe(finalize(() => this.filtersLoading.set(false)))
      .subscribe({
        next: (options) => this.brandOptions.set(options),
        error: (error) => this.filtersError.set(this.api.errorMessage(error)),
      });
  }

  protected activeFilters(): boolean {
    return (
      !!this.search.trim() ||
      !!this.brandId ||
      this.sort !== 'catalogue' ||
      this.ownership !== 'all'
    );
  }

  protected filteredResults(): boolean {
    const query = this.itemsQuery();
    return !!query.q?.trim() || !!query.brandId || (!!query.ownership && query.ownership !== 'all');
  }

  protected creationReturnUrl(): string {
    return this.router.serializeUrl(
      this.router.createUrlTree(['/catalogue/series', this.series()?.series.id ?? ''], {
        queryParams: this.returnQuery(),
      }),
    );
  }

  protected clearFilters(): void {
    this.search = '';
    this.brandId = '';
    this.sort = 'catalogue';
    this.ownership = 'all';
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        q: null,
        brand: null,
        sort: null,
        page: null,
        series: null,
        scale: null,
        ownership: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected applyFilters(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        q: this.search.trim() || null,
        brand: this.brandId || null,
        sort: this.sort === 'catalogue' ? null : this.sort,
        ownership: this.auth.user() && this.ownership !== 'all' ? this.ownership : null,
        page: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected seriesDetails(row: CatalogueSeriesDetail): string {
    const { series } = row;
    return series.description?.trim() || this.seriesReleaseSummary(row);
  }

  private seriesReleaseSummary(row: CatalogueSeriesDetail): string {
    const { series } = row;
    if (series.release_state !== 'completed') return '';
    const expected = series.expected_item_count;
    if (series.catalogue_completeness === 'complete' && expected && row.item_count === expected) {
      if (expected === 1) {
        return $localize`:@@catalogueCompletedSingleIssue:The series has ended. Its only issue is in the Catalogue.`;
      }
      const noun = localizedCountNoun(expected, 'issue');
      return $localize`:@@catalogueCompletedAllIssues:The series has ended. All ${expected}:COUNT: ${noun}:ISSUE_NOUN: are in the Catalogue.`;
    }
    if (series.catalogue_completeness === 'incomplete') {
      return $localize`:@@catalogueCompletedGrowing:The series has ended. The Catalogue is being expanded.`;
    }
    return $localize`:@@catalogueCompletedUnderReview:The series has ended. Some issues are still being verified.`;
  }

  protected goToPage(page: number): void {
    if (page < 1 || page > this.pageCount() || page === this.page()) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page: page === 1 ? null : page },
      queryParamsHandling: 'merge',
    });
  }

  private validPage(value: string | null): number {
    const parsed = Number(value);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : 1;
  }

  ngOnDestroy(): void {
    this.progressRefresh?.unsubscribe();
    this.filtersRequest?.unsubscribe();
    this.authRequest?.unsubscribe();
    this.request?.unsubscribe();
  }
}
