import { Location, NgTemplateOutlet } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import {
  Component,
  computed,
  ElementRef,
  HostListener,
  inject,
  OnDestroy,
  OnInit,
  signal,
  ViewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { finalize, firstValueFrom, skip, Subscription } from 'rxjs';

import {
  Category,
  CharacteristicDefinition,
  CollectionItem,
  CollectionService,
  CollectionSummary,
  FormerLifecycle,
  ItemSortKey,
  ItemNavigatorInput,
  SortDirection,
  TagResponse,
  Visibility,
  VisibilityState,
  activeCollectionChoices,
  actualDefaultCollection,
} from '../core/collection.service';
import { CatalogueService } from '../core/catalogue.service';
import { DisplayFormatService } from '../core/display-format.service';
import { AuthService } from '../core/auth.service';
import {
  CollectionReturnContext,
  CollectionReturnContextService,
} from '../core/collection-return-context.service';
import { OnboardingService } from '../core/onboarding.service';
import { NavigationScrollService } from '../core/navigation-scroll.service';
import { OwnerPublicProfile } from '../core/public-profile.service';
import { ShareLinkCreated, ShareLinkState } from '../core/share-link.service';
import { colourSwatch } from '../ui/colour-swatch';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { InfoDisclosure } from '../ui/info-disclosure';
import { PhotoViewer, PhotoViewerImage } from '../ui/photo-viewer';

type NavigatorScope =
  { mode: 'selected'; collectionIds: string[] } | { mode: 'all'; collectionIds: [] };

import { WorkspaceScope } from '../core/workspace-scope';

@Component({
  imports: [
    DialogFocusDirective,
    FormsModule,
    InfoDisclosure,
    NgTemplateOutlet,
    PhotoViewer,
    RouterLink,
  ],
  selector: 'app-collections-page',
  templateUrl: './collections-page.html',
})
export class CollectionsPage implements OnInit, OnDestroy {
  protected readonly workspace = inject(WorkspaceScope);
  @ViewChild('newCollectionNameInput')
  private newCollectionNameInput?: ElementRef<HTMLInputElement>;
  @ViewChild('filterPanel')
  private filterPanel?: ElementRef<HTMLDetailsElement>;
  @ViewChild('sortControl')
  private sortControl?: ElementRef<HTMLSelectElement>;

  private readonly itemSections = [
    'collection',
    'duplicate',
    'former',
    'archive',
    'deleted',
  ] as const;
  private readonly api = inject(CollectionService);
  private readonly catalogueApi = inject(CatalogueService);
  private readonly auth = inject(AuthService);
  private readonly onboarding = inject(OnboardingService);
  private readonly display = inject(DisplayFormatService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly location = inject(Location);
  private readonly returnContexts = inject(CollectionReturnContextService);
  private readonly navigationScroll = inject(NavigationScrollService);
  private collectionsRequest?: Subscription;
  private itemRequest?: Subscription;
  private scopeMetadataRequest?: Subscription;
  private definitionsRequest?: Subscription;
  private routeQuerySubscription?: Subscription;
  private collectionsRequestGeneration = 0;
  private itemRequestGeneration = 0;
  private scopeMetadataGeneration = 0;
  private navigationGeneration = 0;
  private canonicalQuerySignature = '';
  private initialNavigatorStatePending = false;
  private invalidCanonicalScope = false;
  private destroyed = false;
  private readonly itemImageRecoveryStates = new Map<
    string,
    'in-flight' | 'completed' | 'exhausted'
  >();
  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly items = signal<CollectionItem[]>([]);
  protected readonly failedItemImages = signal<Record<string, true>>({});
  protected readonly photoViewerImages = signal<PhotoViewerImage[]>([]);
  protected readonly photoViewerMediaId = signal('');
  protected readonly categories = signal<Category[]>([]);
  protected readonly definitions = signal<CharacteristicDefinition[]>([]);
  protected readonly tags = signal<TagResponse[]>([]);
  protected readonly tagsLoading = signal(true);
  protected readonly tagsError = signal('');
  protected readonly selectedId = signal('');
  protected readonly scopeMode = signal<'selected' | 'all'>('selected');
  protected readonly scopeCollectionIds = signal<string[]>([]);
  protected readonly scopeRecoveryRequired = signal(false);
  protected readonly scopeChooserOpen = signal(false);
  protected readonly demoOptionsOpen = signal(false);
  protected scopeDraftMode: 'selected' | 'all' = 'selected';
  protected scopeDraftCollectionIds: string[] = [];
  protected scopeSearch = '';
  protected readonly quickAddTargetId = signal('');
  protected readonly sectionCounts = signal({ collection: 0, duplicate: 0 });
  protected readonly section = signal<
    'collection' | 'duplicate' | 'former' | 'archive' | 'deleted'
  >('collection');
  protected readonly view = signal<'table' | 'gallery'>('gallery');
  protected readonly loading = signal(false);
  protected readonly collectionsLoading = signal(true);
  protected readonly collectionMutation = signal<
    'create' | 'update' | 'default' | 'archive' | 'restore' | 'delete' | null
  >(null);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly error = signal('');
  protected readonly itemsError = signal('');
  protected readonly filterError = signal('');
  protected readonly filterErrorField = signal('');
  protected readonly status = signal('');
  protected readonly visibilityState = signal<VisibilityState | null>(null);
  protected readonly visibilityPending = signal(false);
  protected readonly ownProfile = signal<OwnerPublicProfile | null>(null);
  protected readonly shareState = signal<ShareLinkState | null>(null);
  protected readonly sharePending = signal(false);
  protected readonly shareUrl = signal('');
  protected readonly shareStatus = signal('');
  protected readonly shareError = signal('');
  protected readonly defaultInvariantViolation = signal(false);
  protected readonly showQuickAdd = signal(false);
  protected readonly gettingStarted = signal(
    this.route.snapshot.queryParamMap.get('gettingStarted') === '1',
  );
  protected readonly returnContextKey = signal('');
  private pendingReturnContext: CollectionReturnContext | null = null;
  protected readonly quickAddPending = signal(false);
  protected readonly quickAddError = signal('');
  protected readonly quickAddCatalogueId = signal<string | null>(null);
  protected readonly showCollectionForm = signal(false);
  protected readonly showSettings = signal(false);
  protected newItemName = '';
  protected newCollectionName = '';
  protected newCollectionDescription = '';
  protected collectionEditName = '';
  protected collectionEditDescription = '';
  protected search = '';
  protected appliedSearch = '';
  protected sortBy: ItemSortKey = 'created_at';
  protected sortDirection: SortDirection = 'desc';
  protected filterCondition = '';
  protected filterManufacturer = '';
  protected filterBrand = '';
  protected filterSeries = '';
  protected filterScale = '';
  protected filterVehicleType = '';
  protected filterCategoryId = '';
  protected filterLifecycle: FormerLifecycle | '' = '';
  protected appliedFilterCondition = '';
  protected appliedFilterManufacturer = '';
  protected appliedFilterBrand = '';
  protected appliedFilterSeries = '';
  protected appliedFilterScale = '';
  protected appliedFilterVehicleType = '';
  protected appliedFilterCategoryId = '';
  protected appliedLifecycle: FormerLifecycle | '' = '';
  protected filterTagIds: string[] = [];
  protected appliedFilterTagIds: string[] = [];
  protected filterAcquiredFrom = '';
  protected filterAcquiredTo = '';
  protected filterAcquiredYear = '';
  protected filterProducedFrom = '';
  protected filterProducedTo = '';
  protected filterProducedYear = '';
  protected filterAcquisitionDateState = '';
  protected filterProductionDateState = '';
  protected filterModelNumberExact = '';
  protected filterIssueNumberExact = '';
  protected filterSeller = '';
  protected filterSellerState = '';
  protected filterPriceMin = '';
  protected filterPriceMax = '';
  protected filterPriceCurrency = '';
  protected filterPriceState = '';
  protected filterAcquisitionState = '';
  protected appliedFilterAcquiredFrom = '';
  protected appliedFilterAcquiredTo = '';
  protected appliedFilterProducedFrom = '';
  protected appliedFilterProducedTo = '';
  protected appliedFilterAcquisitionDateState = '';
  protected appliedFilterProductionDateState = '';
  protected appliedFilterModelNumberExact = '';
  protected appliedFilterIssueNumberExact = '';
  protected appliedFilterSeller = '';
  protected appliedFilterSellerState = '';
  protected appliedFilterPriceMin = '';
  protected appliedFilterPriceMax = '';
  protected appliedFilterPriceCurrency = '';
  protected appliedFilterPriceState = '';
  protected appliedFilterAcquisitionState = '';
  protected newCategoryName = '';
  protected newCharacteristicName = '';
  protected newCharacteristicType: CharacteristicDefinition['value_type'] = 'text';
  protected newCharacteristicOptions = '';

  protected readonly photoViewerOpen = computed(() => this.photoViewerMediaId().length > 0);

  protected itemImageUrl(item: CollectionItem): string | null {
    const image = item.display_image;
    if (!image?.url || item.display_delivery_state !== 'ready') return null;
    return this.failedItemImages()[this.itemImageIdentityKey(item)] ? null : image.url;
  }

  protected itemImageLabel(item: CollectionItem): string {
    if (
      item.display_image &&
      (item.display_delivery_state === 'unavailable' ||
        Boolean(this.failedItemImages()[this.itemImageIdentityKey(item)]))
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

  protected itemImageAttribution(item: CollectionItem): string | null {
    const image = item.display_image;
    return image?.source === 'catalogue' && image.attribution_required && image.public_attribution
      ? image.public_attribution
      : null;
  }

  protected itemImageUnavailable(item: CollectionItem): boolean {
    return Boolean(
      item.display_image &&
      (item.display_delivery_state === 'unavailable' ||
        this.failedItemImages()[this.itemImageIdentityKey(item)]),
    );
  }

  protected recoverItemImage(item: CollectionItem): void {
    const identityKey = this.itemImageIdentityKey(item);
    const transportKey = this.itemImageTransportKey(item);
    const state = this.itemImageRecoveryStates.get(identityKey);
    if (state === 'in-flight') return;
    if (state === 'completed' || state === 'exhausted') {
      this.failedItemImages.update((failures) => ({ ...failures, [identityKey]: true }));
      return;
    }
    this.itemImageRecoveryStates.set(identityKey, 'in-flight');
    const generation = this.itemRequestGeneration;
    const catalogueItemId = item.catalogue_item_id;
    const mediaId = item.display_image?.media_id ?? null;
    this.api.getItem(item.id, 'thumbnail').subscribe({
      next: (updated) => {
        if (generation !== this.itemRequestGeneration) return;
        let applied = false;
        this.items.update((rows) =>
          rows.map((row) => {
            if (
              row.id !== item.id ||
              row.catalogue_item_id !== catalogueItemId ||
              (row.display_image?.media_id ?? null) !== mediaId ||
              this.itemImageIdentityKey(row) !== identityKey ||
              this.itemImageTransportKey(row) !== transportKey
            ) {
              return row;
            }
            applied = true;
            return updated;
          }),
        );
        if (applied) {
          this.itemImageRecoveryStates.set(identityKey, 'completed');
          this.failedItemImages.update((failures) => {
            const next = { ...failures };
            delete next[identityKey];
            return next;
          });
        } else {
          this.itemImageRecoveryStates.delete(identityKey);
        }
      },
      error: () => {
        if (generation !== this.itemRequestGeneration) return;
        const current = this.items().find((row) => row.id === item.id);
        if (
          !current ||
          this.itemImageIdentityKey(current) !== identityKey ||
          this.itemImageTransportKey(current) !== transportKey
        ) {
          this.itemImageRecoveryStates.delete(identityKey);
          return;
        }
        this.itemImageRecoveryStates.set(identityKey, 'exhausted');
        this.failedItemImages.update((failures) => ({ ...failures, [identityKey]: true }));
      },
    });
  }

  protected retryItemImage(item: CollectionItem): void {
    const identityKey = this.itemImageIdentityKey(item);
    this.itemImageRecoveryStates.delete(identityKey);
    this.failedItemImages.update((failures) => {
      const next = { ...failures };
      delete next[identityKey];
      return next;
    });
    this.recoverItemImage(item);
  }

  private itemImageIdentityKey(item: CollectionItem): string {
    return `${item.id}:${item.catalogue_item_id ?? 'unlinked'}:${item.display_image?.source ?? 'none'}:${item.display_image?.media_id ?? 'none'}`;
  }

  private itemImageTransportKey(item: CollectionItem): string {
    return `${item.id}:${item.catalogue_item_id ?? 'unlinked'}:${item.display_image?.source ?? 'none'}:${item.display_image?.media_id ?? 'none'}:${item.display_image?.url ?? 'none'}:${item.display_image?.url_expires_at ?? 'none'}`;
  }

  protected async openCardPhoto(item: CollectionItem): Promise<void> {
    const displayMediaId =
      item.display_image?.source === 'personal' ? item.display_image.media_id : null;
    if (!displayMediaId || this.section() === 'deleted') return;
    try {
      const rows = (await firstValueFrom(this.api.listMedia(item.id))).filter(
        (row) => row.processing_status === 'ready',
      );
      const images = await Promise.all(
        rows.map(async (row) => {
          const grant = await firstValueFrom(this.api.getMediaReadGrant(row.id, 'detail'));
          return {
            id: row.id,
            src: grant.url,
            alt: `${item.name} — ${row.original_filename}`,
            caption: row.original_filename,
          } satisfies PhotoViewerImage;
        }),
      );
      if (!images.length) return;
      this.photoViewerImages.set(images);
      this.photoViewerMediaId.set(
        images.some((image) => image.id === displayMediaId) ? displayMediaId : images[0].id,
      );
    } catch {
      this.status.set($localize`:@@mediaReadError:Could not open this private photo.`);
    }
  }

  protected async refreshCardViewerImage(mediaId: string): Promise<void> {
    try {
      const grant = await firstValueFrom(this.api.getMediaReadGrant(mediaId, 'detail'));
      this.photoViewerImages.update((images) =>
        images.map((image) => (image.id === mediaId ? { ...image, src: grant.url } : image)),
      );
    } catch {
      this.status.set($localize`:@@mediaReadError:Could not open this private photo.`);
    }
  }

  protected closeCardPhotoViewer(): void {
    this.photoViewerMediaId.set('');
    this.photoViewerImages.set([]);
  }

  ngOnInit(): void {
    const queryParams = this.route.snapshot.queryParamMap;
    const hasCanonicalState = this.hasCanonicalState(queryParams);
    this.initialNavigatorStatePending = hasCanonicalState;
    const canonicalScope = hasCanonicalState ? this.applyCanonicalState(queryParams) : undefined;
    this.initializeReturnContext(hasCanonicalState);
    const requestedSection = queryParams.get('section');
    if (
      !this.pendingReturnContext &&
      ['collection', 'duplicate', 'former', 'archive', 'deleted'].includes(requestedSection ?? '')
    ) {
      this.section.set(
        requestedSection as 'collection' | 'duplicate' | 'former' | 'archive' | 'deleted',
      );
    }
    this.showQuickAdd.set(this.route.snapshot.queryParamMap.get('quickAdd') === '1');
    const catalogueItemId = this.route.snapshot.queryParamMap.get('catalogueItem');
    if (catalogueItemId) {
      this.quickAddCatalogueId.set(catalogueItemId);
      this.catalogueApi.getItem(catalogueItemId).subscribe({
        next: (item) => (this.newItemName = item.name),
        error: () => {
          this.quickAddCatalogueId.set(null);
          this.quickAddError.set(
            $localize`:@@catalogueErrorUnavailable:We could not load the Catalogue. Try again.`,
          );
        },
      });
    }
    this.loadTags();
    this.loadCollections(
      canonicalScope ??
        this.returnContextScope(this.pendingReturnContext) ??
        (queryParams.get('collectionId')
          ? { mode: 'selected', collectionIds: [queryParams.get('collectionId')!] }
          : undefined),
    );
    this.canonicalQuerySignature = this.invalidCanonicalScope
      ? ''
      : this.navigatorSignature(canonicalScope ?? this.appliedScope());
    const queryParamChanges = this.route.queryParamMap;
    if (queryParamChanges) {
      this.routeQuerySubscription = queryParamChanges.pipe(skip(1)).subscribe((params) => {
        if (!this.hasCanonicalState(params)) return;
        const targetScope = this.applyCanonicalState(params);
        if (this.invalidCanonicalScope) {
          const generation = this.beginScopeTransition();
          this.cancelCollectionsRequest();
          this.rejectRequestedScope(
            $localize`:@@collectionScopeInvalid:The requested Collection scope is invalid. Choose another scope.`,
            generation,
          );
          if (this.collections().length === 0) this.loadCollections(targetScope, generation);
          return;
        }
        const signature = this.navigatorSignature(targetScope);
        if (signature === this.canonicalQuerySignature && !this.scopeRecoveryRequired()) return;
        const generation = this.beginScopeTransition();
        this.cancelCollectionsRequest();
        this.canonicalQuerySignature = signature;
        if (targetScope) {
          if (this.collections().length === 0) {
            this.loadCollections(targetScope, generation);
          } else if (this.scopeIsOwned(targetScope)) {
            this.applyScope(targetScope, true, false, generation);
          } else {
            this.rejectRequestedScope(
              $localize`:@@collectionScopeUnavailable:The requested Collection scope is unavailable. Choose another scope.`,
              generation,
            );
          }
        } else {
          this.loadItems();
        }
      });
    }
  }

  private initializeReturnContext(hasCanonicalState: boolean): void {
    const requested = this.route.snapshot.queryParamMap.get('returnContext');
    const userId = this.workspace.collectorId(this.auth.user()?.id) ?? '';
    const restored = requested && userId ? this.returnContexts.read(requested, userId) : null;
    const key = this.returnContexts.createKey();
    this.returnContextKey.set(key);
    this.pendingReturnContext = restored;
    if (restored && !hasCanonicalState) {
      this.applyReturnContext(restored);
      this.returnContexts.save(key, { ...restored, savedAt: Date.now() });
    } else if (restored) {
      this.returnContexts.save(key, { ...restored, savedAt: Date.now() });
    }
    const url = this.router.serializeUrl(
      this.router.createUrlTree([], {
        relativeTo: this.route,
        queryParams: { returnContext: key },
        queryParamsHandling: 'merge',
      }),
    );
    this.location.replaceState(url);
  }

  private hasCanonicalState(params: ParamMap): boolean {
    return (
      [
        'collection',
        'scope',
        'q',
        'sort',
        'direction',
        'page',
        'view',
        'condition',
        'manufacturer',
        'brand',
        'series',
        'scale',
        'vehicle_type',
        'category_id',
        'tag',
        'acquired_from',
        'acquired_to',
        'produced_from',
        'produced_to',
        'acquisition_date_state',
        'production_date_state',
        'model_number_exact',
        'issue_number_exact',
        'seller',
        'seller_state',
        'price_min',
        'price_max',
        'price_currency',
        'price_state',
        'acquisition_state',
      ].some((key) => params.has(key)) ||
      (params.has('section') && !params.has('returnContext'))
    );
  }

  private applyCanonicalState(params: ParamMap): NavigatorScope | undefined {
    this.invalidCanonicalScope = false;
    const section = params.get('section');
    this.section.set(isItemSection(section) ? section : 'collection');
    const view = params.get('view');
    this.view.set(view === 'table' ? 'table' : 'gallery');
    const requestedPage = Number(params.get('page') ?? '1');
    this.page.set(
      Number.isSafeInteger(requestedPage) && requestedPage >= 1 && requestedPage <= 100_000
        ? requestedPage
        : 1,
    );
    this.search = this.appliedSearch = queryText(params, 'q', 200);
    const requestedSort = params.get('sort') ?? '';
    this.sortBy = isItemSortKey(requestedSort) ? requestedSort : 'created_at';
    this.sortDirection = params.get('direction') === 'asc' ? 'asc' : 'desc';
    this.filterCondition = this.appliedFilterCondition = queryText(params, 'condition', 32);
    this.filterManufacturer = this.appliedFilterManufacturer = queryText(
      params,
      'manufacturer',
      160,
    );
    this.filterBrand = this.appliedFilterBrand = queryText(params, 'brand', 160);
    this.filterSeries = this.appliedFilterSeries = queryText(params, 'series', 160);
    this.filterScale = this.appliedFilterScale = queryText(params, 'scale', 32);
    this.filterVehicleType = this.appliedFilterVehicleType = queryText(params, 'vehicle_type', 100);
    this.filterCategoryId = this.appliedFilterCategoryId = queryText(params, 'category_id', 64);
    this.filterLifecycle = this.appliedLifecycle = (
      this.section() === 'former' && isFormerLifecycle(params.get('lifecycle'))
        ? params.get('lifecycle')
        : ''
    ) as FormerLifecycle | '';
    const tags = params
      .getAll('tag')
      .filter((value) => /^[0-9a-f-]{36}$/iu.test(value))
      .slice(0, 100);
    this.filterTagIds = [...tags];
    this.appliedFilterTagIds = [...tags];
    this.setCanonicalAdvancedField(
      params,
      'acquired_from',
      'filterAcquiredFrom',
      'appliedFilterAcquiredFrom',
      10,
    );
    this.setCanonicalAdvancedField(
      params,
      'acquired_to',
      'filterAcquiredTo',
      'appliedFilterAcquiredTo',
      10,
    );
    this.setCanonicalAdvancedField(
      params,
      'produced_from',
      'filterProducedFrom',
      'appliedFilterProducedFrom',
      10,
    );
    this.setCanonicalAdvancedField(
      params,
      'produced_to',
      'filterProducedTo',
      'appliedFilterProducedTo',
      10,
    );
    this.setCanonicalAdvancedField(
      params,
      'acquisition_date_state',
      'filterAcquisitionDateState',
      'appliedFilterAcquisitionDateState',
      16,
    );
    this.setCanonicalAdvancedField(
      params,
      'production_date_state',
      'filterProductionDateState',
      'appliedFilterProductionDateState',
      16,
    );
    this.setCanonicalAdvancedField(
      params,
      'model_number_exact',
      'filterModelNumberExact',
      'appliedFilterModelNumberExact',
      100,
    );
    this.setCanonicalAdvancedField(
      params,
      'issue_number_exact',
      'filterIssueNumberExact',
      'appliedFilterIssueNumberExact',
      64,
    );
    this.setCanonicalAdvancedField(params, 'seller', 'filterSeller', 'appliedFilterSeller', 200);
    this.setCanonicalAdvancedField(
      params,
      'seller_state',
      'filterSellerState',
      'appliedFilterSellerState',
      16,
    );
    this.setCanonicalAdvancedField(
      params,
      'price_min',
      'filterPriceMin',
      'appliedFilterPriceMin',
      32,
    );
    this.setCanonicalAdvancedField(
      params,
      'price_max',
      'filterPriceMax',
      'appliedFilterPriceMax',
      32,
    );
    this.setCanonicalAdvancedField(
      params,
      'price_currency',
      'filterPriceCurrency',
      'appliedFilterPriceCurrency',
      3,
    );
    this.setCanonicalAdvancedField(
      params,
      'price_state',
      'filterPriceState',
      'appliedFilterPriceState',
      16,
    );
    this.setCanonicalAdvancedField(
      params,
      'acquisition_state',
      'filterAcquisitionState',
      'appliedFilterAcquisitionState',
      16,
    );
    this.filterPriceCurrency = this.filterPriceCurrency.toUpperCase();
    this.appliedFilterPriceCurrency = this.appliedFilterPriceCurrency.toUpperCase();
    this.normalizeCanonicalAdvancedState();
    this.filterAcquiredYear = yearShortcut(this.filterAcquiredFrom, this.filterAcquiredTo);
    this.filterProducedYear = yearShortcut(this.filterProducedFrom, this.filterProducedTo);
    this.filterError.set('');
    this.filterErrorField.set('');
    const requestedScope = params.get('scope');
    const collectionIds = [
      ...params.getAll('collection'),
      ...(params.has('collection') ? [] : [params.get('collectionId') ?? '']),
    ].filter(Boolean);
    const normalizedIds = [
      ...new Set(collectionIds.map((collectionId) => normalizeCollectionScopeId(collectionId))),
    ].sort();
    if (collectionIds.length > 100 || normalizedIds.length > 50) {
      this.invalidCanonicalScope = true;
      return undefined;
    }
    if (requestedScope && !['all', 'selected'].includes(requestedScope)) {
      this.invalidCanonicalScope = true;
      return undefined;
    }
    if (requestedScope === 'all') {
      if (normalizedIds.length) this.invalidCanonicalScope = true;
      return { mode: 'all', collectionIds: [] };
    }
    if (requestedScope === 'selected') {
      if (!normalizedIds.length) this.invalidCanonicalScope = true;
      return { mode: 'selected', collectionIds: normalizedIds };
    }
    if (normalizedIds.length) return { mode: 'selected', collectionIds: normalizedIds };
    return undefined;
  }

  private normalizeCanonicalAdvancedState(): void {
    const set = (draft: AdvancedDraftKey, applied: AdvancedAppliedKey, value: string): void => {
      this[draft] = value;
      this[applied] = value;
    };
    set('filterAcquiredFrom', 'appliedFilterAcquiredFrom', validIsoDate(this.filterAcquiredFrom));
    set('filterAcquiredTo', 'appliedFilterAcquiredTo', validIsoDate(this.filterAcquiredTo));
    set('filterProducedFrom', 'appliedFilterProducedFrom', validIsoDate(this.filterProducedFrom));
    set('filterProducedTo', 'appliedFilterProducedTo', validIsoDate(this.filterProducedTo));
    set(
      'filterAcquisitionDateState',
      'appliedFilterAcquisitionDateState',
      enumValue(this.filterAcquisitionDateState, ['known', 'unknown', 'missing']),
    );
    set(
      'filterProductionDateState',
      'appliedFilterProductionDateState',
      enumValue(this.filterProductionDateState, ['known', 'unknown', 'missing']),
    );
    set(
      'filterSellerState',
      'appliedFilterSellerState',
      enumValue(this.filterSellerState, ['present', 'missing']),
    );
    set(
      'filterPriceState',
      'appliedFilterPriceState',
      enumValue(this.filterPriceState, ['present', 'missing']),
    );
    set(
      'filterAcquisitionState',
      'appliedFilterAcquisitionState',
      enumValue(this.filterAcquisitionState, ['present', 'missing']),
    );
    set('filterPriceMin', 'appliedFilterPriceMin', validPrice(this.filterPriceMin));
    set('filterPriceMax', 'appliedFilterPriceMax', validPrice(this.filterPriceMax));
    set(
      'filterPriceCurrency',
      'appliedFilterPriceCurrency',
      /^[A-Z]{3}$/u.test(this.filterPriceCurrency) ? this.filterPriceCurrency : '',
    );

    if (
      this.filterAcquiredFrom &&
      this.filterAcquiredTo &&
      this.filterAcquiredFrom > this.filterAcquiredTo
    ) {
      set('filterAcquiredFrom', 'appliedFilterAcquiredFrom', '');
      set('filterAcquiredTo', 'appliedFilterAcquiredTo', '');
    }
    if (
      this.filterProducedFrom &&
      this.filterProducedTo &&
      this.filterProducedFrom > this.filterProducedTo
    ) {
      set('filterProducedFrom', 'appliedFilterProducedFrom', '');
      set('filterProducedTo', 'appliedFilterProducedTo', '');
    }
    if (['unknown', 'missing'].includes(this.filterAcquisitionDateState)) {
      set('filterAcquiredFrom', 'appliedFilterAcquiredFrom', '');
      set('filterAcquiredTo', 'appliedFilterAcquiredTo', '');
    }
    if (['unknown', 'missing'].includes(this.filterProductionDateState)) {
      set('filterProducedFrom', 'appliedFilterProducedFrom', '');
      set('filterProducedTo', 'appliedFilterProducedTo', '');
    }
    if (this.filterSellerState === 'missing') {
      set('filterSeller', 'appliedFilterSeller', '');
    }
    if (this.filterPriceState === 'missing') {
      set('filterPriceMin', 'appliedFilterPriceMin', '');
      set('filterPriceMax', 'appliedFilterPriceMax', '');
      set('filterPriceCurrency', 'appliedFilterPriceCurrency', '');
    }
    if (this.filterAcquisitionState === 'missing') {
      set('filterAcquiredFrom', 'appliedFilterAcquiredFrom', '');
      set('filterAcquiredTo', 'appliedFilterAcquiredTo', '');
      if (this.filterAcquisitionDateState !== 'missing') {
        set('filterAcquisitionDateState', 'appliedFilterAcquisitionDateState', '');
      }
      set('filterSeller', 'appliedFilterSeller', '');
      if (this.filterSellerState !== 'missing') {
        set('filterSellerState', 'appliedFilterSellerState', '');
      }
      set('filterPriceMin', 'appliedFilterPriceMin', '');
      set('filterPriceMax', 'appliedFilterPriceMax', '');
      set('filterPriceCurrency', 'appliedFilterPriceCurrency', '');
      if (this.filterPriceState !== 'missing') {
        set('filterPriceState', 'appliedFilterPriceState', '');
      }
      if (this.sortBy === 'acquisition_price') {
        this.sortBy = 'created_at';
        this.sortDirection = 'desc';
      }
    }
    if (
      (this.filterPriceMin || this.filterPriceMax || this.sortBy === 'acquisition_price') &&
      !this.filterPriceCurrency
    ) {
      set('filterPriceMin', 'appliedFilterPriceMin', '');
      set('filterPriceMax', 'appliedFilterPriceMax', '');
      if (this.sortBy === 'acquisition_price') {
        this.sortBy = 'created_at';
        this.sortDirection = 'desc';
      }
    }
  }

  private setCanonicalAdvancedField(
    params: ParamMap,
    queryKey: string,
    draftKey: AdvancedDraftKey,
    appliedKey: AdvancedAppliedKey,
    maximum: number,
  ): void {
    const value = queryText(params, queryKey, maximum);
    this[draftKey] = value;
    this[appliedKey] = value;
  }

  private navigatorQueryParams(
    targetScope = this.appliedScope(),
  ): Record<string, string | string[] | number> {
    const query: Record<string, string | string[] | number> = {
      scope: targetScope.mode,
      section: this.section(),
      sort: this.sortBy,
      direction: this.sortDirection,
      page: this.page(),
      view: this.view(),
      returnContext: this.returnContextKey(),
    };
    if (targetScope.mode === 'selected')
      query['collection'] = [...targetScope.collectionIds].sort();
    const optional: [string, string][] = [
      ['q', this.appliedSearch],
      ['condition', this.appliedFilterCondition],
      ['manufacturer', this.appliedFilterManufacturer],
      ['brand', this.appliedFilterBrand],
      ['series', this.appliedFilterSeries],
      ['scale', this.appliedFilterScale],
      ['vehicle_type', this.appliedFilterVehicleType],
      ['category_id', this.appliedFilterCategoryId],
      ['lifecycle', this.appliedLifecycle],
      ['acquired_from', this.appliedFilterAcquiredFrom],
      ['acquired_to', this.appliedFilterAcquiredTo],
      ['produced_from', this.appliedFilterProducedFrom],
      ['produced_to', this.appliedFilterProducedTo],
      ['acquisition_date_state', this.appliedFilterAcquisitionDateState],
      ['production_date_state', this.appliedFilterProductionDateState],
      ['model_number_exact', this.appliedFilterModelNumberExact],
      ['issue_number_exact', this.appliedFilterIssueNumberExact],
      ['seller', this.appliedFilterSeller],
      ['seller_state', this.appliedFilterSellerState],
      ['price_min', this.appliedFilterPriceMin],
      ['price_max', this.appliedFilterPriceMax],
      ['price_currency', this.appliedFilterPriceCurrency],
      ['price_state', this.appliedFilterPriceState],
      ['acquisition_state', this.appliedFilterAcquisitionState],
    ];
    for (const [key, value] of optional) if (value) query[key] = value;
    if (this.appliedFilterTagIds.length) query['tag'] = [...this.appliedFilterTagIds];
    return query;
  }

  private navigatorSignature(targetScope = this.appliedScope()): string {
    return JSON.stringify(this.navigatorQueryParams(targetScope));
  }

  private syncNavigatorUrl(replace = false): void {
    if (
      this.destroyed ||
      this.scopeRecoveryRequired() ||
      (this.scopeMode() === 'selected' && this.scopeCollectionIds().length === 0)
    )
      return;
    const url = this.router.serializeUrl(
      this.router.createUrlTree(this.workspace.link('/collections'), {
        queryParams: this.navigatorQueryParams(),
      }),
    );
    if (replace) this.location.replaceState(url);
    else this.location.go(url);
    this.canonicalQuerySignature = this.navigatorSignature();
  }

  private beginScopeTransition(): number {
    const generation = ++this.navigationGeneration;
    this.itemRequestGeneration += 1;
    this.itemRequest?.unsubscribe();
    this.itemRequest = undefined;
    this.scopeMetadataGeneration += 1;
    this.scopeMetadataRequest?.unsubscribe();
    this.scopeMetadataRequest = undefined;
    this.definitionsRequest?.unsubscribe();
    this.definitionsRequest = undefined;
    this.loading.set(false);
    return generation;
  }

  private cancelCollectionsRequest(): void {
    this.collectionsRequestGeneration += 1;
    this.collectionsRequest?.unsubscribe();
    this.collectionsRequest = undefined;
    this.collectionsLoading.set(false);
  }

  private navigationIsCurrent(generation: number): boolean {
    return !this.destroyed && generation === this.navigationGeneration;
  }

  private scopeIsOwned(target: NavigatorScope): boolean {
    if (target.mode === 'all') return true;
    const ownedIds = new Set(this.collections().map((collection) => collection.id));
    return (
      target.collectionIds.length > 0 &&
      target.collectionIds.length <= 50 &&
      target.collectionIds.every((collectionId) => ownedIds.has(collectionId))
    );
  }

  private rejectRequestedScope(message: string, generation: number): void {
    if (!this.navigationIsCurrent(generation)) return;
    this.scopeRecoveryRequired.set(true);
    this.canonicalQuerySignature = '';
    this.selectedId.set('');
    this.quickAddTargetId.set('');
    this.showSettings.set(false);
    this.items.set([]);
    this.categories.set([]);
    this.definitions.set([]);
    this.total.set(0);
    this.loading.set(false);
    this.itemsError.set(message);
  }

  private applyReturnContext(context: CollectionReturnContext): void {
    const scope = this.returnContextScope(context);
    if (scope) {
      this.scopeMode.set(scope.mode);
      this.scopeCollectionIds.set(scope.collectionIds);
      this.selectedId.set(
        scope.mode === 'selected' && scope.collectionIds.length === 1 ? scope.collectionIds[0] : '',
      );
    }
    this.section.set(context.section);
    this.view.set(context.view);
    this.page.set(context.page);
    this.search = context.search;
    this.appliedSearch = context.search;
    if (isItemSortKey(context.sortBy)) this.sortBy = context.sortBy;
    this.sortDirection = context.sortDirection;
    this.filterCondition = this.appliedFilterCondition = context.filters['condition'] ?? '';
    this.filterManufacturer = this.appliedFilterManufacturer =
      context.filters['manufacturer'] ?? '';
    this.filterBrand = this.appliedFilterBrand = context.filters['brand'] ?? '';
    this.filterSeries = this.appliedFilterSeries = context.filters['series'] ?? '';
    this.filterScale = this.appliedFilterScale = context.filters['scale'] ?? '';
    this.filterVehicleType = this.appliedFilterVehicleType = context.filters['vehicleType'] ?? '';
    this.filterCategoryId = this.appliedFilterCategoryId = context.filters['categoryId'] ?? '';
    this.filterLifecycle = this.appliedLifecycle = (context.filters['lifecycle'] ?? '') as
      FormerLifecycle | '';
    this.filterTagIds = [...context.tagIds];
    this.appliedFilterTagIds = [...context.tagIds];
    this.filterAcquiredFrom = this.appliedFilterAcquiredFrom =
      context.filters['acquiredFrom'] ?? '';
    this.filterAcquiredTo = this.appliedFilterAcquiredTo = context.filters['acquiredTo'] ?? '';
    this.filterProducedFrom = this.appliedFilterProducedFrom =
      context.filters['producedFrom'] ?? '';
    this.filterProducedTo = this.appliedFilterProducedTo = context.filters['producedTo'] ?? '';
    this.filterAcquisitionDateState = this.appliedFilterAcquisitionDateState =
      context.filters['acquisitionDateState'] ?? '';
    this.filterProductionDateState = this.appliedFilterProductionDateState =
      context.filters['productionDateState'] ?? '';
    this.filterModelNumberExact = this.appliedFilterModelNumberExact =
      context.filters['modelNumberExact'] ?? '';
    this.filterIssueNumberExact = this.appliedFilterIssueNumberExact =
      context.filters['issueNumberExact'] ?? '';
    this.filterSeller = this.appliedFilterSeller = context.filters['seller'] ?? '';
    this.filterSellerState = this.appliedFilterSellerState = context.filters['sellerState'] ?? '';
    this.filterPriceMin = this.appliedFilterPriceMin = context.filters['priceMin'] ?? '';
    this.filterPriceMax = this.appliedFilterPriceMax = context.filters['priceMax'] ?? '';
    this.filterPriceCurrency = this.appliedFilterPriceCurrency =
      context.filters['priceCurrency'] ?? '';
    this.filterPriceState = this.appliedFilterPriceState = context.filters['priceState'] ?? '';
    this.filterAcquisitionState = this.appliedFilterAcquisitionState =
      context.filters['acquisitionState'] ?? '';
  }

  private returnContextScope(context: CollectionReturnContext | null): NavigatorScope | undefined {
    if (!context) return undefined;
    if (context.version === 2 && context.scope) {
      return context.scope.mode === 'all'
        ? { mode: 'all', collectionIds: [] }
        : { mode: 'selected', collectionIds: [...context.scope.collectionIds].sort() };
    }
    return context.collectionId
      ? { mode: 'selected', collectionIds: [context.collectionId] }
      : undefined;
  }

  protected rememberItemReturn(itemId: string): void {
    const key = this.returnContextKey();
    const userId = this.workspace.collectorId(this.auth.user()?.id) ?? '';
    if (!key || !userId) return;
    this.returnContexts.save(key, {
      version: 2,
      userId,
      savedAt: Date.now(),
      collectionId:
        this.selectedId() ||
        this.quickAddTargetId() ||
        actualDefaultCollection(this.collections())?.id ||
        this.collections()[0]?.id ||
        'unavailable',
      scope: this.appliedScope(),
      section: this.section(),
      view: this.view(),
      page: this.page(),
      pageSize: 24,
      search: this.appliedSearch,
      sortBy: this.sortBy,
      sortDirection: this.sortDirection,
      filters: {
        condition: this.appliedFilterCondition,
        manufacturer: this.appliedFilterManufacturer,
        brand: this.appliedFilterBrand,
        series: this.appliedFilterSeries,
        scale: this.appliedFilterScale,
        vehicleType: this.appliedFilterVehicleType,
        categoryId: this.appliedFilterCategoryId,
        lifecycle: this.appliedLifecycle,
        acquiredFrom: this.appliedFilterAcquiredFrom,
        acquiredTo: this.appliedFilterAcquiredTo,
        producedFrom: this.appliedFilterProducedFrom,
        producedTo: this.appliedFilterProducedTo,
        acquisitionDateState: this.appliedFilterAcquisitionDateState,
        productionDateState: this.appliedFilterProductionDateState,
        modelNumberExact: this.appliedFilterModelNumberExact,
        issueNumberExact: this.appliedFilterIssueNumberExact,
        seller: this.appliedFilterSeller,
        sellerState: this.appliedFilterSellerState,
        priceMin: this.appliedFilterPriceMin,
        priceMax: this.appliedFilterPriceMax,
        priceCurrency: this.appliedFilterPriceCurrency,
        priceState: this.appliedFilterPriceState,
        acquisitionState: this.appliedFilterAcquisitionState,
      },
      tagIds: [...this.appliedFilterTagIds],
      scrollY: Math.max(0, globalThis.scrollY ?? 0),
      focusItemId: itemId,
    });
  }

  protected itemReturnQuery(): Record<string, string> | null {
    const key = this.returnContextKey();
    return key ? { returnContext: key } : null;
  }

  protected openRemove(item: CollectionItem): void {
    this.rememberItemReturn(item.id);
    void this.router.navigate(this.workspace.link('/items', item.id), {
      queryParams: { ...(this.itemReturnQuery() ?? {}), remove: '1' },
    });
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

  ngOnDestroy(): void {
    this.destroyed = true;
    this.beginScopeTransition();
    this.cancelCollectionsRequest();
    this.routeQuerySubscription?.unsubscribe();
  }

  protected selected(): CollectionSummary | undefined {
    return this.collections().find((collection) => collection.id === this.selectedId());
  }

  private appliedScope(): NavigatorScope {
    return this.scopeMode() === 'all'
      ? { mode: 'all', collectionIds: [] }
      : { mode: 'selected', collectionIds: [...this.scopeCollectionIds()].sort() };
  }

  protected appliedScopeCollections(): CollectionSummary[] {
    const ids = new Set(this.scopeCollectionIds());
    return this.scopeMode() === 'all'
      ? this.collections()
      : this.collections().filter((collection) => ids.has(collection.id));
  }

  protected scopeSummary(): string {
    if (this.scopeRecoveryRequired()) return $localize`:@@chooseCollections:Choose Collections`;
    if (this.scopeMode() === 'all') return $localize`:@@allCollections:All collections`;
    const rows = this.appliedScopeCollections();
    if (rows.length === 1) return rows[0].name;
    return $localize`:@@selectedCollectionsCount:${rows.length}:COLLECTION_COUNT: collections selected`;
  }

  protected filteredScopeChoices(): CollectionSummary[] {
    const term = this.scopeSearch.trim().toLocaleLowerCase();
    return term
      ? this.collections().filter((collection) =>
          collection.name.toLocaleLowerCase().includes(term),
        )
      : this.collections();
  }

  protected openScopeChooser(): void {
    this.scopeDraftMode = this.scopeMode();
    this.scopeDraftCollectionIds = [...this.scopeCollectionIds()];
    this.scopeSearch = '';
    this.scopeChooserOpen.set(true);
  }

  protected cancelScopeChooser(): void {
    this.scopeChooserOpen.set(false);
    this.scopeSearch = '';
  }

  protected scopeDraftChecked(collectionId: string): boolean {
    return this.scopeDraftCollectionIds.includes(collectionId);
  }

  protected setScopeDraftCollection(collectionId: string, checked: boolean): void {
    const next = checked
      ? [...this.scopeDraftCollectionIds, collectionId]
      : this.scopeDraftCollectionIds.filter((id) => id !== collectionId);
    this.scopeDraftCollectionIds = [...new Set(next)].sort();
    this.scopeDraftMode = 'selected';
  }

  protected scopeDraftLimitExceeded(): boolean {
    return this.scopeDraftMode === 'selected' && this.scopeDraftCollectionIds.length > 50;
  }

  protected applyScopeDraft(): void {
    if (
      this.scopeDraftMode === 'selected' &&
      (this.scopeDraftCollectionIds.length === 0 || this.scopeDraftLimitExceeded())
    )
      return;
    this.scopeChooserOpen.set(false);
    this.applyScope(
      this.scopeDraftMode === 'all'
        ? { mode: 'all', collectionIds: [] }
        : { mode: 'selected', collectionIds: [...this.scopeDraftCollectionIds].sort() },
    );
  }

  protected activeCollections(): CollectionSummary[] {
    return activeCollectionChoices(this.collections());
  }

  protected canAddItems(): boolean {
    return (
      !this.scopeRecoveryRequired() &&
      !this.selected()?.archived_at &&
      this.activeCollections().length > 0
    );
  }

  protected showFirstItemChoices(): boolean {
    return (
      !this.collectionsLoading() &&
      !this.loading() &&
      !this.itemsError() &&
      this.section() === 'collection' &&
      !this.hasAppliedQuery() &&
      this.total() === 0 &&
      this.sectionCounts().collection === 0 &&
      this.sectionCounts().duplicate === 0
    );
  }

  protected openQuickAdd(): void {
    if (!this.canAddItems()) return;
    this.quickAddError.set('');
    this.showQuickAdd.set(true);
  }

  protected closeQuickAdd(): void {
    if (this.quickAddPending()) return;
    this.quickAddError.set('');
    this.showQuickAdd.set(false);
  }

  @HostListener('document:keydown.escape')
  protected closeQuickAddFromKeyboard(): void {
    if (this.scopeChooserOpen()) this.cancelScopeChooser();
    if (this.showQuickAdd()) this.closeQuickAdd();
  }

  protected archivedCollectionLabel(): string {
    return $localize`:@@archivedCollectionLabel:Archived`;
  }

  protected defaultCollectionLabel(): string {
    return $localize`:@@defaultCollection:Default collection`;
  }

  protected collectionMutationLabel(): string {
    const labels = {
      create: $localize`:@@creatingCollectionStatus:Creating collection…`,
      update: $localize`:@@updatingCollectionStatus:Saving collection details…`,
      default: $localize`:@@changingDefaultCollectionStatus:Changing default collection…`,
      archive: $localize`:@@archivingCollectionStatus:Archiving collection…`,
      restore: $localize`:@@restoringCollectionStatus:Restoring collection…`,
      delete: $localize`:@@deletingCollectionStatus:Deleting collection…`,
    };
    return this.collectionMutation() ? labels[this.collectionMutation()!] : '';
  }

  protected workspaceTitle(): string {
    return this.scopeCollectionIds().length || this.scopeMode() === 'all'
      ? this.scopeSummary()
      : $localize`:@@collectionsTitle:Collections`;
  }

  protected loadCollections(
    preferred?: string | NavigatorScope,
    existingNavigationGeneration?: number,
  ): void {
    if (this.destroyed) return;
    const navigationGeneration = existingNavigationGeneration ?? this.beginScopeTransition();
    if (!this.navigationIsCurrent(navigationGeneration)) return;
    const requestGeneration = ++this.collectionsRequestGeneration;
    this.collectionsRequest?.unsubscribe();
    this.collectionsLoading.set(true);
    this.collectionsRequest = this.api
      .listCollections()
      .pipe(
        finalize(() => {
          if (
            requestGeneration === this.collectionsRequestGeneration &&
            this.navigationIsCurrent(navigationGeneration)
          )
            this.collectionsLoading.set(false);
        }),
      )
      .subscribe({
        next: (collections) => {
          if (
            requestGeneration !== this.collectionsRequestGeneration ||
            !this.navigationIsCurrent(navigationGeneration)
          )
            return;
          this.collections.set(collections);
          const actualDefault = actualDefaultCollection(collections);
          this.defaultInvariantViolation.set(!actualDefault);
          const requested =
            typeof preferred === 'string'
              ? ({ mode: 'selected', collectionIds: [preferred] } satisfies NavigatorScope)
              : preferred;
          const target =
            requested ??
            (actualDefault
              ? ({ mode: 'selected', collectionIds: [actualDefault.id] } satisfies NavigatorScope)
              : undefined);
          if (this.invalidCanonicalScope) {
            this.rejectRequestedScope(
              $localize`:@@collectionScopeUnavailable:The requested Collection scope is unavailable. Choose another scope.`,
              navigationGeneration,
            );
          } else if (target && this.scopeIsOwned(target)) {
            const preserveInitialState =
              this.initialNavigatorStatePending || !!this.pendingReturnContext;
            this.initialNavigatorStatePending = false;
            this.applyScope(target, preserveInitialState, false, navigationGeneration);
            this.syncNavigatorUrl(true);
          } else if (target) {
            this.rejectRequestedScope(
              $localize`:@@collectionScopeUnavailable:The requested Collection scope is unavailable. Choose another scope.`,
              navigationGeneration,
            );
          } else {
            this.selectedId.set('');
            this.scopeCollectionIds.set([]);
            this.quickAddTargetId.set('');
            this.showSettings.set(false);
            this.resetCollectionDraft();
          }
        },
        error: () => {
          if (
            requestGeneration !== this.collectionsRequestGeneration ||
            !this.navigationIsCurrent(navigationGeneration)
          )
            return;
          this.error.set($localize`:@@collectionsLoadError:Could not load collections.`);
        },
      });
  }

  protected selectCollection(id: string, preserveListState = false, updateUrl = true): void {
    const selected = this.collections().find((collection) => collection.id === id);
    if (!selected) return;
    this.applyScope({ mode: 'selected', collectionIds: [id] }, preserveListState, updateUrl);
  }

  private applyScope(
    target: NavigatorScope,
    preserveListState = false,
    updateUrl = true,
    existingNavigationGeneration?: number,
  ): void {
    const navigationGeneration = existingNavigationGeneration ?? this.beginScopeTransition();
    if (!this.navigationIsCurrent(navigationGeneration)) return;
    this.invalidCanonicalScope = false;
    const collectionIds = target.mode === 'all' ? [] : [...new Set(target.collectionIds)].sort();
    const normalizedTarget: NavigatorScope =
      target.mode === 'all'
        ? { mode: 'all', collectionIds: [] }
        : { mode: 'selected', collectionIds };
    if (!this.scopeIsOwned(normalizedTarget)) {
      this.rejectRequestedScope(
        $localize`:@@collectionScopeUnavailable:The requested Collection scope is unavailable. Choose another scope.`,
        navigationGeneration,
      );
      return;
    }
    const wasRecovering = this.scopeRecoveryRequired();
    this.scopeRecoveryRequired.set(false);
    const previousSignature = `${this.scopeMode()}:${this.scopeCollectionIds().join(',')}`;
    const nextSignature = `${target.mode}:${collectionIds.join(',')}`;
    if (previousSignature !== nextSignature || wasRecovering) {
      this.items.set([]);
      this.total.set(0);
      this.itemsError.set('');
      this.loading.set(true);
    }
    if (!preserveListState && previousSignature !== nextSignature) {
      const category = this.categories().find((row) => row.id === this.appliedFilterCategoryId);
      if (
        category &&
        target.mode === 'selected' &&
        !collectionIds.includes(category.collection_id)
      ) {
        this.filterCategoryId = '';
        this.appliedFilterCategoryId = '';
      }
      this.definitions.set([]);
    }
    this.scopeMode.set(target.mode);
    this.scopeCollectionIds.set(collectionIds);
    const soleId = target.mode === 'selected' && collectionIds.length === 1 ? collectionIds[0] : '';
    this.selectedId.set(soleId);
    this.shareState.set(null);
    this.shareUrl.set('');
    if (!soleId) this.showSettings.set(false);
    if (!preserveListState) this.page.set(1);
    if (updateUrl) this.syncNavigatorUrl();
    const selected = soleId
      ? this.collections().find((collection) => collection.id === soleId)
      : undefined;
    this.resetCollectionDraft(selected);
    const activeIds = new Set(this.activeCollections().map((collection) => collection.id));
    const currentTarget = this.quickAddTargetId();
    this.quickAddTargetId.set(
      soleId && activeIds.has(soleId)
        ? soleId
        : activeIds.has(currentTarget)
          ? currentTarget
          : (actualDefaultCollection(this.collections())?.id ?? ''),
    );
    this.loadScopeMetadata(normalizedTarget, () => this.loadItems(), navigationGeneration);
    if (soleId) {
      this.definitionsRequest = this.api.listDefinitions(soleId).subscribe((rows) => {
        if (
          this.navigationIsCurrent(navigationGeneration) &&
          !this.scopeRecoveryRequired() &&
          this.selectedId() === soleId
        )
          this.definitions.set(rows);
      });
    }
  }

  private loadScopeMetadata(
    target = this.appliedScope(),
    settled?: () => void,
    navigationGeneration = this.navigationGeneration,
  ): void {
    if (
      !this.navigationIsCurrent(navigationGeneration) ||
      this.scopeRecoveryRequired() ||
      !this.scopeIsOwned(target)
    )
      return;
    const generation = ++this.scopeMetadataGeneration;
    this.scopeMetadataRequest?.unsubscribe();
    const request =
      target.mode === 'selected' && target.collectionIds.length === 1
        ? this.api.listCategories(target.collectionIds[0])
        : this.api.listScopeCategories(target.mode, target.collectionIds);
    this.scopeMetadataRequest = request.subscribe({
      next: (rows) => {
        if (
          generation !== this.scopeMetadataGeneration ||
          !this.navigationIsCurrent(navigationGeneration) ||
          this.scopeRecoveryRequired()
        )
          return;
        this.categories.set(rows);
        if (
          this.appliedFilterCategoryId &&
          !rows.some((row) => row.id === this.appliedFilterCategoryId)
        ) {
          this.filterCategoryId = '';
          this.appliedFilterCategoryId = '';
          this.page.set(1);
          this.syncNavigatorUrl(true);
        }
        settled?.();
      },
      error: () => {
        if (
          generation !== this.scopeMetadataGeneration ||
          !this.navigationIsCurrent(navigationGeneration) ||
          this.scopeRecoveryRequired()
        )
          return;
        this.categories.set([]);
        settled?.();
      },
    });
  }

  private loadCollectionVisibility(collectionId: string): void {
    if (this.workspace.demo) return;
    this.visibilityState.set(null);
    this.api.getCollectionVisibility?.(collectionId).subscribe({
      next: (state) => this.visibilityState.set(state),
      error: () => this.error.set($localize`:@@visibilityLoadError:Could not load visibility.`),
    });
  }

  protected setCollectionVisibility(visibility: Visibility): void {
    const selected = this.selected();
    const current = this.visibilityState();
    if (
      !selected ||
      !current ||
      !this.api.setCollectionVisibility ||
      current.visibility === visibility ||
      this.visibilityPending()
    )
      return;
    if (
      visibility === 'private' &&
      !globalThis.confirm(
        this.shareState()?.active
          ? $localize`:@@collectionPrivateActiveLinkConfirm:This will hide the collection page. Public items inside it will remain public individually, and the active share link will keep working until you revoke it.`
          : $localize`:@@collectionPrivateConfirm:This will hide the collection page. Public items inside it will remain public individually.`,
      )
    )
      return;
    this.visibilityPending.set(true);
    this.error.set('');
    this.api
      .setCollectionVisibility(selected.id, visibility, current.updated_at)
      .pipe(finalize(() => this.visibilityPending.set(false)))
      .subscribe({
        next: (state) => {
          this.visibilityState.set(state);
          this.collections.update((rows) =>
            rows.map((row) => (row.id === selected.id ? { ...row, visibility } : row)),
          );
          this.status.set($localize`:@@visibilitySaved:Visibility saved.`);
        },
        error: () => {
          this.error.set(
            $localize`:@@visibilitySaveError:Could not save visibility. Reload and try again.`,
          );
          this.loadCollectionVisibility(selected.id);
        },
      });
  }

  protected publicCollectionRoute(): string[] | null {
    const selected = this.selected();
    const profile = this.ownProfile();
    return selected && profile?.status === 'active' && this.visibilityState()?.effectively_public
      ? ['/u', profile.handle, 'collections', selected.slug]
      : null;
  }

  protected visibilityReason(): string {
    const state = this.visibilityState();
    if (!state || state.visibility !== 'public' || state.effectively_public) return '';
    if (state.reason === 'profile_missing')
      return $localize`:@@publicProfileRequired:Marked public, but unavailable until you create an active public profile.`;
    if (state.reason === 'profile_inactive')
      return $localize`:@@publicProfileInactiveReason:Marked public, but unavailable until your public profile is active.`;
    if (state.reason === 'resource_archived')
      return $localize`:@@publicResourceArchivedReason:Marked public, but archived content is unavailable publicly.`;
    return $localize`:@@publicResourceUnavailableReason:Marked public, but currently unavailable.`;
  }

  protected chooseSection(
    section: 'collection' | 'duplicate' | 'former' | 'archive' | 'deleted',
  ): void {
    this.section.set(section);
    this.filterLifecycle = '';
    this.appliedLifecycle = '';
    this.page.set(1);
    this.syncNavigatorUrl();
    this.loadItems();
  }

  protected navigateStateTabs(event: KeyboardEvent): void {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    const currentIndex = this.itemSections.indexOf(this.section());
    let nextIndex: number;
    if (event.key === 'Home') nextIndex = 0;
    else if (event.key === 'End') nextIndex = this.itemSections.length - 1;
    else if (event.key === 'ArrowRight') nextIndex = (currentIndex + 1) % this.itemSections.length;
    else nextIndex = (currentIndex - 1 + this.itemSections.length) % this.itemSections.length;
    this.chooseSection(this.itemSections[nextIndex]);
    const tablist = event.currentTarget as HTMLElement;
    setTimeout(() => {
      const selected = tablist.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]');
      selected?.focus();
      selected?.scrollIntoView({ block: 'nearest', inline: 'center' });
    });
  }

  protected activeStateTabId(): string {
    return `state-tab-${this.section()}`;
  }

  protected categoryNameLabel(name: string): string {
    return $localize`:@@categoryNameContext:Category name: ${name}:CATEGORY_NAME:`;
  }

  protected categoryFilterLabel(category: Category): string {
    if (this.selectedId()) return category.name;
    const collectionName =
      category.collection_name ??
      this.collections().find((collection) => collection.id === category.collection_id)?.name;
    return collectionName ? `${category.name} · ${collectionName}` : category.name;
  }

  protected characteristicNameLabel(name: string): string {
    return $localize`:@@characteristicNameContext:Characteristic name: ${name}:CHARACTERISTIC_NAME:`;
  }

  protected categorySortOrderLabel(name: string): string {
    return $localize`:@@categorySortOrderContext:Sort order for category ${name}:CATEGORY_NAME:`;
  }

  protected characteristicSortOrderLabel(name: string): string {
    return $localize`:@@characteristicSortOrderContext:Sort order for characteristic ${name}:CHARACTERISTIC_NAME:`;
  }

  protected categoryActionLabel(category: Category): string {
    const action = this.categoryAction(category);
    return $localize`:@@categoryActionContext:${action}:ACTION: category ${category.name}:CATEGORY_NAME:`;
  }

  protected moreItemActionsLabel(itemName: string): string {
    return $localize`:@@moreItemActionsContext:More actions for ${itemName}:ITEM_NAME:`;
  }

  protected loadItems(preserveCurrentRows = false): void {
    if (
      this.destroyed ||
      this.scopeRecoveryRequired() ||
      (this.scopeMode() === 'selected' && this.scopeCollectionIds().length === 0)
    )
      return;
    const navigationGeneration = this.navigationGeneration;
    const requestGeneration = ++this.itemRequestGeneration;
    this.itemRequest?.unsubscribe();
    const section = this.section();
    const isCurrent = section === 'collection' || section === 'duplicate';
    if (!preserveCurrentRows) {
      this.items.set([]);
      this.itemImageRecoveryStates.clear();
      this.failedItemImages.set({});
      this.total.set(0);
    }
    this.itemsError.set('');
    this.loading.set(true);
    const query: ItemNavigatorInput = {
      view: isCurrent ? 'current' : section,
      role: isCurrent ? section : undefined,
      lifecycle: section === 'former' ? this.appliedLifecycle || undefined : undefined,
      q: this.appliedSearch,
      sort_by: this.sortBy,
      sort_direction: this.sortDirection,
      condition: this.appliedFilterCondition,
      manufacturer: this.appliedFilterManufacturer,
      brand: this.appliedFilterBrand,
      series: this.appliedFilterSeries,
      scale: this.appliedFilterScale,
      vehicle_type: this.appliedFilterVehicleType,
      category_id: this.appliedFilterCategoryId,
      acquired_from: this.appliedFilterAcquiredFrom,
      acquired_to: this.appliedFilterAcquiredTo,
      produced_from: this.appliedFilterProducedFrom,
      produced_to: this.appliedFilterProducedTo,
      acquisition_date_state: this.appliedFilterAcquisitionDateState as
        'known' | 'unknown' | 'missing' | undefined,
      production_date_state: this.appliedFilterProductionDateState as
        'known' | 'unknown' | 'missing' | undefined,
      model_number_exact: this.appliedFilterModelNumberExact,
      issue_number_exact: this.appliedFilterIssueNumberExact,
      seller: this.appliedFilterSeller,
      seller_state: this.appliedFilterSellerState as 'present' | 'missing' | undefined,
      price_min: this.appliedFilterPriceMin,
      price_max: this.appliedFilterPriceMax,
      price_currency: this.appliedFilterPriceCurrency,
      price_state: this.appliedFilterPriceState as 'present' | 'missing' | undefined,
      acquisition_state: this.appliedFilterAcquisitionState as 'present' | 'missing' | undefined,
      ...(this.appliedFilterTagIds.length ? { tag_ids: this.appliedFilterTagIds } : {}),
      page: this.page(),
      page_size: 24,
    };
    const request = this.selectedId()
      ? this.api.listItems(this.selectedId(), query)
      : this.api.listScopedItems(this.scopeMode(), this.scopeCollectionIds(), query);
    this.itemRequest = request
      .pipe(
        finalize(() => {
          if (
            requestGeneration === this.itemRequestGeneration &&
            this.navigationIsCurrent(navigationGeneration) &&
            !this.scopeRecoveryRequired()
          )
            this.loading.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (
            requestGeneration !== this.itemRequestGeneration ||
            !this.navigationIsCurrent(navigationGeneration) ||
            this.scopeRecoveryRequired()
          )
            return;
          const lastPage = Math.max(1, Math.ceil(result.total / result.page_size));
          if (result.page > lastPage) {
            this.page.set(lastPage);
            this.syncNavigatorUrl(true);
            this.loadItems();
            return;
          }
          this.items.set(result.items);
          this.total.set(result.total);
          this.sectionCounts.set({
            collection:
              result.collection_count ??
              this.appliedScopeCollections().reduce(
                (sum, collection) => sum + collection.item_count,
                0,
              ),
            duplicate:
              result.duplicate_count ??
              this.appliedScopeCollections().reduce(
                (sum, collection) => sum + collection.duplicate_count,
                0,
              ),
          });
          this.page.set(result.page);
          this.itemsError.set('');
          this.restoreReturnPosition(requestGeneration);
        },
        error: (reason: unknown) => {
          if (
            requestGeneration !== this.itemRequestGeneration ||
            !this.navigationIsCurrent(navigationGeneration) ||
            this.scopeRecoveryRequired()
          )
            return;
          if (!preserveCurrentRows) this.total.set(0);
          this.itemsError.set(this.navigatorErrorMessage(reason));
        },
      });
  }

  private restoreReturnPosition(requestGeneration: number): void {
    const context = this.pendingReturnContext;
    if (!context) return;
    this.pendingReturnContext = null;
    setTimeout(() => {
      if (requestGeneration !== this.itemRequestGeneration) return;
      const link = [...document.querySelectorAll<HTMLElement>('[data-collection-item-link]')].find(
        (element) => element.dataset['collectionItemLink'] === context.focusItemId,
      );
      this.navigationScroll.restorePosition([0, context.scrollY]);
      (link ?? document.querySelector<HTMLElement>('[data-collection-heading]'))?.focus({
        preventScroll: true,
      });
    });
  }

  protected applySearch(): void {
    this.appliedSearch = this.search.trim();
    this.page.set(1);
    this.syncNavigatorUrl();
    this.loadItems();
  }

  protected clearSearch(): void {
    this.search = '';
    this.appliedSearch = '';
    this.page.set(1);
    this.syncNavigatorUrl();
    this.loadItems();
  }

  protected applyFilters(): void {
    const validation = this.validateAdvancedFilters();
    if (validation) {
      this.filterError.set(validation.message);
      this.filterErrorField.set(validation.fieldId);
      setTimeout(() => document.getElementById(validation.fieldId)?.focus());
      return;
    }
    this.filterError.set('');
    this.filterErrorField.set('');
    this.appliedFilterCondition = this.filterCondition;
    this.appliedFilterManufacturer = this.filterManufacturer.trim();
    this.appliedFilterBrand = this.filterBrand.trim();
    this.appliedFilterSeries = this.filterSeries.trim();
    this.appliedFilterScale = this.filterScale.trim();
    this.appliedFilterVehicleType = this.filterVehicleType.trim();
    this.appliedFilterCategoryId = this.filterCategoryId;
    this.appliedLifecycle = this.section() === 'former' ? this.filterLifecycle : '';
    this.appliedFilterTagIds = [...this.filterTagIds];
    this.appliedFilterAcquiredFrom = this.filterAcquiredFrom;
    this.appliedFilterAcquiredTo = this.filterAcquiredTo;
    this.appliedFilterProducedFrom = this.filterProducedFrom;
    this.appliedFilterProducedTo = this.filterProducedTo;
    this.appliedFilterAcquisitionDateState = this.filterAcquisitionDateState;
    this.appliedFilterProductionDateState = this.filterProductionDateState;
    this.appliedFilterModelNumberExact = this.filterModelNumberExact.trim();
    this.appliedFilterIssueNumberExact = this.filterIssueNumberExact.trim();
    this.appliedFilterSeller = this.filterSeller.trim();
    this.appliedFilterSellerState = this.filterSellerState;
    this.appliedFilterPriceMin = this.filterPriceMin.trim();
    this.appliedFilterPriceMax = this.filterPriceMax.trim();
    this.appliedFilterPriceCurrency = this.filterPriceCurrency.trim().toUpperCase();
    this.filterPriceCurrency = this.appliedFilterPriceCurrency;
    this.appliedFilterPriceState = this.filterPriceState;
    this.appliedFilterAcquisitionState = this.filterAcquisitionState;
    this.page.set(1);
    this.syncNavigatorUrl();
    this.loadItems();
  }

  protected resetFilters(): void {
    this.filterCondition = '';
    this.filterManufacturer = '';
    this.filterBrand = '';
    this.filterSeries = '';
    this.filterScale = '';
    this.filterVehicleType = '';
    this.filterCategoryId = '';
    this.filterLifecycle = '';
    this.appliedFilterCondition = '';
    this.appliedFilterManufacturer = '';
    this.appliedFilterBrand = '';
    this.appliedFilterSeries = '';
    this.appliedFilterScale = '';
    this.appliedFilterVehicleType = '';
    this.appliedFilterCategoryId = '';
    this.appliedLifecycle = '';
    this.filterTagIds = [];
    this.appliedFilterTagIds = [];
    this.resetAdvancedFilters();
    if (this.sortBy === 'acquisition_price') {
      this.sortBy = 'created_at';
      this.sortDirection = 'desc';
    }
    this.filterError.set('');
    this.filterErrorField.set('');
    this.page.set(1);
    this.syncNavigatorUrl();
    this.loadItems();
  }

  private resetAdvancedFilters(): void {
    this.filterAcquiredFrom = this.appliedFilterAcquiredFrom = '';
    this.filterAcquiredTo = this.appliedFilterAcquiredTo = '';
    this.filterAcquiredYear = '';
    this.filterProducedFrom = this.appliedFilterProducedFrom = '';
    this.filterProducedTo = this.appliedFilterProducedTo = '';
    this.filterProducedYear = '';
    this.filterAcquisitionDateState = this.appliedFilterAcquisitionDateState = '';
    this.filterProductionDateState = this.appliedFilterProductionDateState = '';
    this.filterModelNumberExact = this.appliedFilterModelNumberExact = '';
    this.filterIssueNumberExact = this.appliedFilterIssueNumberExact = '';
    this.filterSeller = this.appliedFilterSeller = '';
    this.filterSellerState = this.appliedFilterSellerState = '';
    this.filterPriceMin = this.appliedFilterPriceMin = '';
    this.filterPriceMax = this.appliedFilterPriceMax = '';
    this.filterPriceCurrency = this.appliedFilterPriceCurrency = '';
    this.filterPriceState = this.appliedFilterPriceState = '';
    this.filterAcquisitionState = this.appliedFilterAcquisitionState = '';
  }

  protected setAcquisitionYear(value: string): void {
    this.filterAcquiredYear = value;
    const bounds = yearBounds(value);
    if (bounds) [this.filterAcquiredFrom, this.filterAcquiredTo] = bounds;
    else if (!value) [this.filterAcquiredFrom, this.filterAcquiredTo] = ['', ''];
  }

  protected setProductionYear(value: string): void {
    this.filterProducedYear = value;
    const bounds = yearBounds(value);
    if (bounds) [this.filterProducedFrom, this.filterProducedTo] = bounds;
    else if (!value) [this.filterProducedFrom, this.filterProducedTo] = ['', ''];
  }

  private validateAdvancedFilters(): { message: string; fieldId: string } | null {
    if (
      this.filterAcquiredFrom &&
      this.filterAcquiredTo &&
      this.filterAcquiredFrom > this.filterAcquiredTo
    ) {
      return {
        message: $localize`:@@navigatorAcquisitionDateRangeInvalid:The acquisition date start must not be after the end.`,
        fieldId: 'filter-acquired-from',
      };
    }
    if (
      this.filterProducedFrom &&
      this.filterProducedTo &&
      this.filterProducedFrom > this.filterProducedTo
    ) {
      return {
        message: $localize`:@@navigatorProductionDateRangeInvalid:The production date start must not be after the end.`,
        fieldId: 'filter-produced-from',
      };
    }
    const hasPriceRange = Boolean(this.filterPriceMin.trim() || this.filterPriceMax.trim());
    const currency = this.filterPriceCurrency.trim().toUpperCase();
    if ((hasPriceRange || this.sortBy === 'acquisition_price') && !/^[A-Z]{3}$/u.test(currency)) {
      return {
        message: $localize`:@@navigatorCurrencyRequired:Choose and apply a currency before sorting or filtering by acquisition price.`,
        fieldId: 'filter-price-currency',
      };
    }
    for (const value of [this.filterPriceMin.trim(), this.filterPriceMax.trim()].filter(Boolean)) {
      if (!/^\d{1,16}(?:\.\d{1,4})?$/u.test(value)) {
        return {
          message: $localize`:@@navigatorPriceInvalid:Enter a non-negative acquisition price with up to four decimal places.`,
          fieldId: 'filter-price-min',
        };
      }
    }
    if (
      this.filterPriceMin &&
      this.filterPriceMax &&
      Number(this.filterPriceMin) > Number(this.filterPriceMax)
    ) {
      return {
        message: $localize`:@@navigatorPriceRangeInvalid:The minimum acquisition price must not exceed the maximum.`,
        fieldId: 'filter-price-min',
      };
    }
    if (this.filterPriceState === 'missing' && (hasPriceRange || currency)) {
      return {
        message: $localize`:@@navigatorPriceConflict:Missing price cannot be combined with a price range or currency.`,
        fieldId: 'filter-price-state',
      };
    }
    if (this.filterSellerState === 'missing' && this.filterSeller.trim()) {
      return {
        message: $localize`:@@navigatorSellerConflict:Missing seller cannot be combined with an exact seller name.`,
        fieldId: 'filter-seller-state',
      };
    }
    if (
      ['unknown', 'missing'].includes(this.filterAcquisitionDateState) &&
      (this.filterAcquiredFrom || this.filterAcquiredTo)
    ) {
      return {
        message: $localize`:@@navigatorAcquisitionDateConflict:Unknown or missing acquisition dates cannot be combined with a date range.`,
        fieldId: 'filter-acquisition-date-state',
      };
    }
    if (
      ['unknown', 'missing'].includes(this.filterProductionDateState) &&
      (this.filterProducedFrom || this.filterProducedTo)
    ) {
      return {
        message: $localize`:@@navigatorProductionDateConflict:Unknown or missing production dates cannot be combined with a date range.`,
        fieldId: 'filter-production-date-state',
      };
    }
    if (
      this.filterAcquisitionState === 'missing' &&
      Boolean(
        this.filterAcquiredFrom ||
        this.filterAcquiredTo ||
        ['known', 'unknown'].includes(this.filterAcquisitionDateState) ||
        this.filterSeller.trim() ||
        this.filterSellerState === 'present' ||
        hasPriceRange ||
        currency ||
        this.filterPriceState === 'present' ||
        this.sortBy === 'acquisition_price',
      )
    ) {
      return {
        message: $localize`:@@navigatorAcquisitionConflict:Missing acquisition record cannot be combined with recorded acquisition dates, seller details, prices, or price sorting.`,
        fieldId: 'filter-acquisition-state',
      };
    }
    return null;
  }

  private navigatorErrorMessage(reason: unknown): string {
    const response = reason instanceof HttpErrorResponse ? reason : null;
    const detail = response?.error?.detail;
    const code = detail && typeof detail === 'object' ? String(detail.code ?? '') : '';
    const messages: Record<string, string> = {
      ACQUISITION_DATE_RANGE_INVALID: $localize`:@@navigatorAcquisitionDateRangeInvalid:The acquisition date start must not be after the end.`,
      PRODUCTION_DATE_RANGE_INVALID: $localize`:@@navigatorProductionDateRangeInvalid:The production date start must not be after the end.`,
      ACQUISITION_PRICE_INVALID: $localize`:@@navigatorPriceInvalid:Enter a non-negative acquisition price with up to four decimal places.`,
      ACQUISITION_PRICE_RANGE_INVALID: $localize`:@@navigatorPriceRangeInvalid:The minimum acquisition price must not exceed the maximum.`,
      ACQUISITION_PRICE_CURRENCY_REQUIRED: $localize`:@@navigatorCurrencyRequired:Choose and apply a currency before sorting or filtering by acquisition price.`,
      ACQUISITION_PRICE_FILTER_CONFLICT: $localize`:@@navigatorPriceConflict:Missing price cannot be combined with a price range or currency.`,
      ACQUISITION_SELLER_FILTER_CONFLICT: $localize`:@@navigatorSellerConflict:Missing seller cannot be combined with an exact seller name.`,
      ACQUISITION_DATE_FILTER_CONFLICT: $localize`:@@navigatorAcquisitionDateConflict:Unknown or missing acquisition dates cannot be combined with a date range.`,
      PRODUCTION_DATE_FILTER_CONFLICT: $localize`:@@navigatorProductionDateConflict:Unknown or missing production dates cannot be combined with a date range.`,
      ACQUISITION_FILTER_CONFLICT: $localize`:@@navigatorAcquisitionConflict:Missing acquisition record cannot be combined with recorded acquisition dates, seller details, prices, or price sorting.`,
    };
    if (messages[code]) return messages[code];
    if (response?.status === 422) {
      return $localize`:@@navigatorFiltersInvalid:Review the applied filters and try again.`;
    }
    return $localize`:@@itemsLoadError:Could not load items.`;
  }

  protected changeView(value: 'table' | 'gallery'): void {
    if (this.view() === value) return;
    this.view.set(value);
    this.syncNavigatorUrl();
  }

  protected refreshResults(): void {
    this.page.set(1);
    this.syncNavigatorUrl();
    this.loadItems();
  }

  protected clearNavigator(): void {
    this.search = this.appliedSearch = '';
    this.resetFiltersWithoutLoading();
    this.sortBy = 'created_at';
    this.sortDirection = 'desc';
    this.view.set('gallery');
    this.page.set(1);
    this.filterError.set('');
    this.filterErrorField.set('');
    this.syncNavigatorUrl();
    this.loadItems();
  }

  private resetFiltersWithoutLoading(): void {
    this.filterCondition = this.appliedFilterCondition = '';
    this.filterManufacturer = this.appliedFilterManufacturer = '';
    this.filterBrand = this.appliedFilterBrand = '';
    this.filterSeries = this.appliedFilterSeries = '';
    this.filterScale = this.appliedFilterScale = '';
    this.filterVehicleType = this.appliedFilterVehicleType = '';
    this.filterCategoryId = this.appliedFilterCategoryId = '';
    this.filterLifecycle = this.appliedLifecycle = '';
    this.filterTagIds = [];
    this.appliedFilterTagIds = [];
    this.resetAdvancedFilters();
  }

  protected changeSortKey(value: ItemSortKey): void {
    if (value === 'acquisition_price' && !this.appliedFilterPriceCurrency) {
      this.filterError.set(
        $localize`:@@navigatorCurrencyRequired:Choose and apply a currency before sorting by acquisition price.`,
      );
      this.filterErrorField.set('filter-price-currency');
      if (this.filterPanel) this.filterPanel.nativeElement.open = true;
      setTimeout(() => {
        if (this.sortControl) this.sortControl.nativeElement.value = this.sortBy;
        document.getElementById('filter-price-currency')?.focus();
      });
      return;
    }
    this.filterError.set('');
    this.filterErrorField.set('');
    this.sortBy = value;
    this.sortDirection =
      value === 'name' || value === 'manufacturer' || value === 'model_number' || value === 'seller'
        ? 'asc'
        : 'desc';
    this.page.set(1);
    this.syncNavigatorUrl();
    this.loadItems();
  }

  protected changeSortDirection(value: SortDirection): void {
    this.sortDirection = value;
    this.page.set(1);
    this.syncNavigatorUrl();
    this.loadItems();
  }

  protected activeFilterCount(): number {
    return (
      [
        this.appliedFilterCondition,
        this.appliedFilterManufacturer,
        this.appliedFilterBrand,
        this.appliedFilterSeries,
        this.appliedFilterScale,
        this.appliedFilterVehicleType,
        this.appliedFilterCategoryId,
        this.appliedLifecycle,
        this.appliedFilterAcquiredFrom,
        this.appliedFilterAcquiredTo,
        this.appliedFilterProducedFrom,
        this.appliedFilterProducedTo,
        this.appliedFilterAcquisitionDateState,
        this.appliedFilterProductionDateState,
        this.appliedFilterModelNumberExact,
        this.appliedFilterIssueNumberExact,
        this.appliedFilterSeller,
        this.appliedFilterSellerState,
        this.appliedFilterPriceMin,
        this.appliedFilterPriceMax,
        this.appliedFilterPriceCurrency,
        this.appliedFilterPriceState,
        this.appliedFilterAcquisitionState,
      ].filter(Boolean).length + (this.appliedFilterTagIds.length ? 1 : 0)
    );
  }

  protected activeFilterChips(): { key: string; label: string }[] {
    const chips: { key: string; label: string }[] = [];
    const add = (key: string, label: string, value: string): void => {
      if (value) chips.push({ key, label: `${label}: ${value}` });
    };
    add(
      'condition',
      $localize`:@@conditionColumn:Condition`,
      this.appliedFilterCondition && this.conditionLabel(this.appliedFilterCondition),
    );
    add(
      'manufacturer',
      $localize`:@@manufacturerColumn:Manufacturer`,
      this.appliedFilterManufacturer,
    );
    add('brand', $localize`:@@prototypeBrand:Brand`, this.appliedFilterBrand);
    add('series', $localize`:@@seriesLabel:Series`, this.appliedFilterSeries);
    add('scale', $localize`:@@scaleColumn:Scale`, this.appliedFilterScale);
    add('vehicleType', $localize`:@@vehicleType:Vehicle type`, this.appliedFilterVehicleType);
    const category = this.categories().find((row) => row.id === this.appliedFilterCategoryId);
    add(
      'category',
      $localize`:@@category:Category`,
      category ? this.categoryFilterLabel(category) : this.appliedFilterCategoryId,
    );
    add(
      'lifecycle',
      $localize`:@@lifecycleFilter:Lifecycle`,
      this.appliedLifecycle && this.lifecycleLabel(this.appliedLifecycle),
    );
    if (this.appliedFilterTagIds.length) {
      const names = this.appliedFilterTagIds.map(
        (id) => this.tags().find((row) => row.id === id)?.name ?? id,
      );
      chips.push({ key: 'tags', label: `${$localize`:@@tags:Tags`}: ${names.join(', ')}` });
    }
    const acquired = [this.appliedFilterAcquiredFrom, this.appliedFilterAcquiredTo]
      .filter(Boolean)
      .join(' – ');
    add('acquired', $localize`:@@navigatorAcquiredRange:Acquired`, acquired);
    const produced = [this.appliedFilterProducedFrom, this.appliedFilterProducedTo]
      .filter(Boolean)
      .join(' – ');
    add('produced', $localize`:@@navigatorProducedRange:Produced`, produced);
    add(
      'acquisitionDateState',
      $localize`:@@navigatorAcquisitionDateState:Acquisition date`,
      this.filterStateLabel(this.appliedFilterAcquisitionDateState),
    );
    add(
      'productionDateState',
      $localize`:@@navigatorProductionDateState:Production date`,
      this.filterStateLabel(this.appliedFilterProductionDateState),
    );
    add(
      'modelNumberExact',
      $localize`:@@navigatorExactModelNumber:Exact model number`,
      this.appliedFilterModelNumberExact,
    );
    add(
      'issueNumberExact',
      $localize`:@@navigatorExactIssueNumber:Exact issue number`,
      this.appliedFilterIssueNumberExact,
    );
    add('seller', $localize`:@@navigatorSeller:Seller`, this.appliedFilterSeller);
    add(
      'sellerState',
      $localize`:@@navigatorSellerState:Seller data`,
      this.filterStateLabel(this.appliedFilterSellerState),
    );
    const price = [this.appliedFilterPriceMin, this.appliedFilterPriceMax]
      .filter(Boolean)
      .join(' – ');
    add(
      'price',
      $localize`:@@navigatorAcquisitionPrice:Acquisition price`,
      [price, this.appliedFilterPriceCurrency].filter(Boolean).join(' '),
    );
    add(
      'priceState',
      $localize`:@@navigatorPriceState:Price data`,
      this.filterStateLabel(this.appliedFilterPriceState),
    );
    add(
      'acquisitionState',
      $localize`:@@navigatorAcquisitionState:Acquisition record`,
      this.filterStateLabel(this.appliedFilterAcquisitionState),
    );
    return chips;
  }

  private filterStateLabel(value: string): string {
    switch (value) {
      case 'known':
        return $localize`:@@navigatorKnown:Known`;
      case 'unknown':
        return $localize`:@@navigatorUnknown:Explicitly unknown`;
      case 'missing':
        return $localize`:@@navigatorMissing:Missing`;
      case 'present':
        return $localize`:@@navigatorPresent:Present`;
      default:
        return value;
    }
  }

  protected removeFilterChip(key: string): void {
    const clear = (draft: AdvancedDraftKey, applied: AdvancedAppliedKey): void => {
      this[draft] = '';
      this[applied] = '';
    };
    const actions: Record<string, () => void> = {
      condition: () => {
        this.filterCondition = this.appliedFilterCondition = '';
      },
      manufacturer: () => {
        this.filterManufacturer = this.appliedFilterManufacturer = '';
      },
      brand: () => {
        this.filterBrand = this.appliedFilterBrand = '';
      },
      series: () => {
        this.filterSeries = this.appliedFilterSeries = '';
      },
      scale: () => {
        this.filterScale = this.appliedFilterScale = '';
      },
      vehicleType: () => {
        this.filterVehicleType = this.appliedFilterVehicleType = '';
      },
      category: () => {
        this.filterCategoryId = this.appliedFilterCategoryId = '';
      },
      lifecycle: () => {
        this.filterLifecycle = this.appliedLifecycle = '';
      },
      tags: () => {
        this.filterTagIds = [];
        this.appliedFilterTagIds = [];
      },
      acquired: () => {
        clear('filterAcquiredFrom', 'appliedFilterAcquiredFrom');
        clear('filterAcquiredTo', 'appliedFilterAcquiredTo');
      },
      produced: () => {
        clear('filterProducedFrom', 'appliedFilterProducedFrom');
        clear('filterProducedTo', 'appliedFilterProducedTo');
      },
      acquisitionDateState: () =>
        clear('filterAcquisitionDateState', 'appliedFilterAcquisitionDateState'),
      productionDateState: () =>
        clear('filterProductionDateState', 'appliedFilterProductionDateState'),
      modelNumberExact: () => clear('filterModelNumberExact', 'appliedFilterModelNumberExact'),
      issueNumberExact: () => clear('filterIssueNumberExact', 'appliedFilterIssueNumberExact'),
      seller: () => clear('filterSeller', 'appliedFilterSeller'),
      sellerState: () => clear('filterSellerState', 'appliedFilterSellerState'),
      price: () => {
        clear('filterPriceMin', 'appliedFilterPriceMin');
        clear('filterPriceMax', 'appliedFilterPriceMax');
        clear('filterPriceCurrency', 'appliedFilterPriceCurrency');
        if (this.sortBy === 'acquisition_price') {
          this.sortBy = 'created_at';
          this.sortDirection = 'desc';
        }
      },
      priceState: () => clear('filterPriceState', 'appliedFilterPriceState'),
      acquisitionState: () => clear('filterAcquisitionState', 'appliedFilterAcquisitionState'),
    };
    actions[key]?.();
    this.filterError.set('');
    this.filterErrorField.set('');
    this.page.set(1);
    this.syncNavigatorUrl();
    this.loadItems();
  }

  protected tagFilterChecked(tagId: string): boolean {
    return this.filterTagIds.includes(tagId);
  }

  protected setTagFilter(tagId: string, checked: boolean): void {
    this.filterTagIds = checked
      ? [...this.filterTagIds, tagId]
      : this.filterTagIds.filter((id) => id !== tagId);
  }

  protected hasAppliedQuery(): boolean {
    return Boolean(this.appliedSearch || this.activeFilterCount());
  }

  protected resultCountLabel(): string {
    return $localize`:@@itemResultCount:Results: ${this.total()}:RESULT_COUNT:`;
  }

  protected createItem(): void {
    const name = this.newItemName.trim();
    if (!name || this.quickAddPending()) return;
    const target = this.activeCollections().find(
      (collection) => collection.id === this.quickAddTargetId(),
    );
    if (!target) {
      this.quickAddError.set(
        $localize`:@@quickAddTargetError:Choose an active collection before saving the item.`,
      );
      return;
    }
    this.quickAddError.set('');
    this.quickAddPending.set(true);
    const generation = this.navigationGeneration;
    this.api
      .createItem(target.id, name, this.quickAddCatalogueId() ?? undefined)
      .pipe(finalize(() => this.quickAddPending.set(false)))
      .subscribe({
        next: (item) => {
          if (!this.navigationIsCurrent(generation)) return;
          this.newItemName = '';
          this.quickAddCatalogueId.set(null);
          this.quickAddError.set('');
          this.showQuickAdd.set(false);
          const firstRun = !this.workspace.demo && this.gettingStarted();
          const userId = this.auth.user()?.id;
          if (firstRun && userId) this.onboarding.complete(userId, 'manual');
          this.rememberItemReturn(item.id);
          void this.router.navigate(this.workspace.link('/items', item.id), {
            queryParams: {
              added: 1,
              ...(firstRun ? { firstSuccess: 1 } : {}),
              returnContext: this.returnContextKey(),
            },
          });
        },
        error: () => {
          if (this.navigationIsCurrent(generation)) {
            this.quickAddError.set($localize`:@@itemCreateError:Could not save the item.`);
          }
        },
      });
  }

  protected createCollection(): void {
    const name = this.newCollectionName.trim();
    if (!name || !this.beginCollectionMutation('create')) return;
    const description = this.newCollectionDescription.trim();
    this.api
      .createCollection(name, description || undefined)
      .pipe(finalize(() => this.collectionMutation.set(null)))
      .subscribe({
        next: (collection) => {
          this.resetNewCollectionForm();
          this.showCollectionForm.set(false);
          this.status.set($localize`:@@collectionCreatedStatus:Collection created.`);
          this.loadCollections(collection.id);
        },
        error: () =>
          this.error.set($localize`:@@collectionCreateError:Could not create collection.`),
      });
  }

  protected setDefault(): void {
    const selected = this.selected();
    if (!selected || selected.archived_at || !this.beginCollectionMutation('default')) return;
    this.api
      .setDefault(selected.id)
      .pipe(finalize(() => this.collectionMutation.set(null)))
      .subscribe({
        next: () => {
          this.status.set($localize`:@@collectionDefaultChangedStatus:Default collection changed.`);
          this.loadCollections(selected.id);
        },
        error: (reason: unknown) => {
          const messages: Record<string, string> = {
            COLLECTION_ARCHIVED_DEFAULT_FORBIDDEN: $localize`:@@archivedCollectionDefaultError:An archived collection cannot be the default. Restore it first.`,
          };
          this.error.set(
            messages[this.collectionErrorCode(reason) ?? ''] ??
              $localize`:@@collectionDefaultError:Could not change the default collection.`,
          );
        },
      });
  }

  protected archiveCollection(): void {
    const selected = this.selected();
    if (!selected || selected.is_default || selected.archived_at) return;
    if (
      !globalThis.confirm(
        $localize`:@@archiveCollectionConfirm:Archive this collection? Its items and history will remain available, but it cannot receive new items.`,
      )
    )
      return;
    if (!this.beginCollectionMutation('archive')) return;
    this.api
      .archiveCollection(selected.id)
      .pipe(finalize(() => this.collectionMutation.set(null)))
      .subscribe({
        next: () => {
          this.status.set($localize`:@@collectionArchivedStatus:Collection archived.`);
          this.loadCollections(selected.id);
        },
        error: (reason: unknown) => {
          const messages: Record<string, string> = {
            COLLECTION_DEFAULT_ARCHIVE_FORBIDDEN: $localize`:@@defaultCollectionArchiveError:The default collection cannot be archived. Choose another active default first.`,
          };
          this.error.set(
            messages[this.collectionErrorCode(reason) ?? ''] ??
              $localize`:@@archiveCollectionError:Could not archive the collection.`,
          );
        },
      });
  }

  protected restoreCollection(): void {
    const selected = this.selected();
    if (!selected?.archived_at || !this.beginCollectionMutation('restore')) return;
    this.api
      .restoreCollection(selected.id)
      .pipe(finalize(() => this.collectionMutation.set(null)))
      .subscribe({
        next: () => {
          this.status.set($localize`:@@collectionRestoredStatus:Collection restored.`);
          this.loadCollections(selected.id);
        },
        error: () =>
          this.error.set($localize`:@@restoreCollectionError:Could not restore the collection.`),
      });
  }

  protected saveCollection(): void {
    const name = this.collectionEditName.trim();
    const selectedId = this.selectedId();
    if (!name || !selectedId || !this.beginCollectionMutation('update')) return;
    this.api
      .updateCollection(selectedId, {
        name,
        description: this.collectionEditDescription.trim() || null,
      })
      .pipe(finalize(() => this.collectionMutation.set(null)))
      .subscribe({
        next: () => {
          this.status.set($localize`:@@collectionUpdatedStatus:Collection details saved.`);
          this.loadCollections(selectedId);
        },
        error: () =>
          this.error.set($localize`:@@collectionUpdateError:Could not save collection details.`),
      });
  }

  protected deleteCollection(): void {
    const selected = this.selected();
    if (!selected || selected.is_default) return;
    const message = $localize`:@@deleteCollectionConfirm:Permanently delete this collection? Deletion succeeds only if no items or transfer history reference it. This cannot be undone.`;
    if (!globalThis.confirm(message)) return;
    if (!this.beginCollectionMutation('delete')) return;
    this.api
      .deleteCollection(selected.id)
      .pipe(finalize(() => this.collectionMutation.set(null)))
      .subscribe({
        next: () => {
          this.showSettings.set(false);
          this.status.set($localize`:@@collectionDeletedStatus:Collection deleted.`);
          this.loadCollections();
        },
        error: (reason: unknown) => {
          const messages: Record<string, string> = {
            COLLECTION_DEFAULT_DELETE_FORBIDDEN: $localize`:@@defaultCollectionDeleteError:The default collection cannot be deleted. Choose another default first.`,
            COLLECTION_NOT_EMPTY: $localize`:@@nonEmptyCollectionDeleteError:This collection still contains items, including former, archived or recently deleted items. Remove those items first.`,
            COLLECTION_TRANSFER_HISTORY_EXISTS: $localize`:@@collectionTransferHistoryDeleteError:This collection is referenced by import or export history and cannot be permanently deleted.`,
          };
          this.error.set(
            messages[this.collectionErrorCode(reason) ?? ''] ??
              $localize`:@@collectionDeleteError:Could not delete the collection.`,
          );
        },
      });
  }

  protected toggleCollectionForm(): void {
    if (this.collectionMutation()) return;
    this.clearCollectionFeedback();
    if (this.showCollectionForm()) {
      this.cancelNewCollection();
      return;
    }
    this.resetNewCollectionForm();
    this.showCollectionForm.set(true);
    setTimeout(() => this.newCollectionNameInput?.nativeElement.focus());
  }

  protected cancelNewCollection(): void {
    this.showCollectionForm.set(false);
    this.resetNewCollectionForm();
  }

  protected toggleSettings(): void {
    if (!this.selected() || this.collectionMutation()) return;
    this.clearCollectionFeedback();
    if (this.showSettings()) {
      this.cancelCollectionEdit();
      return;
    }
    this.resetCollectionDraft(this.selected());
    this.showSettings.set(true);
    this.loadCollectionSharingContext(this.selectedId());
  }

  private loadCollectionSharingContext(collectionId: string): void {
    this.loadCollectionVisibility(collectionId);
    this.loadCollectionShareState(collectionId);
    this.api.getOwnPublicProfile?.().subscribe({
      next: (profile) => this.ownProfile.set(profile),
      error: () => this.ownProfile.set(null),
    });
  }

  private loadCollectionShareState(collectionId: string): void {
    this.shareUrl.set('');
    this.shareError.set('');
    this.api.getShareLinkState?.('collections', collectionId).subscribe({
      next: (state) => this.shareState.set(state),
      error: () =>
        this.shareError.set($localize`:@@shareStateLoadError:Could not load share-link state.`),
    });
  }

  protected createCollectionShareLink(): void {
    const selected = this.selected();
    if (!selected || !this.api.createShareLink || this.sharePending()) return;
    this.sharePending.set(true);
    this.shareError.set('');
    this.api
      .createShareLink('collections', selected.id)
      .pipe(finalize(() => this.sharePending.set(false)))
      .subscribe({
        next: (created) => this.receiveShareLink(created),
        error: () =>
          this.shareError.set($localize`:@@shareCreateError:Could not create the share link.`),
      });
  }

  protected revokeCollectionShareLink(): void {
    const selected = this.selected();
    const state = this.shareState();
    if (!selected || !state?.updated_at || !this.api.revokeShareLink || this.sharePending()) return;
    if (
      !globalThis.confirm(
        $localize`:@@revokeShareConfirm:Revoke this share link? The old address will stop working immediately.`,
      )
    )
      return;
    this.sharePending.set(true);
    this.shareError.set('');
    this.api
      .revokeShareLink('collections', selected.id, state.updated_at)
      .pipe(finalize(() => this.sharePending.set(false)))
      .subscribe({
        next: (updated) => {
          this.shareState.set(updated);
          this.shareUrl.set('');
          this.shareStatus.set($localize`:@@shareRevoked:Link revoked.`);
        },
        error: () => {
          this.shareError.set(
            $localize`:@@shareRevokeError:Could not revoke the share link. Reload and try again.`,
          );
          this.loadCollectionShareState(selected.id);
        },
      });
  }

  protected regenerateCollectionShareLink(): void {
    const selected = this.selected();
    const state = this.shareState();
    if (!selected || !state?.updated_at || !this.api.regenerateShareLink || this.sharePending())
      return;
    if (
      !globalThis.confirm(
        $localize`:@@regenerateShareConfirm:Create a new share link? The old address will stop working immediately.`,
      )
    )
      return;
    this.sharePending.set(true);
    this.shareError.set('');
    this.api
      .regenerateShareLink('collections', selected.id, state.updated_at)
      .pipe(finalize(() => this.sharePending.set(false)))
      .subscribe({
        next: (created) => this.receiveShareLink(created),
        error: () => {
          this.shareError.set(
            $localize`:@@shareRegenerateError:Could not create a new share link. Reload and try again.`,
          );
          this.loadCollectionShareState(selected.id);
        },
      });
  }

  private receiveShareLink(created: ShareLinkCreated): void {
    this.shareState.set(created);
    this.shareUrl.set(this.absoluteShareUrl(created.share_path));
    this.shareStatus.set(
      $localize`:@@shareCreated:Share link created. Copy it now; it is not stored in recoverable form.`,
    );
  }

  protected async copyCollectionShareLink(): Promise<void> {
    const value = this.shareUrl();
    if (!value || !globalThis.navigator?.clipboard) {
      this.shareError.set(
        $localize`:@@shareCopyUnavailable:Copy is unavailable. Select the address manually.`,
      );
      return;
    }
    try {
      await globalThis.navigator.clipboard.writeText(value);
      this.shareStatus.set($localize`:@@shareCopied:Link copied.`);
    } catch {
      this.shareError.set(
        $localize`:@@shareCopyUnavailable:Copy is unavailable. Select the address manually.`,
      );
    }
  }

  private absoluteShareUrl(path: string): string {
    const locale = globalThis.location.pathname.match(/^\/(en|ru)(?:\/|$)/)?.[1];
    return new URL(locale ? `/${locale}${path}` : path, globalThis.location.origin).toString();
  }

  protected cancelCollectionEdit(): void {
    this.resetCollectionDraft(this.selected());
    this.showSettings.set(false);
  }

  private beginCollectionMutation(
    mutation: 'create' | 'update' | 'default' | 'archive' | 'restore' | 'delete',
  ): boolean {
    if (this.collectionMutation()) return false;
    this.clearCollectionFeedback();
    this.collectionMutation.set(mutation);
    return true;
  }

  private clearCollectionFeedback(): void {
    this.error.set('');
    this.status.set('');
  }

  private resetNewCollectionForm(): void {
    this.newCollectionName = '';
    this.newCollectionDescription = '';
  }

  private resetCollectionDraft(collection?: CollectionSummary): void {
    this.collectionEditName = collection?.name ?? '';
    this.collectionEditDescription = collection?.description ?? '';
  }

  private collectionErrorCode(reason: unknown): string | undefined {
    return reason instanceof HttpErrorResponse ? reason.error?.detail?.code : undefined;
  }

  protected move(item: CollectionItem): void {
    const target = item.holding_role === 'collection' ? 'duplicate' : 'collection';
    this.api
      .setHoldingRole(item.id, target)
      .subscribe(() => this.loadCollections(this.appliedScope()));
  }

  protected createCategory(): void {
    const name = this.newCategoryName.trim();
    if (!name || !this.selectedId()) return;
    this.api.createCategory(this.selectedId(), name).subscribe(() => {
      this.newCategoryName = '';
      this.api.listCategories(this.selectedId()).subscribe((rows) => this.categories.set(rows));
    });
  }

  protected toggleCategory(category: Category): void {
    this.api
      .updateCategory(this.selectedId(), category.id, { is_active: !category.is_active })
      .subscribe((updated) =>
        this.categories.update((rows) =>
          rows.map((row) => (row.id === updated.id ? updated : row)),
        ),
      );
  }

  protected saveCategory(category: Category): void {
    this.api
      .updateCategory(this.selectedId(), category.id, {
        name: category.name,
        sort_order: category.sort_order,
      })
      .subscribe(() =>
        this.api.listCategories(this.selectedId()).subscribe((rows) => this.categories.set(rows)),
      );
  }

  protected saveDefinition(definition: CharacteristicDefinition): void {
    this.api
      .updateDefinition(this.selectedId(), definition.id, {
        name: definition.name,
        sort_order: definition.sort_order,
      })
      .subscribe(() =>
        this.api.listDefinitions(this.selectedId()).subscribe((rows) => this.definitions.set(rows)),
      );
  }

  protected categoryAction(category: Category): string {
    return category.is_active
      ? $localize`:@@deactivateCategory:Deactivate`
      : $localize`:@@activateCategory:Activate`;
  }

  protected moveLabel(): string {
    return this.section() === 'collection'
      ? $localize`:@@moveToDuplicates:Move to duplicates`
      : $localize`:@@moveToCollection:Move to collection`;
  }

  protected archive(item: CollectionItem): void {
    if (!globalThis.confirm($localize`:@@archiveConfirm:Archive this former item?`)) return;
    this.api.archiveItem(item.id).subscribe({
      next: () => this.loadCollections(this.appliedScope()),
      error: () => this.error.set($localize`:@@archiveError:Could not archive the item.`),
    });
  }

  protected unarchive(item: CollectionItem): void {
    this.api.unarchiveItem(item.id).subscribe({
      next: () => this.loadCollections(this.appliedScope()),
      error: () => this.error.set($localize`:@@unarchiveError:Could not unarchive the item.`),
    });
  }

  protected softDelete(item: CollectionItem): void {
    const message = $localize`:@@deleteRecoveryConfirm:Delete this archived item? It will move to Recently Deleted and can be restored for 30 days. It is not permanently deleted now.`;
    if (!globalThis.confirm(message)) return;
    const context = this.removalMutationContext(item.id);
    this.api.softDeleteItem(item, 'terminal_archive').subscribe({
      next: (updated) => this.adoptListRemovalMutation(updated, context),
      error: (reason) => {
        if (this.removalMutationIsCurrent(context)) {
          this.error.set(this.removalError(reason, false));
        }
      },
    });
  }

  protected restore(item: CollectionItem): void {
    const context = this.removalMutationContext(item.id);
    this.api.restoreItem(item).subscribe({
      next: (updated) => this.adoptListRemovalMutation(updated, context),
      error: (reason) => {
        if (this.removalMutationIsCurrent(context)) {
          this.error.set(this.removalError(reason, true));
        }
      },
    });
  }

  private removalMutationContext(itemId: string): {
    itemId: string;
    navigationGeneration: number;
    navigatorSignature: string;
    sourceOwnedRole: 'collection' | 'duplicate' | null;
  } {
    const section = this.section();
    return {
      itemId,
      navigationGeneration: this.navigationGeneration,
      navigatorSignature: this.navigatorSignature(),
      sourceOwnedRole: section === 'collection' || section === 'duplicate' ? section : null,
    };
  }

  private removalMutationIsCurrent(context: {
    itemId: string;
    navigationGeneration: number;
    navigatorSignature: string;
    sourceOwnedRole: 'collection' | 'duplicate' | null;
  }): boolean {
    return (
      this.navigationIsCurrent(context.navigationGeneration) &&
      this.navigatorSignature() === context.navigatorSignature
    );
  }

  private adoptListRemovalMutation(
    updated: CollectionItem,
    context: {
      itemId: string;
      navigationGeneration: number;
      navigatorSignature: string;
      sourceOwnedRole: 'collection' | 'duplicate' | null;
    },
  ): void {
    if (!this.removalMutationIsCurrent(context) || updated.id !== context.itemId) return;
    const contained = this.items().some((row) => row.id === updated.id);
    const sourceOwnedRole = context.sourceOwnedRole;
    this.items.update((rows) => rows.filter((row) => row.id !== updated.id));
    if (contained) this.total.update((value) => Math.max(0, value - 1));
    if (contained && updated.deleted_at !== null && sourceOwnedRole !== null) {
      this.sectionCounts.update((counts) => ({
        ...counts,
        [sourceOwnedRole]: Math.max(0, counts[sourceOwnedRole] - 1),
      }));
    } else if (
      contained &&
      updated.deleted_at === null &&
      updated.lifecycle_status === 'owned' &&
      (updated.holding_role === 'collection' || updated.holding_role === 'duplicate')
    ) {
      this.sectionCounts.update((counts) => ({
        ...counts,
        [updated.holding_role]: counts[updated.holding_role] + 1,
      }));
    }
    this.error.set('');
    this.loadItems(true);
  }

  protected deletedKindLabel(item: CollectionItem): string {
    return item.lifecycle_status === 'owned'
      ? $localize`:@@deletedMistakenEntry:Added by mistake`
      : $localize`:@@deletedFormerItem:Former item`;
  }

  protected recoveryDeadline(item: CollectionItem): string {
    return item.purge_after
      ? $localize`:@@recoverUntil:Recover until ${this.display.dateTime(item.purge_after)}:RECOVERY_DEADLINE:`
      : '';
  }

  protected recoveryAvailable(item: CollectionItem): boolean {
    return !!item.purge_after && Date.parse(item.purge_after) > Date.now();
  }

  private removalError(reason: unknown, restoring: boolean): string {
    const code = reason instanceof HttpErrorResponse ? reason.error?.detail?.code : undefined;
    if (code === 'RECOVERY_WINDOW_EXPIRED') {
      return $localize`:@@itemRecoveryExpired:The 30-day recovery period has ended. This item can no longer be restored.`;
    }
    if (code === 'ITEM_STATE_STALE') {
      return $localize`:@@itemRemovalStale:The item changed in another session. Review its current state before trying again.`;
    }
    return restoring
      ? $localize`:@@restoreItemError:Could not restore the item.`
      : $localize`:@@deleteItemError:Could not delete the item.`;
  }

  protected lifecycleLabel(value: string): string {
    const labels: Record<string, string> = {
      owned: $localize`:@@lifecycleOwned:Owned`,
      sold: $localize`:@@lifecycleSold:Sold`,
      exchanged: $localize`:@@lifecycleExchanged:Exchanged`,
      gifted: $localize`:@@lifecycleGifted:Gifted`,
      lost: $localize`:@@historicalLossStatus:Reported lost`,
      disposed: $localize`:@@dispositionOther:Other disposition`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected conditionLabel(value: string | null): string {
    if (!value) return '—';
    const labels: Record<string, string> = {
      mint: $localize`:@@conditionMint:Mint`,
      excellent: $localize`:@@conditionExcellent:Excellent`,
      good: $localize`:@@conditionGood:Good`,
      fair: $localize`:@@conditionFair:Fair`,
      poor: $localize`:@@conditionPoor:Poor`,
      damaged: $localize`:@@conditionDamaged:Damaged`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
      other: $localize`:@@conditionOther:Other`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected colourStyle(value: string | null, explicitHex: string | null = null): string {
    return colourSwatch(value, explicitHex);
  }

  protected productionLabel(item: CollectionItem): string {
    return item.production_date ? this.display.historicalDate(item.production_date) : '—';
  }

  protected emptyTitle(): string {
    if (this.section() === 'former') return $localize`:@@emptyFormer:No former items`;
    if (this.section() === 'archive') return $localize`:@@emptyArchive:Archive is empty`;
    if (this.section() === 'deleted') return $localize`:@@emptyDeleted:Nothing recently deleted`;
    return $localize`:@@emptyItemsTitle:No items here yet`;
  }

  protected manufacturerFallback(): string {
    return $localize`:@@manufacturerNotRecorded:Manufacturer not recorded`;
  }

  protected scaleFallback(): string {
    return $localize`:@@scaleNotRecorded:Scale not recorded`;
  }

  protected createCharacteristic(): void {
    const name = this.newCharacteristicName.trim();
    if (!name || !this.selectedId()) return;
    const requiresOptions = ['select', 'multi_select'].includes(this.newCharacteristicType);
    const options = requiresOptions
      ? this.newCharacteristicOptions
          .split(',')
          .map((value) => value.trim())
          .filter(Boolean)
      : null;
    this.api
      .createDefinition(this.selectedId(), {
        name,
        value_type: this.newCharacteristicType,
        options,
      })
      .subscribe(() => {
        this.newCharacteristicName = '';
        this.newCharacteristicOptions = '';
        this.api.listDefinitions(this.selectedId()).subscribe((rows) => this.definitions.set(rows));
      });
  }

  protected previous(): void {
    if (this.page() > 1) {
      this.page.update((value) => value - 1);
      this.syncNavigatorUrl();
      this.loadItems();
    }
  }

  protected next(): void {
    if (this.page() * 24 < this.total()) {
      this.page.update((value) => value + 1);
      this.syncNavigatorUrl();
      this.loadItems();
    }
  }
}

function isItemSortKey(value: string): value is ItemSortKey {
  return [
    'name',
    'created_at',
    'manufacturer',
    'model_number',
    'production_date',
    'acquisition_date',
    'acquisition_price',
    'seller',
  ].includes(value);
}

function isItemSection(
  value: string | null,
): value is 'collection' | 'duplicate' | 'former' | 'archive' | 'deleted' {
  return ['collection', 'duplicate', 'former', 'archive', 'deleted'].includes(value ?? '');
}

function isFormerLifecycle(value: string | null): value is FormerLifecycle {
  return ['sold', 'exchanged', 'gifted', 'lost', 'disposed'].includes(value ?? '');
}

function queryText(params: ParamMap, key: string, maximum: number): string {
  const value = params.get(key)?.trim() ?? '';
  return value.length <= maximum ? value : '';
}

function normalizeCollectionScopeId(value: string): string {
  const trimmed = value.trim();
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu.test(trimmed)
    ? trimmed.toLowerCase()
    : trimmed;
}

function validIsoDate(value: string): string {
  if (!/^\d{4}-\d{2}-\d{2}$/u.test(value)) return '';
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isNaN(date.valueOf()) || date.toISOString().slice(0, 10) !== value ? '' : value;
}

function validPrice(value: string): string {
  return /^\d{1,16}(?:\.\d{1,4})?$/u.test(value) ? value : '';
}

function enumValue(value: string, values: readonly string[]): string {
  return values.includes(value) ? value : '';
}

function yearBounds(value: string): [string, string] | null {
  return /^(?:1\d{3}|2\d{3})$/u.test(value) ? [`${value}-01-01`, `${value}-12-31`] : null;
}

function yearShortcut(from: string, to: string): string {
  const year = from.match(/^(\d{4})-01-01$/u)?.[1] ?? '';
  return year && to === `${year}-12-31` ? year : '';
}

type AdvancedDraftKey =
  | 'filterAcquiredFrom'
  | 'filterAcquiredTo'
  | 'filterProducedFrom'
  | 'filterProducedTo'
  | 'filterAcquisitionDateState'
  | 'filterProductionDateState'
  | 'filterModelNumberExact'
  | 'filterIssueNumberExact'
  | 'filterSeller'
  | 'filterSellerState'
  | 'filterPriceMin'
  | 'filterPriceMax'
  | 'filterPriceCurrency'
  | 'filterPriceState'
  | 'filterAcquisitionState';

type AdvancedAppliedKey =
  | 'appliedFilterAcquiredFrom'
  | 'appliedFilterAcquiredTo'
  | 'appliedFilterProducedFrom'
  | 'appliedFilterProducedTo'
  | 'appliedFilterAcquisitionDateState'
  | 'appliedFilterProductionDateState'
  | 'appliedFilterModelNumberExact'
  | 'appliedFilterIssueNumberExact'
  | 'appliedFilterSeller'
  | 'appliedFilterSellerState'
  | 'appliedFilterPriceMin'
  | 'appliedFilterPriceMax'
  | 'appliedFilterPriceCurrency'
  | 'appliedFilterPriceState'
  | 'appliedFilterAcquisitionState';
