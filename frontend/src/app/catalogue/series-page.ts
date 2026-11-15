import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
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
  CatalogueService,
} from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { CatalogueCard } from './catalogue-card';
import { CatalogueSectionActions } from './catalogue-section-actions';
import { CatalogueSectionHeader } from './catalogue-section-header';

import { WorkspaceScope } from '../core/workspace-scope';

@Component({
  imports: [
    CatalogueCard,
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
  protected readonly workspace = inject(WorkspaceScope);
  private readonly api = inject(CatalogueService);
  protected readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private request?: Subscription;
  private authRequest?: Subscription;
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
  protected readonly pageSize = 24;
  protected search = '';
  protected sort: 'catalogue' | 'title' | 'article' = 'catalogue';
  protected ownership: 'all' | 'owned' | 'missing' = 'all';

  ngOnInit(): void {
    if (this.workspace.demo) {
      this.initializePage();
      return;
    }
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
          const requestedPage = this.validPage(query.get('page'));
          this.search = query.get('q') ?? '';
          const requestedSort = query.get('sort');
          this.sort =
            requestedSort === 'title' || requestedSort === 'article' ? requestedSort : 'catalogue';
          const requestedOwnership = query.get('ownership');
          this.ownership =
            (this.workspace.demo || this.auth.user()) &&
            (requestedOwnership === 'owned' || requestedOwnership === 'missing')
              ? requestedOwnership
              : 'all';
          return this.api.getSeries(params.get('seriesId') ?? '').pipe(
            switchMap((series) => {
              const query: CatalogueItemQuery = {
                seriesId: series.series.id,
                q: this.search,
                sort: this.sort,
                ownership: this.ownership,
                page: requestedPage,
                pageSize: this.pageSize,
              };
              return forkJoin({
                items: this.api.listItems(query),
                progress:
                  this.workspace.demo || this.auth.user()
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

  protected refreshAfterCollectionChange(): void {
    if (this.ownership === 'missing') {
      this.retry();
      return;
    }
    const seriesId = this.series()?.series.id;
    const viewerId = this.workspace.collectorId(this.auth.user()?.id);
    if (!seriesId || !viewerId) return;
    this.progressRefresh?.unsubscribe();
    this.progressRefresh = this.api
      .getSeriesProgress(seriesId)
      .pipe(catchError(() => of(null)))
      .subscribe((progress) => {
        if (
          this.series()?.series.id === seriesId &&
          this.workspace.collectorId(this.auth.user()?.id) === viewerId
        ) {
          this.progress.set(progress);
        }
      });
  }

  protected pageCount(): number {
    return Math.max(1, Math.ceil(this.total() / this.pageSize));
  }

  protected applyFilters(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        q: this.search.trim() || null,
        sort: this.sort === 'catalogue' ? null : this.sort,
        ownership: this.ownership === 'all' ? null : this.ownership,
        page: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected seriesDetails(row: CatalogueSeriesDetail): string {
    const { series } = row;
    const period = this.releasePeriodLabel(
      series.release_start,
      series.release_end,
      series.release_date_precision,
    );
    return [
      series.description,
      this.releaseStateLabel(series.release_state),
      this.completenessLabel(series.catalogue_completeness),
      period && $localize`:@@catalogueAboutReleasePeriod:Release period: ${period}:PERIOD:.`,
      series.expected_item_count != null &&
        $localize`:@@catalogueAboutExpectedPositions:Expected positions: ${series.expected_item_count}:COUNT:.`,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected releaseStateLabel(state: string | undefined): string {
    if (state === 'ongoing') return $localize`:@@catalogueReleaseOngoing:Ongoing series`;
    if (state === 'completed') return $localize`:@@catalogueReleaseCompleted:Completed series`;
    return $localize`:@@catalogueReleaseUnknown:Release status unknown`;
  }

  protected completenessLabel(state: string | undefined): string {
    if (state === 'complete')
      return $localize`:@@catalogueCompletenessComplete:Complete Catalogue composition`;
    if (state === 'incomplete')
      return $localize`:@@catalogueCompletenessIncomplete:Catalogue is being expanded`;
    return $localize`:@@catalogueCompletenessUnknown:Catalogue completeness unknown`;
  }

  protected releasePeriodLabel(
    start: string | null | undefined,
    end: string | null | undefined,
    precision: string | undefined,
  ): string {
    if (!start && !end) return '';
    const format = (value: string): string => (precision === 'year' ? value.slice(0, 4) : value);
    if (start && end) return `${format(start)}–${format(end)}`;
    return format(start ?? end ?? '');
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
    this.authRequest?.unsubscribe();
    this.request?.unsubscribe();
  }
}
