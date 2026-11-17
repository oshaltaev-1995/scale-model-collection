import { DOCUMENT, NgTemplateOutlet } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import {
  Component,
  computed,
  effect,
  HostListener,
  inject,
  OnDestroy,
  OnInit,
  signal,
  untracked,
  WritableSignal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  catchError,
  combineLatest,
  finalize,
  firstValueFrom,
  forkJoin,
  map,
  Observable,
  of,
  Subscription,
} from 'rxjs';

import {
  Category,
  AcquisitionInput,
  AcquisitionType,
  CharacteristicDefinition,
  CharacteristicValue,
  CatalogueMatchItem,
  CatalogueMatchReason,
  CatalogueMatchSuggestion,
  CollectionItem,
  CollectionSummary,
  CollectionService,
  CustomEvent,
  Disposition,
  HistoricalDate,
  AcquisitionRecord,
  ItemMedia,
  ItemPublicPhotosState,
  MediaDerivative,
  OwnerDisplayImage,
  PackagingRecord,
  PackagingInput,
  PhotoType,
  TagResponse,
  TagSummary,
  TimelineEntry,
  Valuation,
  Visibility,
  VisibilityState,
} from '../core/collection.service';
import {
  CatalogueItemPage,
  CatalogueItemProvenance,
  CatalogueItemReference,
  CatalogueService,
} from '../core/catalogue.service';
import { DisplayFormatService } from '../core/display-format.service';
import { CollectionReturnContextService } from '../core/collection-return-context.service';
import {
  ExchangeOfferReason,
  ExchangeService,
  OwnerExchangeOfferState,
} from '../core/exchange.service';
import { OwnerPublicProfile } from '../core/public-profile.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { ShareLinkCreated, ShareLinkState } from '../core/share-link.service';
import { colourSwatch } from '../ui/colour-swatch';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { InfoDisclosure } from '../ui/info-disclosure';
import { PhotoViewer, PhotoViewerImage } from '../ui/photo-viewer';

type ItemEditSection = 'overview' | 'acquisition' | 'tags' | 'packaging';
type EditorItem = CollectionItem & { production_date: HistoricalDate | null };
type ItemDialog = 'valuation' | 'event' | 'disposition' | 'void-disposition' | 'remove' | null;
type RemoveStep = 'choice' | 'outcome' | 'mistake';
type HistoryDetailSource = 'valuations' | 'dispositions' | 'customEvents';
type MediaOperation = 'delete' | 'finalize' | 'type';
type MediaFailurePhase = 'finalize' | 'upload' | 'validation';

class MediaFileFailure {
  constructor(
    readonly reason: unknown,
    readonly filename: string,
    readonly phase: MediaFailurePhase,
    readonly mediaId: string | null = null,
  ) {}
}

function stableSnapshot(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map((entry) => stableSnapshot(entry)).join(',')}]`;
  if (value && typeof value === 'object') {
    return `{${Object.entries(value as Record<string, unknown>)
      .sort(([left], [right]) => left.localeCompare(right))
      .map(([key, entry]) => `${JSON.stringify(key)}:${stableSnapshot(entry)}`)
      .join(',')}}`;
  }
  return JSON.stringify(value) ?? 'undefined';
}

const MEDIA_POLL_DELAYS_MS = [1500, 2500, 4000, 6000, 8000, 10_000] as const;
const CATALOGUE_SEARCH_PAGE_SIZE = 8;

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
  selector: 'app-item-page',
  templateUrl: './item-page.html',
})
export class ItemPage implements OnInit, OnDestroy {
  protected readonly workspace = inject(WorkspaceScope);
  private readonly api = inject(CollectionService);
  private readonly document = inject(DOCUMENT);
  private readonly catalogueApi = inject(CatalogueService);
  private readonly exchangeApi = inject(ExchangeService);
  protected readonly capabilities = inject(RuntimeCapabilityService);
  private readonly display = inject(DisplayFormatService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly returnContexts = inject(CollectionReturnContextService);
  protected readonly item = signal<EditorItem | null>(null);
  protected readonly firstSuccess = signal(
    this.route.snapshot.queryParamMap.get('firstSuccess') === '1',
  );
  protected readonly recentlyAdded = signal(false);
  private readonly requestDetailsEdit = signal(false);
  protected readonly returnContextKey = signal('');
  protected readonly catalogueReference = signal<CatalogueItemReference | null>(null);
  protected readonly catalogueProvenance = signal<CatalogueItemProvenance | null>(null);
  protected readonly catalogueProvenanceUnavailable = signal(false);
  protected readonly catalogueSuggestions = signal<CatalogueMatchSuggestion[]>([]);
  protected readonly catalogueSearchResults = signal<CatalogueItemReference[]>([]);
  protected readonly catalogueLoading = signal(false);
  protected readonly catalogueSearchLoading = signal(false);
  protected readonly catalogueSearchPage = signal<Omit<CatalogueItemPage, 'items'> | null>(null);
  protected readonly catalogueSearchHasMore = computed(() => {
    const page = this.catalogueSearchPage();
    return page !== null && page.page * page.page_size < page.total;
  });
  protected readonly catalogueSearchOpen = signal(false);
  protected readonly catalogueLinkSaved = signal(false);
  protected readonly catalogueSearchError = signal('');
  protected readonly catalogueError = signal('');
  protected readonly cataloguePending = signal(false);
  private catalogueSearchRequest?: Subscription;
  protected catalogueSearchQuery = '';
  protected readonly draft = signal<EditorItem | null>(null);
  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly editing = signal(false);
  protected readonly editSection = signal<ItemEditSection>('overview');
  private editReturnFocus: HTMLElement | null = null;
  private editingFromMenu = false;
  private editSession = 0;
  protected readonly photoManagement = signal(false);
  protected readonly actionMenuOpen = signal(false);
  protected readonly unsavedDialogOpen = signal(false);
  protected readonly unsavedNavigation = signal(false);
  protected readonly unsavedSaving = signal(false);
  protected readonly unsavedSaveError = signal('');
  protected readonly unsavedSaveBlocked = computed(
    () =>
      this.unsavedSaving() ||
      this.saving() ||
      this.acquisitionPending() ||
      this.packagingPending() ||
      this.tagsPending() ||
      this.characteristicsPending() ||
      (this.publicPhotoDirty() && (this.publicPhotoLoading() || this.mediaDialogBusy())),
  );
  protected readonly dialog = signal<ItemDialog>(null);
  protected readonly removeStep = signal<RemoveStep>('choice');
  protected readonly categories = signal<Category[]>([]);
  protected readonly definitions = signal<CharacteristicDefinition[]>([]);
  protected readonly tags = signal<TagResponse[]>([]);
  protected readonly assignedTags = signal<TagSummary[]>([]);
  private readonly persistedTagIds = signal<string[]>([]);
  protected readonly tagDraftIds = signal<string[]>([]);
  protected readonly tagsLoading = signal(true);
  protected readonly tagsError = signal('');
  protected readonly tagsStatus = signal('');
  protected readonly tagsPending = signal(false);
  protected readonly tagCreatePending = signal(false);
  protected readonly tagManagementPendingId = signal('');
  protected readonly tagRenameDrafts = signal<Record<string, string>>({});
  protected readonly values = signal<Record<string, unknown>>({});
  private readonly persistedValues = signal<Record<string, unknown>>({});
  protected readonly saved = signal('');
  protected readonly error = signal('');
  protected readonly visibilityState = signal<VisibilityState | null>(null);
  protected readonly visibilityPending = signal(false);
  protected readonly exchangeState = signal<OwnerExchangeOfferState | null>(null);
  protected readonly exchangeLoading = signal(true);
  protected readonly exchangePending = signal(false);
  protected readonly exchangeLoadError = signal('');
  protected readonly exchangeLegalRequired = signal(false);
  protected readonly exchangeMutationError = signal('');
  protected readonly ownProfile = signal<OwnerPublicProfile | null>(null);
  protected readonly shareState = signal<ShareLinkState | null>(null);
  protected readonly sharePending = signal(false);
  protected readonly shareUrl = signal('');
  protected readonly shareStatus = signal('');
  protected readonly shareError = signal('');
  protected readonly editorDataLoading = computed(
    () => this.collectionDataLoading() || this.acquisitionLoading() || this.packagingLoading(),
  );
  protected readonly editorDataError = computed(
    () => this.collectionDataError() || this.acquisitionLoadError() || this.packagingLoadError(),
  );
  private readonly collectionDataLoading = signal(true);
  private readonly acquisitionLoading = signal(true);
  private readonly packagingLoading = signal(true);
  private readonly collectionDataError = signal(false);
  private readonly acquisitionLoadError = signal(false);
  private readonly packagingLoadError = signal(false);
  protected readonly acquisitionPending = signal(false);
  protected readonly packagingPending = signal(false);
  protected readonly characteristicsPending = signal(false);
  protected readonly holdingRolePending = signal(false);
  protected readonly acquisitionError = signal('');
  protected readonly packagingError = signal('');
  protected readonly characteristicsError = signal('');
  protected readonly holdingRoleError = signal('');
  protected readonly itemCollection = signal<CollectionSummary | null>(null);
  protected readonly collectionContextLoading = signal(true);
  protected readonly collectionContextError = signal(false);
  protected readonly timeline = signal<TimelineEntry[]>([]);
  protected readonly timelineLoading = signal(true);
  protected readonly timelineError = signal(false);
  private readonly historyDetailErrors = signal<Record<HistoryDetailSource, boolean>>({
    valuations: false,
    dispositions: false,
    customEvents: false,
  });
  protected readonly historyDetailsUnavailable = computed(() =>
    Object.values(this.historyDetailErrors()).some(Boolean),
  );
  protected readonly historyActionPending = signal(false);
  protected readonly historyActionError = signal('');
  protected readonly valuations = signal<Valuation[]>([]);
  protected readonly dispositions = signal<Disposition[]>([]);
  protected readonly customEvents = signal<CustomEvent[]>([]);
  protected readonly acquisition = signal<AcquisitionRecord | null>(null);
  protected readonly packaging = signal<PackagingRecord | null>(null);
  protected readonly packagingRecords = signal<PackagingRecord[]>([]);
  protected readonly media = signal<ItemMedia[]>([]);
  protected readonly selectedMediaId = signal('');
  protected readonly photoViewerMediaId = signal('');
  protected readonly uploading = signal(false);
  protected readonly mediaMessage = signal('');
  protected readonly mediaActionError = signal('');
  protected readonly mediaLoading = signal(true);
  protected readonly mediaLoadError = signal(false);
  protected readonly mediaStillProcessing = signal(false);
  protected readonly ownerProjectionPending = signal(false);
  protected readonly ownerProjectionError = signal(false);
  protected readonly mediaPrimaryPending = signal(false);
  protected readonly mediaReorderPending = signal(false);
  protected readonly visibilityDetailsOpen = signal(false);
  protected readonly publicPhotoState = signal<ItemPublicPhotosState | null>(null);
  protected readonly publicPhotoIds = signal<string[]>([]);
  protected readonly publicPhotoCover = signal<string | null>(null);
  protected readonly publicPhotoLoading = signal(false);
  protected readonly publicPhotoPending = signal(false);
  protected readonly publicPhotoError = signal('');
  protected readonly publicPhotoStatus = signal('');
  protected readonly publicPhotoConflict = signal(false);
  private publicPhotoLoadGeneration = 0;
  protected readonly publicPhotoDirty = computed(() => {
    const state = this.publicPhotoState();
    const selected = this.publicPhotoIds();
    return Boolean(
      state &&
      (state.cover_media_id !== this.publicPhotoCover() ||
        state.selected_media_ids.length !== selected.length ||
        state.selected_media_ids.some((id) => !selected.includes(id))),
    );
  });
  private readonly mediaPendingOperations = signal<Record<string, MediaOperation>>({});
  private readonly failedMediaImages = signal<Record<string, boolean>>({});
  private readonly failedOwnerImage = signal(false);
  protected readonly mediaAnyRowPending = computed(
    () => Object.keys(this.mediaPendingOperations()).length > 0,
  );
  protected readonly mediaDialogBusy = computed(
    () =>
      this.uploading() ||
      this.publicPhotoPending() ||
      this.mediaPrimaryPending() ||
      this.mediaReorderPending() ||
      this.mediaAnyRowPending(),
  );
  protected readonly hasProcessingMedia = computed(() =>
    this.media().some((row) => this.mediaIsProcessing(row)),
  );
  protected readonly activeMediaCount = computed(
    () => this.media().filter((row) => row.processing_status !== 'failed').length,
  );
  protected readonly selectedMedia = computed(
    () =>
      this.media().find((row) => row.id === this.selectedMediaId()) ??
      this.media().find((row) => row.is_primary && row.processing_status === 'ready') ??
      this.media().find((row) => row.processing_status === 'ready') ??
      null,
  );
  protected readonly photoViewerImages = computed<PhotoViewerImage[]>(() =>
    this.media()
      .filter((row) => row.processing_status === 'ready')
      .flatMap((row) => {
        const source = this.derivative(row, 'detail') ?? this.derivative(row, 'gallery');
        return source
          ? [
              {
                id: row.id,
                src: source.url,
                alt: `${this.item()?.name ?? ''} — ${this.photoTypeLabel(row.photo_type)}`,
                caption: this.photoTypeLabel(row.photo_type),
              },
            ]
          : [];
      }),
  );
  protected readonly ownerHeroImage = computed(() => {
    if (this.mediaLoading() || this.mediaLoadError() || this.selectedMedia()) return null;
    const current = this.item();
    const image = current?.display_image;
    return image?.url && current?.display_delivery_state === 'ready' && !this.failedOwnerImage()
      ? image
      : null;
  });
  protected readonly ownerHeroUnavailable = computed(() => {
    if (this.mediaLoading() || this.mediaLoadError() || this.selectedMedia()) return null;
    const current = this.item();
    return current?.display_image &&
      (current.display_delivery_state === 'unavailable' || this.failedOwnerImage())
      ? current.display_image
      : null;
  });
  protected readonly currentValuations = computed(() =>
    this.valuations().filter((row) => row.is_current && !row.voided_at),
  );
  protected readonly activeDisposition = computed(
    () => this.dispositions().find((row) => !row.voided_at) ?? null,
  );
  protected readonly categoryName = computed(
    () => this.categories().find((row) => row.id === this.item()?.category_id)?.name ?? '',
  );
  private mediaPoll: ReturnType<typeof setTimeout> | undefined;
  private mediaLoadGeneration = 0;
  private mediaUploadAttempt: {
    mediaIds: Set<string>;
    failedWithoutMediaId: number;
    skipped: number;
  } | null = null;
  private mediaPollAttempt = 0;
  private readonly mediaImageRecoveryAttempts = new Set<string>();
  private photoViewerOpenGeneration = 0;
  private ownerImageRecoveryKey = '';
  private ownerProjectionRequired = false;
  private ownerImageRefreshGeneration = 0;
  private mediaFocusAfterRefresh: string | null = null;
  protected productionPrecision = '';
  protected productionStart = '';
  protected productionEnd = '';
  protected productionDisplay = '';
  protected acquisitionType: AcquisitionType = 'purchase';
  protected acquisitionPrecision: HistoricalDate['precision'] = 'exact_day';
  protected acquisitionStart = '';
  protected acquisitionEnd = '';
  protected acquisitionDisplay = '';
  protected acquisitionSeller = '';
  protected acquisitionSource = '';
  protected acquisitionPrice = '';
  protected acquisitionCurrency = '';
  protected acquisitionNotes = '';
  protected packagingPresence: PackagingRecord['presence'] = 'unknown';
  protected packagingKind: PackagingRecord['kind'] = 'unknown';
  protected packagingCondition: PackagingRecord['condition'] = 'unknown';
  protected packagingDescription = '';
  protected packagingPrecision: HistoricalDate['precision'] = 'exact_day';
  protected packagingStart = '';
  protected packagingEnd = '';
  protected packagingDisplay = '';
  protected packagingSeller = '';
  protected packagingSource = '';
  protected packagingPrice = '';
  protected packagingCurrency = '';
  protected packagingNotes = '';
  protected packagingEditId = '';
  protected newTagName = '';
  protected valuationAmount = '';
  protected valuationCurrency = '';
  protected valuationSource = '';
  protected valuationNotes = '';
  protected valuationPrecision: HistoricalDate['precision'] = 'exact_day';
  protected valuationStart = '';
  protected valuationEnd = '';
  protected valuationDisplay = '';
  protected valuationCorrectionId = '';
  protected valuationCorrectionReason = '';
  protected dispositionKind: Disposition['kind'] = 'sale';
  protected dispositionPrecision: HistoricalDate['precision'] = 'exact_day';
  protected dispositionStart = '';
  protected dispositionEnd = '';
  protected dispositionDisplay = '';
  protected dispositionAmount = '';
  protected dispositionCurrency = '';
  protected dispositionCounterparty = '';
  protected dispositionChannel = '';
  protected dispositionNotes = '';
  protected dispositionVoidReason = '';
  protected customEventType: CustomEvent['event_type'] = 'note';
  protected customEventPrecision: HistoricalDate['precision'] = 'exact_day';
  protected customEventStart = '';
  protected customEventEnd = '';
  protected customEventDisplay = '';
  protected customEventTitle = '';
  protected customEventNotes = '';
  protected customEventEditId = '';
  private messageTimer: ReturnType<typeof setTimeout> | undefined;
  private dialogReturnFocus: HTMLElement | null = null;
  private exchangeGeneration = 0;
  private routeSubscription?: Subscription;
  private itemEpisodeGeneration = 0;
  private routeItemId = '';
  private destroyed = false;
  private overviewBaseline = '';
  private acquisitionBaseline = '';
  private packagingBaseline = '';
  private tagsBaseline = '';
  private characteristicsBaseline = '';
  private pendingLeaveResolver?: (leave: boolean) => void;
  private pendingDiscardAction?: () => void;
  private unsavedDialogReturnFocus: HTMLElement | null = null;
  private removeRouteRequest = '';

  constructor() {
    effect(() => {
      const current = this.item();
      if (
        this.requestDetailsEdit() &&
        current &&
        !current.deleted_at &&
        !this.editorDataLoading() &&
        !this.editorDataError()
      ) {
        this.requestDetailsEdit.set(false);
        untracked(() => this.startEdit());
      }
    });
  }

  ngOnInit(): void {
    this.routeSubscription = combineLatest([
      this.route.paramMap,
      this.route.queryParamMap,
    ]).subscribe(([params, query]) => {
      this.firstSuccess.set(query.get('firstSuccess') === '1');
      this.recentlyAdded.set(query.get('added') === '1');
      const returnKey = query.get('returnContext');
      this.returnContextKey.set(this.returnContexts.validKey(returnKey) ? returnKey : '');
      const id = params.get('itemId') ?? '';
      const wantsRemove = query.get('remove') === '1';
      if (!wantsRemove) this.removeRouteRequest = '';
      if (id && id !== this.routeItemId) {
        this.requestDetailsEdit.set(query.get('editDetails') === '1' && !wantsRemove);
        this.loadRouteItem(id);
      } else if (
        id &&
        wantsRemove &&
        this.item()?.id === id &&
        this.removeRouteRequest !== id &&
        this.item()?.lifecycle_status === 'owned' &&
        !this.item()?.deleted_at
      ) {
        this.removeRouteRequest = id;
        this.openRemove();
      }
    });
  }

  protected collectionReturnQuery(extra: Record<string, string> = {}): Record<string, string> {
    const key = this.returnContextKey();
    return key ? { ...extra, returnContext: key } : extra;
  }

  protected collectionListReturnQuery(): Record<string, string> {
    const item = this.item();
    const action = this.route.snapshot.queryParamMap.get('showcase');
    return item && (action === 'visibility' || action === 'photos')
      ? this.collectionReturnQuery({ collection: item.collection_id, settings: action })
      : this.collectionReturnQuery();
  }

  private loadRouteItem(id: string): void {
    const generation = ++this.itemEpisodeGeneration;
    this.routeItemId = id;
    this.resetItemEpisode();
    this.api
      .getItem(id)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(id, generation)) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (item) => {
          if (!this.isCurrentEpisode(id, generation)) return;
          this.item.set(item);
          this.draft.set(structuredClone(item));
          if (
            this.route.snapshot.queryParamMap.get('remove') === '1' &&
            item.lifecycle_status === 'owned' &&
            !item.deleted_at
          ) {
            this.removeRouteRequest = item.id;
            this.openRemove();
          }
          this.productionPrecision = item.production_date?.precision ?? '';
          this.productionStart = item.production_date?.start ?? '';
          this.productionEnd = item.production_date?.end ?? '';
          this.productionDisplay = item.production_date?.display_text ?? '';
          this.loadCatalogueReference(item);
          this.loadExchangeState(item.id);
          this.loadCollectionContext(item);
          this.loadCollectionData(item);
          this.loadHistory(item.id);
          this.loadSupportingRecords(item.id);
          this.loadTags(item.id);
          this.refreshMedia(item.id, true);
          if (!this.workspace.demo && !item.deleted_at) {
            const showcase = this.route.snapshot.queryParamMap.get('showcase');
            if (showcase === 'visibility') {
              this.visibilityDetailsOpen.set(true);
              setTimeout(() => {
                if (this.isCurrentEpisode(id, generation)) {
                  this.document.getElementById('item-visibility-heading')?.focus();
                }
              });
            } else if (showcase === 'photos' && !item.archived_at) {
              this.openPhotoManagement(null);
            }
          }
        },
        error: () => {
          if (this.isCurrentEpisode(id, generation)) {
            this.error.set($localize`:@@itemLoadError:Could not load the item.`);
          }
        },
      });
  }

  private isCurrentEpisode(itemId: string, generation = this.itemEpisodeGeneration): boolean {
    return (
      !this.destroyed && generation === this.itemEpisodeGeneration && itemId === this.routeItemId
    );
  }

  private resetItemEpisode(): void {
    this.mediaLoadGeneration += 1;
    this.ownerImageRefreshGeneration += 1;
    this.exchangeGeneration += 1;
    if (this.mediaPoll) clearTimeout(this.mediaPoll);
    if (this.messageTimer) clearTimeout(this.messageTimer);
    this.item.set(null);
    this.draft.set(null);
    this.loading.set(true);
    this.saving.set(false);
    this.editing.set(false);
    this.editReturnFocus = null;
    this.editingFromMenu = false;
    this.editSection.set('overview');
    this.photoManagement.set(false);
    this.actionMenuOpen.set(false);
    this.dialog.set(null);
    this.removeStep.set('choice');
    this.unsavedDialogOpen.set(false);
    this.unsavedNavigation.set(false);
    this.unsavedSaving.set(false);
    this.unsavedSaveError.set('');
    this.unsavedDialogReturnFocus = null;
    this.pendingLeaveResolver?.(true);
    this.pendingLeaveResolver = undefined;
    this.pendingDiscardAction = undefined;
    this.clearMessages();
    this.clearSectionMessages();
    this.catalogueReference.set(null);
    this.catalogueProvenance.set(null);
    this.catalogueProvenanceUnavailable.set(false);
    this.catalogueSuggestions.set([]);
    this.closeCatalogueSearch();
    this.catalogueLinkSaved.set(false);
    this.catalogueLoading.set(false);
    this.catalogueError.set('');
    this.cataloguePending.set(false);
    this.categories.set([]);
    this.definitions.set([]);
    this.tags.set([]);
    this.assignedTags.set([]);
    this.persistedTagIds.set([]);
    this.tagDraftIds.set([]);
    this.tagsLoading.set(true);
    this.tagsError.set('');
    this.tagsStatus.set('');
    this.tagsPending.set(false);
    this.tagCreatePending.set(false);
    this.tagManagementPendingId.set('');
    this.tagRenameDrafts.set({});
    this.newTagName = '';
    this.values.set({});
    this.persistedValues.set({});
    this.collectionDataLoading.set(true);
    this.acquisitionLoading.set(true);
    this.packagingLoading.set(true);
    this.collectionDataError.set(false);
    this.acquisitionLoadError.set(false);
    this.packagingLoadError.set(false);
    this.acquisitionPending.set(false);
    this.packagingPending.set(false);
    this.characteristicsPending.set(false);
    this.holdingRolePending.set(false);
    this.itemCollection.set(null);
    this.collectionContextLoading.set(true);
    this.collectionContextError.set(false);
    this.timeline.set([]);
    this.timelineLoading.set(true);
    this.timelineError.set(false);
    this.historyActionPending.set(false);
    this.historyActionError.set('');
    this.historyDetailErrors.set({ valuations: false, dispositions: false, customEvents: false });
    this.valuations.set([]);
    this.dispositions.set([]);
    this.customEvents.set([]);
    this.acquisition.set(null);
    this.packaging.set(null);
    this.packagingRecords.set([]);
    this.media.set([]);
    this.visibilityDetailsOpen.set(false);
    this.publicPhotoLoadGeneration += 1;
    this.publicPhotoState.set(null);
    this.publicPhotoIds.set([]);
    this.publicPhotoCover.set(null);
    this.publicPhotoLoading.set(false);
    this.publicPhotoPending.set(false);
    this.publicPhotoError.set('');
    this.publicPhotoStatus.set('');
    this.publicPhotoConflict.set(false);
    this.selectedMediaId.set('');
    this.photoViewerMediaId.set('');
    this.photoViewerOpenGeneration += 1;
    this.mediaLoading.set(true);
    this.mediaLoadError.set(false);
    this.mediaStillProcessing.set(false);
    this.ownerProjectionPending.set(false);
    this.ownerProjectionError.set(false);
    this.mediaPendingOperations.set({});
    this.mediaPrimaryPending.set(false);
    this.mediaReorderPending.set(false);
    this.uploading.set(false);
    this.mediaUploadAttempt = null;
    this.mediaFocusAfterRefresh = null;
    this.mediaImageRecoveryAttempts.clear();
    this.failedMediaImages.set({});
    this.failedOwnerImage.set(false);
    this.ownerImageRecoveryKey = '';
    this.ownerProjectionRequired = false;
    this.clearMediaFeedback();
    this.visibilityState.set(null);
    this.visibilityPending.set(false);
    this.shareState.set(null);
    this.sharePending.set(false);
    this.shareUrl.set('');
    this.shareStatus.set('');
    this.shareError.set('');
    this.exchangeState.set(null);
    this.exchangeLoading.set(true);
    this.exchangePending.set(false);
    this.exchangeLoadError.set('');
    this.exchangeMutationError.set('');
    this.resetPackagingForm();
    this.resetValuationForm();
    this.resetCustomEventForm();
    this.resetDispositionForm();
    this.dispositionVoidReason = '';
    this.resetDraftBaselines();
  }

  canDeactivate(): boolean | Promise<boolean> {
    if (this.pendingLeaveResolver) {
      return new Promise((resolve) => {
        const previous = this.pendingLeaveResolver!;
        this.pendingLeaveResolver = (leave) => {
          previous(leave);
          resolve(leave);
        };
      });
    }
    if (!this.hasDirtyDrafts()) return true;
    this.unsavedNavigation.set(true);
    this.openUnsavedDialog();
    return new Promise((resolve) => (this.pendingLeaveResolver = resolve));
  }

  @HostListener('window:beforeunload', ['$event'])
  protected warnBeforeUnload(event: BeforeUnloadEvent): void {
    if (!this.hasDirtyDrafts()) return;
    event.preventDefault();
    event.returnValue = '';
  }

  protected hasDirtyDrafts(): boolean {
    return this.publicPhotoDirty() || this.hasEditorDrafts();
  }

  private hasEditorDrafts(): boolean {
    return (
      this.sectionDirty('overview') ||
      this.sectionDirty('acquisition') ||
      this.sectionDirty('packaging') ||
      this.sectionDirty('tags') ||
      this.sectionDirty('characteristics')
    );
  }

  protected sectionDirty(
    section: 'overview' | 'acquisition' | 'packaging' | 'tags' | 'characteristics',
  ): boolean {
    if (!this.editing()) return false;
    const current = {
      overview: this.overviewSnapshot(),
      acquisition: this.acquisitionSnapshot(),
      packaging: this.packagingSnapshot(),
      tags: this.tagsSnapshot(),
      characteristics: this.characteristicsSnapshot(),
    }[section];
    const baseline = {
      overview: this.overviewBaseline,
      acquisition: this.acquisitionBaseline,
      packaging: this.packagingBaseline,
      tags: this.tagsBaseline,
      characteristics: this.characteristicsBaseline,
    }[section];
    return current !== baseline;
  }

  protected stayOnItem(): void {
    if (this.unsavedSaving()) return;
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    const previousFocus = this.unsavedDialogReturnFocus;
    this.closeUnsavedDialog(false);
    setTimeout(() => {
      if (!this.isCurrentEpisode(itemId, generation) || this.unsavedDialogOpen()) return;
      const fallback = this.photoManagement()
        ? this.document.querySelector<HTMLElement>('[data-media-dialog-focus]')
        : this.document.getElementById('item-action-trigger');
      (previousFocus?.isConnected && previousFocus !== this.document.body
        ? previousFocus
        : fallback
      )?.focus();
    });
  }

  protected discardUnsavedChanges(): void {
    if (this.unsavedSaving()) return;
    if (this.unsavedNavigation()) {
      const state = this.publicPhotoState();
      if (state && this.publicPhotoDirty()) {
        this.adoptPublicPhotoState(state);
        this.publicPhotoError.set('');
        this.publicPhotoStatus.set('');
        this.publicPhotoConflict.set(false);
      }
      if (this.editing()) this.finishCancelEdit();
    } else {
      this.pendingDiscardAction?.();
    }
    this.closeUnsavedDialog(true);
  }

  protected async saveUnsavedChangesAndLeave(): Promise<void> {
    if (!this.pendingLeaveResolver || this.unsavedSaveBlocked()) return;
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    const fail = (message?: string) => {
      if (!this.isCurrentEpisode(itemId, generation)) return;
      this.unsavedSaveError.set(
        message ||
          $localize`:@@unsavedSaveError:Some changes could not be saved. Review the remaining changes and try again.`,
      );
    };
    this.unsavedSaving.set(true);
    this.unsavedSaveError.set('');
    try {
      // The photo endpoint checks the item version held by the selection. Save it
      // before an overview write advances that version.
      if (this.publicPhotoDirty() && !(await this.savePublicPhotos())) {
        fail(this.publicPhotoError());
        return;
      }
      const sections = [
        ['overview', () => this.saveOverview(), this.error],
        ['acquisition', () => this.saveAcquisition(), this.acquisitionError],
        ['packaging', () => this.savePackaging(), this.packagingError],
        ['tags', () => this.saveTags(), this.tagsError],
        ['characteristics', () => this.saveCharacteristics(), this.characteristicsError],
      ] as const;
      for (const [section, save, error] of sections) {
        if (!this.isCurrentEpisode(itemId, generation)) return;
        if (this.sectionDirty(section) && !(await save())) {
          fail(error());
          return;
        }
      }
      if (!this.isCurrentEpisode(itemId, generation)) return;
      if (this.hasDirtyDrafts()) {
        fail();
        return;
      }
      this.closeUnsavedDialog(true);
    } finally {
      if (this.isCurrentEpisode(itemId, generation)) this.unsavedSaving.set(false);
    }
  }

  private openUnsavedDialog(discardAction?: () => void): void {
    this.unsavedDialogReturnFocus =
      this.document.activeElement instanceof HTMLElement ? this.document.activeElement : null;
    this.pendingDiscardAction = discardAction;
    this.unsavedDialogOpen.set(true);
  }

  private closeUnsavedDialog(leave: boolean): void {
    const resolver = this.pendingLeaveResolver;
    this.pendingLeaveResolver = undefined;
    this.pendingDiscardAction = undefined;
    this.unsavedDialogReturnFocus = null;
    this.unsavedNavigation.set(false);
    this.unsavedDialogOpen.set(false);
    this.unsavedSaveError.set('');
    resolver?.(leave);
  }

  private persistItemDraft<T>(
    itemId: string,
    pending: WritableSignal<boolean>,
    request: Observable<T>,
    saved: (result: T) => void,
    failed: (reason: unknown) => void,
  ): Promise<boolean> {
    const generation = this.itemEpisodeGeneration;
    pending.set(true);
    return firstValueFrom(
      request.pipe(
        map((result) => {
          if (!this.isCurrentEpisode(itemId, generation)) return false;
          saved(result);
          return true;
        }),
        catchError((reason: unknown) => {
          if (this.isCurrentEpisode(itemId, generation)) failed(reason);
          return of(false);
        }),
        finalize(() => {
          if (this.isCurrentEpisode(itemId, generation)) pending.set(false);
        }),
      ),
      { defaultValue: false },
    );
  }

  private captureDraftBaselines(): void {
    this.overviewBaseline = this.overviewSnapshot();
    this.acquisitionBaseline = this.acquisitionSnapshot();
    this.packagingBaseline = this.packagingSnapshot();
    this.tagsBaseline = this.tagsSnapshot();
    this.characteristicsBaseline = this.characteristicsSnapshot();
  }

  private resetDraftBaselines(): void {
    this.overviewBaseline = '';
    this.acquisitionBaseline = '';
    this.packagingBaseline = '';
    this.tagsBaseline = '';
    this.characteristicsBaseline = '';
  }

  private overviewSnapshot(): string {
    const draft = this.draft();
    if (!draft) return '';
    return this.overviewSnapshotFor(draft, {
      precision: this.productionPrecision,
      start: this.productionStart,
      end: this.productionEnd,
      display: this.productionDisplay,
    });
  }

  private overviewSnapshotFor(
    draft: CollectionItem,
    production: { precision: string; start: string; end: string; display: string },
  ): string {
    return stableSnapshot({
      name: draft.name,
      vehicle_type: draft.vehicle_type,
      prototype_brand: draft.prototype_brand,
      prototype_model: draft.prototype_model,
      model_manufacturer: draft.model_manufacturer,
      model_number: draft.model_number,
      issue_number: draft.issue_number,
      article_number: draft.article_number,
      series: draft.series,
      scale: draft.scale,
      colour: draft.colour,
      colour_hex: draft.colour_hex,
      condition: draft.condition,
      category_id: draft.category_id,
      description: draft.description,
      private_notes: draft.private_notes,
      productionPrecision: production.precision,
      productionStart: production.start,
      productionEnd: production.end,
      productionDisplay: production.display,
    });
  }

  private mergeOverviewDraft(
    authoritative: CollectionItem,
    current: CollectionItem,
  ): CollectionItem {
    return {
      ...structuredClone(authoritative),
      name: current.name,
      vehicle_type: current.vehicle_type,
      prototype_brand: current.prototype_brand,
      prototype_model: current.prototype_model,
      model_manufacturer: current.model_manufacturer,
      model_number: current.model_number,
      issue_number: current.issue_number,
      article_number: current.article_number,
      series: current.series,
      scale: current.scale,
      colour: current.colour,
      colour_hex: current.colour_hex,
      production_date: current.production_date,
      condition: current.condition,
      category_id: current.category_id,
      description: current.description,
      private_notes: current.private_notes,
    };
  }

  private adoptAuthoritativeItem(updated: CollectionItem): void {
    const currentDraft = this.draft();
    this.item.set(updated);
    if (this.editing() && currentDraft) {
      Object.assign(currentDraft, this.mergeOverviewDraft(updated, currentDraft));
      return;
    }
    this.draft.set(structuredClone(updated));
  }

  private acquisitionSnapshot(): string {
    return stableSnapshot({
      type: this.acquisitionType,
      precision: this.acquisitionPrecision,
      start: this.acquisitionStart,
      end: this.acquisitionEnd,
      display: this.acquisitionDisplay,
      seller: this.acquisitionSeller,
      source: this.acquisitionSource,
      price: this.acquisitionPrice,
      currency: this.acquisitionCurrency,
      notes: this.acquisitionNotes,
    });
  }

  private acquisitionDraftState() {
    return {
      type: this.acquisitionType,
      precision: this.acquisitionPrecision,
      start: this.acquisitionStart,
      end: this.acquisitionEnd,
      display: this.acquisitionDisplay,
      seller: this.acquisitionSeller,
      source: this.acquisitionSource,
      price: this.acquisitionPrice,
      currency: this.acquisitionCurrency,
      notes: this.acquisitionNotes,
    };
  }

  private restoreAcquisitionDraft(state: ReturnType<ItemPage['acquisitionDraftState']>): void {
    this.acquisitionType = state.type;
    this.acquisitionPrecision = state.precision;
    this.acquisitionStart = state.start;
    this.acquisitionEnd = state.end;
    this.acquisitionDisplay = state.display;
    this.acquisitionSeller = state.seller;
    this.acquisitionSource = state.source;
    this.acquisitionPrice = state.price;
    this.acquisitionCurrency = state.currency;
    this.acquisitionNotes = state.notes;
  }

  private packagingSnapshot(): string {
    return stableSnapshot({
      editId: this.packagingEditId,
      presence: this.packagingPresence,
      kind: this.packagingKind,
      condition: this.packagingCondition,
      description: this.packagingDescription,
      precision: this.packagingPrecision,
      start: this.packagingStart,
      end: this.packagingEnd,
      display: this.packagingDisplay,
      seller: this.packagingSeller,
      source: this.packagingSource,
      price: this.packagingPrice,
      currency: this.packagingCurrency,
      notes: this.packagingNotes,
    });
  }

  private packagingDraftState() {
    return {
      editId: this.packagingEditId,
      presence: this.packagingPresence,
      kind: this.packagingKind,
      condition: this.packagingCondition,
      description: this.packagingDescription,
      precision: this.packagingPrecision,
      start: this.packagingStart,
      end: this.packagingEnd,
      display: this.packagingDisplay,
      seller: this.packagingSeller,
      source: this.packagingSource,
      price: this.packagingPrice,
      currency: this.packagingCurrency,
      notes: this.packagingNotes,
    };
  }

  private restorePackagingDraft(state: ReturnType<ItemPage['packagingDraftState']>): void {
    this.packagingEditId = state.editId;
    this.packagingPresence = state.presence;
    this.packagingKind = state.kind;
    this.packagingCondition = state.condition;
    this.packagingDescription = state.description;
    this.packagingPrecision = state.precision;
    this.packagingStart = state.start;
    this.packagingEnd = state.end;
    this.packagingDisplay = state.display;
    this.packagingSeller = state.seller;
    this.packagingSource = state.source;
    this.packagingPrice = state.price;
    this.packagingCurrency = state.currency;
    this.packagingNotes = state.notes;
  }

  private tagsSnapshot(): string {
    return stableSnapshot([...this.tagDraftIds()].sort());
  }

  private characteristicsSnapshot(): string {
    return stableSnapshot(this.values());
  }

  protected loadItemSharingContext(event: Event): void {
    const details = event.currentTarget as HTMLDetailsElement;
    this.visibilityDetailsOpen.set(details.open);
    const current = this.item();
    if (!details.open || !current) return;
    if (!this.visibilityState()) this.loadItemVisibility(current.id);
    if (!this.shareState()) this.loadItemShareState(current.id);
    if (!this.ownProfile()) {
      const generation = this.itemEpisodeGeneration;
      const itemId = current.id;
      this.api.getOwnPublicProfile?.().subscribe({
        next: (profile) => {
          if (this.isCurrentEpisode(itemId, generation)) this.ownProfile.set(profile);
        },
        error: () => {
          if (this.isCurrentEpisode(itemId, generation)) this.ownProfile.set(null);
        },
      });
    }
  }

  private loadItemShareState(itemId: string): void {
    const generation = this.itemEpisodeGeneration;
    this.shareUrl.set('');
    this.shareError.set('');
    this.api.getShareLinkState?.('items', itemId).subscribe({
      next: (state) => {
        if (this.isCurrentEpisode(itemId, generation)) this.shareState.set(state);
      },
      error: () => {
        if (this.isCurrentEpisode(itemId, generation)) {
          this.shareError.set($localize`:@@shareStateLoadError:Could not load share-link state.`);
        }
      },
    });
  }

  protected createItemShareLink(): void {
    const current = this.item();
    if (!current || !this.api.createShareLink || this.sharePending()) return;
    const generation = this.itemEpisodeGeneration;
    this.sharePending.set(true);
    this.shareError.set('');
    this.api
      .createShareLink('items', current.id)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(current.id, generation)) this.sharePending.set(false);
        }),
      )
      .subscribe({
        next: (created) => {
          if (this.isCurrentEpisode(current.id, generation)) this.receiveShareLink(created);
        },
        error: () => {
          if (this.isCurrentEpisode(current.id, generation)) {
            this.shareError.set($localize`:@@shareCreateError:Could not create the share link.`);
          }
        },
      });
  }

  protected revokeItemShareLink(): void {
    const current = this.item();
    const state = this.shareState();
    if (!current || !state?.updated_at || !this.api.revokeShareLink || this.sharePending()) return;
    if (
      !globalThis.confirm(
        $localize`:@@revokeShareConfirm:Revoke this share link? The old address will stop working immediately.`,
      )
    )
      return;
    const generation = this.itemEpisodeGeneration;
    this.sharePending.set(true);
    this.shareError.set('');
    this.api
      .revokeShareLink('items', current.id, state.updated_at)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(current.id, generation)) this.sharePending.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(current.id, generation)) return;
          this.shareState.set(updated);
          this.shareUrl.set('');
          this.shareStatus.set($localize`:@@shareRevoked:Link revoked.`);
        },
        error: () => {
          if (!this.isCurrentEpisode(current.id, generation)) return;
          this.shareError.set(
            $localize`:@@shareRevokeError:Could not revoke the share link. Reload and try again.`,
          );
          this.loadItemShareState(current.id);
        },
      });
  }

  protected regenerateItemShareLink(): void {
    const current = this.item();
    const state = this.shareState();
    if (!current || !state?.updated_at || !this.api.regenerateShareLink || this.sharePending())
      return;
    const generation = this.itemEpisodeGeneration;
    if (
      !globalThis.confirm(
        $localize`:@@regenerateShareConfirm:Create a new share link? The old address will stop working immediately.`,
      )
    )
      return;
    this.sharePending.set(true);
    this.shareError.set('');
    this.api
      .regenerateShareLink('items', current.id, state.updated_at)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(current.id, generation)) this.sharePending.set(false);
        }),
      )
      .subscribe({
        next: (created) => {
          if (this.isCurrentEpisode(current.id, generation)) this.receiveShareLink(created);
        },
        error: () => {
          if (!this.isCurrentEpisode(current.id, generation)) return;
          this.shareError.set(
            $localize`:@@shareRegenerateError:Could not create a new share link. Reload and try again.`,
          );
          this.loadItemShareState(current.id);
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

  protected async copyItemShareLink(): Promise<void> {
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    const value = this.shareUrl();
    if (!value || !globalThis.navigator?.clipboard) {
      this.shareError.set(
        $localize`:@@shareCopyUnavailable:Copy is unavailable. Select the address manually.`,
      );
      return;
    }
    try {
      await globalThis.navigator.clipboard.writeText(value);
      if (this.isCurrentEpisode(itemId, generation)) {
        this.shareStatus.set($localize`:@@shareCopied:Link copied.`);
      }
    } catch {
      if (this.isCurrentEpisode(itemId, generation)) {
        this.shareError.set(
          $localize`:@@shareCopyUnavailable:Copy is unavailable. Select the address manually.`,
        );
      }
    }
  }

  private absoluteShareUrl(path: string): string {
    const locale = globalThis.location.pathname.match(/^\/(en|ru)(?:\/|$)/)?.[1];
    return new URL(locale ? `/${locale}${path}` : path, globalThis.location.origin).toString();
  }

  private loadItemVisibility(itemId: string): void {
    const generation = this.itemEpisodeGeneration;
    this.visibilityState.set(null);
    this.api.getItemVisibility?.(itemId).subscribe({
      next: (state) => {
        if (this.isCurrentEpisode(itemId, generation)) this.visibilityState.set(state);
      },
      error: () => {
        if (this.isCurrentEpisode(itemId, generation)) {
          this.error.set($localize`:@@visibilityLoadError:Could not load visibility.`);
        }
      },
    });
  }

  protected setItemVisibility(visibility: Visibility): void {
    const currentItem = this.item();
    const current = this.visibilityState();
    if (
      !currentItem ||
      !current ||
      !this.api.setItemVisibility ||
      current.visibility === visibility ||
      this.visibilityPending()
    )
      return;
    const generation = this.itemEpisodeGeneration;
    if (
      visibility === 'private' &&
      !globalThis.confirm(
        this.shareState()?.active
          ? $localize`:@@itemPrivateActiveLinkConfirm:Making this item private removes its public page, but the active share link will keep working until you revoke it.`
          : $localize`:@@itemPrivateConfirm:Make this item private? Its public page will stop working.`,
      )
    )
      return;
    this.visibilityPending.set(true);
    this.error.set('');
    this.api
      .setItemVisibility(currentItem.id, visibility, current.updated_at)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(currentItem.id, generation)) {
            this.visibilityPending.set(false);
          }
        }),
      )
      .subscribe({
        next: (state) => {
          if (!this.isCurrentEpisode(currentItem.id, generation)) return;
          this.visibilityState.set(state);
          this.item.update((item) => (item ? { ...item, visibility } : item));
          this.draft.update((item) => (item ? { ...item, visibility } : item));
          this.loadExchangeState(currentItem.id);
          this.saved.set($localize`:@@visibilitySaved:Visibility saved.`);
        },
        error: () => {
          if (!this.isCurrentEpisode(currentItem.id, generation)) return;
          this.error.set(
            $localize`:@@visibilitySaveError:Could not save visibility. Reload and try again.`,
          );
          this.loadItemVisibility(currentItem.id);
        },
      });
  }

  protected publicItemRoute(): string[] | null {
    const current = this.item();
    const profile = this.ownProfile();
    return current && profile?.status === 'active' && this.visibilityState()?.effectively_public
      ? ['/u', profile.handle, 'items', current.id]
      : null;
  }

  protected itemVisibilityReason(): string {
    const state = this.visibilityState();
    if (!state || state.visibility !== 'public' || state.effectively_public) return '';
    if (state.reason === 'profile_missing')
      return $localize`:@@publicProfileRequired:Marked public, but unavailable until you create an active public profile.`;
    if (state.reason === 'profile_inactive')
      return $localize`:@@publicProfileInactiveReason:Marked public, but unavailable until your public profile is active.`;
    if (state.reason === 'resource_archived' || state.reason === 'resource_deleted')
      return $localize`:@@publicResourceArchivedReason:Marked public, but archived content is unavailable publicly.`;
    return $localize`:@@publicResourceUnavailableReason:Marked public, but currently unavailable.`;
  }

  protected setExchangeOffered(offered: boolean, control?: HTMLInputElement): void {
    const currentItem = this.item();
    const currentState = this.exchangeState();
    if (
      !currentItem ||
      !currentState ||
      currentState.offered === offered ||
      this.exchangePending()
    ) {
      return;
    }
    if (control) control.checked = currentState.offered;
    const generation = ++this.exchangeGeneration;
    this.exchangePending.set(true);
    this.exchangeMutationError.set('');
    const mutation = offered
      ? this.exchangeApi.offer(currentItem.id)
      : this.exchangeApi.withdraw(currentItem.id);
    mutation
      .pipe(
        finalize(() => {
          if (generation === this.exchangeGeneration) this.exchangePending.set(false);
        }),
      )
      .subscribe({
        next: (state) => {
          if (generation !== this.exchangeGeneration || this.item()?.id !== currentItem.id) return;
          this.exchangeState.set(state);
        },
        error: (error: unknown) => {
          if (generation !== this.exchangeGeneration || this.item()?.id !== currentItem.id) return;
          this.exchangeMutationError.set(this.exchangeApi.ownerErrorMessage(error));
        },
      });
  }

  protected retryExchangeState(): void {
    const current = this.item();
    if (current) this.loadExchangeState(current.id);
  }

  protected exchangeStatusTitle(): string {
    const state = this.exchangeState();
    if (!state?.offered) return $localize`:@@exchangeOwnerNotOffered:Not available for exchange`;
    if (state.effectively_public) {
      return $localize`:@@exchangeOwnerVisible:Visible in the exchange fund`;
    }
    return $localize`:@@exchangeOwnerHidden:Marked for exchange, but not publicly visible`;
  }

  protected exchangeStatusHelper(): string {
    const state = this.exchangeState();
    if (!state?.offered || state.effectively_public) return '';
    const helpers: Record<ExchangeOfferReason, string> = {
      no_offer: '',
      public_eligible: '',
      item_private: $localize`:@@exchangeOwnerPrivate:Marked for exchange, but the item is private.`,
      public_profile_unavailable: $localize`:@@exchangeOwnerProfileUnavailable:Marked for exchange, but your public profile is not active.`,
      catalogue_link_missing: $localize`:@@exchangeOwnerCatalogueMissing:Marked for exchange, but the item is not linked to the Catalogue.`,
      item_not_owned: $localize`:@@exchangeOwnerNotOwned:Exchange offer is hidden because this item is no longer owned.`,
      item_archived: $localize`:@@exchangeOwnerArchived:Exchange offer is hidden while this item is archived.`,
      item_deleted: $localize`:@@exchangeOwnerDeleted:Exchange offer is hidden because this item was deleted.`,
      catalogue_item_unavailable: $localize`:@@exchangeOwnerCatalogueUnavailable:Exchange offer is hidden because the Catalogue record is unavailable.`,
      owner_unavailable: $localize`:@@exchangeOwnerAccountUnavailable:Exchange offer is hidden because the owner account is unavailable.`,
    };
    return helpers[state.reason];
  }

  protected mayCreateExchangeOffer(): boolean {
    const current = this.item();
    return Boolean(
      current &&
      !current.archived_at &&
      !current.deleted_at &&
      current.lifecycle_status === 'owned',
    );
  }

  private loadExchangeState(itemId: string): void {
    if (this.workspace.demo) return;
    const generation = ++this.exchangeGeneration;
    this.exchangeLoading.set(true);
    this.exchangeLoadError.set('');
    this.exchangeLegalRequired.set(false);
    this.exchangeMutationError.set('');
    this.exchangeApi
      .getOwnerState(itemId)
      .pipe(
        finalize(() => {
          if (generation === this.exchangeGeneration) this.exchangeLoading.set(false);
        }),
      )
      .subscribe({
        next: (state) => {
          if (generation === this.exchangeGeneration && this.item()?.id === itemId) {
            this.exchangeState.set(state);
          }
        },
        error: (error: unknown) => {
          if (generation === this.exchangeGeneration && this.item()?.id === itemId) {
            const legalRequired =
              error instanceof HttpErrorResponse &&
              error.status === 403 &&
              error.error?.detail?.code === 'LEGAL_ACCEPTANCE_REQUIRED';
            this.exchangeLegalRequired.set(legalRequired);
            this.exchangeLoadError.set(
              legalRequired
                ? $localize`:@@exchangeLegalRequired:Review and confirm the current Terms and Privacy Policy to use Exchange.`
                : $localize`:@@exchangeOwnerLoadError:Exchange status could not be loaded. Try again.`,
            );
          }
        },
      });
  }

  private loadCatalogueReference(item: CollectionItem): void {
    const generation = this.itemEpisodeGeneration;
    this.catalogueReference.set(null);
    this.catalogueProvenance.set(null);
    this.catalogueProvenanceUnavailable.set(false);
    this.catalogueSuggestions.set([]);
    this.catalogueError.set('');
    if (item.catalogue_link_state === 'deleted') {
      this.catalogueLoading.set(false);
      return;
    }
    if (!item.catalogue_item_id) {
      if (this.workspace.demo || item.archived_at || item.deleted_at) {
        this.catalogueLoading.set(false);
        return;
      }
      this.catalogueLoading.set(true);
      this.api
        .getCatalogueSuggestions(item.id)
        .pipe(
          finalize(() => {
            if (this.isCurrentEpisode(item.id, generation)) this.catalogueLoading.set(false);
          }),
        )
        .subscribe({
          next: (response) => {
            if (this.isCurrentEpisode(item.id, generation)) {
              this.catalogueSuggestions.set(response.suggestions);
            }
          },
          error: () => {
            if (this.isCurrentEpisode(item.id, generation)) {
              this.catalogueError.set(
                $localize`:@@catalogueSuggestionsLoadError:Catalogue suggestions are unavailable.`,
              );
            }
          },
        });
      return;
    }
    this.catalogueLoading.set(true);
    this.catalogueApi
      .getItem(item.catalogue_item_id)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.catalogueLoading.set(false);
        }),
      )
      .subscribe({
        next: (reference) => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.catalogueReference.set(reference);
          if (this.workspace.demo) return;
          this.catalogueApi.getProvenance(reference.id).subscribe({
            next: (provenance) => {
              if (this.isCurrentEpisode(item.id, generation)) {
                this.catalogueProvenance.set(provenance);
              }
            },
            error: () => {
              if (!this.isCurrentEpisode(item.id, generation)) return;
              this.catalogueProvenance.set(null);
              this.catalogueProvenanceUnavailable.set(true);
            },
          });
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.catalogueError.set(
              $localize`:@@catalogueReferenceLoadError:Catalogue reference is unavailable.`,
            );
          }
        },
      });
  }

  protected catalogueReferenceLabel(reference: CatalogueItemReference): string {
    return this.catalogueItemLabel(
      reference,
      reference.manufacturer.display_name || reference.manufacturer.name,
      reference.series?.display_name || reference.series?.name,
    );
  }

  protected catalogueFactLabel(key: string): string {
    const labels: Record<string, string> = {
      manufacturer: $localize`:@@catalogueFactManufacturer:Scale-model maker / publisher`,
      brand: $localize`:@@catalogueFactBrand:Prototype marque`,
      series: $localize`:@@catalogueFactSeries:Series`,
      scale: $localize`:@@catalogueFactScale:Scale`,
      name: $localize`:@@catalogueFactName:Original name`,
      article_number: $localize`:@@catalogueFactArticle:Article`,
      issue_number: $localize`:@@catalogueFactIssue:Issue`,
      prototype_model: $localize`:@@catalogueFactPrototype:Prototype`,
      colour_name: $localize`:@@catalogueFactColour:Colour`,
      release_date: $localize`:@@catalogueFactReleaseDate:Release date`,
      alias: $localize`:@@catalogueFactAlias:Alias`,
    };
    return labels[key] ?? key;
  }

  protected catalogueOriginLabel(origin: string): string {
    const labels: Record<string, string> = {
      external_dataset: $localize`:@@catalogueOriginDataset:External dataset`,
      manufacturer_documentation: $localize`:@@catalogueOriginManufacturer:Manufacturer documentation`,
      packaging: $localize`:@@catalogueOriginPackaging:Packaging`,
      collector_reference: $localize`:@@catalogueOriginCollector:Collector reference`,
      reviewed_user_contribution: $localize`:@@catalogueOriginContribution:Reviewed contribution`,
      curated_historical_evidence: $localize`:@@catalogueOriginHistorical:Curated historical evidence`,
      operator_curation: $localize`:@@catalogueOriginOperator:Operator curation`,
      derived_from_existing_source: $localize`:@@catalogueOriginDerived:Derived from existing source`,
      other: $localize`:@@catalogueOriginOther:Other reviewed source`,
    };
    return labels[origin] ?? origin;
  }

  protected catalogueMatchLabel(item: CatalogueMatchItem): string {
    return this.catalogueItemLabel(item, item.manufacturer, item.series);
  }

  private catalogueItemLabel(
    item: Pick<CatalogueItemReference, 'name' | 'issue_number' | 'article_number' | 'colour_name'>,
    manufacturer: string,
    series?: string | null,
  ): string {
    const details = [
      manufacturer,
      series === manufacturer ? null : series,
      item.issue_number ? `#${item.issue_number}` : null,
      item.article_number,
      item.colour_name,
    ].filter(Boolean);
    return `${item.name} — ${details.join(' · ')}`;
  }

  protected catalogueReasonLabel(reason: CatalogueMatchReason): string {
    const labels: Record<CatalogueMatchReason, string> = {
      exact_saratov_number: $localize`:@@catalogueReasonSaratovNumber:exact Saratov model number`,
      manufacturer_match: $localize`:@@catalogueReasonManufacturer:manufacturer`,
      manufacturer_history_match: $localize`:@@catalogueReasonManufacturerHistory:production history`,
      exact_model_name: $localize`:@@catalogueReasonModelName:exact model name`,
      prototype_model_match: $localize`:@@catalogueReasonPrototype:prototype model`,
      alias_match: $localize`:@@catalogueReasonAlias:Catalogue alias`,
      scale_match: $localize`:@@catalogueReasonScale:scale`,
      series_match: $localize`:@@catalogueReasonSeries:series`,
      brand_match: $localize`:@@catalogueReasonBrand:brand`,
      issue_number_match: $localize`:@@catalogueReasonIssue:issue number`,
      exact_series_issue: $localize`:@@catalogueReasonSeriesIssue:exact series and issue`,
      article_match: $localize`:@@catalogueReasonArticle:article code`,
      article_reused: $localize`:@@catalogueReasonArticleReused:reused article code`,
    };
    return labels[reason];
  }

  protected confirmCatalogue(catalogueItemId: string): void {
    const current = this.item();
    if (!current || this.cataloguePending()) return;
    const generation = this.itemEpisodeGeneration;
    this.cataloguePending.set(true);
    this.catalogueError.set('');
    this.api
      .setCatalogueLink(current.id, catalogueItemId)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(current.id, generation)) this.cataloguePending.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(current.id, generation)) return;
          this.adoptAuthoritativeItem(updated);
          this.closeCatalogueSearch();
          this.catalogueLinkSaved.set(true);
          this.loadCatalogueReference(updated);
          this.loadExchangeState(updated.id);
          this.refreshOwnerImageProjection(updated.id, this.mediaLoadGeneration);
          this.focusItemControl('item-action-trigger');
        },
        error: () => {
          if (this.isCurrentEpisode(current.id, generation)) {
            this.catalogueError.set(
              $localize`:@@catalogueLinkError:Could not link the Catalogue reference.`,
            );
          }
        },
      });
  }

  protected dismissCatalogueSuggestion(catalogueItemId: string): void {
    const current = this.item();
    if (!current || this.cataloguePending()) return;
    const generation = this.itemEpisodeGeneration;
    this.cataloguePending.set(true);
    this.catalogueError.set('');
    this.api
      .dismissCatalogueSuggestion(current.id, catalogueItemId)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(current.id, generation)) this.cataloguePending.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (this.isCurrentEpisode(current.id, generation)) {
            this.catalogueSuggestions.update((rows) =>
              rows.filter((row) => row.catalogue_item.id !== catalogueItemId),
            );
          }
        },
        error: () => {
          if (this.isCurrentEpisode(current.id, generation)) {
            this.catalogueError.set(
              $localize`:@@catalogueDismissError:Could not dismiss this suggestion.`,
            );
          }
        },
      });
  }

  protected setCatalogueSearchQuery(value: string): void {
    if (this.catalogueSearchQuery.trim() !== value.trim()) this.resetCatalogueSearchResults();
    this.catalogueSearchQuery = value;
  }

  protected searchCatalogue(): void {
    if (this.catalogueSearchLoading() || this.cataloguePending()) return;
    this.resetCatalogueSearchResults();
    this.catalogueError.set('');
    this.loadCatalogueSearchPage(1);
  }

  protected loadMoreCatalogueResults(): void {
    const current = this.catalogueSearchPage();
    if (!current || !this.catalogueSearchHasMore()) return;
    this.loadCatalogueSearchPage(current.page + 1);
  }

  private loadCatalogueSearchPage(page: number): void {
    const query = this.catalogueSearchQuery.trim();
    if (!query || this.catalogueSearchLoading() || this.cataloguePending()) return;
    this.catalogueSearchLoading.set(true);
    this.catalogueSearchError.set('');
    const generation = this.itemEpisodeGeneration;
    const itemId = this.routeItemId;
    this.catalogueSearchRequest = this.catalogueApi
      .listItems({ q: query, page, pageSize: CATALOGUE_SEARCH_PAGE_SIZE })
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(itemId, generation)) this.catalogueSearchLoading.set(false);
        }),
      )
      .subscribe({
        next: ({ items, ...resultPage }) => {
          if (!this.isCurrentEpisode(itemId, generation)) return;
          const previous = page === 1 ? [] : this.catalogueSearchResults();
          const ids = new Set(previous.map((row) => row.id));
          const added = items.filter((row) => !ids.has(row.id));
          this.catalogueSearchResults.set([...previous, ...added]);
          this.catalogueSearchPage.set(resultPage);
          if (page > 1 && this.document.activeElement?.id === 'catalogue-load-more' && added[0]) {
            this.focusItemControl(`catalogue-link-${added[0].id}`);
          }
        },
        error: () => {
          if (this.isCurrentEpisode(itemId, generation)) {
            this.catalogueSearchError.set(
              $localize`:@@catalogueSearchError:Catalogue search failed.`,
            );
          }
        },
      });
  }

  private resetCatalogueSearchResults(): void {
    this.catalogueSearchRequest?.unsubscribe();
    this.catalogueSearchRequest = undefined;
    this.catalogueSearchLoading.set(false);
    this.catalogueSearchPage.set(null);
    this.catalogueSearchResults.set([]);
    this.catalogueSearchError.set('');
  }

  private closeCatalogueSearch(): void {
    this.resetCatalogueSearchResults();
    this.catalogueSearchQuery = '';
    this.catalogueSearchOpen.set(false);
  }

  protected unlinkCatalogue(): void {
    const current = this.item();
    if (!current || this.cataloguePending()) return;
    const generation = this.itemEpisodeGeneration;
    this.cataloguePending.set(true);
    this.catalogueError.set('');
    this.api
      .setCatalogueLink(current.id, null)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(current.id, generation)) this.cataloguePending.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(current.id, generation)) return;
          this.adoptAuthoritativeItem(updated);
          this.closeCatalogueSearch();
          this.catalogueLinkSaved.set(false);
          this.saved.set($localize`:@@catalogueUnlinked:Catalogue reference unlinked.`);
          this.loadCatalogueReference(updated);
          this.loadExchangeState(updated.id);
          this.refreshOwnerImageProjection(updated.id, this.mediaLoadGeneration);
          if (!this.editing()) this.focusItemControl('item-action-trigger');
        },
        error: () => {
          if (this.isCurrentEpisode(current.id, generation)) {
            this.catalogueError.set(
              $localize`:@@catalogueUnlinkError:Could not unlink the Catalogue reference.`,
            );
          }
        },
      });
  }

  protected focusCatalogueSearch(): void {
    const item = this.item();
    if (!item || item.archived_at || item.deleted_at || this.catalogueLoading()) return;
    this.actionMenuOpen.set(false);
    this.catalogueSearchOpen.set(true);
    this.catalogueLinkSaved.set(false);
    this.focusItemControl('catalogue-search');
  }

  protected cancelCatalogueSearch(): void {
    if (this.cataloguePending()) return;
    this.closeCatalogueSearch();
    this.catalogueError.set('');
    this.focusItemControl('item-action-trigger');
  }

  private focusItemControl(id: string): void {
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    setTimeout(() => {
      if (this.isCurrentEpisode(itemId, generation)) this.document.getElementById(id)?.focus();
    });
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    this.itemEpisodeGeneration += 1;
    this.mediaLoadGeneration += 1;
    this.ownerImageRefreshGeneration += 1;
    this.exchangeGeneration += 1;
    this.routeSubscription?.unsubscribe();
    this.catalogueSearchRequest?.unsubscribe();
    if (this.mediaPoll) clearTimeout(this.mediaPoll);
    if (this.messageTimer) clearTimeout(this.messageTimer);
  }

  private refreshMedia(itemId: string, initial = false): void {
    if (!this.isCurrentEpisode(itemId)) return;
    this.mediaLoadGeneration += 1;
    this.mediaPollAttempt = 0;
    this.mediaStillProcessing.set(false);
    this.mediaLoadError.set(false);
    this.mediaImageRecoveryAttempts.clear();
    this.failedMediaImages.set({});
    if (this.mediaPoll) clearTimeout(this.mediaPoll);
    if (initial) this.mediaLoading.set(true);
    this.requestMedia(itemId, this.mediaLoadGeneration);
  }

  private requestMedia(itemId: string, generation: number): void {
    this.api.listMedia(itemId).subscribe({
      next: (rows) => {
        if (generation !== this.mediaLoadGeneration || !this.isCurrentEpisode(itemId)) return;
        this.mediaLoading.set(false);
        this.mediaLoadError.set(false);
        this.media.set(rows);
        const eligible = this.publicPhotoIds().filter((id) =>
          rows.some((row) => row.id === id && row.processing_status === 'ready'),
        );
        if (eligible.length !== this.publicPhotoIds().length) {
          this.publicPhotoIds.set(eligible);
          if (!eligible.includes(this.publicPhotoCover() ?? '')) {
            this.publicPhotoCover.set(eligible[0] ?? null);
          }
        }
        const projectionRequired = this.invalidateRemovedPersonalProjection(rows);
        this.refreshOwnerImageProjection(itemId, generation, projectionRequired);
        const current = this.selectedMediaId();
        if (!rows.some((row) => row.id === current && row.processing_status === 'ready')) {
          this.selectedMediaId.set(
            rows.find((row) => row.is_primary && row.processing_status === 'ready')?.id ??
              rows.find((row) => row.processing_status === 'ready')?.id ??
              '',
          );
        }
        this.restoreMediaFocus();
        this.settleCurrentUploadFeedback(rows);
        const unsettled = rows.some((row) => this.mediaIsProcessing(row));
        if (!unsettled) {
          this.mediaStillProcessing.set(false);
          return;
        }
        const delay = MEDIA_POLL_DELAYS_MS[this.mediaPollAttempt];
        if (delay === undefined) {
          this.mediaStillProcessing.set(true);
          return;
        }
        this.mediaPollAttempt += 1;
        if (this.mediaPoll) clearTimeout(this.mediaPoll);
        this.mediaPoll = setTimeout(() => this.requestMedia(itemId, generation), delay);
      },
      error: () => {
        if (generation !== this.mediaLoadGeneration || !this.isCurrentEpisode(itemId)) return;
        this.mediaLoading.set(false);
        this.mediaLoadError.set(true);
      },
    });
  }

  protected retryMediaLoad(): void {
    const item = this.item();
    if (item) {
      this.clearMediaFeedback();
      this.refreshMedia(item.id, this.media().length === 0);
    }
  }

  protected mediaIsProcessing(row: ItemMedia): boolean {
    return ['awaiting_upload', 'quarantined', 'processing'].includes(row.processing_status);
  }

  protected derivative(
    row: ItemMedia | null,
    kind: MediaDerivative['kind'],
  ): MediaDerivative | null {
    if (row && this.failedMediaImages()[this.mediaImageKey(row.id, kind)]) return null;
    return row?.derivatives.find((candidate) => candidate.kind === kind) ?? null;
  }

  protected recoverMediaImage(row: ItemMedia, kind: MediaDerivative['kind']): void {
    const key = this.mediaImageKey(row.id, kind);
    if (this.mediaImageRecoveryAttempts.has(key)) {
      this.failedMediaImages.update((failures) => ({ ...failures, [key]: true }));
      return;
    }
    this.mediaImageRecoveryAttempts.add(key);
    const generation = this.itemEpisodeGeneration;
    this.api.getMediaReadGrant(row.id, kind).subscribe({
      next: (grant) => {
        if (!this.isCurrentEpisode(row.collection_item_id, generation)) return;
        this.media.update((rows) =>
          rows.map((candidate) =>
            candidate.id === row.id
              ? {
                  ...candidate,
                  derivatives: candidate.derivatives.map((value) =>
                    value.kind === kind
                      ? { ...value, url: grant.url, url_expires_at: grant.expires_at }
                      : value,
                  ),
                }
              : candidate,
          ),
        );
      },
      error: () => {
        if (this.isCurrentEpisode(row.collection_item_id, generation)) {
          this.failedMediaImages.update((failures) => ({ ...failures, [key]: true }));
        }
      },
    });
  }

  protected ownerImageLabel(image: OwnerDisplayImage): string {
    if (image.content_kind === 'personal_photo') {
      return $localize`:@@ownerImagePersonalPhoto:Your photo`;
    }
    return $localize`:@@ownerImageFromCatalogue:From Catalogue`;
  }

  protected recoverOwnerImage(): void {
    const current = this.item();
    const image = current?.display_image;
    if (!current || !image) return;
    const identityKey = this.ownerImageIdentityKey(current, image);
    const transportKey = this.ownerImageTransportKey(current, image);
    if (this.ownerImageRecoveryKey === identityKey) {
      this.failedOwnerImage.set(true);
      return;
    }
    this.ownerImageRecoveryKey = identityKey;
    const generation = this.mediaLoadGeneration;
    const refreshGeneration = ++this.ownerImageRefreshGeneration;
    const catalogueItemId = current.catalogue_item_id;
    this.api.getItem(current.id, 'detail').subscribe({
      next: (updated) => {
        const active = this.item();
        if (
          generation !== this.mediaLoadGeneration ||
          refreshGeneration !== this.ownerImageRefreshGeneration ||
          active?.id !== current.id ||
          active.catalogue_item_id !== catalogueItemId ||
          !active.display_image ||
          this.ownerImageIdentityKey(active, active.display_image) !== identityKey ||
          this.ownerImageTransportKey(active, active.display_image) !== transportKey
        ) {
          return;
        }
        this.applyOwnerImageProjection(updated);
        this.failedOwnerImage.set(false);
      },
      error: () => {
        const active = this.item();
        if (
          generation !== this.mediaLoadGeneration ||
          refreshGeneration !== this.ownerImageRefreshGeneration ||
          !active?.display_image ||
          this.ownerImageIdentityKey(active, active.display_image) !== identityKey ||
          this.ownerImageTransportKey(active, active.display_image) !== transportKey
        )
          return;
        this.failedOwnerImage.set(true);
      },
    });
  }

  protected retryOwnerImage(): void {
    this.ownerImageRecoveryKey = '';
    this.failedOwnerImage.set(false);
    this.recoverOwnerImage();
  }

  private refreshOwnerImageProjection(
    itemId: string,
    generation: number,
    projectionRequired = false,
  ): void {
    const current = this.item();
    if (!current || current.id !== itemId) return;
    if (projectionRequired) this.ownerProjectionRequired = true;
    if (this.ownerProjectionRequired) {
      this.ownerProjectionPending.set(true);
      this.ownerProjectionError.set(false);
    }
    const refreshGeneration = ++this.ownerImageRefreshGeneration;
    const catalogueItemId = current.catalogue_item_id;
    this.api.getItem(itemId, 'detail').subscribe({
      next: (updated) => {
        const active = this.item();
        if (
          generation !== this.mediaLoadGeneration ||
          refreshGeneration !== this.ownerImageRefreshGeneration ||
          active?.id !== itemId ||
          active.catalogue_item_id !== catalogueItemId
        ) {
          return;
        }
        this.applyOwnerImageProjection(updated);
        this.failedOwnerImage.set(false);
        this.ownerProjectionRequired = false;
        this.ownerProjectionPending.set(false);
        this.ownerProjectionError.set(false);
      },
      error: () => {
        const active = this.item();
        if (
          !this.ownerProjectionRequired ||
          generation !== this.mediaLoadGeneration ||
          refreshGeneration !== this.ownerImageRefreshGeneration ||
          active?.id !== itemId ||
          active.catalogue_item_id !== catalogueItemId
        ) {
          return;
        }
        this.ownerProjectionPending.set(false);
        this.ownerProjectionError.set(true);
      },
    });
  }

  protected retryOwnerProjection(): void {
    const current = this.item();
    if (!current || this.ownerProjectionPending()) return;
    this.refreshOwnerImageProjection(current.id, this.mediaLoadGeneration, true);
  }

  private invalidateRemovedPersonalProjection(rows: ItemMedia[]): boolean {
    const current = this.item();
    const image = current?.display_image;
    if (
      !current ||
      image?.source !== 'personal' ||
      rows.some((row) => row.id === image.media_id && row.processing_status === 'ready')
    ) {
      return false;
    }
    const readyCount = rows.filter((row) => row.processing_status === 'ready').length;
    const processingCount = rows.filter((row) => this.mediaIsProcessing(row)).length;
    const failedCount = rows.filter((row) => row.processing_status === 'failed').length;
    const personalMediaState = readyCount
      ? 'ready'
      : processingCount
        ? 'processing'
        : failedCount
          ? 'failed'
          : 'none';
    const cleared: Partial<CollectionItem> = {
      display_image: null,
      display_delivery_state: 'none',
      personal_media_state: personalMediaState,
      personal_media_summary: {
        ready_count: readyCount,
        processing_count: processingCount,
        failed_count: failedCount,
      },
      primary_media_id: null,
      primary_thumbnail_url: null,
      primary_thumbnail_expires_at: null,
    };
    this.item.update((value) => (value ? { ...value, ...cleared } : value));
    this.draft.update((value) => (value ? { ...value, ...cleared } : value));
    this.ownerImageRecoveryKey = '';
    this.failedOwnerImage.set(false);
    this.ownerProjectionRequired = true;
    this.ownerProjectionPending.set(true);
    this.ownerProjectionError.set(false);
    return true;
  }

  private applyOwnerImageProjection(updated: CollectionItem): void {
    const previous = this.item();
    const previousIdentity = previous?.display_image
      ? this.ownerImageIdentityKey(previous, previous.display_image)
      : '';
    const updatedIdentity = updated.display_image
      ? this.ownerImageIdentityKey(updated, updated.display_image)
      : '';
    const projection = {
      display_image: updated.display_image,
      display_delivery_state: updated.display_delivery_state,
      personal_media_state: updated.personal_media_state,
      personal_media_summary: updated.personal_media_summary,
      primary_media_id: updated.primary_media_id,
      primary_thumbnail_url: updated.primary_thumbnail_url,
      primary_thumbnail_expires_at: updated.primary_thumbnail_expires_at,
    };
    this.item.update((current) => (current ? { ...current, ...projection } : current));
    this.draft.update((current) => (current ? { ...current, ...projection } : current));
    if (previousIdentity !== updatedIdentity) {
      this.ownerImageRecoveryKey = '';
      this.failedOwnerImage.set(false);
    }
  }

  private mediaImageKey(mediaId: string, kind: MediaDerivative['kind']): string {
    return `${mediaId}:${kind}`;
  }

  private ownerImageIdentityKey(item: CollectionItem, image: OwnerDisplayImage): string {
    return `${item.id}:${item.catalogue_item_id ?? 'unlinked'}:${image.source}:${image.media_id}`;
  }

  private ownerImageTransportKey(item: CollectionItem, image: OwnerDisplayImage): string {
    return `${item.id}:${item.catalogue_item_id ?? 'unlinked'}:${image.source}:${image.media_id}:${image.url ?? 'none'}:${image.url_expires_at ?? 'none'}`;
  }

  protected async selectPhoto(row: ItemMedia): Promise<void> {
    if (row.processing_status !== 'ready') return;
    const generation = this.itemEpisodeGeneration;
    this.selectedMediaId.set(row.id);
    this.mediaActionError.set('');
    const key = this.mediaImageKey(row.id, 'detail');
    this.mediaImageRecoveryAttempts.delete(key);
    this.failedMediaImages.update((failures) => ({ ...failures, [key]: false }));
    if (!(await this.renewMediaDetailGrant(row, generation))) {
      if (this.isCurrentEpisode(row.collection_item_id, generation)) {
        this.mediaActionError.set($localize`:@@mediaReadError:Could not open this private photo.`);
      }
    }
  }

  protected async openPhotoViewer(row: ItemMedia | null): Promise<void> {
    if (!row || row.processing_status !== 'ready') return;
    const generation = this.itemEpisodeGeneration;
    const openGeneration = ++this.photoViewerOpenGeneration;
    this.selectedMediaId.set(row.id);
    this.mediaActionError.set('');
    const readyRows = this.media().filter((candidate) => candidate.processing_status === 'ready');
    for (const candidate of readyRows) {
      const key = this.mediaImageKey(candidate.id, 'detail');
      this.mediaImageRecoveryAttempts.delete(key);
      this.failedMediaImages.update((failures) => ({ ...failures, [key]: false }));
    }
    const renewed = await Promise.all(
      readyRows.map((candidate) =>
        this.renewMediaDetailGrant(candidate, generation, openGeneration),
      ),
    );
    const selectedIndex = readyRows.findIndex((candidate) => candidate.id === row.id);
    if (selectedIndex < 0 || !renewed[selectedIndex]) {
      if (
        openGeneration === this.photoViewerOpenGeneration &&
        this.isCurrentEpisode(row.collection_item_id, generation)
      ) {
        this.mediaActionError.set($localize`:@@mediaReadError:Could not open this private photo.`);
      }
      return;
    }
    if (
      openGeneration === this.photoViewerOpenGeneration &&
      this.isCurrentEpisode(row.collection_item_id, generation) &&
      this.photoViewerImages().some((image) => image.id === row.id)
    ) {
      this.photoViewerMediaId.set(row.id);
    }
  }

  protected closePhotoViewer(): void {
    this.photoViewerOpenGeneration += 1;
    this.photoViewerMediaId.set('');
  }

  private async renewMediaDetailGrant(
    row: ItemMedia,
    generation: number,
    viewerGeneration?: number,
  ): Promise<boolean> {
    try {
      const grant = await firstValueFrom(this.api.getMediaReadGrant(row.id, 'detail'));
      if (
        !this.isCurrentEpisode(row.collection_item_id, generation) ||
        (viewerGeneration !== undefined && viewerGeneration !== this.photoViewerOpenGeneration)
      ) {
        return false;
      }
      this.media.update((rows) =>
        rows.map((candidate) =>
          candidate.id === row.id
            ? {
                ...candidate,
                derivatives: candidate.derivatives.map((value) =>
                  value.kind === 'detail'
                    ? { ...value, url: grant.url, url_expires_at: grant.expires_at }
                    : value,
                ),
              }
            : candidate,
        ),
      );
      return true;
    } catch {
      return false;
    }
  }

  protected refreshViewerImage(mediaId: string): void {
    const row = this.media().find((candidate) => candidate.id === mediaId);
    if (row) this.recoverMediaImage(row, 'detail');
  }

  protected async uploadFiles(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const files = [...(input.files ?? [])];
    const item = this.item();
    if (!item || files.length === 0 || this.uploading()) return;
    const generation = this.itemEpisodeGeneration;
    // Disabling the focused file input for upload would otherwise leave focus
    // on the document body as soon as the native chooser returns.
    const focusDialog = this.photoManagement() && input.isConnected;
    if (focusDialog) input.closest<HTMLElement>('[role="dialog"]')?.focus({ preventScroll: true });
    this.uploading.set(true);
    this.clearMediaFeedback();
    let completed = 0;
    const mediaIds: string[] = [];
    try {
      for (let index = 0; index < files.length; index += 1) {
        const file = files[index];
        try {
          mediaIds.push(await this.uploadFile(item.id, file));
          completed += 1;
        } catch (reason) {
          const failure =
            reason instanceof MediaFileFailure
              ? reason
              : new MediaFileFailure(reason, file.name, 'upload');
          if (failure.mediaId) mediaIds.push(failure.mediaId);
          if (this.isCurrentEpisode(item.id, generation)) {
            this.mediaActionError.set(
              this.mediaBatchFailure(failure, completed, files.length - index - 1),
            );
            this.mediaUploadAttempt = {
              mediaIds: new Set(mediaIds),
              failedWithoutMediaId: failure.mediaId ? 0 : 1,
              skipped: files.length - index - 1,
            };
            this.refreshMedia(item.id);
          }
          return;
        }
      }
      if (this.isCurrentEpisode(item.id, generation)) {
        this.mediaMessage.set(
          $localize`:@@mediaProcessingMessage:Upload complete. Private derivatives are processing.`,
        );
        this.mediaUploadAttempt = {
          mediaIds: new Set(mediaIds),
          failedWithoutMediaId: 0,
          skipped: 0,
        };
        this.refreshMedia(item.id);
      }
    } finally {
      input.value = '';
      if (this.isCurrentEpisode(item.id, generation)) {
        this.uploading.set(false);
        if (focusDialog) {
          requestAnimationFrame(() => {
            if (!this.isCurrentEpisode(item.id, generation) || !this.photoManagement()) return;
            const dialog = input.closest('[role="dialog"]');
            const focus = this.document.activeElement;
            if (
              dialog &&
              (focus === dialog || focus === this.document.body) &&
              !this.unsavedDialogOpen()
            ) {
              const next = input.disabled
                ? dialog.querySelector<HTMLButtonElement>('[data-media-dialog-focus]')
                : input;
              next?.focus({ preventScroll: true });
            }
          });
        }
      }
    }
  }

  private async uploadFile(itemId: string, file: File): Promise<string> {
    if (file.size > 20 * 1024 * 1024) {
      throw new MediaFileFailure(new Error('MEDIA_FILE_TOO_LARGE'), file.name, 'validation');
    }
    let mediaType: string;
    try {
      mediaType = this.uploadMediaType(file);
    } catch (reason) {
      throw new MediaFileFailure(reason, file.name, 'validation');
    }
    const intent = await firstValueFrom(
      this.api.createUploadIntent(itemId, file.name, mediaType),
    ).catch((reason: unknown) => {
      throw new MediaFileFailure(reason, file.name, 'validation');
    });
    const body = new FormData();
    for (const [key, value] of Object.entries(intent.upload.fields)) body.append(key, value);
    body.append('file', file, file.name);
    let response: Response;
    try {
      response = await fetch(intent.upload.url, { method: 'POST', body, credentials: 'omit' });
    } catch (reason) {
      // A direct S3 POST can be durably accepted while the browser rejects access to
      // its response (for example, a missing/intermittent CORS response header). The
      // authoritative finalize HEAD resolves that ambiguous outcome without a second
      // upload. Keep the intent for explicit retry/expiry if finalization also fails.
      try {
        await firstValueFrom(this.api.finalizeUpload(intent.media.id));
        return intent.media.id;
      } catch (finalizeReason) {
        throw new MediaFileFailure(
          finalizeReason ?? reason,
          file.name,
          'finalize',
          intent.media.id,
        );
      }
    }
    if (!response.ok) {
      await firstValueFrom(this.api.deleteMedia(intent.media.id)).catch(() => undefined);
      throw new MediaFileFailure(new Error('MEDIA_DIRECT_UPLOAD_FAILED'), file.name, 'upload');
    }
    try {
      await firstValueFrom(this.api.finalizeUpload(intent.media.id));
    } catch (reason) {
      throw new MediaFileFailure(reason, file.name, 'finalize', intent.media.id);
    }
    return intent.media.id;
  }

  private uploadMediaType(file: File): string {
    const declared = file.type.toLowerCase();
    if (['image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif'].includes(declared)) {
      return declared;
    }
    const extension = file.name.toLowerCase().split('.').pop();
    const types: Record<string, string> = {
      jpg: 'image/jpeg',
      jpeg: 'image/jpeg',
      png: 'image/png',
      webp: 'image/webp',
      heic: 'image/heic',
      heif: 'image/heif',
    };
    const inferred = extension ? types[extension] : undefined;
    if (!inferred) throw new Error('MEDIA_TYPE_UNSUPPORTED');
    return inferred;
  }

  private mediaErrorText(reason: unknown): string {
    const responseCode =
      typeof reason === 'object' && reason !== null && 'error' in reason
        ? ((reason as { error?: { code?: string; detail?: { code?: string } } }).error?.detail
            ?.code ?? (reason as { error?: { code?: string } }).error?.code)
        : undefined;
    const code = responseCode ?? (reason instanceof Error ? reason.message : '');
    const messages: Record<string, string> = {
      MEDIA_FILE_TOO_LARGE: $localize`:@@mediaTooLarge:This photo is larger than 20 MiB.`,
      MEDIA_PHOTO_LIMIT_REACHED: $localize`:@@mediaLimitReached:An item can have at most 10 active photos.`,
      MEDIA_HEIF_DISABLED: $localize`:@@mediaHeifDisabled:HEIC/HEIF is temporarily unavailable. Convert the photo to JPEG, PNG or WebP.`,
      MEDIA_TYPE_UNSUPPORTED: $localize`:@@mediaUnsupported:Use JPEG, PNG, WebP, HEIC or HEIF.`,
      MEDIA_DIRECT_UPLOAD_FAILED: $localize`:@@mediaUploadFailed:The private upload failed. Please try again.`,
      MEDIA_UPLOAD_EXPIRED: $localize`:@@mediaExpired:Upload expired`,
      MEDIA_UPLOAD_NOT_FOUND: $localize`:@@mediaUploadNotFound:The uploaded file is not available yet.`,
      MEDIA_DIMENSION_TOO_LARGE: $localize`:@@mediaDimensionTooLarge:Image width or height is too large.`,
      MEDIA_IMAGE_TOO_LARGE: $localize`:@@mediaPixelsTooLarge:Decoded image resolution is too large.`,
      MEDIA_CORRUPT: $localize`:@@mediaCorrupt:The photo file is corrupt.`,
      MEDIA_ANIMATED_NOT_SUPPORTED: $localize`:@@mediaAnimated:Animated or multi-frame photos are not supported.`,
      MEDIA_UNSUPPORTED_FORMAT: $localize`:@@mediaUnsupported:Use JPEG, PNG, WebP, HEIC or HEIF.`,
      MEDIA_TYPE_MISMATCH: $localize`:@@mediaUnsupported:Use JPEG, PNG, WebP, HEIC or HEIF.`,
      MEDIA_PROCESSING_FAILED: $localize`:@@mediaProcessingFailed:Photo processing failed. You can remove it and try again.`,
    };
    return (
      messages[code] ?? $localize`:@@mediaUploadFailed:The private upload failed. Please try again.`
    );
  }

  private mediaBatchFailure(failure: MediaFileFailure, completed: number, skipped: number): string {
    const detail = this.mediaErrorText(failure.reason);
    if (failure.phase === 'finalize' && this.isTransientMediaFailure(failure.reason)) {
      return $localize`:@@mediaBatchFinalizeRetry:Upload stopped at ${failure.filename}:filename:. ${completed}:completed: completed; ${skipped}:skipped: not uploaded. The file reached private storage, but finalization was interrupted. Use Retry finalization; do not upload it again.`;
    }
    return $localize`:@@mediaBatchFailure:Upload stopped at ${failure.filename}:filename:. ${completed}:completed: completed; ${skipped}:skipped: not uploaded. ${detail}:detail:`;
  }

  private isTransientMediaFailure(reason: unknown): boolean {
    return !(reason instanceof HttpErrorResponse) || reason.status === 0 || reason.status >= 500;
  }

  private clearMediaFeedback(): void {
    this.mediaUploadAttempt = null;
    this.mediaActionError.set('');
    this.mediaMessage.set('');
  }

  private settleCurrentUploadFeedback(rows: ItemMedia[]): void {
    const attempt = this.mediaUploadAttempt;
    if (!attempt) return;
    const currentRows = rows.filter((row) => attempt.mediaIds.has(row.id));
    if (
      currentRows.length < attempt.mediaIds.size ||
      currentRows.some((row) => this.mediaIsProcessing(row))
    ) {
      return;
    }
    this.mediaUploadAttempt = null;
    const ready = currentRows.filter((row) => row.processing_status === 'ready').length;
    const failed = attempt.mediaIds.size - ready + attempt.failedWithoutMediaId;
    if (failed === 0 && attempt.skipped === 0) {
      this.mediaActionError.set('');
      this.mediaMessage.set(
        $localize`:@@mediaProcessingFinished:Upload complete. The private photo is ready.`,
      );
      return;
    }
    this.mediaMessage.set('');
    this.mediaActionError.set(
      $localize`:@@mediaBatchOutcome:Upload result: ${ready}:ready: ready; ${failed}:failed: failed; ${attempt.skipped}:skipped: not uploaded.`,
    );
  }

  protected setPrimary(row: ItemMedia): void {
    if (this.mediaPrimaryPending() || this.mediaReorderPending() || this.mediaRowPending(row.id))
      return;
    this.clearMediaFeedback();
    const generation = this.itemEpisodeGeneration;
    this.mediaPrimaryPending.set(true);
    this.api
      .setPrimaryMedia(row.id)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(row.collection_item_id, generation)) {
            this.mediaPrimaryPending.set(false);
          }
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(row.collection_item_id, generation)) return;
          this.media.update((rows) =>
            rows.map((candidate) => ({
              ...candidate,
              is_primary: candidate.id === updated.id,
            })),
          );
          this.selectedMediaId.set(row.id);
          this.refreshMedia(row.collection_item_id);
        },
        error: () => {
          if (!this.isCurrentEpisode(row.collection_item_id, generation)) return;
          this.mediaActionError.set(
            $localize`:@@mediaPrimaryError:Could not set the primary photo.`,
          );
          this.refreshMedia(row.collection_item_id);
        },
      });
  }

  protected movePhoto(row: ItemMedia, offset: -1 | 1): void {
    const item = this.item();
    const rows = this.media().filter((candidate) => candidate.processing_status !== 'failed');
    const index = rows.findIndex((candidate) => candidate.id === row.id);
    const target = index + offset;
    if (
      !item ||
      this.mediaReorderPending() ||
      this.mediaAnyRowPending() ||
      index < 0 ||
      target < 0 ||
      target >= rows.length
    )
      return;
    this.clearMediaFeedback();
    const generation = this.itemEpisodeGeneration;
    this.mediaReorderPending.set(true);
    const reordered = [...rows];
    [reordered[index], reordered[target]] = [reordered[target], reordered[index]];
    this.api
      .reorderMedia(
        item.id,
        reordered.map((candidate) => candidate.id),
      )
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.mediaReorderPending.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.media.set([
            ...result,
            ...this.media().filter((candidate) => candidate.processing_status === 'failed'),
          ]);
          this.refreshOwnerImageProjection(item.id, this.mediaLoadGeneration);
        },
        error: () => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.mediaActionError.set($localize`:@@mediaOrderError:Could not reorder photos.`);
          this.refreshMedia(item.id);
        },
      });
  }

  protected canMovePhoto(row: ItemMedia, offset: -1 | 1): boolean {
    const rows = this.media().filter((candidate) => candidate.processing_status !== 'failed');
    const index = rows.findIndex((candidate) => candidate.id === row.id);
    return index >= 0 && index + offset >= 0 && index + offset < rows.length;
  }

  protected changePhotoType(row: ItemMedia, photoType: PhotoType | null): void {
    if (!this.startMediaOperation(row.id, 'type')) return;
    const generation = this.itemEpisodeGeneration;
    this.clearMediaFeedback();
    this.api
      .updateMediaType(row.id, photoType)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(row.collection_item_id, generation)) {
            this.finishMediaOperation(row.id);
          }
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(row.collection_item_id, generation)) return;
          this.media.update((rows) =>
            rows.map((candidate) => (candidate.id === updated.id ? updated : candidate)),
          );
        },
        error: () => {
          if (!this.isCurrentEpisode(row.collection_item_id, generation)) return;
          this.mediaActionError.set($localize`:@@mediaTypeError:Could not update the photo type.`);
          this.refreshMedia(row.collection_item_id);
        },
      });
  }

  protected retryFinalization(row: ItemMedia): void {
    if (!this.startMediaOperation(row.id, 'finalize')) return;
    const generation = this.itemEpisodeGeneration;
    this.clearMediaFeedback();
    this.api
      .finalizeUpload(row.id)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(row.collection_item_id, generation)) {
            this.finishMediaOperation(row.id);
          }
        }),
      )
      .subscribe({
        next: () => {
          if (!this.isCurrentEpisode(row.collection_item_id, generation)) return;
          this.mediaMessage.set(
            $localize`:@@mediaFinalizeRetried:Finalization resumed. Private derivatives are processing.`,
          );
          this.refreshMedia(row.collection_item_id);
        },
        error: (reason: unknown) => {
          if (!this.isCurrentEpisode(row.collection_item_id, generation)) return;
          this.mediaActionError.set(this.mediaErrorText(reason));
          this.refreshMedia(row.collection_item_id);
        },
      });
  }

  protected removePhoto(row: ItemMedia): void {
    if (!globalThis.confirm($localize`:@@mediaDeleteConfirm:Delete this private photo?`)) return;
    if (!this.startMediaOperation(row.id, 'delete')) return;
    this.clearMediaFeedback();
    const rows = this.media();
    const index = rows.findIndex((candidate) => candidate.id === row.id);
    this.mediaFocusAfterRefresh = rows[index + 1]?.id ?? rows[index - 1]?.id ?? '';
    const generation = this.itemEpisodeGeneration;
    this.api
      .deleteMedia(row.id)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(row.collection_item_id, generation)) {
            this.finishMediaOperation(row.id);
          }
        }),
      )
      .subscribe({
        next: () => {
          if (!this.isCurrentEpisode(row.collection_item_id, generation)) return;
          const remaining = this.media().filter((candidate) => candidate.id !== row.id);
          this.media.set(remaining);
          if (
            this.publicPhotoIds().includes(row.id) ||
            this.publicPhotoState()?.selected_media_ids.includes(row.id)
          ) {
            this.loadPublicPhotos({ keepDraft: this.publicPhotoDirty(), removedId: row.id });
          }
          if (this.selectedMediaId() === row.id) {
            this.selectedMediaId.set(
              remaining.find((candidate) => candidate.processing_status === 'ready')?.id ?? '',
            );
          }
          if (this.photoViewerMediaId() === row.id) this.photoViewerMediaId.set('');
          this.failedMediaImages.update((failures) =>
            Object.fromEntries(
              Object.entries(failures).filter(([key]) => !key.startsWith(`${row.id}:`)),
            ),
          );
          this.invalidateRemovedPersonalProjection(remaining);
          this.refreshMedia(row.collection_item_id);
        },
        error: () => {
          if (!this.isCurrentEpisode(row.collection_item_id, generation)) return;
          this.mediaFocusAfterRefresh = null;
          this.mediaActionError.set($localize`:@@mediaDeleteError:Could not delete the photo.`);
        },
      });
  }

  protected mediaRowPending(mediaId: string): boolean {
    return Boolean(this.mediaPendingOperations()[mediaId]);
  }

  private startMediaOperation(mediaId: string, operation: MediaOperation): boolean {
    if (this.mediaReorderPending() || this.mediaPendingOperations()[mediaId]) return false;
    this.mediaPendingOperations.update((pending) => ({ ...pending, [mediaId]: operation }));
    return true;
  }

  private finishMediaOperation(mediaId: string): void {
    this.mediaPendingOperations.update((pending) => {
      const next = { ...pending };
      delete next[mediaId];
      return next;
    });
  }

  private restoreMediaFocus(): void {
    if (this.mediaFocusAfterRefresh === null) return;
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    const mediaId = this.mediaFocusAfterRefresh;
    this.mediaFocusAfterRefresh = null;
    setTimeout(() => {
      if (!this.isCurrentEpisode(itemId, generation)) return;
      const card = mediaId
        ? document.querySelector<HTMLElement>(`[data-media-id="${mediaId}"]`)
        : null;
      const control = card?.querySelector<HTMLElement>('select, button:not(:disabled)');
      (control ?? document.querySelector<HTMLElement>('[data-media-dialog-focus]'))?.focus();
    });
  }

  protected photoTypeLabel(value: PhotoType | null): string {
    if (value === null) return $localize`:@@photoUnspecified:Photo`;
    const labels: Record<PhotoType, string> = {
      general: $localize`:@@photoGeneral:General`,
      front: $localize`:@@photoFront:Front`,
      rear: $localize`:@@photoRear:Rear`,
      side: $localize`:@@photoSide:Side`,
      bottom: $localize`:@@photoBottom:Bottom`,
      interior: $localize`:@@photoInterior:Interior`,
      packaging: $localize`:@@photoPackaging:Packaging`,
      marking: $localize`:@@photoMarking:Marking`,
      defect: $localize`:@@photoDefect:Defect`,
      other: $localize`:@@photoOther:Other`,
    };
    return labels[value];
  }

  protected photoTypeControlLabel(row: ItemMedia): string {
    const index = this.photoIndex(row);
    return $localize`:@@photoTypeContext:Photo ${index}:PHOTO_INDEX: type`;
  }

  protected movePhotoLeftLabel(row: ItemMedia): string {
    const index = this.photoIndex(row);
    return $localize`:@@movePhotoLeftContext:Move photo ${index}:PHOTO_INDEX: left`;
  }

  protected movePhotoRightLabel(row: ItemMedia): string {
    const index = this.photoIndex(row);
    return $localize`:@@movePhotoRightContext:Move photo ${index}:PHOTO_INDEX: right`;
  }

  protected makePhotoPrimaryLabel(row: ItemMedia): string {
    const index = this.photoIndex(row);
    return $localize`:@@makePhotoPrimaryContext:Make photo ${index}:PHOTO_INDEX: primary`;
  }

  protected retryPhotoFinalizationLabel(row: ItemMedia): string {
    const index = this.photoIndex(row);
    return $localize`:@@retryPhotoContext:Retry finalization for photo ${index}:PHOTO_INDEX:`;
  }

  protected deletePhotoLabel(row: ItemMedia): string {
    const index = this.photoIndex(row);
    return $localize`:@@deletePhotoContext:Delete photo ${index}:PHOTO_INDEX:`;
  }

  private photoIndex(row: ItemMedia): number {
    return Math.max(1, this.media().findIndex((candidate) => candidate.id === row.id) + 1);
  }

  protected mediaStatusLabel(row: ItemMedia): string {
    if (row.processing_status === 'failed') {
      const failures: Record<string, string> = {
        MEDIA_UPLOAD_EXPIRED: $localize`:@@mediaExpired:Upload expired`,
        MEDIA_FILE_TOO_LARGE: $localize`:@@mediaTooLarge:This photo is larger than 20 MiB.`,
        MEDIA_DIMENSION_TOO_LARGE: $localize`:@@mediaDimensionTooLarge:Image width or height is too large.`,
        MEDIA_IMAGE_TOO_LARGE: $localize`:@@mediaPixelsTooLarge:Decoded image resolution is too large.`,
        MEDIA_CORRUPT: $localize`:@@mediaCorrupt:The photo file is corrupt.`,
        MEDIA_ANIMATED_NOT_SUPPORTED: $localize`:@@mediaAnimated:Animated or multi-frame photos are not supported.`,
        MEDIA_UNSUPPORTED_FORMAT: $localize`:@@mediaUnsupported:Use JPEG, PNG, WebP, HEIC or HEIF.`,
        MEDIA_TYPE_MISMATCH: $localize`:@@mediaUnsupported:Use JPEG, PNG, WebP, HEIC or HEIF.`,
        MEDIA_PROCESSING_FAILED: $localize`:@@mediaProcessingFailed:Photo processing failed. You can remove it and try again.`,
      };
      return failures[row.error_code ?? ''] ?? $localize`:@@mediaRejected:Photo rejected`;
    }
    if (row.processing_status === 'ready') return $localize`:@@mediaReady:Ready`;
    return $localize`:@@mediaProcessing:Processing`;
  }

  private reloadItem(): void {
    const item = this.item();
    if (!item) return;
    const generation = this.itemEpisodeGeneration;
    this.api.getItem(item.id).subscribe((updated) => {
      if (!this.isCurrentEpisode(item.id, generation)) return;
      this.adoptAuthoritativeItem(updated);
      this.loadCollectionContext(updated);
      this.loadHistory(updated.id);
      this.loadSupportingRecords(updated.id, !this.editing());
    });
  }

  private loadHistory(itemId: string): void {
    if (this.workspace.demo) {
      this.timelineLoading.set(false);
      return;
    }
    this.loadTimeline(itemId);
    this.loadHistoryDetails(itemId);
  }

  private loadTimeline(itemId: string): void {
    const generation = this.itemEpisodeGeneration;
    this.timelineLoading.set(true);
    this.timelineError.set(false);
    this.api
      .getTimeline(itemId)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(itemId, generation)) this.timelineLoading.set(false);
        }),
      )
      .subscribe({
        next: (rows) => {
          if (this.isCurrentEpisode(itemId, generation)) this.timeline.set(rows);
        },
        error: () => {
          if (this.isCurrentEpisode(itemId, generation)) this.timelineError.set(true);
        },
      });
  }

  private loadHistoryDetails(itemId: string): void {
    this.loadHistoryDetail('valuations', this.api.listValuations(itemId), (rows) =>
      this.valuations.set(rows),
    );
    this.loadHistoryDetail('dispositions', this.api.listDispositions(itemId), (rows) =>
      this.dispositions.set(rows),
    );
    this.loadHistoryDetail('customEvents', this.api.listCustomEvents(itemId), (rows) =>
      this.customEvents.set(rows),
    );
  }

  private loadHistoryDetail<T>(
    source: HistoryDetailSource,
    request: Observable<T>,
    apply: (value: T) => void,
  ): void {
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    this.setHistoryDetailError(source, false);
    request.subscribe({
      next: (value) => {
        if (this.isCurrentEpisode(itemId, generation)) apply(value);
      },
      error: () => {
        if (this.isCurrentEpisode(itemId, generation)) this.setHistoryDetailError(source, true);
      },
    });
  }

  private setHistoryDetailError(source: HistoryDetailSource, failed: boolean): void {
    this.historyDetailErrors.update((state) => ({ ...state, [source]: failed }));
  }

  protected retryHistory(): void {
    const item = this.item();
    if (!item || this.timelineLoading()) return;
    this.loadHistory(item.id);
  }

  private loadCollectionContext(item: CollectionItem): void {
    const generation = this.itemEpisodeGeneration;
    this.collectionContextLoading.set(true);
    this.collectionContextError.set(false);
    this.api
      .listCollections()
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.collectionContextLoading.set(false);
        }),
      )
      .subscribe({
        next: (rows) => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          const collection = rows.find((row) => row.id === item.collection_id) ?? null;
          this.itemCollection.set(collection);
          this.collectionContextError.set(!collection);
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) this.collectionContextError.set(true);
        },
      });
  }

  protected retryCollectionContext(): void {
    const item = this.item();
    if (!item || this.collectionContextLoading()) return;
    this.loadCollectionContext(item);
  }

  private loadSupportingRecords(itemId: string, replaceAcquisitionDraft = true): void {
    this.refreshAcquisition(itemId, replaceAcquisitionDraft);
    this.refreshPackaging(itemId);
  }

  protected loadTags(itemId = this.item()?.id): void {
    if (!itemId) return;
    const generation = this.itemEpisodeGeneration;
    this.tagsLoading.set(true);
    this.tagsError.set('');
    forkJoin({ definitions: this.api.listTags(), assigned: this.api.listItemTags(itemId) })
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(itemId, generation)) this.tagsLoading.set(false);
        }),
      )
      .subscribe({
        next: ({ definitions, assigned }) => {
          if (!this.isCurrentEpisode(itemId, generation)) return;
          this.tags.set(definitions);
          this.assignedTags.set(assigned);
          const ids = assigned.map((tag) => tag.id);
          this.persistedTagIds.set(ids);
          if (!this.editing()) this.tagDraftIds.set([...ids]);
          this.tagRenameDrafts.set(
            Object.fromEntries(definitions.map((tag) => [tag.id, tag.name])),
          );
        },
        error: () => {
          if (this.isCurrentEpisode(itemId, generation)) {
            this.tagsError.set($localize`:@@tagsLoadError:Could not load Tags.`);
          }
        },
      });
  }

  private refreshAcquisition(itemId: string, replaceDraft: boolean): void {
    const generation = this.itemEpisodeGeneration;
    this.acquisitionLoading.set(true);
    this.acquisitionLoadError.set(false);
    this.api
      .getAcquisition(itemId)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(itemId, generation)) this.acquisitionLoading.set(false);
        }),
      )
      .subscribe({
        next: (row) => {
          if (!this.isCurrentEpisode(itemId, generation)) return;
          this.acquisition.set(row);
          if (replaceDraft) this.applyAcquisitionDraft(row);
        },
        error: () => {
          if (this.isCurrentEpisode(itemId, generation)) this.acquisitionLoadError.set(true);
        },
      });
  }

  private refreshPackaging(itemId: string): void {
    const generation = this.itemEpisodeGeneration;
    this.packagingLoading.set(true);
    this.packagingLoadError.set(false);
    this.api
      .listPackaging(itemId)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(itemId, generation)) this.packagingLoading.set(false);
        }),
      )
      .subscribe({
        next: (rows) => {
          if (this.isCurrentEpisode(itemId, generation)) this.applyPackagingRecords(rows);
        },
        error: () => {
          if (this.isCurrentEpisode(itemId, generation)) this.packagingLoadError.set(true);
        },
      });
  }

  private applyAcquisitionDraft(row: AcquisitionRecord | null): void {
    this.acquisitionType = row?.acquisition_type ?? 'purchase';
    this.acquisitionPrecision = row?.date?.precision ?? 'exact_day';
    this.acquisitionStart = row?.date?.start ?? '';
    this.acquisitionEnd = row?.date?.end ?? '';
    this.acquisitionDisplay = row?.date?.display_text ?? '';
    this.acquisitionSeller = row?.seller_name ?? '';
    this.acquisitionSource = row?.source ?? '';
    this.acquisitionPrice = row?.price ?? '';
    this.acquisitionCurrency = row?.currency ?? '';
    this.acquisitionNotes = row?.notes ?? '';
  }

  private applyPackagingRecords(rows: PackagingRecord[]): void {
    this.packagingRecords.set(rows);
    this.packaging.set(rows.find((row) => row.is_current && !row.voided_at) ?? null);
  }

  private applyCharacteristicValues(rows: CharacteristicValue[], replaceDraft = true): void {
    const authoritative = Object.fromEntries(rows.map((row) => [row.definition_id, row.value]));
    this.persistedValues.set(structuredClone(authoritative));
    if (replaceDraft) this.values.set(structuredClone(authoritative));
  }

  protected startPackagingCorrection(row: PackagingRecord): void {
    if (!this.editing()) this.startEdit();
    this.packagingError.set('');
    this.packagingEditId = row.id;
    this.packagingPresence = row.presence;
    this.packagingKind = row.kind;
    this.packagingCondition = row.condition;
    this.packagingDescription = row.description ?? '';
    this.packagingPrecision = row.acquired_date?.precision ?? 'exact_day';
    this.packagingStart = row.acquired_date?.start ?? '';
    this.packagingEnd = row.acquired_date?.end ?? '';
    this.packagingDisplay = row.acquired_date?.display_text ?? '';
    this.packagingSeller = row.seller_name ?? '';
    this.packagingSource = row.source ?? '';
    this.packagingPrice = row.acquisition_price ?? '';
    this.packagingCurrency = row.currency ?? '';
    this.packagingNotes = row.notes ?? '';
    this.editing.set(true);
    this.packagingBaseline = this.packagingSnapshot();
  }

  protected cancelPackagingEdit(): void {
    this.packagingError.set('');
    this.resetPackagingForm();
    this.packagingBaseline = this.packagingSnapshot();
    this.finishMenuEdit('packaging');
  }

  private resetPackagingForm(): void {
    this.packagingEditId = '';
    this.packagingPresence = 'unknown';
    this.packagingKind = 'unknown';
    this.packagingCondition = 'unknown';
    this.packagingDescription = '';
    this.packagingPrecision = 'exact_day';
    this.packagingStart = '';
    this.packagingEnd = '';
    this.packagingDisplay = '';
    this.packagingSeller = '';
    this.packagingSource = '';
    this.packagingPrice = '';
    this.packagingCurrency = '';
    this.packagingNotes = '';
  }

  protected editSectionLabel(): string {
    switch (this.editSection()) {
      case 'acquisition':
        return $localize`:@@acquisitionTitle:Acquisition`;
      case 'tags':
        return $localize`:@@tagsTitle:Tags`;
      case 'packaging':
        return $localize`:@@packagingTitle:Packaging`;
      default:
        return $localize`:@@editItemTitle:Edit item information`;
    }
  }

  protected startEdit(section: ItemEditSection = 'overview', fromMenu = false): void {
    const item = this.item();
    if (!item || item.deleted_at || this.editorDataLoading() || this.editorDataError()) return;
    if (this.editing()) return;
    const generation = this.itemEpisodeGeneration;
    this.editSession += 1;
    this.editingFromMenu = fromMenu;
    this.actionMenuOpen.set(false);
    this.closeCatalogueSearch();
    this.editReturnFocus =
      this.document.activeElement instanceof HTMLElement &&
      this.document.activeElement !== this.document.body
        ? this.document.activeElement
        : null;
    this.editSection.set(section);
    this.draft.set(structuredClone(item));
    this.productionPrecision = item.production_date?.precision ?? '';
    this.productionStart = item.production_date?.start ?? '';
    this.productionEnd = item.production_date?.end ?? '';
    this.productionDisplay = item.production_date?.display_text ?? '';
    this.applyAcquisitionDraft(this.acquisition());
    this.resetPackagingForm();
    this.values.set(structuredClone(this.persistedValues()));
    this.tagDraftIds.set([...this.persistedTagIds()]);
    this.clearSectionMessages();
    this.clearMessages();
    this.editing.set(true);
    this.captureDraftBaselines();
    setTimeout(() => {
      if (this.isCurrentEpisode(item.id, generation)) {
        this.document
          .querySelector<HTMLElement>(
            section === 'overview' ? '.edit-workspace [name="name"]' : '#edit-title',
          )
          ?.focus();
      }
    });
  }

  protected cancelEdit(): void {
    if (this.hasEditorDrafts()) {
      this.openUnsavedDialog(() => this.finishCancelEdit());
      return;
    }
    this.finishCancelEdit();
  }

  private finishCancelEdit(): void {
    const item = this.item();
    if (item) this.draft.set(structuredClone(item));
    this.applyAcquisitionDraft(this.acquisition());
    this.resetPackagingForm();
    this.values.set(structuredClone(this.persistedValues()));
    this.tagDraftIds.set([...this.persistedTagIds()]);
    this.tagsError.set('');
    this.tagsStatus.set('');
    this.clearSectionMessages();
    this.clearMessages();
    this.finishEdit();
  }

  private finishEdit(): void {
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    const trigger = this.editingFromMenu ? null : this.editReturnFocus;
    this.editReturnFocus = null;
    this.editingFromMenu = false;
    this.editing.set(false);
    this.resetDraftBaselines();
    setTimeout(() => {
      if (this.isCurrentEpisode(itemId, generation) && !this.editing()) {
        (trigger?.isConnected
          ? trigger
          : this.document.getElementById('item-action-trigger')
        )?.focus();
      }
    });
  }

  private finishMenuEdit(section: ItemEditSection, session = this.editSession): boolean {
    if (
      session === this.editSession &&
      this.editingFromMenu &&
      this.editSection() === section &&
      !this.hasEditorDrafts()
    ) {
      this.finishEdit();
      return true;
    }
    return false;
  }

  protected cancelAcquisitionEdit(): void {
    this.applyAcquisitionDraft(this.acquisition());
    this.acquisitionError.set('');
    this.acquisitionBaseline = this.acquisitionSnapshot();
    this.finishMenuEdit('acquisition');
  }

  protected cancelCharacteristicsEdit(): void {
    this.values.set(structuredClone(this.persistedValues()));
    this.characteristicsError.set('');
    this.characteristicsBaseline = this.characteristicsSnapshot();
  }

  protected tagChecked(tagId: string): boolean {
    return this.tagDraftIds().includes(tagId);
  }

  protected setTagChecked(tagId: string, checked: boolean): void {
    this.tagDraftIds.update((ids) =>
      checked ? [...ids.filter((id) => id !== tagId), tagId] : ids.filter((id) => id !== tagId),
    );
    this.tagsStatus.set('');
  }

  protected removeTagLabel(tag: TagSummary): string {
    return $localize`:@@removeNamedTag:Remove tag ${tag.name}:TAG_NAME:`;
  }

  protected cancelTagEdit(): void {
    this.tagDraftIds.set([...this.persistedTagIds()]);
    this.tagsError.set('');
    this.tagsStatus.set('');
    this.tagsBaseline = this.tagsSnapshot();
    this.finishMenuEdit('tags');
  }

  protected saveTags(): Promise<boolean> | false {
    const item = this.item();
    if (!item || this.tagsPending()) return false;
    const editSession = this.editSession;
    this.tagsError.set('');
    this.tagsStatus.set('');
    return this.persistItemDraft(
      item.id,
      this.tagsPending,
      this.api.replaceItemTags(item.id, { tag_ids: this.tagDraftIds() }),
      (assigned) => {
        this.assignedTags.set(assigned);
        const ids = assigned.map((tag) => tag.id);
        this.persistedTagIds.set(ids);
        this.tagDraftIds.set([...ids]);
        this.tagsBaseline = this.tagsSnapshot();
        this.refreshTagDefinitions();
        const message = $localize`:@@tagsSaved:Tags saved.`;
        if (this.finishMenuEdit('tags', editSession)) {
          this.showSaved(message);
        } else {
          this.tagsStatus.set(message);
        }
      },
      () => {
        this.tagsError.set($localize`:@@tagsSaveError:Could not save Tags.`);
      },
    );
  }

  protected createTag(): void {
    const name = this.newTagName;
    if (!name.trim() || this.tagCreatePending()) return;
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    this.tagCreatePending.set(true);
    this.tagsError.set('');
    this.tagsStatus.set('');
    this.api
      .createTag(name)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(itemId, generation)) this.tagCreatePending.set(false);
        }),
      )
      .subscribe({
        next: (tag) => {
          if (!this.isCurrentEpisode(itemId, generation)) return;
          this.tags.update((rows) =>
            [...rows, tag].sort((left, right) => left.name.localeCompare(right.name)),
          );
          this.tagRenameDrafts.update((drafts) => ({ ...drafts, [tag.id]: tag.name }));
          this.setTagChecked(tag.id, true);
          this.newTagName = '';
          this.tagsStatus.set($localize`:@@tagCreatedSelected:Tag created and selected.`);
        },
        error: (reason: unknown) => {
          if (this.isCurrentEpisode(itemId, generation)) {
            this.tagsError.set(this.tagMutationError(reason));
          }
        },
      });
  }

  protected setTagRenameDraft(tagId: string, name: string): void {
    this.tagRenameDrafts.update((drafts) => ({ ...drafts, [tagId]: name }));
  }

  protected renameTag(tag: TagResponse): void {
    const name = this.tagRenameDrafts()[tag.id] ?? tag.name;
    if (!name.trim() || this.tagManagementPendingId()) return;
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    this.tagManagementPendingId.set(tag.id);
    this.tagsError.set('');
    this.api
      .renameTag(tag.id, name)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(itemId, generation)) this.tagManagementPendingId.set('');
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(itemId, generation)) return;
          this.tags.update((rows) =>
            rows
              .map((row) => (row.id === updated.id ? updated : row))
              .sort((left, right) => left.name.localeCompare(right.name)),
          );
          this.assignedTags.update((rows) =>
            rows.map((row) =>
              row.id === updated.id ? { id: updated.id, name: updated.name } : row,
            ),
          );
          this.tagRenameDrafts.update((drafts) => ({ ...drafts, [tag.id]: updated.name }));
          this.tagsStatus.set($localize`:@@tagRenamed:Tag renamed.`);
        },
        error: (reason: unknown) => {
          if (this.isCurrentEpisode(itemId, generation)) {
            this.tagsError.set(this.tagMutationError(reason));
          }
        },
      });
  }

  protected deleteTag(tag: TagResponse): void {
    if (this.tagManagementPendingId()) return;
    if (
      tag.usage_count > 0 &&
      !globalThis.confirm(
        $localize`:@@tagDeleteUsedConfirm:Delete “${tag.name}:TAG_NAME:” and remove its assignments? Items will not be deleted.`,
      )
    ) {
      return;
    }
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    this.tagManagementPendingId.set(tag.id);
    this.tagsError.set('');
    this.api
      .deleteTag(tag.id)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(itemId, generation)) this.tagManagementPendingId.set('');
        }),
      )
      .subscribe({
        next: () => {
          if (!this.isCurrentEpisode(itemId, generation)) return;
          this.tags.update((rows) => rows.filter((row) => row.id !== tag.id));
          this.assignedTags.update((rows) => rows.filter((row) => row.id !== tag.id));
          this.persistedTagIds.update((ids) => ids.filter((id) => id !== tag.id));
          this.tagDraftIds.update((ids) => ids.filter((id) => id !== tag.id));
          this.tagsStatus.set($localize`:@@tagDeleted:Tag deleted. Items were not deleted.`);
        },
        error: () => {
          if (this.isCurrentEpisode(itemId, generation)) {
            this.tagsError.set($localize`:@@tagDeleteError:Could not delete Tag.`);
          }
        },
      });
  }

  protected tagUsageLabel(count: number): string {
    return count === 1
      ? $localize`:@@tagUsageCountOne:Used on 1 item`
      : $localize`:@@tagUsageCountMany:Used on ${count}:USAGE_COUNT: items`;
  }

  private refreshTagDefinitions(): void {
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    this.api.listTags().subscribe({
      next: (rows) => {
        if (!this.isCurrentEpisode(itemId, generation)) return;
        this.tags.set(rows);
        this.tagRenameDrafts.set(Object.fromEntries(rows.map((tag) => [tag.id, tag.name])));
      },
      error: () => undefined,
    });
  }

  private tagMutationError(reason: unknown): string {
    const code = reason instanceof HttpErrorResponse ? reason.error?.detail?.code : undefined;
    if (code === 'TAG_NAME_CONFLICT') {
      return $localize`:@@tagNameConflict:A Tag with this name already exists.`;
    }
    if (reason instanceof HttpErrorResponse && reason.status === 422) {
      return $localize`:@@tagNameValidation:Enter a Tag name of up to 100 characters without control characters.`;
    }
    return $localize`:@@tagMutationError:Could not update Tag.`;
  }

  protected retryEditorData(): void {
    const item = this.item();
    if (!item || this.editorDataLoading()) return;
    this.loadCollectionData(item);
    this.loadSupportingRecords(item.id, !this.editing());
  }

  private openDialog(kind: Exclude<ItemDialog, null>, trigger?: EventTarget | null): void {
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    if (this.actionMenuOpen()) {
      this.dialogReturnFocus = this.document.getElementById('item-action-trigger');
    } else if (!this.dialog()) {
      const active = this.document.activeElement;
      this.dialogReturnFocus =
        trigger instanceof HTMLElement
          ? trigger
          : active instanceof HTMLElement && active !== this.document.body
            ? active
            : null;
    }
    this.actionMenuOpen.set(false);
    this.dialog.set(kind);
    setTimeout(() => {
      if (this.isCurrentEpisode(itemId, generation)) {
        (
          document.querySelector<HTMLElement>('.dialog [data-dialog-initial-focus]') ??
          document.querySelector<HTMLElement>('.dialog button')
        )?.focus();
      }
    });
  }

  protected openValuation(trigger?: EventTarget | null): void {
    this.resetValuationForm();
    this.historyActionError.set('');
    this.openDialog('valuation', trigger);
  }

  protected openCustomEvent(trigger?: EventTarget | null): void {
    this.resetCustomEventForm();
    this.historyActionError.set('');
    this.openDialog('event', trigger);
  }

  protected openDisposition(kind: Disposition['kind'], trigger?: EventTarget | null): void {
    this.resetDispositionForm();
    this.dispositionKind = kind;
    this.historyActionError.set('');
    this.openDialog('disposition', trigger);
  }

  protected openRemove(trigger?: EventTarget | null): void {
    const item = this.item();
    if (!item || item.lifecycle_status !== 'owned' || item.deleted_at || this.editing()) return;
    this.removeStep.set('choice');
    this.historyActionError.set('');
    this.openDialog('remove', trigger);
  }

  protected chooseRemovalOutcome(): void {
    this.removeStep.set('outcome');
    this.focusRemoveControl('[data-remove-outcome-first]');
  }

  protected chooseMistakenEntry(): void {
    this.removeStep.set('mistake');
    this.focusRemoveControl('[data-remove-confirm]');
  }

  protected resetRemoveChoice(): void {
    const prior = this.removeStep();
    this.removeStep.set('choice');
    this.historyActionError.set('');
    this.focusRemoveControl(
      prior === 'mistake' ? '[data-remove-mistake-choice]' : '[data-remove-outcome-choice]',
    );
  }

  private focusRemoveControl(selector: string): void {
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    setTimeout(() => {
      if (this.isCurrentEpisode(itemId, generation) && this.dialog() === 'remove') {
        document.querySelector<HTMLElement>(`.dialog ${selector}`)?.focus();
      }
    });
  }

  protected openVoidDisposition(trigger?: EventTarget | null): void {
    this.dispositionVoidReason = '';
    this.historyActionError.set('');
    this.openDialog('void-disposition', trigger);
  }

  protected closeDialog(): void {
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    const closing = this.dialog();
    this.dialog.set(null);
    if (closing === 'valuation') this.resetValuationForm();
    if (closing === 'event') this.resetCustomEventForm();
    if (closing === 'disposition') this.resetDispositionForm();
    if (closing === 'void-disposition') this.dispositionVoidReason = '';
    this.historyActionError.set('');
    const target = this.dialogReturnFocus;
    this.dialogReturnFocus = null;
    setTimeout(() => {
      if (this.isCurrentEpisode(itemId, generation)) {
        (target?.isConnected
          ? target
          : this.document.getElementById('item-action-trigger')
        )?.focus();
      }
    });
  }

  protected openPhotoManagement(trigger?: EventTarget | null): void {
    this.dialogReturnFocus =
      trigger instanceof HTMLElement
        ? trigger
        : trigger !== null && document.activeElement instanceof HTMLElement
          ? document.activeElement
          : null;
    this.photoManagement.set(true);
    this.loadPublicPhotos({ keepDraft: this.publicPhotoDirty() });
  }

  protected closePhotoManagement(): void {
    if (this.mediaDialogBusy()) return;
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    this.photoManagement.set(false);
    this.clearMediaFeedback();
    const target = this.dialogReturnFocus;
    this.dialogReturnFocus = null;
    setTimeout(() => {
      if (this.isCurrentEpisode(itemId, generation)) {
        (target?.isConnected && target !== this.document.body
          ? target
          : [...this.document.querySelectorAll<HTMLElement>('[data-photo-manager-trigger]')].find(
              (control) => control.getClientRects().length && !control.hasAttribute('disabled'),
            )
        )?.focus();
      }
    });
  }

  protected loadPublicPhotos({
    keepDraft = false,
    removedId,
  }: { keepDraft?: boolean; removedId?: string } = {}): void {
    const item = this.item();
    if (
      !item ||
      this.workspace.demo ||
      item.deleted_at ||
      item.archived_at ||
      !this.api.getItemPublicPhotos
    )
      return;
    const generation = this.itemEpisodeGeneration;
    const request = ++this.publicPhotoLoadGeneration;
    const previousCollectionId = this.publicPhotoState()?.collection_id;
    this.publicPhotoLoading.set(true);
    this.publicPhotoError.set('');
    this.api
      .getItemPublicPhotos(item.id)
      .pipe(
        finalize(() => {
          if (
            this.isCurrentEpisode(item.id, generation) &&
            request === this.publicPhotoLoadGeneration
          )
            this.publicPhotoLoading.set(false);
        }),
      )
      .subscribe({
        next: (state) => {
          if (
            !this.isCurrentEpisode(item.id, generation) ||
            request !== this.publicPhotoLoadGeneration
          )
            return;
          this.publicPhotoConflict.set(false);
          if (keepDraft && previousCollectionId === state.collection_id) {
            this.publicPhotoState.set(state);
            const eligible = this.publicPhotoIds().filter((id) => id !== removedId);
            this.publicPhotoIds.set(eligible);
            if (!eligible.includes(this.publicPhotoCover() ?? '')) {
              this.publicPhotoCover.set(eligible[0] ?? null);
            }
          } else {
            this.adoptPublicPhotoState(state);
            if (keepDraft && previousCollectionId && previousCollectionId !== state.collection_id) {
              this.publicPhotoError.set(
                $localize`:@@publicPhotoCollectionChanged:This model is now in another collection. Choose the photos again for that collection.`,
              );
            }
          }
        },
        error: () => {
          if (
            !this.isCurrentEpisode(item.id, generation) ||
            request !== this.publicPhotoLoadGeneration
          )
            return;
          this.publicPhotoError.set(
            $localize`:@@publicPhotoLoadError:Could not load the public photo selection.`,
          );
        },
      });
  }

  private adoptPublicPhotoState(state: ItemPublicPhotosState): void {
    this.publicPhotoState.set(state);
    this.publicPhotoIds.set(state.selected_media_ids);
    this.publicPhotoCover.set(state.cover_media_id);
  }

  protected togglePublicPhoto(row: ItemMedia, checked: boolean): void {
    if (row.processing_status !== 'ready' || this.publicPhotoPending()) return;
    const ids = this.publicPhotoIds().filter((id) => id !== row.id);
    if (checked) ids.push(row.id);
    this.publicPhotoIds.set(ids);
    if (!ids.includes(this.publicPhotoCover() ?? '')) this.publicPhotoCover.set(ids[0] ?? null);
    this.publicPhotoStatus.set('');
  }

  protected choosePublicPhotoCover(row: ItemMedia): void {
    if (this.publicPhotoPending() || !this.publicPhotoIds().includes(row.id)) return;
    this.publicPhotoCover.set(row.id);
    this.publicPhotoStatus.set('');
  }

  protected savePublicPhotos(): Promise<boolean> | false {
    const item = this.item();
    const state = this.publicPhotoState();
    if (
      !item ||
      !state ||
      !this.publicPhotoDirty() ||
      this.publicPhotoLoading() ||
      this.mediaDialogBusy() ||
      this.publicPhotoConflict()
    )
      return false;
    this.publicPhotoError.set('');
    this.publicPhotoStatus.set('');
    return this.persistItemDraft(
      item.id,
      this.publicPhotoPending,
      this.api.setItemPublicPhotos(item.id, state, this.publicPhotoIds(), this.publicPhotoCover()),
      (saved) => {
        this.adoptPublicPhotoState(saved);
        this.publicPhotoStatus.set($localize`:@@publicPhotoSaved:Public photo selection saved.`);
      },
      (error: unknown) => {
        const conflict =
          error instanceof HttpErrorResponse && (error.status === 409 || error.status === 422);
        this.publicPhotoConflict.set(conflict);
        this.publicPhotoError.set(
          conflict
            ? $localize`:@@publicPhotoConflict:The model or its photos changed. Refresh the selection before saving.`
            : $localize`:@@publicPhotoSaveError:Could not save your selection. Your choices are still here.`,
        );
      },
    );
  }

  protected refreshPublicPhotoSelection(): void {
    const item = this.item();
    if (!item) return;
    this.refreshMedia(item.id);
    this.loadPublicPhotos({ keepDraft: this.publicPhotoDirty() });
  }

  protected publicPhotoControlLabel(row: ItemMedia, field: 'selected' | 'cover'): string {
    const index = this.photoIndex(row);
    return field === 'selected'
      ? $localize`:@@publicPhotoSelectedControl:Show photo ${index}:PHOTO_INDEX: publicly`
      : $localize`:@@publicPhotoCoverControl:Use photo ${index}:PHOTO_INDEX: as the public cover`;
  }

  @HostListener('document:keydown.escape')
  protected closeTransientUi(): void {
    if (this.unsavedDialogOpen()) {
      this.stayOnItem();
      return;
    }
    if (this.dialog()) {
      if (!this.historyActionPending()) this.closeDialog();
      return;
    }
    if (this.photoManagement()) {
      if (!this.mediaDialogBusy()) this.closePhotoManagement();
      return;
    }
    if (this.actionMenuOpen()) {
      this.actionMenuOpen.set(false);
      this.focusItemControl('item-action-trigger');
    } else if (this.catalogueSearchOpen()) {
      this.cancelCatalogueSearch();
    }
  }

  protected toggleActionMenu(): void {
    const opening = !this.actionMenuOpen();
    this.actionMenuOpen.set(opening);
    if (opening) {
      const itemId = this.routeItemId;
      const generation = this.itemEpisodeGeneration;
      setTimeout(() => {
        if (this.isCurrentEpisode(itemId, generation)) {
          document
            .querySelector<HTMLElement>('#item-action-disclosure button:not(:disabled)')
            ?.focus();
        }
      });
    }
  }

  protected restore(): void {
    const item = this.item();
    if (!item || this.historyActionPending()) return;
    const generation = this.itemEpisodeGeneration;
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    this.api
      .restoreItem(item)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.adoptAuthoritativeItem(updated);
          this.loadHistory(updated.id);
        },
        error: (reason) => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set(this.removalError(reason, true));
          }
        },
      });
  }

  protected recoveryAvailable(item: CollectionItem): boolean {
    return !!item.purge_after && Date.parse(item.purge_after) > Date.now();
  }

  private loadCollectionData(item: CollectionItem): void {
    const generation = this.itemEpisodeGeneration;
    this.collectionDataLoading.set(true);
    this.collectionDataError.set(false);
    forkJoin({
      categories: this.api.listCategories(item.collection_id),
      definitions: this.api.listDefinitions(item.collection_id),
      values: this.api.getValues(item.id),
    })
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.collectionDataLoading.set(false);
        }),
      )
      .subscribe({
        next: ({ categories, definitions, values }) => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.categories.set(categories);
          this.definitions.set(definitions);
          this.applyCharacteristicValues(values, !this.editing());
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) this.collectionDataError.set(true);
        },
      });
  }

  protected setValue(definitionId: string, value: unknown): void {
    this.values.update((values) => ({ ...values, [definitionId]: value }));
  }

  protected toggleMulti(definitionId: string, option: string, checked: boolean): void {
    const current = this.values()[definitionId];
    const values = Array.isArray(current)
      ? current.filter((value): value is string => typeof value === 'string')
      : [];
    this.setValue(
      definitionId,
      checked ? [...new Set([...values, option])] : values.filter((value) => value !== option),
    );
  }

  protected multiChecked(definitionId: string, option: string): boolean {
    const value = this.values()[definitionId];
    return Array.isArray(value) && value.includes(option);
  }

  private clearAddedNotice(itemId: string): void {
    const snapshot = this.route.snapshot;
    const query = snapshot.queryParamMap;
    if (
      snapshot.paramMap.get('itemId') !== itemId ||
      query.get('remove') === '1' ||
      this.router.currentNavigation() ||
      (query.get('added') !== '1' && query.get('firstSuccess') !== '1')
    ) {
      return;
    }
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { added: null, firstSuccess: null },
      queryParamsHandling: 'merge',
      preserveFragment: true,
      replaceUrl: true,
    });
  }

  protected saveOverview(): Promise<boolean> | false {
    const item = this.item();
    const draft = this.draft();
    if (!item || !draft || this.saving()) return false;
    const editSession = this.editSession;
    const production_date = this.historicalDate(
      this.productionPrecision,
      this.productionStart,
      this.productionEnd,
      this.productionDisplay,
    );
    if (this.productionPrecision && !production_date) {
      this.error.set(
        $localize`:@@productionDateValidation:Complete the production date for the selected precision.`,
      );
      if (!this.unsavedDialogOpen()) this.focusEditorControl('productionStart');
      return false;
    }
    if (!draft.name.trim()) {
      this.error.set($localize`:@@itemNameValidation:Enter an item name.`);
      if (!this.unsavedDialogOpen()) this.focusEditorControl('name');
      return false;
    }
    const submittedSnapshot = this.overviewSnapshot();
    this.clearMessages();
    return this.persistItemDraft(
      item.id,
      this.saving,
      this.api.updateItem(item.id, {
        name: draft.name,
        vehicle_type: draft.vehicle_type,
        prototype_brand: draft.prototype_brand,
        prototype_model: draft.prototype_model,
        model_manufacturer: draft.model_manufacturer,
        model_number: draft.model_number,
        issue_number: draft.issue_number,
        article_number: draft.article_number,
        series: draft.series,
        scale: draft.scale,
        colour: draft.colour,
        colour_hex: draft.colour_hex,
        production_date,
        condition: draft.condition,
        category_id: draft.category_id,
        description: draft.description,
        private_notes: draft.private_notes,
      }),
      (updated) => {
        const hasNewerDraft = this.overviewSnapshot() !== submittedSnapshot;
        const newerDraft = this.draft();
        const newerProduction = {
          precision: this.productionPrecision,
          start: this.productionStart,
          end: this.productionEnd,
          display: this.productionDisplay,
        };
        this.item.set(updated);
        const savedProduction = {
          precision: updated.production_date?.precision ?? '',
          start: updated.production_date?.start ?? '',
          end: updated.production_date?.end ?? '',
          display: updated.production_date?.display_text ?? '',
        };
        this.overviewBaseline = this.overviewSnapshotFor(updated, savedProduction);
        if (hasNewerDraft && newerDraft) {
          Object.assign(newerDraft, this.mergeOverviewDraft(updated, newerDraft));
          this.productionPrecision = newerProduction.precision;
          this.productionStart = newerProduction.start;
          this.productionEnd = newerProduction.end;
          this.productionDisplay = newerProduction.display;
        } else {
          this.draft.set(structuredClone(updated));
          this.productionPrecision = savedProduction.precision;
          this.productionStart = savedProduction.start;
          this.productionEnd = savedProduction.end;
          this.productionDisplay = savedProduction.display;
        }
        this.showSaved($localize`:@@overviewSaved:Overview saved.`);
        this.finishMenuEdit('overview', editSession);
        this.clearAddedNotice(item.id);
      },
      (reason: unknown) => {
        this.error.set(
          this.validationMessage(reason, $localize`:@@overviewSaveError:Could not save overview.`),
        );
      },
    );
  }

  protected saveCharacteristics(): Promise<boolean> | false {
    const item = this.item();
    if (!item || this.characteristicsPending()) return false;
    const values: CharacteristicValue[] = this.definitions()
      .filter((definition) => definition.is_active)
      .filter((definition) => {
        const value = this.values()[definition.id];
        return (
          value !== null &&
          value !== undefined &&
          value !== '' &&
          (!Array.isArray(value) || value.length > 0)
        );
      })
      .map((definition) => {
        const existing = this.values()[definition.id];
        return {
          definition_id: definition.id,
          value:
            definition.value_type === 'date' && typeof existing === 'string'
              ? this.historicalDate('exact_day', existing, '', '')
              : existing,
        };
      });
    const submittedSnapshot = this.characteristicsSnapshot();
    this.characteristicsError.set('');
    return this.persistItemDraft(
      item.id,
      this.characteristicsPending,
      this.api.putValues(item.id, values),
      (rows) => {
        const hasNewerDraft = this.characteristicsSnapshot() !== submittedSnapshot;
        const authoritative = Object.fromEntries(rows.map((row) => [row.definition_id, row.value]));
        this.applyCharacteristicValues(rows, !hasNewerDraft);
        this.characteristicsBaseline = stableSnapshot(authoritative);
        this.showSaved($localize`:@@characteristicsSaved:Characteristics saved.`);
      },
      () => {
        this.characteristicsError.set(
          $localize`:@@characteristicsSaveError:Could not save characteristics.`,
        );
      },
    );
  }

  protected saveAcquisition(): Promise<boolean> | false {
    const item = this.item();
    if (!item || this.acquisitionPending()) return false;
    const editSession = this.editSession;
    const date = this.historicalDate(
      this.acquisitionPrecision,
      this.acquisitionStart,
      this.acquisitionEnd,
      this.acquisitionDisplay,
    );
    if ((this.acquisitionStart || this.acquisitionDisplay) && !date) {
      this.acquisitionError.set(
        $localize`:@@acquisitionDateValidation:Complete the acquisition date.`,
      );
      return false;
    }
    if (Boolean(this.acquisitionPrice) !== Boolean(this.acquisitionCurrency.trim())) {
      this.acquisitionError.set(
        $localize`:@@moneyCurrencyValidation:Enter a three-letter currency for the amount.`,
      );
      return false;
    }
    if (this.acquisitionCurrency && !/^[A-Za-z]{3}$/.test(this.acquisitionCurrency.trim())) {
      this.acquisitionError.set(
        $localize`:@@moneyCurrencyValidation:Enter a three-letter currency for the amount.`,
      );
      return false;
    }
    this.acquisitionError.set('');
    const input: AcquisitionInput = {
      acquisition_type: this.acquisitionType,
      date,
      seller_name: this.acquisitionSeller || null,
      source: this.acquisitionSource || null,
      price: this.acquisitionPrice || null,
      currency: this.acquisitionPrice ? this.acquisitionCurrency : null,
      notes: this.acquisitionNotes || null,
    };
    const submittedSnapshot = this.acquisitionSnapshot();
    return this.persistItemDraft(
      item.id,
      this.acquisitionPending,
      this.api.putAcquisition(item.id, input),
      (row) => {
        const hasNewerDraft = this.acquisitionSnapshot() !== submittedSnapshot;
        const newerDraft = this.acquisitionDraftState();
        this.acquisition.set(row);
        this.applyAcquisitionDraft(row);
        this.acquisitionBaseline = this.acquisitionSnapshot();
        if (hasNewerDraft) this.restoreAcquisitionDraft(newerDraft);
        this.loadTimeline(item.id);
        this.showSaved($localize`:@@acquisitionSaved:Acquisition saved.`);
        this.finishMenuEdit('acquisition', editSession);
      },
      (reason: unknown) => {
        this.acquisitionError.set(
          this.validationMessage(
            reason,
            $localize`:@@acquisitionSaveError:Could not save acquisition.`,
          ),
        );
      },
    );
  }

  protected savePackaging(): Promise<boolean> | false {
    const item = this.item();
    if (!item || this.packagingPending()) return false;
    const editSession = this.editSession;
    const acquiredDate = this.historicalDate(
      this.packagingPrecision,
      this.packagingStart,
      this.packagingEnd,
      this.packagingDisplay,
    );
    if ((this.packagingStart || this.packagingDisplay) && !acquiredDate) {
      this.packagingError.set(
        $localize`:@@packagingDateValidation:Complete the packaging acquisition date.`,
      );
      return false;
    }
    if (Boolean(this.packagingPrice) !== Boolean(this.packagingCurrency.trim())) {
      this.packagingError.set(
        $localize`:@@moneyCurrencyValidation:Enter a three-letter currency for the amount.`,
      );
      return false;
    }
    if (this.packagingCurrency && !/^[A-Za-z]{3}$/.test(this.packagingCurrency.trim())) {
      this.packagingError.set(
        $localize`:@@moneyCurrencyValidation:Enter a three-letter currency for the amount.`,
      );
      return false;
    }
    this.packagingError.set('');
    const input: PackagingInput = {
      presence: this.packagingPresence,
      kind: this.packagingPresence === 'present' ? this.packagingKind : 'unknown',
      condition: this.packagingPresence === 'present' ? this.packagingCondition : 'unknown',
      description: this.packagingDescription || null,
      acquired_date: acquiredDate,
      seller_name: this.packagingSeller || null,
      source: this.packagingSource || null,
      acquisition_price: this.packagingPrice || null,
      currency: this.packagingPrice ? this.packagingCurrency : null,
      notes: this.packagingNotes || null,
    };
    const submittedSnapshot = this.packagingSnapshot();
    const operation = this.packagingEditId
      ? this.api.correctPackaging(item.id, this.packagingEditId, input)
      : this.api.createPackaging(item.id, input);
    return this.persistItemDraft(
      item.id,
      this.packagingPending,
      operation,
      (row) => {
        const hasNewerDraft = this.packagingSnapshot() !== submittedSnapshot;
        const newerDraft = this.packagingDraftState();
        this.applyPackagingRecords([
          row,
          ...this.packagingRecords().filter((candidate) => candidate.id !== row.id),
        ]);
        this.resetPackagingForm();
        this.packagingBaseline = this.packagingSnapshot();
        if (hasNewerDraft) this.restorePackagingDraft(newerDraft);
        this.refreshPackaging(item.id);
        this.loadTimeline(item.id);
        this.showSaved($localize`:@@packagingSaved:Packaging history saved.`);
        this.finishMenuEdit('packaging', editSession);
      },
      (reason: unknown) => {
        this.packagingError.set(
          this.validationMessage(
            reason,
            $localize`:@@packagingSaveError:Could not save packaging.`,
          ),
        );
      },
    );
  }

  protected voidPackaging(row: PackagingRecord): void {
    const item = this.item();
    if (!item || row.voided_at || this.historyActionPending()) return;
    const reason = globalThis.prompt(
      $localize`:@@voidPackagingReason:Why should this packaging record be voided?`,
    );
    if (!reason?.trim()) return;
    const generation = this.itemEpisodeGeneration;
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    this.api
      .voidPackaging(item.id, row.id, reason.trim())
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.refreshPackaging(item.id);
          this.loadTimeline(item.id);
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set(
              $localize`:@@voidPackagingError:Could not void packaging record.`,
            );
          }
        },
      });
  }

  protected move(): void {
    const item = this.item();
    if (!item || this.holdingRolePending()) return;
    const generation = this.itemEpisodeGeneration;
    const role = item.holding_role === 'collection' ? 'duplicate' : 'collection';
    this.holdingRoleError.set('');
    this.holdingRolePending.set(true);
    this.api
      .setHoldingRole(item.id, role)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.holdingRolePending.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.adoptAuthoritativeItem(updated);
          this.actionMenuOpen.set(false);
          this.showSaved($localize`:@@holdingRoleSaved:Holding role updated.`);
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.holdingRoleError.set(
              $localize`:@@holdingRoleSaveError:Could not change the holding role. The item may no longer be owned.`,
            );
          }
        },
      });
  }

  protected moveLabel(): string {
    return this.item()?.holding_role === 'collection'
      ? $localize`:@@moveToDuplicates:Move to duplicates`
      : $localize`:@@moveToCollection:Move to collection`;
  }

  protected saveValuation(): void {
    const item = this.item();
    const valuationDate = this.historicalDate(
      this.valuationPrecision,
      this.valuationStart,
      this.valuationEnd,
      this.valuationDisplay,
    );
    if (
      !item ||
      this.historyActionPending() ||
      !valuationDate ||
      !this.valuationAmount ||
      !this.valuationCurrency.trim()
    )
      return;
    const generation = this.itemEpisodeGeneration;
    const input: Record<string, unknown> = {
      date: valuationDate,
      amount: this.valuationAmount,
      currency: this.valuationCurrency,
      source: this.valuationSource.trim() || null,
      notes: this.valuationNotes.trim() || null,
    };
    const request = this.valuationCorrectionId
      ? this.api.correctValuation(item.id, this.valuationCorrectionId, {
          ...input,
          reason: this.valuationCorrectionReason,
        })
      : this.api.addValuation(item.id, input);
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    request
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.resetValuationForm();
          this.loadHistory(item.id);
          this.closeDialog();
          this.showSaved($localize`:@@valuationSaved:Valuation saved.`);
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set($localize`:@@valuationSaveError:Could not save valuation.`);
          }
        },
      });
  }

  protected startValuationCorrection(valuation: Valuation): void {
    this.resetValuationForm();
    this.historyActionError.set('');
    this.valuationCorrectionId = valuation.id;
    this.valuationAmount = valuation.amount;
    this.valuationCurrency = valuation.currency;
    this.valuationSource = valuation.source ?? '';
    this.valuationNotes = valuation.notes ?? '';
    this.valuationPrecision = valuation.date.precision;
    this.valuationStart = valuation.date.start ?? '';
    this.valuationEnd = valuation.date.end ?? '';
    this.valuationDisplay = valuation.date.display_text ?? '';
    this.openDialog('valuation');
  }

  protected voidValuation(valuation: Valuation): void {
    const item = this.item();
    const reason = globalThis.prompt(
      $localize`:@@valuationVoidReason:Why is this valuation incorrect?`,
    );
    if (!item || !reason?.trim() || this.historyActionPending()) return;
    const generation = this.itemEpisodeGeneration;
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    this.api
      .voidValuation(item.id, valuation.id, reason.trim())
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (this.isCurrentEpisode(item.id, generation)) this.loadHistory(item.id);
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set($localize`:@@valuationVoidError:Could not void valuation.`);
          }
        },
      });
  }

  private resetValuationForm(): void {
    this.valuationAmount = '';
    this.valuationCurrency = '';
    this.valuationSource = '';
    this.valuationNotes = '';
    this.valuationPrecision = 'exact_day';
    this.valuationStart = '';
    this.valuationEnd = '';
    this.valuationDisplay = '';
    this.valuationCorrectionId = '';
    this.valuationCorrectionReason = '';
  }

  protected dispose(): void {
    const item = this.item();
    const occurred = this.historicalDate(
      this.dispositionPrecision,
      this.dispositionStart,
      this.dispositionEnd,
      this.dispositionDisplay,
    );
    if (!item || this.historyActionPending() || !occurred) return;
    const generation = this.itemEpisodeGeneration;
    const action = this.dispositionLabel(this.dispositionKind);
    if (!globalThis.confirm($localize`:@@dispositionConfirm:Confirm ${action}:action:?`)) return;
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    this.api
      .disposeItem(item.id, {
        kind: this.dispositionKind,
        date: occurred,
        amount:
          this.dispositionKind === 'sale' && this.dispositionAmount ? this.dispositionAmount : null,
        currency:
          this.dispositionKind === 'sale' && this.dispositionAmount
            ? this.dispositionCurrency
            : null,
        counterparty: this.dispositionCounterparty.trim() || null,
        channel: this.dispositionChannel.trim() || null,
        notes: this.dispositionNotes.trim() || null,
      })
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.reloadItem();
          this.closeDialog();
          this.showSaved(
            $localize`:@@dispositionSaved:Disposition recorded. The item remains in Former Items until you archive it.`,
          );
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set(
              $localize`:@@dispositionError:Could not record disposition.`,
            );
          }
        },
      });
  }

  protected voidActiveDisposition(disposition: Disposition): void {
    const item = this.item();
    if (!item || !this.dispositionVoidReason.trim() || this.historyActionPending()) return;
    if (
      !globalThis.confirm(
        $localize`:@@voidDispositionConfirm:Void this disposition and restore ownership?`,
      )
    )
      return;
    const generation = this.itemEpisodeGeneration;
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    this.api
      .voidDisposition(item.id, disposition.id, this.dispositionVoidReason.trim())
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.dispositionVoidReason = '';
          this.reloadItem();
          this.closeDialog();
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set(
              $localize`:@@voidDispositionError:Could not void disposition.`,
            );
          }
        },
      });
  }

  protected archive(): void {
    const item = this.item();
    if (
      !item ||
      this.historyActionPending() ||
      !globalThis.confirm($localize`:@@archiveConfirm:Archive this former item?`)
    )
      return;
    const generation = this.itemEpisodeGeneration;
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    this.api
      .archiveItem(item.id)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.adoptAuthoritativeItem(updated);
          this.actionMenuOpen.set(false);
          this.loadHistory(updated.id);
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set($localize`:@@itemArchiveError:Could not archive the item.`);
          }
        },
      });
  }

  protected unarchive(): void {
    const item = this.item();
    if (!item || this.historyActionPending()) return;
    const generation = this.itemEpisodeGeneration;
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    this.api
      .unarchiveItem(item.id)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.adoptAuthoritativeItem(updated);
          this.actionMenuOpen.set(false);
          this.loadHistory(updated.id);
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set(
              $localize`:@@itemUnarchiveError:Could not unarchive the item.`,
            );
          }
        },
      });
  }

  protected softDelete(): void {
    const item = this.item();
    if (!item || this.historyActionPending()) return;
    const message = $localize`:@@deleteRecoveryConfirm:Delete this archived item? It will move to Recently Deleted and can be restored for 30 days. It is not permanently deleted now.`;
    if (!globalThis.confirm(message)) return;
    const generation = this.itemEpisodeGeneration;
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    this.api
      .softDeleteItem(item, 'terminal_archive')
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (this.isCurrentEpisode(item.id, generation))
            void this.router.navigate(this.workspace.link('/collections'));
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set($localize`:@@itemDeleteError:Could not delete the item.`);
          }
        },
      });
  }

  protected confirmMistakenRemoval(): void {
    const item = this.item();
    if (
      !item ||
      item.lifecycle_status !== 'owned' ||
      item.archived_at ||
      item.deleted_at ||
      this.historyActionPending()
    )
      return;
    const generation = this.itemEpisodeGeneration;
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    this.api
      .softDeleteItem(item, 'mistaken_entry')
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.adoptAuthoritativeItem(updated);
          this.dialog.set(null);
          void this.router.navigate(this.workspace.link('/collections'), {
            queryParams: { collectionId: updated.collection_id, section: 'deleted' },
          });
        },
        error: (reason) => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set(this.removalError(reason, false));
          }
        },
      });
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
      ? $localize`:@@itemRestoreError:Could not restore the item.`
      : $localize`:@@itemDeleteError:Could not delete the item.`;
  }

  protected saveCustomEvent(): void {
    const item = this.item();
    const occurred = this.historicalDate(
      this.customEventPrecision,
      this.customEventStart,
      this.customEventEnd,
      this.customEventDisplay,
    );
    if (!item || this.historyActionPending() || !occurred) return;
    const generation = this.itemEpisodeGeneration;
    const input = {
      event_type: this.customEventType,
      date: occurred,
      title: this.customEventTitle.trim() || null,
      notes: this.customEventNotes.trim() || null,
    };
    const request = this.customEventEditId
      ? this.api.updateCustomEvent(item.id, this.customEventEditId, input)
      : this.api.createCustomEvent(item.id, input);
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    request
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (!this.isCurrentEpisode(item.id, generation)) return;
          this.resetCustomEventForm();
          this.loadHistory(item.id);
          this.closeDialog();
          this.showSaved($localize`:@@customEventSaved:History event saved.`);
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set(
              $localize`:@@customEventError:Could not save history event.`,
            );
          }
        },
      });
  }

  protected editCustomEvent(event: CustomEvent): void {
    this.resetCustomEventForm();
    this.historyActionError.set('');
    this.customEventEditId = event.id;
    this.customEventType = event.event_type;
    this.customEventPrecision = event.date.precision;
    this.customEventStart = event.date.start ?? '';
    this.customEventEnd = event.date.end ?? '';
    this.customEventDisplay = event.date.display_text ?? '';
    this.customEventTitle = event.title ?? '';
    this.customEventNotes = event.notes ?? '';
    this.openDialog('event');
  }

  protected deleteCustomEvent(event: CustomEvent): void {
    const item = this.item();
    if (
      !item ||
      this.historyActionPending() ||
      !globalThis.confirm($localize`:@@voidHistoryConfirm:Void this custom history event?`)
    )
      return;
    const generation = this.itemEpisodeGeneration;
    this.historyActionError.set('');
    this.historyActionPending.set(true);
    this.api
      .deleteCustomEvent(item.id, event.id)
      .pipe(
        finalize(() => {
          if (this.isCurrentEpisode(item.id, generation)) this.historyActionPending.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (this.isCurrentEpisode(item.id, generation)) this.loadHistory(item.id);
        },
        error: () => {
          if (this.isCurrentEpisode(item.id, generation)) {
            this.historyActionError.set(
              $localize`:@@customEventVoidError:Could not void history event.`,
            );
          }
        },
      });
  }

  private resetCustomEventForm(): void {
    this.customEventEditId = '';
    this.customEventType = 'note';
    this.customEventPrecision = 'exact_day';
    this.customEventStart = '';
    this.customEventEnd = '';
    this.customEventDisplay = '';
    this.customEventTitle = '';
    this.customEventNotes = '';
  }

  private resetDispositionForm(): void {
    this.dispositionPrecision = 'exact_day';
    this.dispositionStart = '';
    this.dispositionEnd = '';
    this.dispositionDisplay = '';
    this.dispositionAmount = '';
    this.dispositionCurrency = '';
    this.dispositionCounterparty = '';
    this.dispositionChannel = '';
    this.dispositionNotes = '';
  }

  protected dispositionLabel(kind: string): string {
    const labels: Record<string, string> = {
      sale: $localize`:@@dispositionSale:Sale`,
      exchange: $localize`:@@dispositionExchange:Exchange`,
      gift: $localize`:@@dispositionGift:Gift`,
      lost: $localize`:@@dispositionLost:Loss`,
      disposed: $localize`:@@dispositionDisposed:Disposed`,
      other: $localize`:@@dispositionOther:Other disposition`,
    };
    return labels[kind] ?? $localize`:@@unknownValue:Unknown value`;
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

  protected holdingRoleLabel(value: string): string {
    const labels: Record<string, string> = {
      collection: $localize`:@@currentCollection:Collection`,
      duplicate: $localize`:@@duplicates:Duplicates`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected hasExceptionalState(item: CollectionItem): boolean {
    return (
      item.lifecycle_status !== 'owned' ||
      item.holding_role === 'duplicate' ||
      Boolean(item.archived_at || item.deleted_at)
    );
  }

  protected colourStyle(value: string | null, explicitHex: string | null = null): string {
    return colourSwatch(value, explicitHex);
  }

  protected setColourHex(value: string): void {
    this.draft.update((draft) => (draft ? { ...draft, colour_hex: value.toUpperCase() } : draft));
  }

  protected resetColourHex(): void {
    this.draft.update((draft) => (draft ? { ...draft, colour_hex: null } : draft));
    this.focusItemControl('item-colour-shade');
  }

  protected hasRecordedCharacteristics(): boolean {
    return this.definitions().some((definition) => this.characteristicValue(definition) !== '');
  }

  protected conditionLabel(value: string | null): string {
    if (!value) return '';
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

  protected packagingKindLabel(value: PackagingRecord['kind']): string {
    const labels: Record<PackagingRecord['kind'], string> = {
      original: $localize`:@@packagingKindOriginal:Original`,
      replacement: $localize`:@@packagingKindReplacement:Replacement`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
    };
    return labels[value];
  }

  protected packagingConditionLabel(value: PackagingRecord['condition']): string {
    const labels: Record<PackagingRecord['condition'], string> = {
      normal: $localize`:@@packagingConditionNormal:Normal`,
      damaged: $localize`:@@packagingConditionDamaged:Damaged`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
    };
    return labels[value];
  }

  protected characteristicDateInput(definitionId: string): string {
    const value = this.values()[definitionId];
    if (typeof value === 'string') return value;
    if (
      value &&
      typeof value === 'object' &&
      'precision' in value &&
      value.precision === 'exact_day' &&
      'start' in value
    ) {
      return typeof value.start === 'string' ? value.start : '';
    }
    return '';
  }

  protected characteristicHistoricalDate(definitionId: string): string {
    const value = this.values()[definitionId];
    return value &&
      typeof value === 'object' &&
      'precision' in value &&
      value.precision !== 'exact_day'
      ? this.dateLabel(value as HistoricalDate)
      : '';
  }

  protected characteristicValue(definition: CharacteristicDefinition): string {
    const value = this.values()[definition.id];
    if (value === true) return $localize`:@@yes:Yes`;
    if (value === false) return $localize`:@@no:No`;
    if (Array.isArray(value)) return value.join(', ');
    if (value && typeof value === 'object' && 'precision' in value) {
      return this.dateLabel(value as HistoricalDate);
    }
    return value === undefined || value === null ? '' : String(value);
  }

  protected hasAdvancedFields(item: CollectionItem): boolean {
    return Boolean(
      item.prototype_brand || item.prototype_model || item.series || item.vehicle_type,
    );
  }

  protected hasSecondaryInformation(item: CollectionItem): boolean {
    return Boolean(
      this.hasAdvancedFields(item) || this.hasRecordedCharacteristics() || this.timeline().length,
    );
  }

  protected collectionSection(item: CollectionItem): string {
    if (item.deleted_at) return 'deleted';
    if (item.archived_at) return 'archive';
    if (item.lifecycle_status !== 'owned') return 'former';
    return item.holding_role === 'duplicate' ? 'duplicate' : 'collection';
  }

  protected acquisitionFor(entry: TimelineEntry): AcquisitionRecord | null {
    const row = this.acquisition();
    return row?.id === entry.source_id ? row : null;
  }

  protected packagingFor(entry: TimelineEntry): PackagingRecord | undefined {
    return this.packagingRecords().find((row) => row.id === entry.source_id);
  }

  protected valuationFor(entry: TimelineEntry): Valuation | undefined {
    return this.valuations().find((row) => row.id === entry.source_id);
  }

  protected dispositionFor(entry: TimelineEntry): Disposition | undefined {
    return this.dispositions().find((row) => row.id === entry.source_id);
  }

  protected customEventFor(entry: TimelineEntry): CustomEvent | undefined {
    return this.customEvents().find((row) => row.id === entry.source_id);
  }

  protected timelineKindLabel(kind: TimelineEntry['kind']): string {
    const labels: Record<TimelineEntry['kind'], string> = {
      acquisition: $localize`:@@timelineAcquisition:Acquisition`,
      packaging: $localize`:@@timelinePackaging:Packaging`,
      valuation: $localize`:@@timelineValuation:Valuation`,
      disposition: $localize`:@@timelineDisposition:Disposition`,
      custom_event: $localize`:@@timelineCustomEvent:Collector event`,
    };
    return labels[kind];
  }

  protected timelineEventLabel(entry: TimelineEntry): string {
    if (entry.kind === 'disposition') return this.dispositionLabel(entry.event_type);
    if (entry.kind === 'custom_event') return this.customEventTypeLabel(entry.event_type);
    if (entry.kind === 'acquisition') return this.acquisitionTypeLabel(entry.event_type);
    if (entry.kind === 'packaging') return this.packagingPresenceLabel(entry.event_type);
    return $localize`:@@timelineValuation:Valuation`;
  }

  protected acquisitionTypeLabel(value: string): string {
    const labels: Record<string, string> = {
      purchase: $localize`:@@acquisitionPurchase:Purchase`,
      gift: $localize`:@@acquisitionGift:Gift`,
      exchange: $localize`:@@acquisitionExchange:Exchange`,
      inheritance: $localize`:@@acquisitionInheritance:Inheritance`,
      other: $localize`:@@acquisitionOther:Other`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  private packagingPresenceLabel(value: string): string {
    const labels: Record<string, string> = {
      present: $localize`:@@packagingPresent:Present`,
      none: $localize`:@@packagingNone:None`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  private customEventTypeLabel(value: string): string {
    const labels: Record<string, string> = {
      restoration: $localize`:@@eventRestoration:Restoration`,
      repair: $localize`:@@eventRepair:Repair`,
      defect: $localize`:@@eventDefect:Defect discovered`,
      replaced_part: $localize`:@@eventReplacedPart:Part replaced`,
      provenance: $localize`:@@eventProvenance:Provenance note`,
      note: $localize`:@@eventNote:Collector note`,
      other: $localize`:@@eventOther:Other`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected timelineEntryIsCurrent(entry: TimelineEntry): boolean {
    if (entry.kind === 'packaging') return Boolean(this.packagingFor(entry)?.is_current);
    if (entry.kind === 'valuation') return Boolean(this.valuationFor(entry)?.is_current);
    if (entry.kind === 'disposition') return this.activeDisposition()?.id === entry.source_id;
    return false;
  }

  protected valuationCorrectionLabel(valuation: Valuation): string {
    if (valuation.supersedes_valuation_id) {
      return $localize`:@@correctsEarlierValuation:Corrects an earlier valuation`;
    }
    if (this.valuations().some((row) => row.supersedes_valuation_id === valuation.id)) {
      return $localize`:@@correctedByLaterValuation:Corrected by a later valuation`;
    }
    return '';
  }

  protected dispositionCorrectionLabel(disposition: Disposition): string {
    if (disposition.correction_of_id) {
      return $localize`:@@correctsEarlierDisposition:Corrects an earlier disposition`;
    }
    if (this.dispositions().some((row) => row.correction_of_id === disposition.id)) {
      return $localize`:@@correctedByLaterDisposition:Corrected by a later disposition`;
    }
    return '';
  }

  protected eventTypeLabel(value: string): string {
    const labels: Record<string, string> = {
      purchase: $localize`:@@acquisitionPurchase:Purchase`,
      inheritance: $localize`:@@acquisitionInheritance:Inheritance`,
      present: $localize`:@@packagingPresent:Present`,
      none: $localize`:@@packagingNone:None`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
      valuation: $localize`:@@timelineValuation:Valuation`,
      sale: $localize`:@@dispositionSale:Sale`,
      exchange: $localize`:@@dispositionExchange:Exchange`,
      gift: $localize`:@@dispositionGift:Gift`,
      lost: $localize`:@@dispositionLost:Loss`,
      disposed: $localize`:@@dispositionDisposed:Disposed`,
      restoration: $localize`:@@eventRestoration:Restoration`,
      repair: $localize`:@@eventRepair:Repair`,
      defect: $localize`:@@eventDefect:Defect discovered`,
      replaced_part: $localize`:@@eventReplacedPart:Part replaced`,
      provenance: $localize`:@@eventProvenance:Provenance note`,
      note: $localize`:@@eventNote:Collector note`,
      other: $localize`:@@eventOther:Other`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected statusLabel(value: string): string {
    const labels: Record<string, string> = {
      voided: $localize`:@@voided:Voided`,
      superseded: $localize`:@@superseded:Superseded`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected valuationStatusLabel(valuation: Valuation): string {
    const superseded = this.valuations().some(
      (candidate) => candidate.supersedes_valuation_id === valuation.id,
    );
    return this.statusLabel(superseded ? 'superseded' : 'voided');
  }

  protected dateLabel(value: HistoricalDate | null): string {
    return this.display.historicalDate(value);
  }

  protected money(amount: string | null, currency: string | null): string {
    return this.display.money(amount, currency);
  }

  private historicalDate(
    precision: string,
    start: string,
    end: string,
    displayText: string,
  ): HistoricalDate | null {
    if (!precision || (precision !== 'unknown' && !start)) return null;
    if (precision === 'range' && !end) return null;
    if (precision === 'approximate' && !displayText.trim()) return null;
    if (precision === 'month') {
      const parsed = new Date(`${start}T00:00:00Z`);
      if (Number.isNaN(parsed.getTime())) return null;
      const year = parsed.getUTCFullYear();
      const month = parsed.getUTCMonth();
      const first = `${year}-${String(month + 1).padStart(2, '0')}-01`;
      const lastDay = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
      const last = `${year}-${String(month + 1).padStart(2, '0')}-${String(lastDay).padStart(2, '0')}`;
      return {
        precision: 'month',
        start: first,
        end: last,
        display_text: displayText.trim() || `${year}-${String(month + 1).padStart(2, '0')}`,
      };
    }
    if (precision === 'year') {
      const year = Number(start.slice(0, 4));
      if (!Number.isInteger(year) || year < 1 || year > 9999) return null;
      return {
        precision: 'year',
        start: `${String(year).padStart(4, '0')}-01-01`,
        end: `${String(year).padStart(4, '0')}-12-31`,
        display_text: displayText.trim() || String(year),
      };
    }
    return {
      precision: precision as HistoricalDate['precision'],
      start: precision === 'unknown' ? null : start,
      end: precision === 'unknown' || precision === 'exact_day' ? null : end || null,
      display_text: displayText || null,
    };
  }

  private clearMessages(): void {
    this.saved.set('');
    this.error.set('');
    if (this.messageTimer) clearTimeout(this.messageTimer);
  }

  private focusEditorControl(name: string): void {
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    setTimeout(() => {
      if (this.isCurrentEpisode(itemId, generation)) {
        document.querySelector<HTMLElement>(`[name="${name}"]`)?.focus();
      }
    });
  }

  private clearSectionMessages(): void {
    this.acquisitionError.set('');
    this.packagingError.set('');
    this.characteristicsError.set('');
    this.holdingRoleError.set('');
  }

  private showSaved(message: string): void {
    const itemId = this.routeItemId;
    const generation = this.itemEpisodeGeneration;
    this.clearMessages();
    this.saved.set(message);
    this.messageTimer = setTimeout(() => {
      if (this.isCurrentEpisode(itemId, generation)) this.saved.set('');
    }, 3500);
  }

  private validationMessage(reason: unknown, fallback: string): string {
    if (!(reason instanceof HttpErrorResponse) || reason.status !== 422) return fallback;
    const details = Array.isArray(reason.error?.detail) ? reason.error.detail : [];
    const field = details[0]?.loc?.at?.(-1);
    const fields: Record<string, string> = {
      name: $localize`:@@itemNameValidation:Enter an item name.`,
      production_date: $localize`:@@productionDateValidation:Complete the production date for the selected precision.`,
      date: $localize`:@@dateSectionValidation:Complete the date for the selected precision.`,
      currency: $localize`:@@moneyCurrencyValidation:Enter a three-letter currency for the amount.`,
      category_id: $localize`:@@categoryValidation:Choose a valid category from this collection.`,
      price: $localize`:@@moneyAmountValidation:Enter a non-negative amount with no more than four decimal places.`,
      acquisition_price: $localize`:@@moneyAmountValidation:Enter a non-negative amount with no more than four decimal places.`,
      seller_name: $localize`:@@sellerValidation:Check the seller name and its length.`,
      source: $localize`:@@sourceValidation:Check the source and its length.`,
      presence: $localize`:@@packagingDimensionsValidation:Choose a valid packaging presence, kind and condition combination.`,
      kind: $localize`:@@packagingDimensionsValidation:Choose a valid packaging presence, kind and condition combination.`,
      condition: $localize`:@@conditionValidation:Choose a valid condition.`,
      vehicle_type: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      prototype_brand: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      prototype_model: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      model_manufacturer: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      model_number: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      issue_number: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      article_number: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      series: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      scale: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      colour: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      colour_hex: $localize`:@@invalidColourShade:Choose a valid visual shade.`,
      description: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      private_notes: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
      notes: $localize`:@@boundedTextValidation:One or more fields exceed the supported length.`,
    };
    return typeof field === 'string' && fields[field] ? fields[field] : fallback;
  }
}
