import { NgTemplateOutlet } from '@angular/common';
import {
  afterNextRender,
  Component,
  computed,
  ElementRef,
  HostListener,
  inject,
  Injector,
  OnDestroy,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { catchError, finalize, forkJoin, Observable, of, Subscription, switchMap } from 'rxjs';

import { CataloguePagination } from '../catalogue/catalogue-pagination';

import {
  CatalogueItemReference,
  CatalogueManufacturer,
  CatalogueManufacturerGroup,
  CataloguePrimaryImage,
  CatalogueScale,
  CatalogueSeries,
  CatalogueService,
} from '../core/catalogue.service';

import {
  CollectionService,
  CollectionSummary,
  WishlistItem,
  WishlistPriority,
  WishlistState,
  activeCollectionChoices,
  actualDefaultCollection,
} from '../core/collection.service';
import { DisplayFormatService } from '../core/display-format.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';
import { SearchablePicker, SearchablePickerOption } from '../ui/searchable-picker';

import { WorkspaceScope } from '../core/workspace-scope';
import { WishlistDialog } from './wishlist-dialog';

@Component({
  imports: [
    CatalogueMediaPlaceholder,
    DialogFocusDirective,
    FormsModule,
    CataloguePagination,
    NgTemplateOutlet,
    RouterLink,
    SearchablePicker,
    WishlistDialog,
  ],
  selector: 'app-wishlist-page',
  styleUrl: './wishlist-page.scss',
  templateUrl: './wishlist-page.html',
})
export class WishlistPage implements OnInit, OnDestroy {
  protected readonly workspace = inject(WorkspaceScope);
  private readonly api = inject(CollectionService);
  private readonly catalogueApi = inject(CatalogueService);
  private readonly display = inject(DisplayFormatService);
  private readonly router = inject(Router);
  private readonly injector = inject(Injector);
  private readonly savedModelsHeading = viewChild<ElementRef<HTMLElement>>('savedModelsHeading');
  private focusAfterLoad = false;
  private wishlistRequest?: Subscription;
  private previewRequest?: Subscription;
  private catalogueSeriesRequest?: Subscription;
  private wishlistRequestGeneration = 0;
  private appliedQuery?: Parameters<CollectionService['listWishlist']>[0];
  private readonly renewedPreviewUrls = new Set<string>();
  protected readonly failedPreviewUrls = signal<ReadonlySet<string>>(new Set());
  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly items = signal<WishlistItem[]>([]);
  protected readonly state = signal<WishlistState>('active');
  protected readonly loading = signal(false);
  protected readonly error = signal('');
  protected readonly listError = signal('');
  protected readonly dialogError = signal('');
  protected readonly dialogPending = signal(false);
  private readonly pendingRowIds = signal<ReadonlySet<string>>(new Set());
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  private readonly pageSize = 12;
  protected readonly pageCount = computed(() =>
    Math.max(1, Math.ceil(this.total() / this.pageSize)),
  );
  protected readonly catalogueItems = computed(() =>
    this.items().filter((item) => item.catalogue_item_id),
  );
  protected readonly manualItems = computed(() =>
    this.items().filter((item) => !item.catalogue_item_id),
  );
  protected readonly showForm = signal(false);
  protected readonly editingId = signal<string | null>(null);
  protected readonly unavailableTargetReset = signal(false);
  protected readonly converting = signal<WishlistItem | null>(null);
  protected readonly conversionMode = signal<'create' | 'existing'>('create');
  protected readonly existingItems = signal<
    import('../core/collection.service').PersonalSearchResult[]
  >([]);
  protected readonly createMode = signal<'catalogue' | 'manual'>('catalogue');
  protected readonly catalogueResults = signal<CatalogueItemReference[]>([]);
  protected readonly catalogueResultPage = signal(1);
  protected readonly catalogueResultTotal = signal(0);
  protected readonly catalogueSearching = signal(false);
  protected readonly selectedCatalogueItem = signal<CatalogueItemReference | null>(null);
  protected readonly catalogueManufacturers = signal<CatalogueManufacturer[]>([]);
  protected readonly catalogueManufacturerGroups = signal<CatalogueManufacturerGroup[]>([]);
  private readonly catalogueAllSeries = signal<CatalogueSeries[]>([]);
  protected readonly catalogueSeries = signal<CatalogueSeries[]>([]);
  protected readonly catalogueScales = signal<CatalogueScale[]>([]);
  protected readonly catalogueFiltersLoading = signal(false);
  private catalogueFiltersLoaded = false;
  protected readonly filtersOpen = signal(!this.mobileViewport());
  protected search = '';
  protected catalogueQuery = '';
  protected catalogueManufacturerId = '';
  protected catalogueSeriesId = '';
  protected catalogueScaleId = '';
  protected existingItemQuery = '';
  protected priorityFilter: '' | WishlistPriority = '';
  protected targetFilter = '';
  protected name = '';
  protected manufacturer = '';
  protected modelNumber = '';
  protected articleNumber = '';
  protected series = '';
  protected scale = '';
  protected desiredVariant = '';
  protected desiredCondition = '';
  protected maximumPrice: number | null = null;
  protected currency = '';
  protected priority: WishlistPriority = 'normal';
  protected notes = '';
  protected targetCollectionId = '';
  protected conversionCollectionId = '';
  protected existingCollectionItemId = '';
  protected conversionRole: 'collection' | 'duplicate' = 'collection';
  protected actualCondition = '';
  protected recordAcquisition = false;
  protected acquisitionType = 'purchase';
  protected acquisitionDate = '';
  protected acquisitionPrecision = 'exact_day';
  protected acquisitionDisplay = '';
  protected sellerName = '';
  protected source = '';
  protected actualPrice: number | null = null;
  protected actualCurrency = '';
  protected acquisitionNotes = '';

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
      error: () =>
        this.error.set($localize`:@@wishlistCollectionsError:Could not load collections.`),
    });
    this.load();
  }

  ngOnDestroy(): void {
    this.wishlistRequestGeneration += 1;
    this.wishlistRequest?.unsubscribe();
    this.previewRequest?.unsubscribe();
    this.catalogueSeriesRequest?.unsubscribe();
  }

  protected chooseState(state: WishlistState): void {
    this.state.set(state);
    this.page.set(1);
    this.total.set(0);
    this.focusAfterLoad = false;
    this.load();
  }

  protected goToPage(page: number): void {
    const target = Math.max(1, Math.min(this.pageCount(), page));
    if (target === this.page()) return;
    this.page.set(target);
    this.focusAfterLoad = true;
    this.load(this.appliedQuery);
  }

  protected load(applied?: Parameters<CollectionService['listWishlist']>[0]): void {
    const requestGeneration = ++this.wishlistRequestGeneration;
    this.wishlistRequest?.unsubscribe();
    this.previewRequest?.unsubscribe();
    this.renewedPreviewUrls.clear();
    this.failedPreviewUrls.set(new Set());
    this.items.set([]);
    this.loading.set(true);
    this.listError.set('');
    this.appliedQuery = {
      ...(applied ?? {
        state: this.state(),
        q: this.search,
        priority: this.priorityFilter || undefined,
        target_collection_id: this.targetFilter || undefined,
      }),
      page: this.page(),
      page_size: this.pageSize,
    };
    this.wishlistRequest = this.api
      .listWishlist(this.appliedQuery)
      .pipe(
        switchMap((result) => {
          const lastPage = Math.max(1, Math.ceil(result.total / this.pageSize));
          if (requestGeneration === this.wishlistRequestGeneration && this.page() > lastPage) {
            this.page.set(lastPage);
            this.appliedQuery = { ...this.appliedQuery!, page: lastPage };
            return this.api.listWishlist(this.appliedQuery);
          }
          return of(result);
        }),
        finalize(() => {
          if (requestGeneration === this.wishlistRequestGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (requestGeneration !== this.wishlistRequestGeneration) return;
          this.items.set(result.items);
          this.total.set(result.total);
          this.page.set(result.page);
          if (this.focusAfterLoad) {
            this.focusAfterLoad = false;
            afterNextRender(
              () => {
                if (requestGeneration !== this.wishlistRequestGeneration) return;
                const heading = this.savedModelsHeading()?.nativeElement;
                heading?.focus({ preventScroll: true });
                heading?.scrollIntoView?.({ block: 'start', behavior: 'auto' });
              },
              { injector: this.injector },
            );
          }
        },
        error: () => {
          if (requestGeneration !== this.wishlistRequestGeneration) return;
          this.listError.set($localize`:@@wishlistLoadError:Could not load Favourites.`);
        },
      });
  }

  protected wishlistCardMetadata(item: WishlistItem): string {
    const issue = item.catalogue_preview?.issue_number;
    return [item.scale, issue ? `#${issue}` : item.model_number || item.article_number]
      .filter(Boolean)
      .join(' · ');
  }

  protected onPreviewError(item: WishlistItem, image: CataloguePrimaryImage): void {
    if (!this.items().includes(item) || this.failedPreviewUrls().has(image.url)) return;
    this.failedPreviewUrls.update((failed) => new Set([...failed, image.url]));
    const query = this.appliedQuery;
    if (!query || (this.previewRequest && !this.previewRequest.closed)) return;
    const expired = Date.parse(image.url_expires_at) <= Date.now();
    if (this.renewedPreviewUrls.has(image.url) && !expired) return;

    // Renew the displayed page, using its applied filters even while the search form is edited.
    const generation = this.wishlistRequestGeneration;
    this.previewRequest = this.api.listWishlist(query).subscribe({
      next: ({ items }) => {
        if (generation !== this.wishlistRequestGeneration) return;
        const byId = new Map(items.map((row) => [row.id, row]));
        const failed = new Set<string>();
        this.renewedPreviewUrls.clear();
        this.items.update((rows) =>
          rows.map((row) => {
            const refreshed = byId.get(row.id);
            const preview =
              refreshed?.catalogue_item_id === row.catalogue_item_id
                ? (refreshed?.catalogue_preview ?? null)
                : null;
            const grant = preview?.image;
            if (grant) {
              this.renewedPreviewUrls.add(grant.url);
              if (
                this.failedPreviewUrls().has(grant.url) ||
                Date.parse(grant.url_expires_at) <= Date.now()
              )
                failed.add(grant.url);
            }
            return { ...row, catalogue_preview: preview };
          }),
        );
        this.failedPreviewUrls.set(failed);
      },
      // Keep the affected image as a neutral placeholder if the renewal request fails.
      error: () => undefined,
    });
  }

  protected applyFilters(): void {
    this.page.set(1);
    this.total.set(0);
    this.focusAfterLoad = false;
    this.load();
    if (this.mobileViewport()) this.filtersOpen.set(false);
  }

  protected clearFilters(): void {
    this.search = '';
    this.priorityFilter = '';
    this.targetFilter = '';
    this.page.set(1);
    this.total.set(0);
    this.focusAfterLoad = false;
    this.load();
    if (this.mobileViewport()) this.filtersOpen.set(false);
  }

  protected activeFilterCount(): number {
    return (
      Number(Boolean(this.search.trim())) +
      Number(Boolean(this.priorityFilter)) +
      Number(Boolean(this.targetFilter))
    );
  }

  protected newItem(): void {
    this.resetForm();
    this.dialogError.set('');
    this.loadCatalogueFilters();
    this.showForm.set(true);
  }

  protected closeForm(): void {
    if (this.dialogPending()) return;
    this.showForm.set(false);
    this.dialogError.set('');
    this.unavailableTargetReset.set(false);
  }

  protected closeConversion(): void {
    if (this.dialogPending()) return;
    this.converting.set(null);
    this.dialogError.set('');
  }

  @HostListener('document:keydown.escape')
  protected closeDialog(): void {
    if (this.dialogPending()) return;
    if (this.showForm()) this.closeForm();
    else if (this.converting()) this.closeConversion();
  }

  protected edit(item: WishlistItem): void {
    this.dialogError.set('');
    this.editingId.set(item.id);
    this.createMode.set(item.catalogue_item_id ? 'catalogue' : 'manual');
    this.name = item.name;
    this.manufacturer = item.manufacturer ?? '';
    this.modelNumber = item.model_number ?? '';
    this.articleNumber = item.article_number ?? '';
    this.series = item.series ?? '';
    this.scale = item.scale ?? '';
    this.desiredVariant = item.desired_variant ?? '';
    this.desiredCondition = item.desired_condition ?? '';
    this.maximumPrice = item.maximum_price === null ? null : Number(item.maximum_price);
    this.currency = item.currency ?? '';
    this.priority = item.priority;
    this.notes = item.notes ?? '';
    const target = this.collections().find((row) => row.id === item.target_collection_id);
    const unavailableTarget = Boolean(item.target_collection_id && (!target || target.archived_at));
    this.targetCollectionId = unavailableTarget ? '' : (item.target_collection_id ?? '');
    this.unavailableTargetReset.set(unavailableTarget);
    this.showForm.set(true);
  }

  protected save(): void {
    if (this.dialogPending()) return;
    if ((this.maximumPrice === null) !== !this.currency.trim()) {
      this.dialogError.set(
        $localize`:@@wishlistMoneyPairError:Maximum price and currency must be entered together.`,
      );
      return;
    }
    if (!this.editingId() && this.createMode() === 'catalogue') {
      const selected = this.selectedCatalogueItem();
      if (!selected) {
        this.dialogError.set($localize`:@@wishlistCatalogueRequired:Choose a Catalogue model.`);
        return;
      }
      this.dialogPending.set(true);
      this.api
        .addCatalogueWishlist(selected.id, {
          priority: this.priority,
          notes: this.notes || null,
          target_collection_id: this.targetCollectionId || null,
          desired_variant: this.desiredVariant || null,
          desired_condition: this.desiredCondition || null,
          maximum_price: this.maximumPrice,
          currency: this.currency || null,
        })
        .pipe(finalize(() => this.dialogPending.set(false)))
        .subscribe({
          next: () => {
            this.showForm.set(false);
            this.resetForm();
            this.load();
          },
          error: () =>
            this.dialogError.set($localize`:@@wishlistSaveError:Could not save Favourites item.`),
        });
      return;
    }
    if (!this.name.trim()) return;
    const input: Record<string, unknown> = {
      desired_variant: this.desiredVariant || null,
      desired_condition: this.desiredCondition || null,
      maximum_price: this.maximumPrice,
      currency: this.currency || null,
      priority: this.priority,
      notes: this.notes || null,
      target_collection_id: this.targetCollectionId || null,
    };
    if (this.createMode() === 'manual') {
      Object.assign(input, {
        name: this.name,
        manufacturer: this.manufacturer || null,
        model_number: this.modelNumber || null,
        article_number: this.articleNumber || null,
        series: this.series || null,
        scale: this.scale || null,
      });
    }
    const request = this.editingId()
      ? this.api.updateWishlist(this.editingId()!, input)
      : this.api.createWishlist(input);
    this.dialogError.set('');
    this.dialogPending.set(true);
    request.pipe(finalize(() => this.dialogPending.set(false))).subscribe({
      next: () => {
        this.showForm.set(false);
        this.resetForm();
        this.load();
      },
      error: () =>
        this.dialogError.set($localize`:@@wishlistSaveError:Could not save Favourites item.`),
    });
  }

  protected dismiss(item: WishlistItem): void {
    this.mutateRow(
      item,
      this.api.dismissWishlist(item.id),
      $localize`:@@wishlistDismissError:Could not dismiss this Favourites item.`,
    );
  }

  protected reactivate(item: WishlistItem): void {
    this.mutateRow(
      item,
      this.api.reactivateWishlist(item.id),
      $localize`:@@wishlistReactivateError:Could not reactivate this Favourites item.`,
    );
  }

  protected remove(item: WishlistItem): void {
    if (this.isRowPending(item.id)) return;
    if (!globalThis.confirm($localize`:@@wishlistDeleteConfirm:Remove this Favourites item?`))
      return;
    this.mutateRow(
      item,
      this.api.deleteWishlist(item.id),
      $localize`:@@wishlistRemoveError:Could not remove this Favourites item.`,
    );
  }

  protected startConversion(item: WishlistItem): void {
    this.dialogError.set('');
    const choices = activeCollectionChoices(this.collections());
    const defaultCollection = actualDefaultCollection(choices);
    const preferred = choices.find((row) => row.id === item.target_collection_id);
    this.conversionCollectionId = preferred?.id ?? defaultCollection?.id ?? '';
    if (!this.conversionCollectionId) {
      this.error.set(
        $localize`:@@defaultCollectionInvariantError:No valid default collection is configured. Collection targets are unavailable until this is corrected.`,
      );
      return;
    }
    this.conversionRole = 'collection';
    this.conversionMode.set('create');
    this.existingCollectionItemId = '';
    this.existingItemQuery = '';
    this.searchExistingItems();
    this.actualCondition = '';
    this.recordAcquisition = false;
    this.acquisitionType = 'purchase';
    this.acquisitionDate = '';
    this.acquisitionPrecision = 'exact_day';
    this.acquisitionDisplay = '';
    this.sellerName = '';
    this.source = '';
    this.actualPrice = null;
    this.actualCurrency = '';
    this.acquisitionNotes = '';
    this.converting.set(item);
  }

  protected activeCollections(): CollectionSummary[] {
    return activeCollectionChoices(this.collections());
  }

  protected convert(): void {
    const item = this.converting();
    if (
      this.dialogPending() ||
      !item ||
      (this.conversionMode() === 'create' && !this.conversionCollectionId) ||
      (this.conversionMode() === 'existing' && !this.existingCollectionItemId)
    )
      return;
    if (this.conversionMode() === 'existing') {
      this.dialogPending.set(true);
      this.api
        .convertWishlist(item.id, { existing_collection_item_id: this.existingCollectionItemId })
        .pipe(finalize(() => this.dialogPending.set(false)))
        .subscribe({
          next: (result) => {
            this.converting.set(null);
            void this.router.navigate(this.workspace.link('/items', result.collection_item.id));
          },
          error: () =>
            this.dialogError.set($localize`:@@wishlistConvertError:Could not convert this item.`),
        });
      return;
    }
    if (this.recordAcquisition && (this.actualPrice === null) !== !this.actualCurrency.trim()) {
      this.dialogError.set(
        $localize`:@@actualMoneyPairError:Actual price and currency must be entered together.`,
      );
      return;
    }
    if (
      this.recordAcquisition &&
      this.acquisitionDate &&
      this.acquisitionPrecision === 'approximate' &&
      !this.acquisitionDisplay.trim()
    ) {
      this.dialogError.set(
        $localize`:@@approximateDisplayRequired:Approximate dates need collector-friendly display text.`,
      );
      return;
    }
    const input: Record<string, unknown> = {
      target_collection_id: this.conversionCollectionId,
      holding_role: this.conversionRole,
      condition: this.actualCondition || null,
      acquisition: null,
    };
    if (this.recordAcquisition) {
      input['acquisition'] = {
        acquisition_type: this.acquisitionType,
        date: this.acquisitionDate
          ? {
              start: this.acquisitionDate,
              end: null,
              precision: this.acquisitionPrecision,
              display_text: this.acquisitionDisplay || null,
            }
          : null,
        seller_name: this.sellerName || null,
        source: this.source || null,
        price: this.actualPrice,
        currency: this.actualCurrency || null,
        notes: this.acquisitionNotes || null,
      };
    }
    this.dialogError.set('');
    this.dialogPending.set(true);
    this.api
      .convertWishlist(item.id, input)
      .pipe(finalize(() => this.dialogPending.set(false)))
      .subscribe({
        next: (result) => {
          this.converting.set(null);
          void this.router.navigate(this.workspace.link('/items', result.collection_item.id));
        },
        error: () =>
          this.dialogError.set($localize`:@@wishlistConvertError:Could not convert this item.`),
      });
  }

  protected moreWishlistActionsLabel(itemName: string): string {
    return $localize`:@@moreWishlistActionsContext:More Favourites actions for ${itemName}:ITEM_NAME:`;
  }

  protected convertWishlistLabel(itemName: string): string {
    return $localize`:@@convertWishlistContext:Add to collection: ${itemName}:ITEM_NAME:`;
  }

  protected editWishlistLabel(itemName: string): string {
    return $localize`:@@editWishlistContext:Edit Favourites item ${itemName}:ITEM_NAME:`;
  }

  protected dismissWishlistLabel(itemName: string): string {
    return $localize`:@@dismissWishlistContext:Dismiss Favourites item ${itemName}:ITEM_NAME:`;
  }

  protected removeWishlistLabel(itemName: string): string {
    return $localize`:@@removeWishlistContext:Remove Favourites item ${itemName}:ITEM_NAME:`;
  }

  protected reactivateWishlistLabel(itemName: string): string {
    return $localize`:@@reactivateWishlistContext:Reactivate Favourites item ${itemName}:ITEM_NAME:`;
  }

  protected isRowPending(itemId: string): boolean {
    return this.pendingRowIds().has(itemId);
  }

  protected priorityLabel(value: WishlistPriority): string {
    return {
      low: $localize`:@@priorityLow:Low`,
      normal: $localize`:@@priorityNormal:Normal`,
      high: $localize`:@@priorityHigh:High`,
    }[value];
  }

  protected money(amount: string | null, currency: string | null): string {
    return this.display.money(amount, currency);
  }

  protected collectionName(id: string | null): string | null {
    return this.collections().find((row) => row.id === id)?.name ?? null;
  }

  protected formTitle(): string {
    return this.editingId()
      ? $localize`:@@wishlistEditTitle:Edit Favourites item`
      : $localize`:@@wishlistCreateTitle:Add to Favourites`;
  }

  protected chooseCreateMode(mode: 'catalogue' | 'manual'): void {
    if (this.editingId()) return;
    this.createMode.set(mode);
    this.dialogError.set('');
  }

  protected searchCatalogue(): void {
    this.catalogueResultPage.set(1);
    this.loadCatalogueResults(false);
  }

  protected loadMoreCatalogue(): void {
    if (this.catalogueResults().length >= this.catalogueResultTotal()) return;
    this.catalogueResultPage.update((value) => value + 1);
    this.loadCatalogueResults(true);
  }

  protected searchExistingItems(): void {
    this.api
      .personalSearch({
        view: 'current',
        q: this.existingItemQuery.trim() || undefined,
        page_size: 100,
      })
      .subscribe({
        next: (result) => this.existingItems.set(result.items),
        error: () => this.existingItems.set([]),
      });
  }

  private loadCatalogueResults(append: boolean): void {
    const query = this.catalogueQuery.trim();
    if (!this.catalogueSearchReady() || this.catalogueSearching()) return;
    this.catalogueSearching.set(true);
    this.dialogError.set('');
    if (!append) {
      this.catalogueResults.set([]);
      this.selectedCatalogueItem.set(null);
    }
    this.catalogueApi
      .listItems({
        q: query || undefined,
        manufacturerId: this.catalogueManufacturerId.startsWith('group:')
          ? undefined
          : this.catalogueManufacturerId.startsWith('manufacturer:')
            ? this.catalogueManufacturerId.slice(13)
            : this.catalogueManufacturerId || undefined,
        manufacturerGroup: this.catalogueManufacturerId.startsWith('group:')
          ? this.catalogueManufacturerId.slice(6)
          : undefined,
        seriesId: this.catalogueSeriesId || undefined,
        scaleId: this.catalogueScaleId || undefined,
        page: this.catalogueResultPage(),
        pageSize: 24,
      })
      .pipe(finalize(() => this.catalogueSearching.set(false)))
      .subscribe({
        next: (result) => {
          this.catalogueResultTotal.set(result.total);
          this.catalogueResults.update((rows) =>
            append ? [...rows, ...result.items] : result.items,
          );
        },
        error: () =>
          this.dialogError.set(
            $localize`:@@wishlistCatalogueSearchError:Could not search the Catalogue.`,
          ),
      });
  }

  protected selectCatalogueItem(item: CatalogueItemReference): void {
    this.selectedCatalogueItem.set(item);
  }

  protected catalogueSearchReady(): boolean {
    return Boolean(
      this.catalogueQuery.trim() ||
      this.catalogueManufacturerId ||
      this.catalogueSeriesId ||
      this.catalogueScaleId,
    );
  }

  protected manufacturerOptions(): SearchablePickerOption[] {
    return [
      ...this.catalogueManufacturerGroups().map((row) => ({
        value: `group:${row.key}`,
        label: row.display_name || row.name || row.key,
      })),
      ...this.catalogueManufacturers().map((row) => ({
        value: `manufacturer:${row.id}`,
        label: row.display_name || row.name,
      })),
    ];
  }

  protected seriesOptions(): SearchablePickerOption[] {
    return this.catalogueSeries().map((row) => ({
      value: row.id,
      label: row.display_name || row.name,
    }));
  }

  protected catalogueManufacturerChanged(value: string): void {
    this.catalogueManufacturerId = value;
    this.catalogueSeriesId = '';
    this.catalogueSeriesRequest?.unsubscribe();
    if (!value) {
      this.catalogueSeries.set(this.catalogueAllSeries());
      this.catalogueFiltersLoading.set(false);
      return;
    }
    this.catalogueFiltersLoading.set(true);
    const manufacturerId = value.startsWith('group:')
      ? undefined
      : value.startsWith('manufacturer:')
        ? value.slice(13)
        : value || undefined;
    const manufacturerGroup = value.startsWith('group:') ? value.slice(6) : undefined;
    this.catalogueSeriesRequest = this.catalogueApi
      .listSeries(manufacturerId, manufacturerGroup)
      .pipe(finalize(() => this.catalogueFiltersLoading.set(false)))
      .subscribe({
        next: (result) => this.catalogueSeries.set(result.items),
        error: () =>
          this.dialogError.set(
            $localize`:@@wishlistCatalogueFiltersError:Could not load Catalogue filters.`,
          ),
      });
  }

  private loadCatalogueFilters(): void {
    if (this.catalogueFiltersLoaded || this.catalogueFiltersLoading()) return;
    this.catalogueFiltersLoading.set(true);
    forkJoin({
      manufacturers: this.catalogueApi.listManufacturers(),
      manufacturerGroups: this.catalogueApi.listManufacturerGroups(),
      series: this.catalogueApi.listSeries(),
      scales: this.catalogueApi.listScales(),
    })
      .pipe(
        catchError(() => {
          this.dialogError.set(
            $localize`:@@wishlistCatalogueFiltersError:Could not load Catalogue filters.`,
          );
          return of(null);
        }),
        finalize(() => this.catalogueFiltersLoading.set(false)),
      )
      .subscribe((result) => {
        if (!result) return;
        this.catalogueManufacturers.set(result.manufacturers.items);
        this.catalogueManufacturerGroups.set(result.manufacturerGroups.items);
        this.catalogueAllSeries.set(result.series.items);
        this.catalogueSeries.set(result.series.items);
        this.catalogueScales.set(result.scales.items);
        this.catalogueFiltersLoaded = true;
      });
  }

  private resetForm(): void {
    this.editingId.set(null);
    this.createMode.set('catalogue');
    this.catalogueQuery = '';
    this.catalogueManufacturerId = '';
    this.catalogueSeriesId = '';
    this.catalogueScaleId = '';
    this.catalogueSeries.set(this.catalogueAllSeries());
    this.catalogueResults.set([]);
    this.catalogueResultPage.set(1);
    this.catalogueResultTotal.set(0);
    this.selectedCatalogueItem.set(null);
    this.name = '';
    this.manufacturer = '';
    this.modelNumber = '';
    this.articleNumber = '';
    this.series = '';
    this.scale = '';
    this.desiredVariant = '';
    this.desiredCondition = '';
    this.maximumPrice = null;
    this.currency = '';
    this.priority = 'normal';
    this.notes = '';
    this.targetCollectionId = '';
    this.unavailableTargetReset.set(false);
  }

  private mutateRow(
    item: WishlistItem,
    request: Observable<unknown>,
    failureMessage: string,
  ): void {
    if (this.isRowPending(item.id)) return;
    this.pendingRowIds.update((ids) => new Set(ids).add(item.id));
    this.error.set('');
    request
      .pipe(
        finalize(() =>
          this.pendingRowIds.update((ids) => {
            const remaining = new Set(ids);
            remaining.delete(item.id);
            return remaining;
          }),
        ),
      )
      .subscribe({
        next: () => this.load(),
        error: () => this.error.set(failureMessage),
      });
  }

  private mobileViewport(): boolean {
    return (
      typeof globalThis.matchMedia === 'function' &&
      globalThis.matchMedia('(max-width: 46rem)').matches
    );
  }
}
