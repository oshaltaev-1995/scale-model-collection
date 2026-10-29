import { Location } from '@angular/common';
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
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, firstValueFrom, Subscription } from 'rxjs';

import {
  Category,
  CharacteristicDefinition,
  CollectionItem,
  CollectionService,
  CollectionSummary,
  FormerLifecycle,
  ItemSortKey,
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
import { PhotoViewer, PhotoViewerImage } from '../ui/photo-viewer';

@Component({
  imports: [DialogFocusDirective, FormsModule, PhotoViewer, RouterLink],
  selector: 'app-collections-page',
  templateUrl: './collections-page.html',
})
export class CollectionsPage implements OnInit, OnDestroy {
  @ViewChild('newCollectionNameInput')
  private newCollectionNameInput?: ElementRef<HTMLInputElement>;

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
  private itemRequest?: Subscription;
  private itemRequestGeneration = 0;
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
    this.initializeReturnContext();
    const requestedSection = this.route.snapshot.queryParamMap.get('section');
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
      this.pendingReturnContext?.collectionId ??
        this.route.snapshot.queryParamMap.get('collectionId') ??
        undefined,
    );
  }

  private initializeReturnContext(): void {
    const requested = this.route.snapshot.queryParamMap.get('returnContext');
    const userId = this.auth.user()?.id ?? '';
    const restored = requested && userId ? this.returnContexts.read(requested, userId) : null;
    const key = this.returnContexts.createKey();
    this.returnContextKey.set(key);
    this.pendingReturnContext = restored;
    if (restored) {
      this.applyReturnContext(restored);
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

  private applyReturnContext(context: CollectionReturnContext): void {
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
  }

  protected rememberItemReturn(itemId: string): void {
    const key = this.returnContextKey();
    const userId = this.auth.user()?.id ?? '';
    if (!key || !userId) return;
    this.returnContexts.save(key, {
      version: 1,
      userId,
      savedAt: Date.now(),
      collectionId: this.selectedId(),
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
    this.itemRequestGeneration += 1;
    this.itemRequest?.unsubscribe();
  }

  protected selected(): CollectionSummary | undefined {
    return this.collections().find((collection) => collection.id === this.selectedId());
  }

  protected activeCollections(): CollectionSummary[] {
    return activeCollectionChoices(this.collections());
  }

  protected openQuickAdd(): void {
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
    return this.selected()?.name ?? $localize`:@@collectionsTitle:Collections`;
  }

  protected loadCollections(preferredId?: string): void {
    this.collectionsLoading.set(true);
    this.api
      .listCollections()
      .pipe(finalize(() => this.collectionsLoading.set(false)))
      .subscribe({
        next: (collections) => {
          this.collections.set(collections);
          const actualDefault = actualDefaultCollection(collections);
          this.defaultInvariantViolation.set(!actualDefault);
          const selected =
            collections.find((collection) => collection.id === preferredId) ?? actualDefault;
          if (selected) {
            this.selectCollection(
              selected.id,
              this.pendingReturnContext?.collectionId === selected.id,
            );
          } else {
            this.selectedId.set('');
            this.showSettings.set(false);
            this.resetCollectionDraft();
          }
        },
        error: () => this.error.set($localize`:@@collectionsLoadError:Could not load collections.`),
      });
  }

  protected selectCollection(id: string, preserveListState = false): void {
    const selected = this.collections().find((collection) => collection.id === id);
    if (!selected) return;
    if (this.selectedId() && this.selectedId() !== id) {
      this.filterCategoryId = '';
      this.appliedFilterCategoryId = '';
      this.categories.set([]);
      this.definitions.set([]);
    }
    this.selectedId.set(id);
    this.shareState.set(null);
    this.shareUrl.set('');
    if (!preserveListState) this.page.set(1);
    this.resetCollectionDraft(selected);
    this.loadItems();
    this.api.listCategories(id).subscribe((rows) => {
      if (this.selectedId() === id) this.categories.set(rows);
    });
    this.api.listDefinitions(id).subscribe((rows) => {
      if (this.selectedId() === id) this.definitions.set(rows);
    });
  }

  private loadCollectionVisibility(collectionId: string): void {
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

  protected loadItems(): void {
    if (!this.selectedId()) return;
    const requestGeneration = ++this.itemRequestGeneration;
    this.itemRequest?.unsubscribe();
    const section = this.section();
    const isCurrent = section === 'collection' || section === 'duplicate';
    this.items.set([]);
    this.itemImageRecoveryStates.clear();
    this.failedItemImages.set({});
    this.total.set(0);
    this.itemsError.set('');
    this.loading.set(true);
    this.itemRequest = this.api
      .listItems(this.selectedId(), {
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
        ...(this.appliedFilterTagIds.length ? { tag_ids: this.appliedFilterTagIds } : {}),
        page: this.page(),
        page_size: 24,
      })
      .pipe(
        finalize(() => {
          if (requestGeneration === this.itemRequestGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (requestGeneration !== this.itemRequestGeneration) return;
          const lastPage = Math.max(1, Math.ceil(result.total / result.page_size));
          if (this.pendingReturnContext && result.page > lastPage) {
            this.page.set(lastPage);
            this.loadItems();
            return;
          }
          this.items.set(result.items);
          this.total.set(result.total);
          this.page.set(result.page);
          this.itemsError.set('');
          this.restoreReturnPosition(requestGeneration);
        },
        error: () => {
          if (requestGeneration !== this.itemRequestGeneration) return;
          this.total.set(0);
          this.itemsError.set($localize`:@@itemsLoadError:Could not load items.`);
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
    this.loadItems();
  }

  protected clearSearch(): void {
    this.search = '';
    this.appliedSearch = '';
    this.page.set(1);
    this.loadItems();
  }

  protected applyFilters(): void {
    this.appliedFilterCondition = this.filterCondition;
    this.appliedFilterManufacturer = this.filterManufacturer.trim();
    this.appliedFilterBrand = this.filterBrand.trim();
    this.appliedFilterSeries = this.filterSeries.trim();
    this.appliedFilterScale = this.filterScale.trim();
    this.appliedFilterVehicleType = this.filterVehicleType.trim();
    this.appliedFilterCategoryId = this.filterCategoryId;
    this.appliedLifecycle = this.section() === 'former' ? this.filterLifecycle : '';
    this.appliedFilterTagIds = [...this.filterTagIds];
    this.page.set(1);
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
    this.page.set(1);
    this.loadItems();
  }

  protected changeSortKey(value: ItemSortKey): void {
    this.sortBy = value;
    this.sortDirection =
      value === 'name' || value === 'manufacturer' || value === 'model_number' ? 'asc' : 'desc';
    this.page.set(1);
    this.loadItems();
  }

  protected changeSortDirection(value: SortDirection): void {
    this.sortDirection = value;
    this.page.set(1);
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
      ].filter(Boolean).length + (this.appliedFilterTagIds.length ? 1 : 0)
    );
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
      (collection) => collection.id === this.selectedId(),
    );
    if (!target) {
      this.quickAddError.set(
        $localize`:@@quickAddTargetError:Choose an active collection before saving the item.`,
      );
      return;
    }
    this.quickAddError.set('');
    this.quickAddPending.set(true);
    this.api
      .createItem(target.id, name, this.quickAddCatalogueId() ?? undefined)
      .pipe(finalize(() => this.quickAddPending.set(false)))
      .subscribe({
        next: (item) => {
          this.newItemName = '';
          this.quickAddCatalogueId.set(null);
          this.quickAddError.set('');
          this.showQuickAdd.set(false);
          this.loadCollections(target.id);
          const firstRun = this.gettingStarted();
          const userId = this.auth.user()?.id;
          if (firstRun && userId) this.onboarding.complete(userId, 'manual');
          this.rememberItemReturn(item.id);
          if (firstRun) {
            void this.router.navigate(['/items', item.id], {
              queryParams: { firstSuccess: 1, returnContext: this.returnContextKey() },
            });
          } else {
            void this.router.navigate(['/items', item.id], {
              queryParams: { returnContext: this.returnContextKey() },
            });
          }
        },
        error: () => this.quickAddError.set($localize`:@@itemCreateError:Could not save the item.`),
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
      .subscribe(() => this.loadCollections(this.selectedId()));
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
      next: () => this.loadCollections(this.selectedId()),
      error: () => this.error.set($localize`:@@archiveError:Could not archive the item.`),
    });
  }

  protected unarchive(item: CollectionItem): void {
    this.api.unarchiveItem(item.id).subscribe({
      next: () => this.loadCollections(this.selectedId()),
      error: () => this.error.set($localize`:@@unarchiveError:Could not unarchive the item.`),
    });
  }

  protected softDelete(item: CollectionItem): void {
    const message = $localize`:@@deleteRecoveryConfirm:Delete this archived item? It will move to Recently Deleted and can be restored for 30 days. It is not permanently deleted now.`;
    if (!globalThis.confirm(message)) return;
    this.api.softDeleteItem(item.id).subscribe({
      next: () => this.loadCollections(this.selectedId()),
      error: () => this.error.set($localize`:@@deleteItemError:Could not delete the item.`),
    });
  }

  protected restore(item: CollectionItem): void {
    this.api.restoreItem(item.id).subscribe({
      next: () => this.loadCollections(this.selectedId()),
      error: () => this.error.set($localize`:@@restoreItemError:Could not restore the item.`),
    });
  }

  protected lifecycleLabel(value: string): string {
    const labels: Record<string, string> = {
      owned: $localize`:@@lifecycleOwned:Owned`,
      sold: $localize`:@@lifecycleSold:Sold`,
      exchanged: $localize`:@@lifecycleExchanged:Exchanged`,
      gifted: $localize`:@@lifecycleGifted:Gifted`,
      lost: $localize`:@@lifecycleLost:Lost`,
      disposed: $localize`:@@lifecycleDisposed:Disposed`,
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
      this.loadItems();
    }
  }

  protected next(): void {
    if (this.page() * 24 < this.total()) {
      this.page.update((value) => value + 1);
      this.loadItems();
    }
  }
}

function isItemSortKey(value: string): value is ItemSortKey {
  return ['name', 'created_at', 'manufacturer', 'model_number', 'production_date'].includes(value);
}
