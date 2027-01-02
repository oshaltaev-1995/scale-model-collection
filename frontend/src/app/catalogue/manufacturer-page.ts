import {
  afterRenderEffect,
  Component,
  computed,
  ElementRef,
  inject,
  OnDestroy,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catalogueShelfQuery } from './catalogue-shelf-query';
import {
  BehaviorSubject,
  catchError,
  combineLatest,
  EMPTY,
  finalize,
  forkJoin,
  from,
  ignoreElements,
  map,
  Observable,
  of,
  Subscription,
  switchMap,
  tap,
} from 'rxjs';

import {
  CatalogueItemQuery,
  CatalogueItemReference,
  CatalogueManufacturerDetail,
  CatalogueManufacturerGroup,
  catalogueSectionKey,
  CatalogueService,
} from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { canAdministerSite } from '../core/catalogue-access';
import { CatalogueFilterOptionsService } from '../core/catalogue-filter-options.service';
import { SearchablePickerOption } from '../ui/searchable-picker';
import { CatalogueFilterToolbar } from './catalogue-filter-toolbar';
import { CatalogueCard } from './catalogue-card';
import { injectCatalogueGrid } from './catalogue-grid';
import { CataloguePagination } from './catalogue-pagination';
import { CatalogueSectionActions } from './catalogue-section-actions';
import { CatalogueMark } from './catalogue-mark';
import { CatalogueBackLink } from './catalogue-back-link';
import { CatalogueSectionHeader } from './catalogue-section-header';

import { ReleaseFeatures } from '../core/release-features';

import { CatalogueEditLink } from './catalogue-edit-link';

import { CatalogueCount, CatalogueHoldings } from './catalogue-count';

@Component({
  providers: [CatalogueHoldings],
  imports: [
    CatalogueMark,
    CatalogueCount,
    CatalogueEditLink,
    CatalogueCard,
    CatalogueFilterToolbar,
    CataloguePagination,
    CatalogueSectionActions,
    CatalogueBackLink,
    CatalogueSectionHeader,
    RouterLink,
  ],
  selector: 'app-catalogue-manufacturer-page',
  styleUrl: './taxonomy-page.scss',
  templateUrl: './manufacturer-page.html',
})
export class CatalogueManufacturerPage implements OnInit, OnDestroy {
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
  private readonly reload = new BehaviorSubject(0);
  private readonly seriesHeading = viewChild<ElementRef<HTMLHeadingElement>>('makerSeriesHeading');
  private readonly modelsHeading = viewChild<ElementRef<HTMLHeadingElement>>('makerModelsHeading');
  private readonly paginationFocus = signal<{
    page: number;
    manufacturerId: string;
    target: 'series' | 'models';
  } | null>(null);
  protected readonly manufacturer = signal<CatalogueManufacturerDetail | null>(null);
  protected readonly parentGroup = signal<CatalogueManufacturerGroup | null>(null);
  protected readonly parentGroupPage = signal(1);
  private readonly returnQuery = signal<Record<string, string | string[]>>({});
  private readonly collectionId = signal<string | null>(null);
  protected readonly items = signal<CatalogueItemReference[]>([]);
  protected readonly itemsQuery = signal<CatalogueItemQuery>({});
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly page = signal(1);
  protected readonly total = signal(0);
  private readonly grid = injectCatalogueGrid(() => this.retry());
  protected readonly seriesPage = signal(1);
  protected readonly seriesPageCount = computed(() =>
    Math.max(1, Math.ceil((this.manufacturer()?.series.length ?? 0) / this.grid.pageSize())),
  );
  protected readonly visibleSeries = computed(() => {
    const page = Math.min(this.seriesPage(), this.seriesPageCount());
    const size = this.grid.pageSize();
    return this.manufacturer()?.series.slice((page - 1) * size, page * size) ?? [];
  });
  protected readonly brandOptions = signal<SearchablePickerOption[]>([]);
  protected readonly filtersLoading = signal(false);
  protected readonly filtersError = signal('');
  protected readonly filtersExpanded = signal(false);
  protected brandId = '';
  protected search = '';
  protected sort: 'catalogue' | 'title' | 'article' = 'catalogue';

  constructor() {
    afterRenderEffect(() => {
      const request = this.paginationFocus();
      if (
        !request ||
        this.loading() ||
        this.error() ||
        (request.target === 'models' ? this.page() : this.seriesPage()) !== request.page ||
        this.manufacturer()?.manufacturer.id !== request.manufacturerId
      )
        return;
      const heading =
        request.target === 'models'
          ? this.modelsHeading()?.nativeElement
          : this.seriesHeading()?.nativeElement;
      if (!heading) return;
      this.paginationFocus.set(null);
      heading.focus({ preventScroll: true });
      heading.scrollIntoView?.({ block: 'start', behavior: 'auto' });
    });
  }

  ngOnInit(): void {
    this.retryFilters();
    this.authRequest = this.auth.ensureInitialized().subscribe(() => this.initializePage());
  }

  private initializePage(): void {
    this.request = combineLatest([this.route.paramMap, this.route.queryParamMap, this.reload])
      .pipe(
        tap(() => {
          this.loading.set(true);
          this.error.set('');
        }),
        switchMap(([params, query]) => {
          this.parentGroup.set(null);
          this.parentGroupPage.set(this.validPage(query.get('groupPage')));
          this.collectionId.set(
            this.release.personalCollectionsEnabled ? query.get('addToCollection') : null,
          );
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
          this.seriesPage.set(this.validPage(query.get('seriesPage')));
          const requestedPage = this.validPage(query.get('page'));
          const focus = this.paginationFocus();
          if (focus?.page !== (focus?.target === 'models' ? requestedPage : this.seriesPage()))
            this.paginationFocus.set(null);
          this.search = query.get('q') ?? '';
          this.brandId = query.get('brand') ?? '';
          const requestedSort = query.get('sort');
          this.sort =
            requestedSort === 'title' || requestedSort === 'article' ? requestedSort : 'catalogue';
          return this.api.getManufacturer(params.get('manufacturerId') ?? '').pipe(
            switchMap((manufacturer) => {
              const publicSection = catalogueSectionKey(manufacturer.public_section_key ?? null);
              const query: CatalogueItemQuery = {
                manufacturerId: manufacturer.manufacturer.id,
                q: this.search,
                ...(this.brandId ? { brandId: this.brandId } : {}),
                sort: this.sort,
                page: requestedPage,
                pageSize: this.grid.pageSize(),
              };
              // A maker with series is a navigation page. Models are browsed in the series,
              // so it does not fetch or render a second maker-wide model index below them.
              const loadPage = (parentGroup: Observable<CatalogueManufacturerGroup | null>) =>
                forkJoin({
                  items: manufacturer.series.length
                    ? of({ items: [], page: 1, page_size: this.grid.pageSize(), total: 0 })
                    : this.api.listItems(query),
                  parentGroup,
                }).pipe(
                  map(({ items, parentGroup }) => ({ items, parentGroup, manufacturer, query })),
                );
              const parentGroup = this.loadParentGroup(parentKey, manufacturer.manufacturer.id);
              if (!publicSection) return loadPage(parentGroup);

              // Older API builds can return an alias for a published factory child.
              return parentGroup.pipe(
                switchMap((verifiedParent) => {
                  if (verifiedParent) return loadPage(of(verifiedParent));
                  return from(
                    this.router.navigate(['/catalogue/sections', publicSection], {
                      queryParams: this.shelfQuery(),
                      replaceUrl: true,
                    }),
                  ).pipe(ignoreElements());
                }),
              );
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
        next: ({ items, parentGroup, manufacturer, query }) => {
          this.manufacturer.set(manufacturer);
          this.parentGroup.set(parentGroup);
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

  protected pageCount(): number {
    return Math.max(1, Math.ceil(this.total() / this.grid.pageSize()));
  }

  protected selectedCollection(): string | null {
    return this.collectionId();
  }

  protected creationReturnUrl(): string {
    return this.router.serializeUrl(
      this.router.createUrlTree(
        ['/catalogue/manufacturers', this.manufacturer()?.manufacturer.id ?? ''],
        { queryParams: this.returnQuery() },
      ),
    );
  }

  private loadParentGroup(
    key: string | undefined,
    manufacturerId: string,
  ): Observable<CatalogueManufacturerGroup | null> {
    if (!key) return of(null);
    return this.api.listManufacturerGroups().pipe(
      switchMap(({ items }) => {
        const group = items.find(
          (row) => row.key === key && row.navigation_kind === 'manufacturer_children',
        );
        if (!group) return of(null);
        return this.api
          .listGroupManufacturers(key, this.parentGroupPage(), this.grid.pageSize())
          .pipe(
            map((page) => (page.items.some((maker) => maker.id === manufacturerId) ? group : null)),
          );
      }),
      catchError(() => of(null)),
    );
  }

  protected filteredResults(): boolean {
    const query = this.itemsQuery();
    return !!query.q?.trim() || !!query.brandId;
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
    return !!this.search.trim() || !!this.brandId || this.sort !== 'catalogue';
  }

  protected clearFilters(): void {
    this.search = '';
    this.brandId = '';
    this.sort = 'catalogue';
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        q: null,
        brand: null,
        sort: null,
        page: null,
        series: null,
        scale: null,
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
        page: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected goToPage(page: number): void {
    if (page < 1 || page > this.pageCount() || page === this.page()) return;
    const request = {
      page,
      manufacturerId: this.manufacturer()?.manufacturer.id ?? '',
      target: 'models' as const,
    };
    this.paginationFocus.set(request);
    void this.router
      .navigate([], {
        relativeTo: this.route,
        queryParams: { page: page === 1 ? null : page },
        queryParamsHandling: 'merge',
      })
      .then(
        (navigated) => {
          if (!navigated && this.paginationFocus() === request) this.paginationFocus.set(null);
        },
        () => {
          if (this.paginationFocus() === request) this.paginationFocus.set(null);
        },
      );
  }

  protected goToSeriesPage(page: number): void {
    if (page < 1 || page > this.seriesPageCount() || page === this.seriesPage()) return;
    const request = {
      page,
      manufacturerId: this.manufacturer()?.manufacturer.id ?? '',
      target: 'series' as const,
    };
    this.paginationFocus.set(request);
    void this.router
      .navigate([], {
        relativeTo: this.route,
        queryParams: { seriesPage: page === 1 ? null : page },
        queryParamsHandling: 'merge',
      })
      .then(
        (navigated) => {
          if (!navigated && this.paginationFocus() === request) this.paginationFocus.set(null);
        },
        () => {
          if (this.paginationFocus() === request) this.paginationFocus.set(null);
        },
      );
  }

  private validPage(value: string | null): number {
    const parsed = Number(value);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : 1;
  }

  ngOnDestroy(): void {
    this.filtersRequest?.unsubscribe();
    this.authRequest?.unsubscribe();
    this.request?.unsubscribe();
  }
}
