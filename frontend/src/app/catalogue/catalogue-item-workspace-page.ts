import { CommonModule } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import {
  afterNextRender,
  Component,
  HostListener,
  computed,
  ElementRef,
  inject,
  Injector,
  LOCALE_ID,
  OnDestroy,
  OnInit,
  signal,
  ViewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  catchError,
  combineLatest,
  distinctUntilChanged,
  finalize,
  firstValueFrom,
  forkJoin,
  map,
  of,
  Subscription,
  throwError,
} from 'rxjs';

import { AuthService } from '../core/auth.service';
import { canAdministerSite } from '../core/catalogue-access';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import {
  authoringDisplayName,
  AuthoringInput,
  AuthoringRecord,
  CatalogueAuthoringService,
  CataloguePresentationGroup,
  CatalogueRecordStatus,
} from '../core/catalogue-authoring.service';
import {
  CatalogueIllustrationItemPublication,
  CatalogueIllustrationItemPublicationState,
  CatalogueIllustrationMediaHistoryEntry,
  CatalogueIllustrationReviewDetail,
  CatalogueMediaContentKind,
  CatalogueMediaDeclaration,
  CatalogueMediaPrototypeGranularity,
  CatalogueQuickPublishIntent,
  CatalogueMediaRightsBasis,
  CatalogueMediaService,
  CatalogueMediaStatus,
  CatalogueMediaSubmission,
  CatalogueMediaSubmissionRightsBasis,
} from '../core/catalogue-media.service';
import {
  CatalogueBrand,
  CatalogueItemReference,
  CatalogueScale,
  CatalogueService,
  SARATOV_HISTORICAL_LINEAGE_GROUP,
} from '../core/catalogue.service';
import {
  CatalogueTimelinePage,
  CatalogueTimelineService,
} from '../core/catalogue-timeline.service';
import { CataloguePreview, catalogueViewerUrl } from '../ui/catalogue-preview';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';
import { InfoDisclosure } from '../ui/info-disclosure';
import { PhotoViewer, PhotoViewerImage } from '../ui/photo-viewer';
import { SearchablePicker, SearchablePickerOption } from '../ui/searchable-picker';
import {
  catalogueEditorDestination,
  catalogueEditorReturnTree,
  EditorLeaveState,
  EditorUnsavedChangesDialog,
  safeCatalogueEditorReturn,
} from '../ui/editor-unsaved-changes';
import { CatalogueItemGroupMemberships } from './catalogue-item-group-memberships';
import { CatalogueTimelinePanel } from './catalogue-timeline-panel';

type WorkspaceAction =
  | 'save'
  | 'upload'
  | 'refresh'
  | 'approve'
  | 'recheck'
  | 'select'
  | 'suitability'
  | 'publish_record'
  | 'publish_image'
  | 'quick_publish'
  | 'replace'
  | 'none';

type UploadMode = 'candidate' | 'quick_publish';
type RecordLifecycleAction = 'archive' | 'delete';

interface WorkspaceRouteState {
  itemId: string;
  history: boolean;
  candidate: string;
  upload: boolean;
  returnUrl: string;
  edit: boolean;
  manufacturer: string;
  series: string;
  group: string;
}

const PROCESSING_STATUSES = new Set<CatalogueMediaStatus>([
  'awaiting_upload',
  'quarantined',
  'processing',
]);
const MAX_PROCESSING_POLLS = 18;

@Component({
  imports: [
    CataloguePreview,
    CatalogueItemGroupMemberships,
    EditorUnsavedChangesDialog,
    CatalogueMediaPlaceholder,
    CatalogueTimelinePanel,
    CommonModule,
    FormsModule,
    InfoDisclosure,
    PhotoViewer,
    RouterLink,
    SearchablePicker,
  ],
  selector: 'app-catalogue-item-workspace-page',
  styleUrl: './catalogue-item-workspace-page.scss',
  templateUrl: './catalogue-item-workspace-page.html',
})
export class CatalogueItemWorkspacePage implements OnInit, OnDestroy {
  private readonly auth = inject(AuthService);
  private readonly authoring = inject(CatalogueAuthoringService);
  private readonly catalogue = inject(CatalogueService);
  private readonly media = inject(CatalogueMediaService);
  private readonly timeline = inject(CatalogueTimelineService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly locale = inject(LOCALE_ID);

  protected readonly isOwner = computed(() => canAdministerSite(this.auth.user()));
  protected readonly loading = signal(true);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly record = signal<AuthoringRecord | null>(null);
  protected readonly review = signal<CatalogueIllustrationReviewDetail | null>(null);
  protected readonly publication = signal<CatalogueIllustrationItemPublication | null>(null);
  protected readonly publicItem = signal<CatalogueItemReference | null>(null);
  protected readonly candidate = signal<CatalogueMediaSubmission | null>(null);
  protected readonly quickIntent = signal<CatalogueQuickPublishIntent | null>(null);
  protected readonly initialTimeline = signal<CatalogueTimelinePage | null>(null);
  protected readonly tombstoneTimeline = signal<CatalogueTimelinePage | null>(null);
  protected readonly activeCandidateId = signal('');
  protected readonly publicImageLoaded = signal(false);
  protected readonly publicImageFailed = signal(false);
  protected readonly failedMediaImages = signal<ReadonlySet<string>>(new Set());
  protected readonly verificationPending = signal(false);
  protected readonly showUpload = signal(false);
  protected readonly uploadError = signal('');
  protected readonly uploadStage = signal<'idle' | 'uploading' | 'processing'>('idle');
  protected readonly quickPublishDraftConfirmed = signal(false);
  protected readonly confirmRecordPublication = signal(false);
  protected readonly confirmRecordLifecycle = signal<RecordLifecycleAction | null>(null);
  protected readonly openRecordDetails = signal(false);
  protected readonly confirmImagePublication = signal(false);
  protected readonly showRevoke = signal(false);
  protected readonly viewerInitialId = signal('');
  protected readonly recordConflict = signal(false);
  protected readonly manufacturers = signal<AuthoringRecord[]>([]);
  protected readonly series = signal<AuthoringRecord[]>([]);
  protected readonly brands = signal<CatalogueBrand[]>([]);
  protected readonly scales = signal<CatalogueScale[]>([]);
  protected readonly presentationGroups = signal<CataloguePresentationGroup[]>([]);
  protected readonly presentationGroupsError = signal('');
  private restoreLifecycleFocus: RecordLifecycleAction | null = null;
  @ViewChild('lifecycleConfirmTitle') set lifecycleConfirmTitle(
    element: ElementRef<HTMLElement> | undefined,
  ) {
    if (element) queueMicrotask(() => element.nativeElement.focus());
  }
  @ViewChild('lifecycleActions') set lifecycleActions(
    element: ElementRef<HTMLElement> | undefined,
  ) {
    if (!element || !this.restoreLifecycleFocus) return;
    const action = this.restoreLifecycleFocus;
    this.restoreLifecycleFocus = null;
    queueMicrotask(() =>
      element.nativeElement.querySelector<HTMLElement>(`[data-record-action="${action}"]`)?.focus(),
    );
  }
  @ViewChild('candidateStrip') private candidateStrip?: ElementRef<HTMLElement>;
  @ViewChild('uploadInput') set uploadInput(element: ElementRef<HTMLInputElement> | undefined) {
    if (!element || !this.uploadEntryPending) return;
    this.uploadEntryPending = false;
    queueMicrotask(() => {
      if (this.destroyed || !this.showUpload() || !element.nativeElement.isConnected) return;
      element.nativeElement.scrollIntoView?.({ block: 'center' });
      element.nativeElement.focus({ preventScroll: true });
    });
  }

  protected itemId = '';
  protected returnUrl = '/catalogue/manage';
  protected openHistoryInitially = false;

  protected name = '';
  protected displayNameEn = '';
  protected displayNameRu = '';
  protected descriptionEn = '';
  protected descriptionRu = '';
  protected manufacturerId = '';
  protected seriesId = '';
  protected brandId = '';
  protected scaleId = '';
  protected articleNumber = '';
  protected issueNumber = '';
  protected prototypeModel = '';
  protected prototypeProductionYears = '';
  protected prototypeProductionYearsSource = '';
  protected colourName = '';
  protected releaseDate = '';
  protected displayOrder = 0;
  protected aliasesToAdd = '';
  protected presentationGroupKey = '';

  protected selectedFile: File | null = null;
  protected filePreviewUrl = '';
  protected contentKind: CatalogueMediaContentKind | '' = 'prototype_illustration';
  protected prototypeGranularity: CatalogueMediaPrototypeGranularity = 'exact_modification';
  protected rightsBasis: CatalogueMediaSubmissionRightsBasis | '' = 'generated';
  protected sourceUrl = '';
  protected licenceName = '';
  protected licenceUrl = '';
  protected permissionReference = '';
  protected evidenceNote =
    'File supplied directly by the catalogue administrator through the model editor.';
  protected attributionRequired = false;
  protected publicAttribution = '';
  protected caption = '';
  protected rightsConfirmed = false;
  protected decisionComment = '';
  protected revokeReason = '';

  protected readonly leaveState = new EditorLeaveState();
  protected readonly localeNavigation = inject(PendingLocaleNavigationService);
  private readonly localeGuard = this.localeNavigation.register(() => this.canDeactivate());
  private formBaseline: string | null = null;
  private imageBaseline: string | null = null;
  private uploadReturnFocus: HTMLElement | null = null;
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);

  private clientRequestId: string | null = null;
  private transferredSubmission: { id: string; operation: string; mode: UploadMode } | null = null;
  private pollTimer?: ReturnType<typeof setTimeout>;
  private pollCount = 0;
  private quickPollCount = 0;
  private destroyed = false;
  private viewGeneration = 0;
  private routeIdentity: string | null = null;
  private routeUpload = false;
  private creationRouteKey = '';
  private creationContext: Pick<WorkspaceRouteState, 'manufacturer' | 'series'> | null = null;
  private uploadEntryPending = false;
  private transitioningCreatedItemId: string | null = null;
  private readonly subscriptions = new Subscription();

  ngOnInit(): void {
    if (this.isOwner()) this.loadReferenceData();
    this.subscriptions.add(
      combineLatest([this.route.paramMap, this.route.queryParamMap])
        .pipe(
          map(([params, query]) => ({
            itemId:
              (params.get('catalogueItemId') ?? '') === 'new'
                ? ''
                : (params.get('catalogueItemId') ?? ''),
            history: query.get('history') === '1',
            candidate: query.get('candidate') ?? '',
            upload: query.get('image') === 'upload',
            returnUrl: this.safeReturnUrl(query.get('return')),
            edit: query.get('edit') === '1',
            manufacturer: query.get('manufacturer') ?? '',
            series: query.get('series') ?? '',
            group: query.get('group') ?? '',
          })),
          distinctUntilChanged(
            (left, right) =>
              left.itemId === right.itemId &&
              left.history === right.history &&
              left.candidate === right.candidate &&
              left.upload === right.upload &&
              left.returnUrl === right.returnUrl &&
              left.edit === right.edit &&
              left.manufacturer === right.manufacturer &&
              left.series === right.series &&
              left.group === right.group,
          ),
        )
        .subscribe((state) => this.applyRouteState(state)),
    );
  }

  ngOnDestroy(): void {
    this.localeGuard.destroy();
    this.leaveState.destroy();
    this.destroyed = true;
    this.viewGeneration += 1;
    this.subscriptions.unsubscribe();
    if (this.pollTimer) clearTimeout(this.pollTimer);
    if (this.filePreviewUrl) URL.revokeObjectURL(this.filePreviewUrl);
  }

  protected returnTree() {
    return catalogueEditorReturnTree(this.returnUrl);
  }

  canDeactivate(nextUrl?: string): boolean | Promise<boolean> {
    const next = catalogueEditorDestination(nextUrl);
    if (next?.pathname === `/catalogue/manage/items/${this.itemId || 'new'}`) {
      if (
        this.itemId ||
        JSON.stringify([
          next.searchParams.get('manufacturer') || '',
          next.searchParams.get('series') || '',
          next.searchParams.get('group') || '',
        ]) === this.creationRouteKey
      )
        return true;
    }
    return this.leaveState.request(this.hasPendingChanges());
  }

  @HostListener('window:beforeunload', ['$event'])
  protected beforeUnload(event: BeforeUnloadEvent): void {
    if (this.localeGuard.consumeApprovedUnload()) return;
    if (!this.hasPendingChanges()) return;
    event.preventDefault();
    event.returnValue = '';
  }

  protected hasPendingChanges(): boolean {
    return Boolean(
      this.isOwner() &&
      (this.busy() ||
        this.hasMetadataChanges() ||
        this.selectedFile ||
        (this.imageBaseline !== null && this.imageSnapshot() !== this.imageBaseline) ||
        this.decisionComment.trim() ||
        this.revokeReason.trim()),
    );
  }

  protected hasMetadataChanges(): boolean {
    return this.formBaseline !== null && this.formSnapshot() !== this.formBaseline;
  }

  private formSnapshot(): string {
    return JSON.stringify({
      name: this.name,
      displayNameEn: this.displayNameEn,
      displayNameRu: this.displayNameRu,
      descriptionEn: this.descriptionEn,
      descriptionRu: this.descriptionRu,
      manufacturerId: this.manufacturerId,
      seriesId: this.seriesId,
      brandId: this.brandId,
      scaleId: this.scaleId,
      articleNumber: this.articleNumber,
      issueNumber: this.issueNumber,
      prototypeModel: this.prototypeModel,
      prototypeProductionYears: this.prototypeProductionYears,
      prototypeProductionYearsSource: this.prototypeProductionYearsSource,
      colourName: this.colourName,
      releaseDate: this.releaseDate,
      displayOrder: this.displayOrder,
      aliasesToAdd: this.aliasesToAdd,
      presentationGroupKey: this.isNew() ? this.presentationGroupKey : '',
    });
  }

  private imageSnapshot(): string {
    return JSON.stringify([
      this.contentKind,
      this.prototypeGranularity,
      this.rightsBasis,
      this.sourceUrl,
      this.licenceName,
      this.licenceUrl,
      this.permissionReference,
      this.evidenceNote,
      this.attributionRequired,
      this.publicAttribution,
      this.caption,
      this.quickPublishDraftConfirmed(),
    ]);
  }

  protected creationGroupLabel(): string {
    if (!this.isNew() || !this.presentationGroupKey) return '';
    const group = this.presentationGroups().find(
      (candidate) => candidate.key === this.presentationGroupKey,
    );
    return group ? this.groupName(group) : '';
  }

  protected back(): void {
    const deletedPublicRecord =
      this.recordState() === 'deleted' && this.returnUrl.startsWith('/catalogue/items/');
    void this.router.navigateByUrl(deletedPublicRecord ? '/catalogue/manage' : this.returnUrl);
  }

  protected isNew(): boolean {
    return !this.itemId;
  }

  protected recordState(): CatalogueRecordStatus {
    return (
      this.tombstoneTimeline()?.item.editorial_state ??
      this.record()?.editorial_state ??
      this.review()?.editorial_state ??
      this.initialTimeline()?.item.editorial_state ??
      'draft'
    );
  }

  protected recordStateLabel(): string {
    if (this.tombstoneTimeline()) return $localize`:@@catalogueTimelineMergedStatus:Merged`;
    return {
      archived: $localize`:@@catalogueStatusArchived:Archived`,
      deleted: $localize`:@@catalogueStatusDeleted:Deleted`,
      draft: $localize`:@@catalogueStatusDraft:Draft`,
      published: $localize`:@@catalogueWorkspaceCardPublished:Catalogue record published`,
    }[this.recordState()];
  }

  protected title(): string {
    const record = this.record();
    return (
      (this.tombstoneTimeline()?.item.name ??
        (record && this.displayRecordName(record)) ??
        this.review()?.name ??
        this.initialTimeline()?.item.name ??
        this.name.trim()) ||
      $localize`:@@catalogueWorkspaceNewModel:New Catalogue model`
    );
  }

  protected contextLine(): string {
    const tombstone = this.tombstoneTimeline()?.item;
    if (tombstone?.survivor_name) {
      return $localize`:@@catalogueTimelineMergedInto:Merged into ${tombstone.survivor_name}`;
    }
    const review = this.review();
    if (review && !this.isOwner()) {
      return [review.manufacturer_name, review.series_name, review.article_number]
        .filter(Boolean)
        .join(' · ');
    }
    const maker = this.manufacturers().find((value) => value.id === this.manufacturerId);
    const series = this.series().find((value) => value.id === this.seriesId);
    return [
      maker && this.displayRecordName(maker),
      series && this.displayRecordName(series),
      this.articleNumber.trim(),
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected canSaveRecord(): boolean {
    return Boolean(
      this.isOwner() &&
      this.recordState() !== 'deleted' &&
      this.name.trim() &&
      this.manufacturerId &&
      !this.busy() &&
      (!this.isNew() ||
        !this.presentationGroupKey ||
        this.presentationGroups().some((group) => group.key === this.presentationGroupKey)),
    );
  }

  protected saveDisabledReason(): string {
    if (this.busy()) return $localize`:@@catalogueSaveInProgress:Saving changes…`;
    if (!this.name.trim() && !this.manufacturerId) {
      return $localize`:@@catalogueSaveNameAndManufacturerRequired:Enter the original name and choose a manufacturer / publisher.`;
    }
    if (!this.name.trim()) {
      return $localize`:@@catalogueSaveNameRequired:Enter the original name.`;
    }
    if (!this.manufacturerId) {
      return $localize`:@@catalogueSaveManufacturerRequired:Choose a manufacturer / publisher.`;
    }
    if (
      this.isNew() &&
      this.presentationGroupKey &&
      !this.presentationGroups().some((group) => group.key === this.presentationGroupKey)
    ) {
      return $localize`:@@catalogueGroupingNotReady:Choose an available Catalogue grouping before saving.`;
    }
    return '';
  }

  protected saveRecord(createAnother = false): void {
    if (!this.canSaveRecord()) return;
    const existing = this.record();
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    const input = this.recordInput();
    const group = this.presentationGroupKey;
    this.startMutation();
    const request = existing
      ? this.authoring.update('items', existing, input)
      : this.authoring.create('items', input);
    request
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (saved) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.busy.set(false);
          if (createAnother) {
            if (existing) {
              this.record.set(saved);
              this.populateRecordForm(saved);
              this.recordConflict.set(false);
            }
            this.continueCreating(input.manufacturer_id ?? '', input.series_id ?? '', group);
            return;
          }
          const created = !this.itemId;
          this.itemId = saved.id;
          this.record.set(saved);
          this.populateRecordForm(saved);
          this.recordConflict.set(false);
          this.notice.set(
            created
              ? $localize`:@@catalogueWorkspaceDraftSaved:Draft saved. You can add its image without leaving this workspace.`
              : $localize`:@@catalogueAuthoringSaved:Catalogue record saved.`,
          );
          if (created) {
            this.transitioningCreatedItemId = saved.id;
            this.openUpload();
            void this.router.navigate(['/catalogue/manage/items', saved.id], {
              queryParams: { return: this.returnUrl },
              replaceUrl: true,
            });
          }
          this.loadWorkspace(false);
        },
        error: (reason) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.recordConflict.set(this.authoring.isConflict(reason));
          this.error.set(this.authoring.errorMessage(reason));
        },
      });
  }

  private continueCreating(manufacturer: string, series: string, group: string): void {
    const isNew = this.isNew();
    if (isNew) {
      // The URL may already be canonical for this form. Reset even when the
      // Router correctly keeps that same URL.
      this.resetItemView();
      this.creationContext = { manufacturer, series };
      this.presentationGroupKey = group;
      this.applyCreationContext();
      this.loadPresentationGroups();
      this.loading.set(false);
      this.notice.set($localize`:@@catalogueAuthoringSaved:Catalogue record saved.`);
    }
    void this.router.navigate(['/catalogue/manage/items', 'new'], {
      queryParams: {
        manufacturer: manufacturer || null,
        series: series || null,
        group: group || null,
        return: this.returnUrl,
      },
      replaceUrl: isNew,
    });
  }

  protected reloadRecord(): void {
    if (!this.itemId || !this.isOwner()) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.busy.set(true);
    this.authoring
      .get('items', itemId)
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (record) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.record.set(record);
          this.populateRecordForm(record);
          this.recordConflict.set(false);
          this.error.set('');
        },
        error: (reason) => {
          if (this.isCurrentView(generation, itemId)) {
            this.error.set(this.authoring.errorMessage(reason));
          }
        },
      });
  }

  protected publishRecord(): void {
    const record = this.record();
    if (!record || record.editorial_state === 'deleted' || !this.isOwner() || this.busy()) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.startMutation();
    this.authoring
      .action('items', record, 'publish')
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (published) => {
          if (!this.isCurrentView(generation, itemId)) return;
          const metadataDirty = this.hasMetadataChanges();
          this.record.set(published);
          if (!metadataDirty) this.populateRecordForm(published);
          this.confirmRecordPublication.set(false);
          this.notice.set(
            $localize`:@@catalogueWorkspaceRecordPublished:The Catalogue record is public. Its image remains a separate publication decision.`,
          );
          this.loadWorkspace(false);
        },
        error: (reason) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.recordConflict.set(this.authoring.isConflict(reason));
          this.error.set(this.authoring.errorMessage(reason));
        },
      });
  }

  protected changeRecordLifecycle(action: RecordLifecycleAction): void {
    const record = this.record();
    if (
      !record ||
      record.editorial_state === 'deleted' ||
      !this.isOwner() ||
      this.busy() ||
      this.confirmRecordLifecycle() !== action
    ) {
      return;
    }
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.startMutation();
    this.authoring
      .action('items', record, action)
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.confirmRecordLifecycle.set(null);
          if (action === 'delete') {
            this.resetItemView();
            this.record.set(updated);
            this.loading.set(false);
            this.notice.set($localize`:@@catalogueDeleteSuccess:Model deleted from the Catalogue.`);
          } else {
            this.record.set(updated);
            this.publicItem.set(null);
            this.notice.set($localize`:@@catalogueArchivedNotice:Record archived.`);
            this.loadWorkspace(false);
          }
        },
        error: (reason) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.recordConflict.set(this.authoring.isConflict(reason));
          this.error.set(this.authoring.errorMessage(reason));
        },
      });
  }

  protected cancelRecordLifecycle(): void {
    this.restoreLifecycleFocus = this.confirmRecordLifecycle();
    this.confirmRecordLifecycle.set(null);
    this.error.set('');
    this.recordConflict.set(false);
  }

  protected manufacturerOptions(): SearchablePickerOption[] {
    return this.manufacturers()
      .filter((value) => value.editorial_state !== 'archived')
      .map((value) => ({ value: value.id, label: this.displayRecordName(value) }));
  }

  protected seriesOptions(): SearchablePickerOption[] {
    return this.series()
      .filter(
        (value) =>
          value.editorial_state !== 'archived' && value.manufacturer_id === this.manufacturerId,
      )
      .map((value) => ({ value: value.id, label: this.displayRecordName(value) }));
  }

  protected brandOptions(): SearchablePickerOption[] {
    return this.brands().map((value) => ({ value: value.id, label: value.name }));
  }

  protected scaleOptions(): SearchablePickerOption[] {
    return this.scales().map((value) => ({ value: value.id, label: value.display_name }));
  }

  protected manufacturerChanged(value: string): void {
    this.creationContext = null;
    this.manufacturerId = value;
    if (!this.seriesOptions().some((entry) => entry.value === this.seriesId)) this.seriesId = '';
  }

  protected groupName(group: CataloguePresentationGroup): string {
    if (group.key === SARATOV_HISTORICAL_LINEAGE_GROUP || group.key === 'saratov-lineage') {
      return $localize`:@@cataloguePublicMakerSaratov:Saratov line`;
    }
    return this.locale.startsWith('ru') ? group.display_name_ru : group.display_name_en;
  }

  private displayRecordName(record: AuthoringRecord): string {
    return authoringDisplayName(record, this.locale);
  }

  protected catalogueCandidates(): CatalogueIllustrationMediaHistoryEntry[] {
    return this.review()?.media_history.filter((entry) => entry.source === 'catalogue_media') ?? [];
  }

  protected factoryAttempts(): CatalogueIllustrationMediaHistoryEntry[] {
    return (
      this.review()?.media_history.filter((entry) => entry.source === 'illustration_attempt') ?? []
    );
  }

  protected chooseCandidate(entry: CatalogueIllustrationMediaHistoryEntry): void {
    if (entry.source !== 'catalogue_media' || this.busy()) return;
    this.activeCandidateId.set(entry.id);
    this.loadCandidate(entry.id);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { candidate: entry.id },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  protected candidateEntry(): CatalogueIllustrationMediaHistoryEntry | null {
    return (
      this.catalogueCandidates().find((entry) => entry.id === this.activeCandidateId()) ?? null
    );
  }

  protected candidateImageUrl(): string {
    if (this.mediaImageFailed(this.activeCandidateId())) return '';
    const derivative = this.candidate()?.derivatives.find((value) => value.kind === 'detail')?.url;
    return derivative ?? this.candidateEntry()?.url ?? '';
  }

  protected selectedImageUrl(): string {
    return this.review()?.selection?.detail_url ?? this.review()?.selection?.thumbnail_url ?? '';
  }

  protected publicImageUrl(): string {
    if (this.publicImageFailed()) return '';
    return this.publicItem()?.primary_image?.url ?? '';
  }

  protected mediaImageFailed(mediaId: string): boolean {
    return Boolean(mediaId) && this.failedMediaImages().has(mediaId);
  }

  protected mediaImageDidFail(mediaId: string): void {
    if (!mediaId || this.failedMediaImages().has(mediaId)) return;
    this.failedMediaImages.update((current) => new Set([...current, mediaId]));
  }

  protected hasCandidate(): boolean {
    return Boolean(this.candidateImageUrl() || this.candidate() || this.candidateEntry());
  }

  protected viewerImages(): PhotoViewerImage[] {
    const images: PhotoViewerImage[] = [];
    const published = this.publicItem()?.primary_image;
    const publicUrl = this.publicImageUrl();
    const candidateUrl = this.candidateImageUrl();
    if (publicUrl && published) {
      images.push({
        id: 'public',
        src: catalogueViewerUrl(published),
        alt: this.title(),
        caption: $localize`:@@catalogueWorkspaceVisibleInCatalogue:Visible in Catalogue`,
      });
    }
    if (candidateUrl && (!publicUrl || this.isReplacement())) {
      images.push({
        id: 'candidate',
        src: candidateUrl,
        alt: this.title(),
        caption: this.isReplacement()
          ? $localize`:@@catalogueWorkspacePreparedReplacement:Prepared replacement`
          : $localize`:@@catalogueWorkspacePreparedCandidate:Prepared candidate`,
      });
    }
    return images;
  }

  protected openViewer(id: 'public' | 'candidate'): void {
    if (!this.viewerImages().some((image) => image.id === id)) return;
    this.viewerInitialId.set(id);
  }

  protected closeViewer(): void {
    this.viewerInitialId.set('');
  }

  protected scrollCandidates(direction: -1 | 1): void {
    const strip = this.candidateStrip?.nativeElement;
    if (!strip) return;
    strip.scrollBy({
      left: direction * Math.max(220, strip.clientWidth * 0.8),
      behavior: 'smooth',
    });
  }

  protected taskEyebrow(): string {
    if (this.nextAction() === 'quick_publish' || this.quickPublishNeedsReview()) {
      return $localize`:@@catalogueQuickPublishEyebrow:Quick Publish`;
    }
    if (this.nextAction() === 'replace') {
      return $localize`:@@catalogueWorkspacePublishedEyebrow:Published`;
    }
    return $localize`:@@catalogueWorkspaceCurrentStep:Current step`;
  }

  protected factoryLineageSelected(): boolean {
    return Boolean(
      this.review()?.selection?.attempt_id &&
      this.review()?.selection?.media_id === this.activeCandidateId(),
    );
  }

  protected isReplacement(): boolean {
    const publication = this.publication();
    return Boolean(
      this.publicImageUrl() &&
      this.activeCandidateId() &&
      publication?.published_media_id &&
      publication.published_media_id !== this.activeCandidateId(),
    );
  }

  protected candidateStatusLabel(status: CatalogueMediaStatus | undefined): string {
    if (!status) return $localize`:@@catalogueWorkspaceNoCandidate:No candidate`;
    const labels: Record<CatalogueMediaStatus, string> = {
      awaiting_upload: $localize`:@@catalogueMediaStatusAwaiting:Awaiting upload`,
      quarantined: $localize`:@@catalogueMediaStatusQuarantined:Processing queued`,
      processing: $localize`:@@catalogueMediaStatusProcessing:Processing`,
      pending_review: $localize`:@@catalogueMediaStatusPending:Pending review`,
      approved: $localize`:@@catalogueMediaStatusApproved:Approved`,
      rejected: $localize`:@@catalogueMediaStatusRejected:Rejected`,
      withdrawn: $localize`:@@catalogueMediaStatusWithdrawn:Withdrawn`,
      hidden: $localize`:@@catalogueMediaStatusHidden:Hidden / unpublished`,
      duplicate: $localize`:@@catalogueMediaStatusDuplicate:Exact duplicate`,
      failed: $localize`:@@catalogueMediaStatusFailed:Processing failed`,
    };
    return labels[status];
  }

  protected reviewStateLabel(): string {
    const state = this.review()?.review_state;
    if (!state) return $localize`:@@catalogueIllustrationMissingImage:Missing image`;
    return {
      no_image: $localize`:@@catalogueIllustrationMissingImage:Missing image`,
      requires_review: $localize`:@@catalogueIllustrationRequiresReview:Requires review`,
      suitable: $localize`:@@catalogueIllustrationSuitable:Suitable`,
      replacement_required: $localize`:@@catalogueIllustrationReplacementRequired:Replacement required`,
    }[state];
  }

  protected decisionLabel(decision: 'suitable' | 'replacement_required'): string {
    return decision === 'suitable'
      ? $localize`:@@catalogueIllustrationSuitable:Suitable`
      : $localize`:@@catalogueIllustrationReplacementRequired:Replacement required`;
  }

  protected publicationStateLabel(
    state: CatalogueIllustrationItemPublicationState | undefined,
  ): string {
    if (!state) return $localize`:@@catalogueIllustrationNotPublic:Not public`;
    return {
      unpublished: $localize`:@@catalogueWorkspacePublicationUnpublished:Withheld`,
      legacy_cohort: $localize`:@@catalogueWorkspacePublicationLegacy:Published by historical checkpoint`,
      active: $localize`:@@catalogueWorkspacePublicationActive:Published`,
      replacement_staged: $localize`:@@catalogueWorkspacePublicationStaged:Replacement staged`,
      update_required: $localize`:@@catalogueWorkspacePublicationUpdateRequired:Update required`,
      revoked: $localize`:@@catalogueWorkspacePublicationRevoked:Revoked`,
    }[state];
  }

  protected selectionLabel(): string {
    return this.review()?.selection
      ? $localize`:@@catalogueWorkspaceSelectionActive:Candidate selected`
      : $localize`:@@catalogueWorkspaceSelectionMissing:Not selected`;
  }

  protected mediaSummaryLabel(): string {
    if (this.uploadStage() === 'uploading') {
      return $localize`:@@catalogueWorkspaceUploadingImage:Uploading image…`;
    }
    const quickIntent = this.relevantQuickIntent();
    if (quickIntent) return this.quickPublishStatusLabel(quickIntent);
    if (this.uploadStage() === 'processing') {
      return $localize`:@@catalogueMediaStatusProcessing:Processing`;
    }
    return this.candidateStatusLabel(this.candidate()?.status ?? this.candidateEntry()?.status);
  }

  protected quickPublishStatusLabel(intent = this.quickIntent()): string {
    if (!intent) return '';
    if (intent.status === 'awaiting_upload' && this.uploadStage() === 'uploading') {
      return $localize`:@@catalogueQuickPublishUploading:Uploading file`;
    }
    return {
      awaiting_upload: $localize`:@@catalogueQuickPublishUploadIncomplete:File transfer incomplete`,
      processing: $localize`:@@catalogueQuickPublishProcessing:Preparing image`,
      advancing: $localize`:@@catalogueQuickPublishPublishing:Publishing image`,
      published: $localize`:@@catalogueQuickPublishCompleted:Image published`,
      stale: $localize`:@@catalogueQuickPublishStaleTitle:Model data changed`,
      blocked: $localize`:@@catalogueQuickPublishBlockedTitle:Publication blocked`,
      failed: $localize`:@@catalogueQuickPublishFailedTitle:Image processing failed`,
      verification_failed: $localize`:@@catalogueQuickPublishVerificationFailedTitle:Publication verification failed`,
    }[intent.status];
  }

  protected quickPublishStatusBody(): string {
    const intent = this.relevantQuickIntent();
    if (!intent) return '';
    if (intent.status === 'awaiting_upload') {
      if (this.uploadStage() === 'uploading') {
        return $localize`:@@catalogueQuickPublishUploadingBody:Keep this page open until the file transfer finishes. If this is a replacement, the current Catalogue image stays visible.`;
      }
      return $localize`:@@catalogueQuickPublishUploadInterrupted:The file was not fully uploaded. Choose it again and restart “Save and publish”.`;
    }
    if (intent.status === 'processing') {
      return this.quickPollingPaused()
        ? $localize`:@@catalogueQuickPublishProcessingContinues:Processing continues on the server. You can close this page and check the result later.`
        : $localize`:@@catalogueQuickPublishProcessingBody:File received. We are checking it and preparing it for the Catalogue. You can close this page—the work will continue.`;
    }
    if (intent.status === 'advancing') {
      return $localize`:@@catalogueQuickPublishPublishingBody:The image is ready. We are publishing it and checking that it appears in the Catalogue.`;
    }
    if (intent.status === 'published') {
      return $localize`:@@catalogueQuickPublishCompletedBody:It is already visible in the Catalogue.`;
    }
    return this.media.errorMessage(
      new HttpErrorResponse({
        status: 409,
        error: { detail: { code: intent.error_code ?? 'CATALOGUE_MEDIA_UNAVAILABLE' } },
      }),
    );
  }

  protected relevantQuickIntent(): CatalogueQuickPublishIntent | null {
    const intent = this.quickIntent();
    if (!intent) return null;
    if (['awaiting_upload', 'processing', 'advancing'].includes(intent.status)) return intent;
    return !this.activeCandidateId() || this.activeCandidateId() === intent.catalogue_media_id
      ? intent
      : null;
  }

  protected quickPublishNeedsReview(): boolean {
    const status = this.relevantQuickIntent()?.status;
    if (status === 'awaiting_upload' && this.uploadStage() === 'uploading') return false;
    return Boolean(
      status &&
      ['awaiting_upload', 'stale', 'blocked', 'failed', 'verification_failed'].includes(status),
    );
  }

  protected quickPublishIsRunning(): boolean {
    const status = this.relevantQuickIntent()?.status;
    return (
      (status === 'awaiting_upload' && this.uploadStage() === 'uploading') ||
      status === 'processing' ||
      status === 'advancing'
    );
  }

  protected quickPollingPaused(): boolean {
    return this.quickPublishIsRunning() && this.quickPollCount >= MAX_PROCESSING_POLLS;
  }

  protected nextAction(): WorkspaceAction {
    if (!this.isOwner()) return 'none';
    if (!this.itemId) return 'save';
    const quickIntent = this.relevantQuickIntent();
    if (quickIntent && this.quickPublishIsRunning()) {
      return 'quick_publish';
    }
    if (this.quickPublishNeedsReview()) return 'none';
    if (this.uploadStage() !== 'idle') return 'refresh';
    const candidate = this.candidate();
    const entries = this.catalogueCandidates();
    if (!candidate && this.review()?.selection) return 'refresh';
    if (!entries.length && !candidate)
      return this.publicImageUrl() && this.recordState() === 'published' ? 'replace' : 'upload';
    if (!candidate) return 'none';
    if (PROCESSING_STATUSES.has(candidate.status)) return 'refresh';
    if (candidate.technical_recheck_required) {
      return candidate.technical_recheck_fingerprint ? 'recheck' : 'none';
    }
    if (candidate.status === 'pending_review') return 'approve';
    if (candidate.status !== 'approved') return 'upload';
    if (this.review()?.selection?.media_id !== candidate.id) return 'select';
    if (this.review()?.review_state !== 'suitable') return 'suitability';
    if (this.recordState() !== 'published') return 'publish_record';
    const publication = this.publication();
    if (
      publication?.ready &&
      !['active', 'legacy_cohort'].includes(publication.publication_state)
    ) {
      return 'publish_image';
    }
    if (
      publication?.publication_state === 'active' ||
      publication?.publication_state === 'legacy_cohort'
    ) {
      return 'replace';
    }
    return 'none';
  }

  protected nextActionTitle(): string {
    if (!this.isOwner()) {
      return $localize`:@@catalogueWorkspaceReviewOnly:Review only`;
    }
    if (this.nextAction() === 'publish_image' && this.isReplacement()) {
      return $localize`:@@catalogueWorkspaceReplacementReady:Replacement ready`;
    }
    if (this.quickPublishNeedsReview()) return this.quickPublishStatusLabel();
    if (this.uploadStage() === 'uploading' && this.nextAction() === 'refresh') {
      return $localize`:@@catalogueWorkspaceUploadingImage:Uploading image…`;
    }
    const labels: Record<WorkspaceAction, string> = {
      save: $localize`:@@catalogueWorkspaceNextSave:Save this draft first`,
      upload: $localize`:@@catalogueWorkspaceNextUpload:Add an image`,
      refresh: $localize`:@@catalogueWorkspaceNextProcessing:Image processing is still running`,
      approve: $localize`:@@catalogueWorkspaceNextApprove:Complete the technical review`,
      recheck: $localize`:@@catalogueWorkspaceNextRecheck:Repeat the technical review`,
      select: $localize`:@@catalogueWorkspaceNextSelect:Choose this candidate for the model`,
      suitability: $localize`:@@catalogueWorkspaceNextSuitability:Confirm that the image matches this model`,
      publish_record: $localize`:@@catalogueWorkspaceNextRecordPublish:Publish the Catalogue record`,
      publish_image: $localize`:@@catalogueWorkspaceNextImagePublish:Publish this model image`,
      quick_publish: this.quickPublishStatusLabel(),
      replace: $localize`:@@catalogueWorkspaceNextComplete:Image published`,
      none: $localize`:@@catalogueWorkspaceNextReview:Review the current blockers`,
    };
    return labels[this.nextAction()];
  }

  protected nextActionBody(): string {
    if (this.quickPublishNeedsReview()) return this.quickPublishStatusBody();
    if (this.uploadStage() === 'uploading' && this.nextAction() === 'refresh') {
      return $localize`:@@catalogueQuickPublishUploadingBody:Keep this page open until the file transfer finishes. If this is a replacement, the current Catalogue image stays visible.`;
    }
    const candidate = this.candidate();
    if (candidate?.technical_recheck_required && !candidate.technical_recheck_fingerprint) {
      return $localize`:@@catalogueWorkspaceRecheckRecovery:This image needs a separate recovery review. You can also upload a different image.`;
    }
    const labels: Record<WorkspaceAction, string> = {
      save: $localize`:@@catalogueWorkspaceNextSaveBody:Create the stable draft before uploading rights-documented media.`,
      upload: $localize`:@@catalogueWorkspaceNextUploadBody:Choose a photograph or illustration for this model.`,
      refresh: $localize`:@@catalogueWorkspaceNextProcessingBody:The image is still being prepared. Check again in a moment.`,
      approve: $localize`:@@catalogueWorkspaceNextApproveBody:Inspect the processed candidate and approve its technical result.`,
      recheck: $localize`:@@catalogueWorkspaceNextRecheckBody:Inspect this candidate again. The system will check the stored image and its current rights before you proceed.`,
      select: $localize`:@@catalogueWorkspaceNextSelectBody:Selection records which exact candidate should represent this model.`,
      suitability: $localize`:@@catalogueWorkspaceNextSuitabilityBody:Check that the image matches the model’s name and characteristics.`,
      publish_record: $localize`:@@catalogueWorkspaceNextRecordPublishBody:The image is ready, but the Catalogue record itself is still a draft.`,
      publish_image: $localize`:@@catalogueWorkspaceNextImagePublishBody:All image checks are ready. Publication still requires your explicit confirmation.`,
      quick_publish: this.quickPublishStatusBody(),
      replace: $localize`:@@catalogueWorkspaceNextCompleteBody:It is already visible in the Catalogue.`,
      none: this.firstBlocker(),
    };
    return labels[this.nextAction()];
  }

  protected firstBlocker(): string {
    return this.blockerLabel(this.publication()?.blockers[0]);
  }

  protected blockerLabel(blocker: string | undefined): string {
    if (!blocker)
      return $localize`:@@catalogueWorkspaceNoAction:No action is available for the current state.`;
    const labels: Record<string, string> = {
      item_not_published: $localize`:@@catalogueWorkspaceBlockerItemDraft:The Catalogue record must be published first.`,
      item_merged: $localize`:@@catalogueWorkspaceBlockerMerged:This model was merged and cannot publish media.`,
      manufacturer_not_published: $localize`:@@catalogueWorkspaceBlockerMaker:The manufacturer must be published first.`,
      series_not_published: $localize`:@@catalogueWorkspaceBlockerSeries:The series must be published first.`,
      selection_missing: $localize`:@@catalogueWorkspaceBlockerSelection:Select an approved candidate.`,
      checksum_missing: $localize`:@@catalogueWorkspaceBlockerChecksum:The candidate checksum is not ready.`,
      media_review_stale: $localize`:@@catalogueWorkspaceBlockerReviewStale:The technical review is stale. Inspect the candidate and repeat its technical review when available.`,
      media_not_approved: $localize`:@@catalogueWorkspaceBlockerApproval:The selected candidate needs technical approval.`,
      rights_incomplete: $localize`:@@catalogueWorkspaceBlockerRights:Rights or provenance evidence is incomplete.`,
      content_kind_invalid: $localize`:@@catalogueWorkspaceBlockerContentKind:The candidate content type is not publishable.`,
      canonical_media_not_approved: $localize`:@@catalogueWorkspaceBlockerCanonical:The canonical media bytes are not approved.`,
      canonical_review_stale: $localize`:@@catalogueWorkspaceBlockerCanonicalStale:The canonical media review is stale.`,
      canonical_media_mismatch: $localize`:@@catalogueWorkspaceBlockerMismatch:The candidate no longer matches its canonical bytes.`,
      canonical_rights_incomplete: $localize`:@@catalogueWorkspaceBlockerCanonicalRights:The canonical media rights evidence is incomplete.`,
      derivatives_incomplete: $localize`:@@catalogueWorkspaceBlockerDerivatives:Required display derivatives are not ready.`,
      suitability_missing: $localize`:@@catalogueWorkspaceBlockerSuitability:Confirm suitability for the selected candidate.`,
      suitability_stale: $localize`:@@catalogueWorkspaceBlockerSuitabilityStale:Suitability refers to an older selection. Review the current candidate.`,
      replacement_required: $localize`:@@catalogueWorkspaceBlockerReplacement:A replacement is required before publication.`,
    };
    return labels[blocker] ?? blocker.replaceAll('_', ' ');
  }

  protected beginPhotoUpload(event?: Event): void {
    this.rememberUploadFocus(event);
    if (!this.isOwner() || this.busy() || this.showUpload()) return;
    if (this.isNew()) {
      // A real stable record is required before the existing upload flow can start.
      this.saveRecord();
      return;
    }
    this.openUpload();
  }

  private rememberUploadFocus(event?: Event): void {
    if (event?.currentTarget instanceof HTMLElement) this.uploadReturnFocus = event.currentTarget;
    else if (
      !this.uploadReturnFocus &&
      document.activeElement instanceof HTMLElement &&
      document.activeElement !== document.body
    )
      this.uploadReturnFocus = document.activeElement;
  }

  protected closeUpload(): void {
    this.showUpload.set(false);
    const trigger = this.uploadReturnFocus;
    const generation = this.viewGeneration;
    this.uploadReturnFocus = null;
    afterNextRender(
      () => {
        if (this.destroyed || this.showUpload() || generation !== this.viewGeneration) return;
        const fallback = this.host.nativeElement.querySelector<HTMLElement>(
          '.photo-edit-action, .photo-add-action',
        );
        (trigger?.isConnected ? trigger : fallback)?.focus({ preventScroll: true });
      },
      { injector: this.injector },
    );
  }

  protected openUpload(event?: Event): void {
    if (this.showUpload()) return;
    this.rememberUploadFocus(event);
    this.uploadEntryPending = true;
    this.showUpload.set(true);
  }

  protected selectFile(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0] ?? null;
    if (this.filePreviewUrl) URL.revokeObjectURL(this.filePreviewUrl);
    this.filePreviewUrl = '';
    this.selectedFile = null;
    this.rightsConfirmed = false;
    this.clientRequestId = null;
    this.transferredSubmission = null;
    this.uploadError.set('');
    if (!file) return;
    try {
      this.uploadMediaType(file);
    } catch {
      this.uploadError.set(
        $localize`:@@catalogueWorkspaceInvalidFileType:Choose a JPEG, PNG or WebP image.`,
      );
      return;
    }
    if (file.size > 20 * 1024 * 1024) {
      this.uploadError.set(
        $localize`:@@catalogueMediaErrorTooLarge:This image is larger than 20 MiB.`,
      );
      return;
    }
    this.selectedFile = file;
    this.clientRequestId = crypto.randomUUID();
    this.filePreviewUrl = URL.createObjectURL(file);
  }

  protected pendingFinalizeMode(): UploadMode | null {
    return this.transferredSubmission?.mode ?? null;
  }

  protected contentKindChanged(): void {
    this.rightsBasis = this.contentKind === 'photograph' ? 'own_work' : 'generated';
    this.rightsConfirmed = false;
  }

  protected uploadDisabledReason(mode: UploadMode = 'candidate'): string {
    if (this.transferredSubmission && mode !== this.transferredSubmission.mode) {
      return $localize`:@@catalogueWorkspaceUploadModeChanged:Continue with the original save option, or choose the file again to start a new upload.`;
    }
    if (!this.selectedFile) return $localize`:@@catalogueWorkspaceChooseFile:Choose an image file.`;
    if (!this.contentKind) {
      return $localize`:@@catalogueWorkspaceChooseImageType:Choose whether this is a photograph or an illustration.`;
    }
    if (!this.rightsBasis) {
      return $localize`:@@catalogueWorkspaceChooseImageSource:Choose how the image was obtained.`;
    }
    if (
      this.rightsBasis === 'licensed' &&
      (!this.sourceUrl.trim() || !this.licenceName.trim() || !this.licenceUrl.trim())
    ) {
      return $localize`:@@catalogueMediaErrorLicence:Provide the source, licence name, and licence URL.`;
    }
    if (this.rightsBasis === 'rights_holder_permission' && !this.permissionReference.trim()) {
      return $localize`:@@catalogueMediaErrorPermission:Provide the rights-holder permission reference.`;
    }
    if (
      this.rightsBasis === 'public_domain' &&
      (!this.sourceUrl.trim() || !this.evidenceNote.trim())
    ) {
      return $localize`:@@catalogueMediaErrorPublicDomain:Provide the source and the basis for the public-domain claim.`;
    }
    if (this.contentKind === 'prototype_illustration' && !this.evidenceNote.trim()) {
      return $localize`:@@catalogueWorkspaceIllustrationEvidence:Describe the illustration source and generation or preparation evidence.`;
    }
    if (this.attributionRequired && !this.publicAttribution.trim()) {
      return $localize`:@@catalogueMediaErrorAttribution:Provide the public attribution required by the licence.`;
    }
    if (
      mode === 'quick_publish' &&
      this.recordState() === 'draft' &&
      !this.quickPublishDraftConfirmed()
    ) {
      return $localize`:@@catalogueQuickPublishDraftConfirmationRequired:Confirm that this model card may be published with its current details.`;
    }
    return '';
  }

  protected async uploadCandidate(mode: UploadMode = 'candidate'): Promise<void> {
    if (!this.isOwner()) return;
    // The explicit save action confirms this exact file; no separate provenance gate.
    this.rightsConfirmed = true;
    const file = this.selectedFile;
    const contentKind = this.contentKind;
    if (
      !this.isOwner() ||
      !file ||
      !contentKind ||
      !this.itemId ||
      this.uploadDisabledReason(mode) ||
      this.busy()
    ) {
      return;
    }
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    let finalizing = false;
    this.startMutation();
    this.uploadError.set('');
    this.uploadStage.set('uploading');
    try {
      const transferred = this.transferredSubmission;
      const idempotencyKey = transferred?.operation ?? this.clientRequestId ?? crypto.randomUUID();
      this.clientRequestId = idempotencyKey;
      const declaration = this.mediaDeclaration();
      const quick =
        !transferred && mode === 'quick_publish'
          ? await firstValueFrom(
              this.media.createQuickPublishIntent(
                itemId,
                file.name,
                this.uploadMediaType(file),
                declaration,
                {
                  expectedItemLockVersion:
                    this.record()?.lock_version ?? this.review()?.item_lock_version ?? 0,
                  authorizeRecordPublication: this.recordState() === 'draft',
                  idempotencyKey,
                  contentKind,
                  prototypeGranularity:
                    contentKind === 'prototype_illustration' ? this.prototypeGranularity : null,
                },
              ),
            )
          : null;
      const standard =
        transferred || quick
          ? null
          : await firstValueFrom(
              this.media.createUploadIntent(itemId, file.name, this.uploadMediaType(file), null, {
                contentKind,
                prototypeGranularity:
                  contentKind === 'prototype_illustration' ? this.prototypeGranularity : null,
                clientRequestId: idempotencyKey,
              }),
            );
      const uploadIntent = quick ?? standard;
      if (quick && this.isCurrentView(generation, itemId)) this.quickIntent.set(quick.intent);
      const submission = transferred?.id ?? uploadIntent?.submission.id;
      if (!submission) throw new Error('CATALOGUE_MEDIA_UPLOAD_GRANT_MISSING');
      if (!transferred && uploadIntent?.submission.status === 'awaiting_upload') {
        if (!uploadIntent.upload) throw new Error('CATALOGUE_MEDIA_UPLOAD_GRANT_MISSING');
        const body = new FormData();
        for (const [key, value] of Object.entries(uploadIntent.upload.fields))
          body.append(key, value);
        body.append('file', file, file.name);
        const upload = await fetch(uploadIntent.upload.url, {
          method: 'POST',
          body,
          credentials: 'omit',
        });
        if (!upload.ok) throw new Error('CATALOGUE_MEDIA_DIRECT_UPLOAD_FAILED');
        if (this.isCurrentView(generation, itemId)) {
          this.transferredSubmission = { id: submission, operation: idempotencyKey, mode };
        }
      }
      finalizing = true;
      const finalized = await firstValueFrom(this.media.finalize(submission, declaration));
      if (!this.isCurrentView(generation, itemId)) return;
      this.candidate.set(finalized);
      this.activeCandidateId.set(finalized.id);
      this.uploadStage.set('processing');
      this.notice.set(
        mode === 'quick_publish'
          ? ''
          : $localize`:@@catalogueWorkspaceUploadTransferred:Upload complete. Server processing is still running; nothing has been published.`,
      );
      this.resetUploadForm();
      this.showUpload.set(false);
      this.loadWorkspace(false, finalized.id);
      const activeQuickIntent =
        mode === 'quick_publish' ? (quick?.intent ?? this.quickIntent()) : null;
      if (activeQuickIntent) {
        this.quickPollCount = 0;
        this.scheduleQuickPoll(activeQuickIntent.id);
      } else {
        this.pollCount = 0;
        this.schedulePoll(finalized.id);
      }
    } catch (reason) {
      if (!this.isCurrentView(generation, itemId)) return;
      this.uploadStage.set('idle');
      if (finalizing && this.transferredSubmission) {
        this.uploadError.set(
          reason instanceof HttpErrorResponse && reason.status > 0
            ? this.media.errorMessage(reason)
            : '',
        );
      } else {
        this.uploadError.set(
          reason instanceof HttpErrorResponse && reason.status > 0
            ? this.media.errorMessage(reason)
            : $localize`:@@catalogueWorkspaceUploadFailed:The image transfer could not be completed. Check storage availability and try again.`,
        );
      }
    } finally {
      if (this.isCurrentView(generation, itemId)) this.busy.set(false);
    }
  }

  protected retryQuickPublishVerification(): void {
    const intent = this.relevantQuickIntent();
    if (!intent?.can_retry_verification || this.busy()) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.startMutation();
    this.media
      .retryQuickPublishVerification(intent.id)
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.quickIntent.set(updated);
          this.notice.set(
            $localize`:@@catalogueQuickPublishVerificationRetried:We are checking the published image again. The publication itself was not repeated.`,
          );
          this.quickPollCount = 0;
          this.scheduleQuickPoll(updated.id);
        },
        error: (reason) => {
          if (this.isCurrentView(generation, itemId)) this.handleMediaError(reason);
        },
      });
  }

  protected refreshProcessing(): void {
    const quickIntent = this.relevantQuickIntent();
    if (quickIntent && ['processing', 'advancing'].includes(quickIntent.status)) {
      this.quickPollCount = 0;
      this.pollQuickIntent(quickIntent.id, false);
      return;
    }
    const id = this.activeCandidateId();
    if (!id || this.busy()) return;
    this.pollCount = 0;
    this.pollSubmission(id, false);
  }

  protected approveCandidate(): void {
    const candidate = this.candidate();
    if (!candidate?.review_fingerprint || !this.isOwner() || this.busy()) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.startMutation();
    this.media
      .approve(
        candidate,
        $localize`:@@catalogueWorkspaceTechnicalApprovalReason:Owner approved the candidate in the guided item workspace.`,
      )
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (approved) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.candidate.set(approved);
          this.notice.set(
            $localize`:@@catalogueWorkspaceCandidateApproved:Technical review complete. The candidate is not selected or public yet.`,
          );
          this.loadWorkspace(false, approved.id);
        },
        error: (reason) => {
          if (this.isCurrentView(generation, itemId)) this.handleMediaError(reason);
        },
      });
  }

  protected recheckCandidate(): void {
    const candidate = this.candidate();
    const fingerprint = candidate?.technical_recheck_fingerprint;
    if (!candidate || !fingerprint || this.nextAction() !== 'recheck' || this.busy()) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.startMutation();
    this.media
      .recheckTechnicalReview(candidate.id, fingerprint)
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (rechecked) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.candidate.set(rechecked);
          this.notice.set(
            $localize`:@@catalogueWorkspaceTechnicalRechecked:Technical review repeated. Publication is a separate step.`,
          );
          this.loadWorkspace(false, candidate.id);
        },
        error: (reason) => {
          if (this.isCurrentView(generation, itemId)) this.handleMediaError(reason);
        },
      });
  }

  protected selectCandidate(): void {
    const candidate = this.candidate();
    if (!candidate || !this.isOwner() || this.busy()) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.startMutation();
    this.media
      .selectCandidate(candidate.id)
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.notice.set(
            $localize`:@@catalogueMediaSelectedNotice:Candidate selected. Confirm that this image matches the model before publishing.`,
          );
          this.loadWorkspace(false, candidate.id);
        },
        error: (reason) => {
          if (this.isCurrentView(generation, itemId)) this.handleMediaError(reason);
        },
      });
  }

  protected decide(decision: 'suitable' | 'replacement_required'): void {
    const review = this.review();
    const comment = this.decisionComment.trim();
    if (!review?.selection || !this.isOwner() || this.busy()) return;
    if (decision === 'replacement_required' && !comment) {
      this.error.set(
        $localize`:@@catalogueIllustrationReplacementCommentRequired:Explain what must be replaced.`,
      );
      return;
    }
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.startMutation();
    this.media
      .decideIllustration(review, decision, comment)
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.decisionComment = '';
          this.notice.set(
            decision === 'suitable'
              ? $localize`:@@catalogueWorkspaceSuitabilitySaved:Suitability saved for the selected image. Publication is a separate step.`
              : $localize`:@@catalogueIllustrationReplacementSaved:Replacement requirement saved.`,
          );
          this.loadWorkspace(false, review.selection?.media_id);
        },
        error: (reason) => {
          if (this.isCurrentView(generation, itemId)) this.handleMediaError(reason);
        },
      });
  }

  protected publishImage(): void {
    const publication = this.publication();
    if (!publication?.ready || !this.isOwner() || this.busy()) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.startMutation();
    this.media
      .publishItem(itemId, publication.readiness_fingerprint)
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.publication.set(updated);
          this.confirmImagePublication.set(false);
          this.notice.set(
            $localize`:@@catalogueWorkspaceCheckpointSaved:Owner checkpoint saved. Verifying the actual public Catalogue image…`,
          );
          this.verifyPublicProjection();
          this.loadWorkspace(false, updated.selected_media_id ?? undefined);
        },
        error: (reason) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.error.set(this.media.errorMessage(reason));
          if (this.errorCode(reason) === 'CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE') {
            this.confirmImagePublication.set(false);
            this.loadWorkspace(false);
          }
        },
      });
  }

  protected revokeImage(): void {
    const reason = this.revokeReason.trim();
    if (!reason || !this.isOwner() || this.busy()) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.startMutation();
    this.media
      .revokeItem(itemId, reason)
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.publication.set(updated);
          this.revokeReason = '';
          this.showRevoke.set(false);
          this.publicImageLoaded.set(false);
          this.notice.set(
            $localize`:@@catalogueWorkspaceImageRevoked:The model image publication was revoked. The Catalogue record remains separate.`,
          );
          this.loadWorkspace(false);
        },
        error: (reason) => {
          if (this.isCurrentView(generation, itemId)) this.handleMediaError(reason);
        },
      });
  }

  protected publicImageDidLoad(): void {
    this.publicImageLoaded.set(true);
    this.publicImageFailed.set(false);
    if (this.verificationPending()) {
      this.verificationPending.set(false);
      this.notice.set('');
    }
  }

  protected publicImageDidFail(): void {
    this.publicImageLoaded.set(false);
    this.publicImageFailed.set(true);
    if (this.verificationPending()) {
      this.verificationPending.set(false);
      this.error.set(
        $localize`:@@catalogueWorkspacePublicImageFailed:Publishing finished, but the image could not be loaded from the Catalogue. Check its state before reporting success.`,
      );
    }
  }

  protected rightsLabel(basis: CatalogueMediaRightsBasis | null | undefined): string {
    if (!basis) return '—';
    return {
      own_work: $localize`:@@catalogueMediaRightsOwnWork:Own work`,
      licensed: $localize`:@@catalogueMediaRightsLicensed:Licensed`,
      rights_holder_permission: $localize`:@@catalogueMediaRightsPermission:Rights-holder permission`,
      public_domain: $localize`:@@catalogueMediaRightsPublicDomain:Public domain`,
      generated: $localize`:@@catalogueMediaRightsGenerated:Generated illustration`,
    }[basis];
  }

  private applyRouteState(state: WorkspaceRouteState): void {
    if (this.destroyed) return;
    const creationRouteKey = state.itemId
      ? ''
      : JSON.stringify([state.manufacturer, state.series, state.group]);
    const creationContextChanged =
      !state.itemId &&
      !this.transitioningCreatedItemId &&
      creationRouteKey !== this.creationRouteKey;
    const identityChanged = state.itemId !== this.routeIdentity || creationContextChanged;
    this.creationRouteKey = creationRouteKey;
    this.openRecordDetails.set(state.edit);
    const uploadChanged = state.upload !== this.routeUpload;
    this.routeUpload = state.upload;
    const historyChanged = state.history !== this.openHistoryInitially;
    const candidateChanged = Boolean(
      state.candidate && state.candidate !== this.activeCandidateId(),
    );
    this.returnUrl = state.returnUrl;
    this.openHistoryInitially = state.history;

    if (!identityChanged) {
      if (uploadChanged && this.isOwner()) {
        this.uploadEntryPending = state.upload;
        this.showUpload.set(state.upload);
      }
      if (historyChanged && state.history && !this.initialTimeline()) {
        this.loadHistoryEntry(state.candidate || undefined, false);
      } else if (candidateChanged) {
        const belongsToItem = this.catalogueCandidates().some(
          (entry) => entry.id === state.candidate,
        );
        if (belongsToItem) {
          this.activeCandidateId.set(state.candidate);
          this.loadCandidate(state.candidate);
        }
      }
      return;
    }

    const createdTransition =
      this.transitioningCreatedItemId !== null &&
      state.itemId !== '' &&
      state.itemId === this.transitioningCreatedItemId;
    this.transitioningCreatedItemId = null;
    this.routeIdentity = state.itemId;
    this.itemId = state.itemId;
    if (!createdTransition) this.resetItemView();
    if (state.upload && this.isOwner()) {
      this.uploadEntryPending = true;
      this.showUpload.set(true);
    }

    if (!this.itemId) {
      if (!this.isOwner()) {
        this.error.set(
          $localize`:@@catalogueWorkspaceOwnerCreateOnly:Only an Owner/Admin can create a Catalogue model.`,
        );
      } else {
        this.creationContext = { manufacturer: state.manufacturer, series: state.series };
        this.presentationGroupKey = state.group;
        this.applyCreationContext();
        this.loadPresentationGroups();
      }
      this.loading.set(false);
      return;
    }
    if (state.history) this.loadHistoryEntry(state.candidate || undefined);
    else this.loadWorkspace(true, state.candidate || undefined);
  }

  private resetItemView(): void {
    this.viewGeneration += 1;
    if (this.pollTimer) clearTimeout(this.pollTimer);
    this.pollTimer = undefined;
    this.pollCount = 0;
    this.quickPollCount = 0;
    this.loading.set(true);
    this.busy.set(false);
    this.error.set('');
    this.notice.set('');
    this.record.set(null);
    this.review.set(null);
    this.publication.set(null);
    this.publicItem.set(null);
    this.candidate.set(null);
    this.quickIntent.set(null);
    this.initialTimeline.set(null);
    this.tombstoneTimeline.set(null);
    this.activeCandidateId.set('');
    this.publicImageLoaded.set(false);
    this.publicImageFailed.set(false);
    this.failedMediaImages.set(new Set());
    this.verificationPending.set(false);
    this.uploadEntryPending = false;
    this.showUpload.set(false);
    this.uploadStage.set('idle');
    this.confirmRecordPublication.set(false);
    this.confirmRecordLifecycle.set(null);
    this.restoreLifecycleFocus = null;
    this.confirmImagePublication.set(false);
    this.showRevoke.set(false);
    this.viewerInitialId.set('');
    this.recordConflict.set(false);
    this.name = '';
    this.displayNameEn = '';
    this.displayNameRu = '';
    this.descriptionEn = '';
    this.descriptionRu = '';
    this.manufacturerId = '';
    this.seriesId = '';
    this.creationContext = null;
    this.presentationGroupKey = '';
    this.presentationGroups.set([]);
    this.presentationGroupsError.set('');
    this.brandId = '';
    this.scaleId = '';
    this.articleNumber = '';
    this.issueNumber = '';
    this.prototypeModel = '';
    this.prototypeProductionYears = '';
    this.prototypeProductionYearsSource = '';
    this.colourName = '';
    this.releaseDate = '';
    this.displayOrder = 0;
    this.aliasesToAdd = '';
    this.decisionComment = '';
    this.revokeReason = '';
    this.resetUploadForm();
    this.formBaseline = this.formSnapshot();
    this.uploadReturnFocus = null;
  }

  private isCurrentView(generation: number, itemId: string): boolean {
    return !this.destroyed && generation === this.viewGeneration && itemId === this.itemId;
  }

  private loadReferenceData(): void {
    forkJoin({
      manufacturers: this.authoring.list('manufacturers'),
      series: this.authoring.list('series'),
      brands: this.catalogue.listBrands(),
      scales: this.catalogue.listScales(),
    }).subscribe({
      next: ({ manufacturers, series, brands, scales }) => {
        this.manufacturers.set(manufacturers);
        this.series.set(series);
        this.brands.set(brands.items);
        this.scales.set(scales.items);
        this.applyCreationContext();
      },
      error: (reason) => this.error.set(this.authoring.errorMessage(reason)),
    });
  }

  private applyCreationContext(): void {
    if (!this.creationContext || this.itemId) return;
    const context = this.creationContext;
    const series = this.series().find((row) => row.id === context.series);
    const manufacturerId = context.manufacturer || series?.manufacturer_id || '';
    this.manufacturerId = this.manufacturers().some((row) => row.id === manufacturerId)
      ? manufacturerId
      : '';
    this.seriesId =
      this.manufacturerId && series?.manufacturer_id === this.manufacturerId ? series.id : '';
    if (this.formBaseline !== null) {
      const baseline = JSON.parse(this.formBaseline) as Record<string, unknown>;
      baseline['manufacturerId'] = this.manufacturerId;
      baseline['seriesId'] = this.seriesId;
      baseline['presentationGroupKey'] = this.presentationGroupKey;
      this.formBaseline = JSON.stringify(baseline);
    }
  }

  protected loadPresentationGroups(): void {
    if (!this.isOwner() || !this.isNew()) return;
    const generation = this.viewGeneration;
    this.presentationGroupsError.set('');
    this.subscriptions.add(
      this.authoring.presentationGroups().subscribe({
        next: (groups) => {
          if (!this.isCurrentView(generation, '')) return;
          this.presentationGroups.set(groups);
          if (
            this.presentationGroupKey &&
            !groups.some((group) => group.key === this.presentationGroupKey)
          ) {
            this.presentationGroupsError.set(
              $localize`:@@catalogueGroupingUnavailable:The requested Catalogue grouping is unavailable. Choose an available grouping to continue.`,
            );
          }
        },
        error: () => {
          if (!this.isCurrentView(generation, '')) return;
          this.presentationGroupsError.set(
            $localize`:@@catalogueGroupsLoadFailed:Could not load Catalogue groupings.`,
          );
        },
      }),
    );
  }

  private loadHistoryEntry(preferredCandidateId?: string, loadLiveWorkspace = true): void {
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.loading.set(true);
    this.timeline.get(itemId, { limit: 25 }).subscribe({
      next: (page) => {
        if (!this.isCurrentView(generation, itemId)) return;
        this.initialTimeline.set(page);
        if (page.item.is_tombstone) {
          this.tombstoneTimeline.set(page);
          this.loading.set(false);
          return;
        }
        if (page.item.editorial_state === 'deleted') {
          this.loading.set(false);
          return;
        }
        if (loadLiveWorkspace) this.loadWorkspace(true, preferredCandidateId);
        else this.loading.set(false);
      },
      error: (reason) => {
        if (!this.isCurrentView(generation, itemId)) return;
        this.loading.set(false);
        this.handleMediaError(reason);
      },
    });
  }

  protected loadWorkspace(showLoading = true, preferredCandidateId?: string): void {
    if (!this.itemId || this.destroyed) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    if (showLoading) this.loading.set(true);
    const previousCandidate = preferredCandidateId ?? this.activeCandidateId();
    forkJoin({
      review: this.media.getIllustrationReviewItem(itemId),
      publication: this.media.getItemPublication(itemId),
      record: this.isOwner()
        ? this.authoring.get('items', itemId)
        : of<AuthoringRecord | null>(null),
      publicItem: this.catalogue.getItem(itemId).pipe(catchError(() => of(null))),
      quickIntent: this.isOwner()
        ? this.media
            .getLatestQuickPublishIntent(itemId)
            .pipe(
              catchError((reason: unknown) =>
                reason instanceof HttpErrorResponse && reason.status === 404
                  ? of<CatalogueQuickPublishIntent | null>(null)
                  : throwError(() => reason),
              ),
            )
        : of<CatalogueQuickPublishIntent | null>(null),
    })
      .pipe(
        finalize(() => {
          if (this.isCurrentView(generation, itemId)) this.loading.set(false);
        }),
      )
      .subscribe({
        next: ({ review, publication, record, publicItem, quickIntent }) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.review.set(review);
          this.publication.set(publication);
          this.publicItem.set(publicItem);
          this.quickIntent.set(quickIntent);
          this.publicImageFailed.set(false);
          this.failedMediaImages.set(new Set());
          if (record && !this.hasMetadataChanges()) {
            this.record.set(record);
            this.populateRecordForm(record);
          }
          if (this.recordState() === 'deleted') return;
          const candidates = review.media_history.filter(
            (entry) => entry.source === 'catalogue_media',
          );
          const nextCandidate =
            candidates.find((entry) => entry.id === previousCandidate)?.id ??
            candidates.find(
              (entry) =>
                quickIntent?.status !== 'published' && entry.id === quickIntent?.catalogue_media_id,
            )?.id ??
            review.selection?.media_id ??
            candidates[0]?.id ??
            '';
          this.activeCandidateId.set(nextCandidate);
          if (nextCandidate) this.loadCandidate(nextCandidate);
          else this.candidate.set(null);
          if (
            quickIntent &&
            ['processing', 'advancing'].includes(quickIntent.status) &&
            !this.pollTimer
          ) {
            this.quickPollCount = 0;
            this.scheduleQuickPoll(quickIntent.id);
          }
        },
        error: (reason) => {
          if (this.isCurrentView(generation, itemId)) this.handleMediaError(reason);
        },
      });
  }

  private loadCandidate(id: string): void {
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.media.getForReview(id).subscribe({
      next: (candidate) => {
        if (this.isCurrentView(generation, itemId) && this.activeCandidateId() === id) {
          this.candidate.set(candidate);
        }
      },
      error: (reason) => {
        if (this.isCurrentView(generation, itemId) && this.activeCandidateId() === id) {
          this.handleMediaError(reason);
        }
      },
    });
  }

  private schedulePoll(id: string): void {
    if (this.destroyed || this.pollCount >= MAX_PROCESSING_POLLS) return;
    if (this.pollTimer) clearTimeout(this.pollTimer);
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    const delay = Math.min(1500 + this.pollCount * 250, 4000);
    this.pollTimer = setTimeout(() => {
      if (this.isCurrentView(generation, itemId)) this.pollSubmission(id, true);
    }, delay);
  }

  private scheduleQuickPoll(id: string): void {
    if (this.destroyed || this.quickPollCount >= MAX_PROCESSING_POLLS) return;
    if (this.pollTimer) clearTimeout(this.pollTimer);
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    const delay = Math.min(1500 + this.quickPollCount * 250, 4000);
    this.pollTimer = setTimeout(() => {
      if (this.isCurrentView(generation, itemId)) this.pollQuickIntent(id, true);
    }, delay);
  }

  private pollQuickIntent(id: string, automatic: boolean): void {
    if (this.destroyed || this.busy()) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    if (!automatic) this.busy.set(true);
    this.media
      .getQuickPublishIntent(id)
      .pipe(
        finalize(() => {
          if (!automatic && this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (intent) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.quickIntent.set(intent);
          this.quickPollCount += 1;
          if (['processing', 'advancing'].includes(intent.status)) {
            this.uploadStage.set(intent.status === 'processing' ? 'processing' : 'idle');
            if (automatic && this.quickPollCount < MAX_PROCESSING_POLLS) {
              this.scheduleQuickPoll(id);
            } else if (this.quickPollCount >= MAX_PROCESSING_POLLS) {
              this.notice.set('');
            }
            return;
          }
          this.uploadStage.set('idle');
          if (intent.status === 'published') {
            this.notice.set('');
          }
          this.loadWorkspace(false, intent.catalogue_media_id);
        },
        error: (reason) => {
          if (this.isCurrentView(generation, itemId)) this.handleMediaError(reason);
        },
      });
  }

  private pollSubmission(id: string, automatic: boolean): void {
    if (this.destroyed || this.busy()) return;
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    if (!automatic) this.busy.set(true);
    this.media
      .getSubmission(id)
      .pipe(
        finalize(() => {
          if (!automatic && this.isCurrentView(generation, itemId)) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (submission) => {
          if (!this.isCurrentView(generation, itemId)) return;
          this.candidate.set(submission);
          this.pollCount += 1;
          if (PROCESSING_STATUSES.has(submission.status)) {
            this.uploadStage.set('processing');
            if (automatic && this.pollCount < MAX_PROCESSING_POLLS) this.schedulePoll(id);
            else if (this.pollCount >= MAX_PROCESSING_POLLS) {
              this.notice.set(
                $localize`:@@catalogueWorkspacePollingPaused:Automatic refresh paused. Processing may continue; refresh when you are ready.`,
              );
            }
            return;
          }
          this.uploadStage.set('idle');
          this.notice.set(
            submission.status === 'pending_review'
              ? $localize`:@@catalogueWorkspaceProcessingComplete:Processing complete. The candidate is ready for technical review.`
              : submission.status === 'failed'
                ? $localize`:@@catalogueWorkspaceProcessingFailed:Processing failed. Review the diagnostic details or upload a replacement.`
                : $localize`:@@catalogueWorkspaceProcessingUpdated:Candidate processing state updated.`,
          );
          this.loadWorkspace(false, id);
        },
        error: (reason) => {
          if (this.isCurrentView(generation, itemId)) this.handleMediaError(reason);
        },
      });
  }

  private verifyPublicProjection(): void {
    const generation = this.viewGeneration;
    const itemId = this.itemId;
    this.verificationPending.set(true);
    this.publicImageLoaded.set(false);
    this.publicImageFailed.set(false);
    this.catalogue.getItem(itemId).subscribe({
      next: (item) => {
        if (!this.isCurrentView(generation, itemId)) return;
        this.publicItem.set(item);
        if (!item.primary_image) {
          this.verificationPending.set(false);
          this.error.set(
            $localize`:@@catalogueWorkspacePublicProjectionMissing:The checkpoint succeeded, but the public Catalogue does not expose an image. Publication is not verified.`,
          );
        }
      },
      error: () => {
        if (!this.isCurrentView(generation, itemId)) return;
        this.verificationPending.set(false);
        this.error.set(
          $localize`:@@catalogueWorkspacePublicProjectionUnavailable:The checkpoint succeeded, but the public Catalogue projection could not be verified. Refresh before reporting success.`,
        );
      },
    });
  }

  private populateRecordForm(record: AuthoringRecord): void {
    this.name = record.name;
    this.displayNameEn = record.display_name_en ?? '';
    this.displayNameRu = record.display_name_ru ?? '';
    this.descriptionEn = record.description_en ?? '';
    this.descriptionRu = record.description_ru ?? '';
    this.manufacturerId = record.manufacturer_id ?? '';
    this.seriesId = record.series_id ?? '';
    this.brandId = record.brand_id ?? '';
    this.scaleId = record.scale_id ?? '';
    this.articleNumber = record.article_number ?? '';
    this.issueNumber = record.issue_number ?? '';
    this.prototypeModel = record.prototype_model ?? '';
    this.prototypeProductionYears = record.prototype_production_years ?? '';
    this.prototypeProductionYearsSource = record.prototype_production_years_source ?? '';
    this.colourName = record.colour_name ?? '';
    this.releaseDate = record.release_date ?? '';
    this.displayOrder = record.display_order ?? 0;
    this.aliasesToAdd = '';
    this.formBaseline = this.formSnapshot();
  }

  private recordInput(): AuthoringInput {
    return {
      name: this.name.trim(),
      display_name_en: this.displayNameEn.trim() || null,
      display_name_ru: this.displayNameRu.trim() || null,
      description_en: this.descriptionEn.trim() || null,
      description_ru: this.descriptionRu.trim() || null,
      manufacturer_id: this.manufacturerId || null,
      series_id: this.seriesId || null,
      brand_id: this.brandId || null,
      scale_id: this.scaleId || null,
      article_number: this.articleNumber.trim() || null,
      issue_number: this.issueNumber.trim() || null,
      prototype_model: this.prototypeModel.trim() || null,
      prototype_production_years: this.prototypeProductionYears.trim() || null,
      prototype_production_years_source: this.prototypeProductionYears.trim()
        ? this.prototypeProductionYearsSource.trim() || null
        : null,
      colour_name: this.colourName.trim() || null,
      release_date: this.releaseDate || null,
      display_order: this.displayOrder,
      aliases: this.aliasesToAdd
        .split(/[\n,]/)
        .map((value) => value.trim())
        .filter(Boolean),
      ...(this.isNew() && this.presentationGroupKey
        ? { presentation_group_key: this.presentationGroupKey }
        : {}),
    };
  }

  private startMutation(): void {
    this.busy.set(true);
    this.error.set('');
    this.notice.set('');
    this.recordConflict.set(false);
  }

  private handleMediaError(reason: unknown): void {
    this.error.set(this.media.errorMessage(reason));
  }

  private errorCode(reason: unknown): string {
    return reason instanceof HttpErrorResponse && typeof reason.error?.detail?.code === 'string'
      ? reason.error.detail.code
      : '';
  }

  private mediaDeclaration(): CatalogueMediaDeclaration {
    if (!this.rightsBasis) throw new Error('CATALOGUE_MEDIA_RIGHTS_BASIS_REQUIRED');
    return {
      rights_basis: this.rightsBasis,
      rights_confirmed: this.rightsConfirmed,
      source_url: this.sourceUrl.trim() || undefined,
      licence_name: this.licenceName.trim() || undefined,
      licence_url: this.licenceUrl.trim() || undefined,
      permission_reference: this.permissionReference.trim() || undefined,
      evidence_note: this.evidenceNote.trim() || undefined,
      attribution_required: this.attributionRequired,
      public_attribution: this.publicAttribution.trim() || undefined,
      caption: this.caption.trim() || undefined,
    };
  }

  private resetUploadForm(): void {
    this.uploadError.set('');
    if (this.filePreviewUrl) URL.revokeObjectURL(this.filePreviewUrl);
    this.filePreviewUrl = '';
    this.selectedFile = null;
    this.rightsConfirmed = false;
    this.clientRequestId = null;
    this.transferredSubmission = null;
    this.contentKind = 'prototype_illustration';
    this.prototypeGranularity = 'exact_modification';
    this.rightsBasis = 'generated';
    this.sourceUrl = '';
    this.licenceName = '';
    this.licenceUrl = '';
    this.permissionReference = '';
    this.evidenceNote =
      'File supplied directly by the catalogue administrator through the model editor.';
    this.attributionRequired = false;
    this.publicAttribution = '';
    this.caption = '';
    this.rightsConfirmed = false;
    this.quickPublishDraftConfirmed.set(false);
    this.imageBaseline = this.imageSnapshot();
  }

  private uploadMediaType(file: File): string {
    const declared = file.type.toLowerCase();
    if (['image/jpeg', 'image/png', 'image/webp'].includes(declared)) return declared;
    const extension = file.name.toLowerCase().split('.').pop();
    const types: Record<string, string> = {
      jpg: 'image/jpeg',
      jpeg: 'image/jpeg',
      png: 'image/png',
      webp: 'image/webp',
    };
    const inferred = extension ? types[extension] : undefined;
    if (!inferred) throw new Error('MEDIA_TYPE_UNSUPPORTED');
    return inferred;
  }

  private safeReturnUrl(value: string | null): string {
    return safeCatalogueEditorReturn(value);
  }
}
