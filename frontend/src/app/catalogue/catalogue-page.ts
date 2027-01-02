import { MOBILE_WORKSPACE } from '../mobile/mobile-mode';
import {
  afterRenderEffect,
  Component,
  computed,
  DestroyRef,
  ElementRef,
  inject,
  OnDestroy,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, NavigationStart, Router, RouterLink } from '@angular/router';
import { localizedCountNoun as countNoun } from '../core/localized-count';
import { groupingLabel } from './grouping-label';
import { catalogueShelfQuery } from './catalogue-shelf-query';
import { catchError, finalize, forkJoin, of, Subscription } from 'rxjs';

import {
  CatalogueItemQuery,
  CatalogueItemReference,
  CatalogueManufacturerGroup,
  CatalogueManufacturer,
  catalogueSectionKey,
  CatalogueService,
  SARATOV_HISTORICAL_LINEAGE_GROUP,
} from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { canAdministerSite } from '../core/catalogue-access';
import { SearchablePicker, SearchablePickerOption } from '../ui/searchable-picker';
import { CatalogueCard } from './catalogue-card';
import { CatalogueFilterToolbar } from './catalogue-filter-toolbar';
import { CatalogueFilterOptionsService } from '../core/catalogue-filter-options.service';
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
    FormsModule,
    RouterLink,
    SearchablePicker,
  ],
  selector: 'app-catalogue-page',
  styleUrl: './catalogue-page.scss',
  templateUrl: './catalogue-page.html',
})
export class CataloguePage implements OnInit, OnDestroy {
  protected readonly mobile = inject(MOBILE_WORKSPACE);
  protected readonly canAdministerSite = canAdministerSite;
  protected readonly release = inject(ReleaseFeatures);
  private readonly api = inject(CatalogueService);
  protected readonly auth = inject(AuthService);
  protected readonly count = viewChild(CatalogueCount);
  private readonly route = inject(ActivatedRoute);
  protected readonly shelfQuery = catalogueShelfQuery(this.route);
  private readonly router = inject(Router);
  private readonly initialNavigationTrigger = this.router.currentNavigation()?.trigger;
  private readonly destroyRef = inject(DestroyRef);
  private readonly filterToolbar = viewChild(CatalogueFilterToolbar);
  private readonly filterOptions = inject(CatalogueFilterOptionsService);
  private readonly searchFocusRequested = signal(false);
  private readonly overviewLoading = signal(true);
  private readonly manufacturersHeading = viewChild<ElementRef<HTMLHeadingElement>>(
    'catalogueManufacturersHeading',
  );
  private readonly paginationFocus = signal<{ page: number } | null>(null);
  private routeSubscription?: Subscription;
  private authSubscription?: Subscription;
  private itemsRequest?: Subscription;
  private requestGeneration = 0;

  protected readonly items = signal<CatalogueItemReference[]>([]);
  protected readonly itemsQuery = signal<CatalogueItemQuery>({});
  protected readonly brands = signal<SearchablePickerOption[]>([]);
  protected readonly manufacturerGroups = signal<CatalogueManufacturerGroup[]>([]);
  protected readonly navigationManufacturers = signal<CatalogueManufacturer[]>([]);
  protected readonly overviewGroups = signal<CatalogueManufacturerGroup[]>([]);
  protected readonly loading = signal(true);
  protected readonly filtersLoading = signal(true);
  protected readonly error = signal('');
  protected readonly filtersError = signal('');
  protected readonly paginationFailure = signal(false);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  private readonly grid = injectCatalogueGrid(() => {
    if (this.routeSubscription && this.modelBrowserVisible()) this.loadItems();
  });
  protected readonly searchOpen = signal(false);
  protected readonly modelBrowserVisible = signal(false);
  protected readonly searchPage = this.route.snapshot.data?.['catalogueSearch'] === true;
  protected readonly cataloguePage = signal(1);
  protected readonly cataloguePageCount = computed(() =>
    Math.max(1, Math.ceil(this.catalogueSections().length / this.grid.cataloguePageSize())),
  );
  protected readonly currentCataloguePage = computed(() =>
    Math.min(this.cataloguePage(), this.cataloguePageCount()),
  );
  protected readonly visibleCatalogues = computed(() => {
    const page = this.currentCataloguePage();
    return this.catalogueSections().slice(
      (page - 1) * this.grid.cataloguePageSize(),
      page * this.grid.cataloguePageSize(),
    );
  });
  protected readonly saratovGroupKey = SARATOV_HISTORICAL_LINEAGE_GROUP;
  protected readonly sectionKey = catalogueSectionKey(this.route.snapshot.data?.['sectionKey']);
  protected readonly modelNoun = countNoun;
  protected readonly groupKey = signal('');
  protected readonly publicGroups = computed(() =>
    this.overviewGroups().filter(
      (group) => group.key !== SARATOV_HISTORICAL_LINEAGE_GROUP && group.item_count > 0,
    ),
  );
  protected readonly sectionGroup = computed(() =>
    this.groupKey()
      ? this.publicGroups().find((group) => group.key === this.groupKey())
      : this.manufacturerGroups().find((group) => group.key === this.sectionKey),
  );
  protected readonly section = computed(() => {
    if (this.groupKey()) return this.sectionGroup() ?? null;
    const key = this.sectionKey;
    if (!key) return null;
    return this.describeGroup(this.sectionGroup() ?? { key, item_count: 0 });
  });

  protected search = '';
  protected manufacturerId = '';
  protected manufacturerGroup = '';
  protected brandId = '';
  protected seriesId = '';
  protected scaleId = '';
  protected presentationGroup = '';
  protected sort: 'catalogue' | 'title' | 'article' = 'catalogue';
  protected ownership: 'all' | 'owned' | 'missing' = 'all';

  constructor() {
    this.router.events.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((event) => {
      if (event instanceof NavigationStart && event.navigationTrigger !== 'imperative') {
        this.searchFocusRequested.set(false);
      }
    });
    afterRenderEffect(() => {
      if (
        !this.searchFocusRequested() ||
        this.overviewLoading() ||
        this.filtersLoading() ||
        !this.searchOpen()
      )
        return;
      const toolbar = this.filterToolbar();
      if (!toolbar) return;
      this.searchFocusRequested.set(false);
      toolbar.focusSearch();
    });
    afterRenderEffect(() => {
      const request = this.paginationFocus();
      if (!request || this.currentCataloguePage() !== request.page) return;
      const heading = this.manufacturersHeading()?.nativeElement;
      if (!heading) return;
      this.paginationFocus.set(null);
      heading.focus({ preventScroll: true });
      heading.scrollIntoView?.({ block: 'start', behavior: 'auto' });
    });
  }

  ngOnInit(): void {
    this.authSubscription = this.auth.ensureInitialized().subscribe(() => this.initializePage());
  }

  private initializePage(): void {
    this.loadReferenceData();
    this.overviewLoading.set(true);
    forkJoin({
      overview:
        !this.sectionKey || this.sectionKey === 'saratov-lineage'
          ? this.api.getOverview().pipe(catchError(() => of(null)))
          : of(null),
      manufacturers: this.sectionKey
        ? of(null)
        : this.api.listManufacturers().pipe(catchError(() => of(null))),
    })
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.overviewLoading.set(false)),
      )
      .subscribe((result) => {
        this.navigationManufacturers.set(result.manufacturers?.items ?? []);
        this.overviewGroups.set(result.overview?.presentation_groups ?? []);
      });
    this.routeSubscription = this.route.queryParamMap.subscribe((params) => {
      this.search = params.get('q') ?? '';
      this.manufacturerId = params.get('manufacturer') ?? '';
      this.manufacturerGroup = this.sectionKey ?? params.get('maker') ?? '';
      this.brandId = params.get('brand') ?? '';
      this.seriesId = params.get('series') ?? '';
      this.scaleId = params.get('scale') ?? '';
      const requestedOwnership = params.get('ownership');
      this.ownership =
        this.release.personalCollectionsEnabled &&
        this.auth.user() &&
        (requestedOwnership === 'owned' || requestedOwnership === 'missing')
          ? requestedOwnership
          : 'all';
      const group = params.get('group') ?? '';
      this.presentationGroup =
        !this.sectionKey && /^[a-z0-9][a-z0-9_-]{0,79}$/.test(group) ? group : '';
      this.groupKey.set(group === SARATOV_HISTORICAL_LINEAGE_GROUP ? '' : this.presentationGroup);
      const requestedSort = params.get('sort');
      this.sort =
        requestedSort === 'title' || requestedSort === 'article' ? requestedSort : 'catalogue';
      this.page.set(this.validPage(params.get('page')));
      this.cataloguePage.set(this.validPage(params.get('cataloguePage')));
      if (this.paginationFocus()?.page !== this.cataloguePage()) this.paginationFocus.set(null);
      this.modelBrowserVisible.set(
        Boolean(
          this.sectionKey ||
          this.groupKey() ||
          this.searchPage ||
          this.hasFilters() ||
          params.get('page') ||
          (this.release.personalCollectionsEnabled && params.get('addToCollection')) ||
          params.get('focusSearch') === 'true',
        ),
      );
      if (params.get('focusSearch') === 'true') this.searchOpen.set(true);
      const trigger = this.router.currentNavigation()?.trigger ?? this.initialNavigationTrigger;
      this.searchFocusRequested.set(
        params.get('focusSearch') === 'true' && trigger !== 'popstate' && trigger !== 'hashchange',
      );
      this.loadItems();
    });
  }

  ngOnDestroy(): void {
    this.requestGeneration += 1;
    this.routeSubscription?.unsubscribe();
    this.authSubscription?.unsubscribe();
    this.itemsRequest?.unsubscribe();
  }

  private collectionParams() {
    const params = this.route.snapshot.queryParamMap;
    return {
      ...this.shelfQuery(),
      addToCollection: this.release.personalCollectionsEnabled
        ? params.get('addToCollection')
        : null,
    };
  }

  protected applyFilters(): void {
    const requestedSection = this.sectionKey ?? catalogueSectionKey(this.manufacturerGroup);
    const section = requestedSection === 'soviet-factory-models' ? null : requestedSection;
    void this.router.navigate(
      section
        ? ['/catalogue/sections', section]
        : [
            this.searchPage || this.manufacturerGroup === 'soviet-factory-models'
              ? '/catalogue/search'
              : '/catalogue',
          ],
      {
        queryParams: {
          q: this.search.trim() || null,
          manufacturer: this.manufacturerId || null,
          maker: section ? null : this.manufacturerGroup || null,
          brand: this.brandId || null,
          series: this.seriesId || null,
          scale: this.scaleId || null,
          group: this.groupKey() || null,
          sort: this.sort === 'catalogue' ? null : this.sort,
          ownership:
            this.release.personalCollectionsEnabled && this.ownership !== 'all'
              ? this.ownership
              : null,
          page: null,
          ...this.collectionParams(),
        },
      },
    );
  }

  protected refreshAfterCollectionChange(): void {
    this.count()?.refresh();
    if (this.release.personalCollectionsEnabled && this.ownership !== 'all') this.loadItems();
  }

  protected clearFilters(): void {
    this.search = '';
    this.manufacturerId = '';
    this.manufacturerGroup = this.sectionKey ?? '';
    this.brandId = '';
    this.seriesId = '';
    this.scaleId = '';
    this.presentationGroup = this.groupKey();
    this.sort = 'catalogue';
    this.ownership = 'all';
    void this.router.navigate(
      this.sectionKey
        ? ['/catalogue/sections', this.sectionKey]
        : [this.searchPage ? '/catalogue/search' : '/catalogue'],
      {
        queryParams: {
          ...this.collectionParams(),
          ...(this.groupKey() ? { group: this.groupKey() } : {}),
        },
      },
    );
  }

  protected creationReturnUrl(): string {
    const url = this.router.parseUrl(this.router.url || '/catalogue');
    if (!this.release.personalCollectionsEnabled) {
      delete url.queryParams['addToCollection'];
      delete url.queryParams['ownership'];
    }
    return this.router.serializeUrl(url);
  }

  protected manufacturerChanged(value: string): void {
    this.manufacturerId = value.startsWith('manufacturer:') ? value.slice(13) : '';
    this.manufacturerGroup = value.startsWith('group:') ? value.slice(6) : '';
    this.presentationGroup = '';
    this.seriesId = '';
    this.applyFilters();
  }

  protected manufacturerOptions(): SearchablePickerOption[] {
    const manufacturers = this.navigationManufacturers()
      .filter((manufacturer) => (manufacturer.item_count ?? 0) > 0)
      .map((manufacturer) => ({
        value: `manufacturer:${manufacturer.id}`,
        label: manufacturer.navigation_label || manufacturer.display_name || manufacturer.name,
        description: $localize`:@@cataloguePickerItemCount:${manufacturer.item_count ?? 0}:ITEM_COUNT: records`,
      }));
    const groups = this.manufacturerGroups().map((group) => ({
      value: `group:${group.key}`,
      label: this.groupLabel(group),
      description: $localize`:@@cataloguePickerItemCount:${group.item_count}:ITEM_COUNT: records`,
    }));
    return [...manufacturers, ...groups];
  }

  protected catalogueSections(): CatalogueManufacturerGroup[] {
    const groups = this.manufacturerGroups()
      .filter((group) => group.item_count > 0)
      .map((group) => this.describeGroup(group));
    const ownerManagedManufacturers = this.navigationManufacturers()
      .filter(
        (manufacturer) =>
          (manufacturer.item_count ?? 0) > 0 || manufacturer.is_catalogue_placeholder,
      )
      .map((manufacturer) => ({
        key: `manufacturer:${manufacturer.id}`,
        item_count: manufacturer.item_count ?? 0,
        name: manufacturer.name,
        display_name: manufacturer.navigation_label || manufacturer.display_name,
        logo_url: manufacturer.logo_url,
        logo_source_url: manufacturer.logo_source_url,
        logo_attribution: manufacturer.logo_attribution,
        public_slug: manufacturer.public_slug || manufacturer.id,
        is_catalogue_placeholder:
          manufacturer.is_catalogue_placeholder && (manufacturer.item_count ?? 0) === 0,
      }));
    return [...groups, ...ownerManagedManufacturers];
  }

  protected catalogueSectionLink(group: CatalogueManufacturerGroup): string[] {
    if (catalogueSectionKey(group.key)) return ['/catalogue/sections', group.key];
    if (group.landing_manufacturer_id) {
      return ['/catalogue/manufacturers', group.landing_manufacturer_id];
    }
    if (group.key.startsWith('manufacturer:')) {
      return ['/catalogue/manufacturers', group.public_slug || group.key.slice(13)];
    }
    return ['/catalogue'];
  }

  protected catalogueSectionQuery(group: CatalogueManufacturerGroup) {
    const dedicated =
      catalogueSectionKey(group.key) ||
      group.key.startsWith('manufacturer:') ||
      group.landing_manufacturer_id;
    return {
      maker: dedicated ? null : group.key,
      ...this.collectionParams(),
    };
  }

  protected manufacturerFilterValue(): string {
    if (this.manufacturerId) return `manufacturer:${this.manufacturerId}`;
    if (this.manufacturerGroup) return `group:${this.manufacturerGroup}`;
    return '';
  }

  protected brandOptions(): SearchablePickerOption[] {
    return this.brands();
  }

  protected groupLabel(group: CatalogueManufacturerGroup): string {
    const labels: Record<string, string> = {
      deagostini: 'DeAgostini',
      'nash-avtoprom': $localize`:@@cataloguePublicMakerNap:Nash Avtoprom (NAP)`,
      'saratov-lineage': $localize`:@@cataloguePublicMakerSaratov:Saratov line`,
    };
    const title = group.display_name ?? group.name ?? labels[group.key] ?? group.key;
    return groupingLabel(group.key, title);
  }

  protected goToPage(page: number): void {
    if (page < 1 || (!this.paginationFailure() && page > this.pageCount()) || page === this.page())
      return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page: page === 1 ? null : page },
      queryParamsHandling: 'merge',
    });
  }

  protected goToCataloguePage(page: number): void {
    if (page < 1 || page > this.cataloguePageCount() || page === this.currentCataloguePage())
      return;
    const request = { page };
    this.paginationFocus.set(request);
    void this.router
      .navigate([], {
        relativeTo: this.route,
        queryParams: { cataloguePage: page === 1 ? null : page },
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

  protected retry(): void {
    this.loadItems();
  }

  protected pageCount(): number {
    return Math.max(1, Math.ceil(this.total() / this.grid.pageSize()));
  }

  protected resultSummary(): string {
    const count = this.total();
    return $localize`:@@catalogueResultCount:Catalogue results: ${count}:INTERPOLATION:`;
  }

  protected hasFilters(): boolean {
    return Boolean(
      this.search.trim() ||
      this.manufacturerId ||
      (!this.sectionKey && this.manufacturerGroup) ||
      this.brandId ||
      this.seriesId ||
      this.scaleId ||
      (this.presentationGroup && !this.groupKey()) ||
      this.sort !== 'catalogue' ||
      (this.release.personalCollectionsEnabled && this.ownership !== 'all'),
    );
  }

  protected filteredResults(): boolean {
    const query = this.itemsQuery();
    return !!(
      query.q?.trim() ||
      query.manufacturerId ||
      query.brandId ||
      query.seriesId ||
      query.scaleId ||
      query.presentationGroup ||
      (query.ownership && query.ownership !== 'all')
    );
  }

  protected loadReferenceData(): void {
    this.filtersLoading.set(true);
    this.filtersError.set('');
    forkJoin({
      brands: this.filterOptions.brands().pipe(
        catchError((error: unknown) => {
          this.filtersError.set(this.api.errorMessage(error));
          return of([]);
        }),
      ),
      manufacturerGroups: this.api.listManufacturerGroups(),
    })
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.filtersLoading.set(false)),
      )
      .subscribe({
        next: ({ brands, manufacturerGroups }) => {
          this.brands.set(brands);
          this.manufacturerGroups.set(manufacturerGroups.items);
        },
        error: (error) => this.filtersError.set(this.api.errorMessage(error)),
      });
  }

  private describeGroup(group: CatalogueManufacturerGroup): CatalogueManufacturerGroup {
    const key = group.key === 'saratov-lineage' ? SARATOV_HISTORICAL_LINEAGE_GROUP : group.key;
    const presentation = this.overviewGroups().find((row) => row.key === key);
    return {
      ...group,
      display_name: presentation?.display_name ?? group.display_name,
      description: group.description ?? presentation?.description,
    };
  }

  private loadItems(): void {
    const generation = ++this.requestGeneration;
    this.itemsRequest?.unsubscribe();
    this.loading.set(true);
    this.error.set('');
    this.paginationFailure.set(false);
    const query: CatalogueItemQuery = {
      q: this.search,
      manufacturerId: this.manufacturerId,
      manufacturerGroup: this.manufacturerGroup,
      brandId: this.brandId,
      seriesId: this.seriesId,
      scaleId: this.scaleId,
      presentationGroup: this.presentationGroup,
      sort: this.sort,
      ownership: this.release.personalCollectionsEnabled ? this.ownership : 'all',
      page: this.page(),
      pageSize: this.grid.pageSize(),
    };
    this.itemsRequest = this.api
      .listItems(query)
      .pipe(
        finalize(() => {
          if (generation === this.requestGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (generation !== this.requestGeneration) return;
          this.itemsQuery.set(query);
          this.items.set(result.items);
          this.total.set(result.total);
          this.page.set(result.page);
        },
        error: (error) => {
          if (generation !== this.requestGeneration) return;
          this.items.set([]);
          this.total.set(0);
          this.paginationFailure.set(this.page() > 1);
          this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private validPage(value: string | null): number {
    const parsed = Number(value);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : 1;
  }
}
