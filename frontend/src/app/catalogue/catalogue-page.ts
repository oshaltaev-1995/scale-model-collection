import { Component, computed, DestroyRef, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catchError, finalize, forkJoin, of, Subscription } from 'rxjs';

import {
  CatalogueBrand,
  CatalogueItemQuery,
  CatalogueItemReference,
  CatalogueManufacturerGroup,
  CatalogueManufacturer,
  CatalogueScale,
  catalogueSectionKey,
  CatalogueSeries,
  CatalogueService,
  SARATOV_HISTORICAL_LINEAGE_GROUP,
} from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { CollectionService } from '../core/collection.service';
import { localizedCountNoun } from '../core/localized-count';
import { InfoDisclosure } from '../ui/info-disclosure';
import { SearchablePicker, SearchablePickerOption } from '../ui/searchable-picker';
import { CatalogueGalleryImage } from './catalogue-gallery-image';
import { CatalogueSectionActions } from './catalogue-section-actions';
import { CatalogueSectionHeader } from './catalogue-section-header';

@Component({
  imports: [
    CatalogueGalleryImage,
    CatalogueSectionActions,
    CatalogueSectionHeader,
    FormsModule,
    InfoDisclosure,
    RouterLink,
    SearchablePicker,
  ],
  selector: 'app-catalogue-page',
  styleUrl: './catalogue-page.scss',
  templateUrl: './catalogue-page.html',
})
export class CataloguePage implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueService);
  protected readonly auth = inject(AuthService);
  private readonly collectionsApi = inject(CollectionService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private routeSubscription?: Subscription;
  private authSubscription?: Subscription;
  private itemsRequest?: Subscription;
  private seriesRequest?: Subscription;
  private requestGeneration = 0;

  protected readonly items = signal<CatalogueItemReference[]>([]);
  protected readonly itemsQuery = signal<CatalogueItemQuery>({});
  protected readonly brands = signal<CatalogueBrand[]>([]);
  protected readonly manufacturerGroups = signal<CatalogueManufacturerGroup[]>([]);
  protected readonly navigationManufacturers = signal<CatalogueManufacturer[]>([]);
  protected readonly overviewGroups = signal<CatalogueManufacturerGroup[]>([]);
  protected readonly series = signal<CatalogueSeries[]>([]);
  protected readonly scales = signal<CatalogueScale[]>([]);
  protected readonly loading = signal(true);
  protected readonly filtersLoading = signal(true);
  protected readonly error = signal('');
  protected readonly filtersError = signal('');
  protected readonly paginationFailure = signal(false);
  protected readonly wishlistBusy = signal(new Set<string>());
  protected readonly wishlistError = signal('');
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly pageSize = 24;
  protected readonly saratovGroupKey = SARATOV_HISTORICAL_LINEAGE_GROUP;
  protected readonly sectionKey = catalogueSectionKey(this.route.snapshot.data?.['sectionKey']);
  protected readonly section = computed(() => {
    const key = this.sectionKey;
    if (!key) return null;
    return this.describeGroup(
      this.manufacturerGroups().find((group) => group.key === key) ?? { key, item_count: 0 },
    );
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

  ngOnInit(): void {
    this.authSubscription = this.auth.ensureInitialized().subscribe(() => this.initializePage());
  }

  private initializePage(): void {
    this.loadReferenceData();
    forkJoin({
      overview:
        !this.sectionKey || this.sectionKey === 'saratov-lineage'
          ? this.api.getOverview().pipe(catchError(() => of(null)))
          : of(null),
      manufacturers: this.sectionKey
        ? of(null)
        : this.api.listManufacturers().pipe(catchError(() => of(null))),
    })
      .pipe(takeUntilDestroyed(this.destroyRef))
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
        this.auth.user() && (requestedOwnership === 'owned' || requestedOwnership === 'missing')
          ? requestedOwnership
          : 'all';
      this.presentationGroup =
        this.sectionKey !== 'saratov-lineage' &&
        params.get('group') === SARATOV_HISTORICAL_LINEAGE_GROUP
          ? SARATOV_HISTORICAL_LINEAGE_GROUP
          : '';
      const requestedSort = params.get('sort');
      this.sort =
        requestedSort === 'title' || requestedSort === 'article' ? requestedSort : 'catalogue';
      this.page.set(this.validPage(params.get('page')));
      this.loadSeries(this.manufacturerId || undefined, this.manufacturerGroup || undefined);
      this.loadItems();
    });
  }

  ngOnDestroy(): void {
    this.requestGeneration += 1;
    this.routeSubscription?.unsubscribe();
    this.authSubscription?.unsubscribe();
    this.itemsRequest?.unsubscribe();
    this.seriesRequest?.unsubscribe();
  }

  protected applyFilters(): void {
    const section = this.sectionKey ?? catalogueSectionKey(this.manufacturerGroup);
    void this.router.navigate(section ? ['/catalogue/sections', section] : ['/catalogue'], {
      queryParams: {
        q: this.search.trim() || null,
        manufacturer: this.manufacturerId || null,
        maker: section ? null : this.manufacturerGroup || null,
        brand: this.brandId || null,
        series: this.seriesId || null,
        scale: this.scaleId || null,
        group: null,
        sort: this.sort === 'catalogue' ? null : this.sort,
        ownership: this.ownership === 'all' ? null : this.ownership,
        page: null,
      },
    });
  }

  protected clearFilters(): void {
    this.search = '';
    this.manufacturerId = '';
    this.manufacturerGroup = this.sectionKey ?? '';
    this.brandId = '';
    this.seriesId = '';
    this.scaleId = '';
    this.presentationGroup = '';
    this.sort = 'catalogue';
    this.ownership = 'all';
    void this.router.navigate(
      this.sectionKey ? ['/catalogue/sections', this.sectionKey] : ['/catalogue'],
    );
  }

  protected manufacturerChanged(value: string): void {
    this.manufacturerId = value.startsWith('manufacturer:') ? value.slice(13) : '';
    this.manufacturerGroup = value.startsWith('group:') ? value.slice(6) : '';
    this.presentationGroup = '';
    this.seriesId = '';
    this.loadSeries(this.manufacturerId || undefined, this.manufacturerGroup || undefined);
  }

  protected manufacturerOptions(): SearchablePickerOption[] {
    const manufacturers = this.navigationManufacturers()
      .filter((manufacturer) => (manufacturer.item_count ?? 0) > 0)
      .map((manufacturer) => ({
        value: `manufacturer:${manufacturer.id}`,
        label: manufacturer.display_name || manufacturer.name,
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
        display_name: manufacturer.display_name,
        description: manufacturer.description,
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

  protected catalogueSectionQuery(group: CatalogueManufacturerGroup): { maker: string } | null {
    return catalogueSectionKey(group.key) ||
      group.key.startsWith('manufacturer:') ||
      group.landing_manufacturer_id
      ? null
      : { maker: group.key };
  }

  protected manufacturerFilterValue(): string {
    if (this.manufacturerId) return `manufacturer:${this.manufacturerId}`;
    if (this.manufacturerGroup) return `group:${this.manufacturerGroup}`;
    return '';
  }

  protected seriesOptions(): SearchablePickerOption[] {
    return this.series().map((row) => ({ value: row.id, label: row.display_name || row.name }));
  }

  protected brandOptions(): SearchablePickerOption[] {
    return this.brands().map((row) => ({ value: row.id, label: row.name }));
  }

  protected groupLabel(group: CatalogueManufacturerGroup): string {
    const labels: Record<string, string> = {
      deagostini: 'DeAgostini',
      'nash-avtoprom': $localize`:@@cataloguePublicMakerNap:Our Autoprom`,
      'saratov-lineage': $localize`:@@cataloguePublicMakerSaratov:Saratov line`,
    };
    if (group.key === 'saratov-lineage') return labels[group.key];
    return group.display_name ?? group.name ?? labels[group.key] ?? group.key;
  }

  protected recordCountLabel(count: number): string {
    return localizedCountNoun(count, 'record');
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

  protected retry(): void {
    this.loadItems();
  }

  protected pageCount(): number {
    return Math.max(1, Math.ceil(this.total() / this.pageSize));
  }

  protected resultSummary(): string {
    const count = this.total();
    return $localize`:@@catalogueResultCount:${count}:INTERPOLATION: Catalogue records`;
  }

  protected itemMeta(item: CatalogueItemReference): string {
    return [
      item.series?.display_name || item.series?.name,
      item.scale?.display_name,
      item.issue_number ? `#${item.issue_number}` : item.article_number,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected hasFilters(): boolean {
    return Boolean(
      this.search.trim() ||
      this.manufacturerId ||
      (!this.sectionKey && this.manufacturerGroup) ||
      this.brandId ||
      this.seriesId ||
      this.scaleId ||
      this.presentationGroup ||
      this.sort !== 'catalogue' ||
      this.ownership !== 'all',
    );
  }

  protected toggleWishlist(item: CatalogueItemReference): void {
    if (!this.auth.user()) {
      void this.router.navigate(['/login'], {
        queryParams: { returnUrl: this.router.url },
      });
      return;
    }
    if (this.wishlistBusy().has(item.id)) return;
    this.wishlistError.set('');
    this.wishlistBusy.update((value) => new Set(value).add(item.id));
    const request =
      item.wishlist_state === 'active' && item.wishlist_item_id
        ? this.collectionsApi.dismissWishlist(item.wishlist_item_id)
        : this.collectionsApi.addCatalogueWishlist(item.id);
    request.pipe(finalize(() => this.finishWishlist(item.id))).subscribe({
      next: (wishlist) => {
        this.items.update((rows) =>
          rows.map((row) =>
            row.id === item.id
              ? {
                  ...row,
                  wishlist_state: wishlist.state,
                  wishlist_item_id: wishlist.id,
                }
              : row,
          ),
        );
      },
      error: () =>
        this.wishlistError.set(
          $localize`:@@catalogueWishlistError:Could not update this Wishlist item.`,
        ),
    });
  }

  protected wishlistLabel(item: CatalogueItemReference): string {
    return item.wishlist_state === 'active'
      ? $localize`:@@catalogueInWishlist:In Wishlist`
      : $localize`:@@catalogueAddWishlist:Add to Wishlist`;
  }

  private finishWishlist(itemId: string): void {
    this.wishlistBusy.update((value) => {
      const next = new Set(value);
      next.delete(itemId);
      return next;
    });
  }

  private loadReferenceData(): void {
    this.filtersLoading.set(true);
    this.filtersError.set('');
    forkJoin({
      brands: this.api.listBrands(),
      manufacturerGroups: this.api.listManufacturerGroups(),
      scales: this.api.listScales(),
    })
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.filtersLoading.set(false)),
      )
      .subscribe({
        next: ({ brands, manufacturerGroups, scales }) => {
          this.brands.set(brands.items);
          this.manufacturerGroups.set(manufacturerGroups.items);
          this.scales.set(scales.items);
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
      description: presentation?.description ?? group.description,
    };
  }

  private loadSeries(manufacturerId?: string, manufacturerGroup?: string): void {
    this.seriesRequest?.unsubscribe();
    this.seriesRequest = this.api.listSeries(manufacturerId, manufacturerGroup).subscribe({
      next: (page) => this.series.set(page.items),
      error: () => this.series.set([]),
    });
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
      ownership: this.ownership,
      page: this.page(),
      pageSize: this.pageSize,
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
