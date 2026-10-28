import {
  Component,
  computed,
  HostListener,
  inject,
  OnDestroy,
  OnInit,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, forkJoin, Subscription, switchMap, takeWhile, timer } from 'rxjs';

import { AuthService } from '../core/auth.service';
import {
  CatalogueIllustrationBatchPreview,
  CatalogueBatchPublication,
  CatalogueBatchPublicationItem,
  CatalogueIllustrationCandidateSource,
  CatalogueIllustrationCohort,
  CatalogueIllustrationImageState,
  CatalogueIllustrationMediaHistoryEntry,
  CatalogueIllustrationPublicState,
  CatalogueIllustrationQueuePublicationState,
  CatalogueIllustrationQueueState,
  CatalogueIllustrationReviewDetail,
  CatalogueIllustrationReviewItem,
  CatalogueIllustrationReviewState,
  CatalogueMediaService,
} from '../core/catalogue-media.service';
import {
  CatalogueManufacturer,
  CatalogueManufacturerGroup,
  CatalogueSeries,
  CatalogueService,
  SARATOV_HISTORICAL_LINEAGE_GROUP,
} from '../core/catalogue.service';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';

const SARATOV_MAKER_VALUE = 'group:saratov-lineage';

@Component({
  imports: [CatalogueMediaPlaceholder, FormsModule, RouterLink],
  selector: 'app-catalogue-media-review-page',
  styleUrl: './media-review-page.scss',
  templateUrl: './media-review-page.html',
})
export class CatalogueMediaReviewPage implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueMediaService);
  private readonly auth = inject(AuthService);
  private readonly catalogueApi = inject(CatalogueService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private routeSubscription?: Subscription;
  private listSubscription?: Subscription;
  private detailSubscription?: Subscription;
  private referenceSubscription?: Subscription;
  private cohortSubscription?: Subscription;
  private batchSubscription?: Subscription;
  private batchCommandSubscription?: Subscription;
  private batchHistorySubscription?: Subscription;
  private listGeneration = 0;
  private detailGeneration = 0;
  private focusFrame: number | null = null;

  protected readonly rows = signal<CatalogueIllustrationReviewItem[]>([]);
  protected readonly manufacturers = signal<CatalogueManufacturer[]>([]);
  protected readonly manufacturerGroups = signal<CatalogueManufacturerGroup[]>([]);
  protected readonly series = signal<CatalogueSeries[]>([]);
  protected readonly detail = signal<CatalogueIllustrationReviewDetail | null>(null);
  protected readonly cohort = signal<CatalogueIllustrationCohort | null>(null);
  protected readonly batchPreview = signal<CatalogueIllustrationBatchPreview | null>(null);
  protected readonly batchPublication = signal<CatalogueBatchPublication | null>(null);
  protected readonly batchHistory = signal<CatalogueBatchPublication[]>([]);
  protected readonly selectedIds = signal<string[]>([]);
  protected readonly loading = signal(true);
  protected readonly detailLoading = signal(false);
  protected readonly filtersLoading = signal(true);
  protected readonly batchLoading = signal(false);
  protected readonly batchStatusLoading = signal(false);
  protected readonly batchSubmitting = signal(false);
  protected readonly batchConfirming = signal(false);
  protected readonly advancedFiltersOpen = signal(false);
  protected readonly pending = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly readiness = signal({
    total: 0,
    suitable: 0,
    requires_review: 0,
    replacement_required: 0,
    no_image: 0,
    published: 0,
    public_reason: '' as string,
    scope_kind: 'catalogue' as 'catalogue' | 'manufacturer' | 'series' | 'presentation_group',
    search_applied: false,
  });
  protected readonly pageSize = 24;
  protected readonly saratovMakerValue = SARATOV_MAKER_VALUE;
  protected readonly isOwner = computed(() => Boolean(this.auth.user()?.is_owner_admin));
  protected readonly pageCount = computed(() =>
    Math.max(1, Math.ceil(this.total() / this.pageSize)),
  );
  protected readonly selectedCount = computed(() => this.selectedIds().length);
  protected readonly actionableBatchCount = computed(
    () =>
      this.batchPreview()?.items.filter(
        (item) => item.ready && (item.effect === 'new' || item.effect === 'replacement'),
      ).length ?? 0,
  );
  private readonly appliedFilters = signal({
    q: '',
    maker: '',
    series: '',
    status: '' as '' | CatalogueIllustrationQueueState,
    source: '' as '' | CatalogueIllustrationCandidateSource,
  });
  protected readonly activeFilterChips = computed(() => {
    const filters = this.appliedFilters();
    const chips: string[] = [];
    if (filters.q) {
      chips.push($localize`:@@catalogueIllustrationActiveSearch:Search: ${filters.q}`);
    }
    if (filters.status) {
      chips.push(this.imageStateLabel(filters.status));
    }
    if (filters.maker) {
      chips.push(this.makerFilterLabel(filters.maker));
    }
    if (filters.series) {
      chips.push(
        this.series().find((entry) => entry.id === filters.series)?.name ??
          $localize`:@@catalogueIllustrationSelectedSeries:Selected series`,
      );
    }
    if (filters.source) {
      chips.push(this.candidateSourceLabel(filters.source));
    }
    return chips;
  });

  protected search = '';
  protected maker = '';
  protected seriesId = '';
  protected queueState: '' | CatalogueIllustrationQueueState = '';
  protected candidateSource: '' | CatalogueIllustrationCandidateSource = '';
  protected comment = '';
  protected selectedItemId = '';
  protected focusItemId = '';
  private activeBatchId = '';
  private batchIdempotencyKey = '';
  private batchConfirmationTrigger: HTMLElement | null = null;

  ngOnInit(): void {
    this.loadManufacturers();
    this.loadBatchHistory();
    this.routeSubscription = this.route.queryParamMap.subscribe((params) => {
      this.search = params.get('q') ?? '';
      this.maker = params.get('maker') ?? '';
      this.seriesId = params.get('series') ?? '';
      this.queueState = this.validQueueState(params.get('status'));
      this.candidateSource = this.validCandidateSource(params.get('source'));
      this.appliedFilters.set({
        q: this.search,
        maker: this.maker,
        series: this.seriesId,
        status: this.queueState,
        source: this.candidateSource,
      });
      this.page.set(this.validPage(params.get('page')));
      this.selectedItemId = params.get('item') ?? '';
      this.focusItemId = params.get('focus') ?? this.selectedItemId;
      const selected = this.validSelectedIds(params.get('selected'));
      if (selected.join(',') !== this.selectedIds().join(',')) {
        this.selectedIds.set(selected);
        this.batchPreview.set(null);
      }
      const batchId = params.get('batch') ?? '';
      if (batchId && batchId !== this.activeBatchId) this.watchBatchPublication(batchId);
      else if (!batchId && this.activeBatchId) {
        this.batchCommandSubscription?.unsubscribe();
        this.activeBatchId = '';
        this.batchPublication.set(null);
      }
      this.comment = '';
      this.notice.set('');
      this.loadSeries();
      this.loadItems();
      if (this.selectedItemId) this.loadDetail(this.selectedItemId);
      else {
        this.detail.set(null);
        this.cohort.set(null);
      }
    });
  }

  ngOnDestroy(): void {
    this.listGeneration += 1;
    this.detailGeneration += 1;
    this.routeSubscription?.unsubscribe();
    this.listSubscription?.unsubscribe();
    this.detailSubscription?.unsubscribe();
    this.referenceSubscription?.unsubscribe();
    this.cohortSubscription?.unsubscribe();
    this.batchSubscription?.unsubscribe();
    this.batchCommandSubscription?.unsubscribe();
    this.batchHistorySubscription?.unsubscribe();
    if (this.focusFrame !== null) window.cancelAnimationFrame(this.focusFrame);
  }

  protected applyFilters(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        q: this.search.trim() || null,
        maker: this.maker || null,
        series: this.seriesId || null,
        status: this.queueState || null,
        source: this.candidateSource || null,
        state: null,
        page: null,
        item: null,
        focus: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected clearFilters(): void {
    this.search = '';
    this.maker = '';
    this.seriesId = '';
    this.queueState = '';
    this.candidateSource = '';
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        q: null,
        maker: null,
        series: null,
        status: null,
        source: null,
        state: null,
        page: null,
        item: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected makerChanged(): void {
    this.seriesId = '';
    this.loadSeries();
  }

  protected toggleAdvancedFilters(): void {
    this.advancedFiltersOpen.update((open) => !open);
  }

  protected goToPage(nextPage: number): void {
    if (nextPage < 1 || nextPage > this.pageCount() || nextPage === this.page()) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page: nextPage === 1 ? null : nextPage, item: null, focus: null },
      queryParamsHandling: 'merge',
    });
  }

  protected openItem(item: CatalogueIllustrationReviewItem): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { item: item.id, focus: item.id },
      queryParamsHandling: 'merge',
    });
  }

  protected isSelected(itemId: string): boolean {
    return this.selectedIds().includes(itemId);
  }

  protected toggleSelection(itemId: string, selected: boolean): void {
    const current = this.selectedIds();
    let next: string[];
    if (selected) {
      if (current.includes(itemId)) return;
      if (current.length >= 20) {
        this.error.set(
          $localize`:@@catalogueIllustrationSelectionLimit:Select no more than 20 models for one preview.`,
        );
        return;
      }
      next = [...current, itemId];
    } else {
      next = current.filter((id) => id !== itemId);
    }
    this.batchPreview.set(null);
    this.batchConfirming.set(false);
    this.batchIdempotencyKey = '';
    this.error.set('');
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { selected: next.length ? next.join(',') : null },
      queryParamsHandling: 'merge',
    });
  }

  protected clearSelection(): void {
    this.batchPreview.set(null);
    this.batchConfirming.set(false);
    this.batchIdempotencyKey = '';
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { selected: null },
      queryParamsHandling: 'merge',
    });
  }

  protected previewSelection(): void {
    const itemIds = this.selectedIds();
    if (!itemIds.length || this.batchLoading()) return;
    this.batchSubscription?.unsubscribe();
    this.batchLoading.set(true);
    this.batchPreview.set(null);
    this.batchConfirming.set(false);
    this.batchIdempotencyKey = '';
    this.error.set('');
    this.batchSubscription = this.api
      .previewIllustrationBatch(itemIds)
      .pipe(finalize(() => this.batchLoading.set(false)))
      .subscribe({
        next: (preview) => this.batchPreview.set(preview),
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  protected openBatchConfirmation(event: Event): void {
    if (!this.isOwner() || !this.actionableBatchCount() || this.batchSubmitting()) return;
    this.batchConfirmationTrigger = event.currentTarget as HTMLElement;
    this.batchIdempotencyKey ||= crypto.randomUUID();
    this.batchConfirming.set(true);
    window.requestAnimationFrame(() => document.getElementById('batch-confirm-publish')?.focus());
  }

  protected closeBatchConfirmation(): void {
    if (this.batchSubmitting()) return;
    this.batchConfirming.set(false);
    window.requestAnimationFrame(() => this.batchConfirmationTrigger?.focus());
  }

  @HostListener('document:keydown.escape')
  protected closeBatchConfirmationWithEscape(): void {
    if (this.batchConfirming()) this.closeBatchConfirmation();
  }

  protected confirmBatchPublication(): void {
    const preview = this.batchPreview();
    if (!this.isOwner() || !preview || !this.actionableBatchCount() || this.batchSubmitting())
      return;
    this.batchIdempotencyKey ||= crypto.randomUUID();
    this.batchSubmitting.set(true);
    this.error.set('');
    this.batchCommandSubscription?.unsubscribe();
    this.batchCommandSubscription = this.api
      .createIllustrationBatchPublication(preview, this.batchIdempotencyKey)
      .pipe(finalize(() => this.batchSubmitting.set(false)))
      .subscribe({
        next: (batch) => {
          this.batchConfirming.set(false);
          this.batchPublication.set(batch);
          this.activeBatchId = batch.id;
          void this.router.navigate([], {
            relativeTo: this.route,
            queryParams: { batch: batch.id },
            queryParamsHandling: 'merge',
          });
          this.watchBatchPublication(batch.id);
          this.loadBatchHistory();
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  protected closeBatchResult(): void {
    this.batchCommandSubscription?.unsubscribe();
    this.activeBatchId = '';
    this.batchPublication.set(null);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { batch: null },
      queryParamsHandling: 'merge',
    });
  }

  protected openBatchItem(item: CatalogueBatchPublicationItem): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { item: item.item_id, focus: item.item_id },
      queryParamsHandling: 'merge',
    });
  }

  protected openBatchHistory(batch: CatalogueBatchPublication): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { batch: batch.id },
      queryParamsHandling: 'merge',
    });
    if (batch.id !== this.activeBatchId) this.watchBatchPublication(batch.id);
  }

  protected workspaceReturnUrl(): string {
    return this.router.url;
  }

  protected closeItem(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { item: null },
      queryParamsHandling: 'merge',
    });
  }

  protected navigateDetail(itemId: string | null): void {
    if (!itemId) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { item: itemId, focus: itemId },
      queryParamsHandling: 'merge',
    });
  }

  protected decide(decision: 'suitable' | 'replacement_required'): void {
    const item = this.detail();
    const comment = this.comment.trim();
    if (!this.isOwner() || !item?.selection || this.pending()) return;
    if (decision === 'replacement_required' && !comment) {
      this.error.set(
        $localize`:@@catalogueIllustrationReplacementCommentRequired:Explain what must be replaced.`,
      );
      return;
    }
    this.pending.set(true);
    this.error.set('');
    this.api
      .decideIllustration(item, decision, comment)
      .pipe(finalize(() => this.pending.set(false)))
      .subscribe({
        next: () => {
          this.comment = '';
          this.notice.set(
            decision === 'suitable'
              ? $localize`:@@catalogueIllustrationSuitableSaved:Illustration marked suitable.`
              : $localize`:@@catalogueIllustrationReplacementSaved:Replacement requirement saved.`,
          );
          this.loadItems();
          this.loadDetail(item.id);
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  protected publishCohort(publish: boolean): void {
    const cohort = this.cohort();
    if (!cohort || !this.isOwner() || this.pending()) return;
    this.pending.set(true);
    this.error.set('');
    const request = publish
      ? this.api.publishIllustrationCohort(
          cohort.scope_kind,
          cohort.scope_key,
          cohort.readiness_fingerprint,
        )
      : this.api.unpublishIllustrationCohort(
          cohort.scope_kind,
          cohort.scope_key,
          $localize`:@@catalogueIllustrationOwnerUnpublishReason:Owner returned the cohort to review.`,
        );
    request.pipe(finalize(() => this.pending.set(false))).subscribe({
      next: (updated) => {
        this.cohort.set(updated);
        this.notice.set(
          publish
            ? updated.publication_state === 'active'
              ? $localize`:@@catalogueIllustrationCohortPublished:Cohort published.`
              : $localize`:@@catalogueIllustrationCohortChangedAfterPublish:The cohort changed after publication. Review the current readiness before publishing again.`
            : $localize`:@@catalogueIllustrationCohortUnpublished:Cohort returned to review.`,
        );
        this.loadItems();
        if (this.selectedItemId) this.loadDetail(this.selectedItemId);
      },
      error: (error) => this.error.set(this.api.errorMessage(error)),
    });
  }

  protected selectedMediaUrl(item: CatalogueIllustrationReviewItem): string {
    return item.selection?.detail_url ?? item.selection?.thumbnail_url ?? '';
  }

  protected cardMediaUrl(item: CatalogueIllustrationReviewItem): string {
    return (
      item.candidate_thumbnail_url ??
      item.selection?.thumbnail_url ??
      item.selection?.detail_url ??
      ''
    );
  }

  protected mediaHistoryUrl(entry: CatalogueIllustrationMediaHistoryEntry): string {
    return entry.url ?? '';
  }

  protected canSelectAlternative(entry: CatalogueIllustrationMediaHistoryEntry): boolean {
    return (
      this.isOwner() &&
      entry.source === 'catalogue_media' &&
      entry.status === 'approved' &&
      entry.id !== this.detail()?.selection?.media_id
    );
  }

  protected selectAlternative(entry: CatalogueIllustrationMediaHistoryEntry): void {
    const item = this.detail();
    const mediaId = entry.id;
    if (!item || !mediaId || !this.canSelectAlternative(entry) || this.pending()) return;
    this.pending.set(true);
    this.error.set('');
    this.api
      .selectCandidate(mediaId)
      .pipe(finalize(() => this.pending.set(false)))
      .subscribe({
        next: () => {
          this.notice.set(
            $localize`:@@catalogueMediaSelectedNotice:Candidate selected. Suitability review is required for these exact bytes.`,
          );
          this.loadItems();
          this.loadDetail(item.id);
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  protected itemMeta(item: CatalogueIllustrationReviewItem): string {
    return [
      item.series_name ?? item.manufacturer_name,
      item.issue_number ? `#${item.issue_number}` : null,
      item.article_number,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected reviewLabel(state: CatalogueIllustrationReviewState): string {
    return {
      requires_review: $localize`:@@catalogueIllustrationRequiresReview:Requires review`,
      suitable: $localize`:@@catalogueIllustrationSuitable:Suitable`,
      replacement_required: $localize`:@@catalogueIllustrationReplacementRequired:Replacement required`,
      no_image: $localize`:@@catalogueIllustrationMissingImage:Missing image`,
    }[state];
  }

  protected publicLabel(state: CatalogueIllustrationPublicState): string {
    return {
      published: $localize`:@@catalogueIllustrationPublished:Published`,
      withheld: $localize`:@@catalogueIllustrationNotPublic:Not public`,
    }[state];
  }

  protected imageStateLabel(state: CatalogueIllustrationImageState): string {
    return {
      no_image: $localize`:@@catalogueIllustrationQueueNoImage:No image`,
      processing: $localize`:@@catalogueIllustrationQueueProcessing:Processing`,
      needs_review: $localize`:@@catalogueIllustrationQueueNeedsReview:Needs review`,
      ready: $localize`:@@catalogueIllustrationQueueReady:Ready to publish`,
      published: $localize`:@@catalogueIllustrationQueuePublished:Published`,
      replacement: $localize`:@@catalogueIllustrationQueueReplacement:Replacement prepared`,
      failed: $localize`:@@catalogueIllustrationQueueFailed:Needs attention`,
    }[state];
  }

  protected candidateSourceLabel(source: CatalogueIllustrationCandidateSource | null): string {
    if (!source) return $localize`:@@catalogueIllustrationSourceUnknown:Source not set`;
    return {
      manual_upload: $localize`:@@catalogueIllustrationSourceManual:Manual upload`,
      factory: $localize`:@@catalogueIllustrationSourceFactory:Factory candidate`,
      migration: $localize`:@@catalogueIllustrationSourceMigration:Historical image`,
    }[source];
  }

  protected candidateCountNoun(count: number): string {
    const absolute = Math.abs(count);
    const remainder100 = absolute % 100;
    const remainder10 = absolute % 10;
    if (remainder10 === 1 && remainder100 !== 11) {
      return $localize`:@@catalogueIllustrationCandidateCountOne:image`;
    }
    if (remainder10 >= 2 && remainder10 <= 4 && (remainder100 < 12 || remainder100 > 14)) {
      return $localize`:@@catalogueIllustrationCandidateCountFew:images`;
    }
    return $localize`:@@catalogueIllustrationCandidateCount:images`;
  }

  protected publicationStateLabel(state: CatalogueIllustrationQueuePublicationState): string {
    return {
      unpublished: $localize`:@@catalogueIllustrationPublicationUnpublished:Not published`,
      legacy_cohort: $localize`:@@catalogueIllustrationPublicationLegacy:Published by historical cohort`,
      active: $localize`:@@catalogueIllustrationPublicationActive:Current public image`,
      replacement_staged: $localize`:@@catalogueIllustrationPublicationReplacementStaged:Replacement staged`,
      update_required: $localize`:@@catalogueIllustrationPublicationUpdateRequired:Publication needs review`,
      revoked: $localize`:@@catalogueIllustrationPublicationRevoked:Publication revoked`,
    }[state];
  }

  protected ownerActionLabel(item: CatalogueIllustrationReviewItem): string {
    if (!item.owner_action_required) {
      return item.image_state === 'processing'
        ? $localize`:@@catalogueIllustrationActionWait:Wait for processing`
        : $localize`:@@catalogueIllustrationActionComplete:No action required`;
    }
    return {
      no_image: $localize`:@@catalogueIllustrationActionAdd:Add an image`,
      processing: $localize`:@@catalogueIllustrationActionWait:Wait for processing`,
      needs_review: $localize`:@@catalogueIllustrationActionReview:Review candidate`,
      ready: $localize`:@@catalogueIllustrationActionPublish:Publish image`,
      published: $localize`:@@catalogueIllustrationActionComplete:No action required`,
      replacement: $localize`:@@catalogueIllustrationActionReviewReplacement:Review replacement`,
      failed: $localize`:@@catalogueIllustrationActionResolve:Resolve media issue`,
    }[item.image_state];
  }

  protected effectLabel(
    effect: CatalogueIllustrationBatchPreview['items'][number]['effect'],
  ): string {
    return {
      new: $localize`:@@catalogueIllustrationEffectNew:New public image`,
      replacement: $localize`:@@catalogueIllustrationEffectReplacement:Replace public image`,
      unchanged: $localize`:@@catalogueIllustrationEffectUnchanged:Public image unchanged`,
      withheld: $localize`:@@catalogueIllustrationEffectWithheld:Remains unpublished`,
    }[effect];
  }

  protected batchStatusLabel(status: CatalogueBatchPublication['status']): string {
    return {
      queued: $localize`:@@catalogueBatchStatusQueued:Waiting to start`,
      running: $localize`:@@catalogueBatchStatusRunning:Publishing selected images`,
      completed: $localize`:@@catalogueBatchStatusCompleted:Batch complete`,
      failed: $localize`:@@catalogueBatchStatusFailed:Batch stopped`,
    }[status];
  }

  protected batchResultLabel(result: CatalogueBatchPublicationItem['result']): string {
    if (!result) return $localize`:@@catalogueBatchResultPending:Pending`;
    return {
      success: $localize`:@@catalogueBatchResultSuccess:Published`,
      skipped: $localize`:@@catalogueBatchResultSkipped:Already current`,
      stale: $localize`:@@catalogueBatchResultStale:Changed — check again`,
      blocked: $localize`:@@catalogueBatchResultBlocked:Blocked`,
      failed: $localize`:@@catalogueBatchResultFailed:Needs attention`,
    }[result];
  }

  protected batchItemNeedsAction(item: CatalogueBatchPublicationItem): boolean {
    return item.result === 'stale' || item.result === 'blocked' || item.result === 'failed';
  }

  protected blockerLabel(blocker: string): string {
    const labels: Record<string, string> = {
      item_not_published: $localize`:@@catalogueIllustrationBlockerItemDraft:Model record is not published.`,
      item_merged: $localize`:@@catalogueIllustrationBlockerMerged:Model was merged into another record.`,
      manufacturer_not_published: $localize`:@@catalogueIllustrationBlockerManufacturer:Manufacturer is not published.`,
      series_not_published: $localize`:@@catalogueIllustrationBlockerSeries:Series is not published.`,
      selection_missing: $localize`:@@catalogueIllustrationBlockerSelection:No image is selected.`,
      checksum_missing: $localize`:@@catalogueIllustrationBlockerChecksum:Image checksum is missing.`,
      media_review_stale: $localize`:@@catalogueIllustrationBlockerMediaReview:Technical approval is out of date.`,
      media_not_approved: $localize`:@@catalogueIllustrationBlockerApproval:Image is not technically approved.`,
      rights_incomplete: $localize`:@@catalogueIllustrationBlockerRights:Rights information is incomplete.`,
      content_kind_invalid: $localize`:@@catalogueIllustrationBlockerKind:Image type is not allowed for publication.`,
      canonical_media_not_approved: $localize`:@@catalogueIllustrationBlockerCanonical:Canonical media is not approved.`,
      canonical_review_stale: $localize`:@@catalogueIllustrationBlockerCanonicalReview:Canonical media approval is out of date.`,
      canonical_media_mismatch: $localize`:@@catalogueIllustrationBlockerMismatch:Selected and canonical bytes do not match.`,
      canonical_rights_incomplete: $localize`:@@catalogueIllustrationBlockerCanonicalRights:Canonical media rights are incomplete.`,
      derivatives_incomplete: $localize`:@@catalogueIllustrationBlockerDerivatives:Required image sizes are not ready.`,
      suitability_missing: $localize`:@@catalogueIllustrationBlockerSuitability:Suitability has not been confirmed.`,
      suitability_stale: $localize`:@@catalogueIllustrationBlockerSuitabilityStale:Suitability confirmation is out of date.`,
      replacement_required: $localize`:@@catalogueIllustrationBlockerReplacement:A replacement is required.`,
    };
    return labels[blocker] ?? blocker.replaceAll('_', ' ');
  }

  protected publicReason(reason: string | null): string {
    if (!reason)
      return $localize`:@@catalogueIllustrationNoPublicReason:No publication reason supplied.`;
    const labels: Record<string, string> = {
      cohort_not_published: $localize`:@@catalogueIllustrationReasonCohortNotPublished:Cohort has not been published.`,
      missing_series: $localize`:@@catalogueIllustrationReasonMissingSeries:Series assignment is missing.`,
      missing_media: $localize`:@@catalogueIllustrationReasonMissingMedia:No eligible illustration is selected.`,
      review_incomplete: $localize`:@@catalogueIllustrationReasonReviewIncomplete:Review is incomplete.`,
      replacement_required: $localize`:@@catalogueIllustrationReasonReplacementRequired:A replacement is required.`,
      selected_media_not_approved: $localize`:@@catalogueIllustrationReasonMediaNotApproved:The selected media is not currently approved.`,
      no_current_selection: $localize`:@@catalogueIllustrationReasonMissingMedia:No eligible illustration is selected.`,
      no_matching_complete_cohort_publication: $localize`:@@catalogueIllustrationReasonCohortNotPublished:Cohort has not been published.`,
      complete_cohort_publication_active: $localize`:@@catalogueIllustrationReasonCohortPublished:Complete cohort publication is active.`,
      item_publication_active: $localize`:@@catalogueIllustrationReasonItemPublished:This model has an active Owner publication checkpoint.`,
      item_publication_revoked: $localize`:@@catalogueIllustrationReasonItemRevoked:The Owner revoked publication for this model.`,
      item_publication_update_required: $localize`:@@catalogueIllustrationReasonItemUpdateRequired:The model publication is withheld until its changed facts or media are reviewed again.`,
    };
    return labels[reason] ?? reason.replaceAll('_', ' ');
  }

  private loadItems(): void {
    const generation = ++this.listGeneration;
    this.listSubscription?.unsubscribe();
    this.loading.set(true);
    this.error.set('');
    this.listSubscription = this.api
      .listIllustrationReviewItems({
        q: this.search,
        manufacturerId: this.maker.startsWith('group:')
          ? undefined
          : this.maker.startsWith('manufacturer:')
            ? this.maker.slice(13)
            : this.maker || undefined,
        manufacturerGroup:
          this.maker.startsWith('group:') && this.maker !== SARATOV_MAKER_VALUE
            ? this.maker.slice(6)
            : undefined,
        presentationGroup:
          this.maker === SARATOV_MAKER_VALUE ? SARATOV_HISTORICAL_LINEAGE_GROUP : undefined,
        seriesId: this.seriesId || undefined,
        queueState: this.queueState || undefined,
        candidateSource: this.candidateSource || undefined,
        page: this.page(),
        pageSize: this.pageSize,
      })
      .pipe(
        finalize(() => {
          if (generation === this.listGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (generation !== this.listGeneration) return;
          this.rows.set(result.items);
          this.total.set(result.total);
          this.cohort.set(result.cohort);
          this.readiness.set({
            total: result.summary.item_count,
            suitable: result.summary.suitable_count,
            requires_review: result.summary.requires_review_count,
            replacement_required: result.summary.replacement_required_count,
            no_image: result.summary.no_image_count,
            published: result.summary.published_count,
            public_reason: '',
            scope_kind: result.summary.scope_kind,
            search_applied: result.summary.search_applied,
          });
          if (!this.selectedItemId) this.scheduleGridFocusRestore();
          if (!result.items.length && result.total > 0 && this.page() > 1) {
            this.goToPage(this.page() - 1);
          }
        },
        error: (error) => {
          if (generation === this.listGeneration) this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private watchBatchPublication(batchId: string): void {
    this.batchCommandSubscription?.unsubscribe();
    this.activeBatchId = batchId;
    this.batchStatusLoading.set(true);
    this.batchCommandSubscription = timer(0, 1200)
      .pipe(
        switchMap(() => this.api.getIllustrationBatchPublication(batchId)),
        takeWhile((batch) => batch.status !== 'completed' && batch.status !== 'failed', true),
        finalize(() => this.batchStatusLoading.set(false)),
      )
      .subscribe({
        next: (batch) => {
          this.batchPublication.set(batch);
          if (batch.status === 'completed' || batch.status === 'failed') {
            this.loadItems();
            this.loadBatchHistory();
          }
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  private loadBatchHistory(): void {
    this.batchHistorySubscription?.unsubscribe();
    this.batchHistorySubscription = this.api.listIllustrationBatchPublications(1, 10).subscribe({
      next: (history) => this.batchHistory.set(history.items),
      error: (error) => this.error.set(this.api.errorMessage(error)),
    });
  }

  private loadDetail(itemId: string): void {
    const generation = ++this.detailGeneration;
    this.detailSubscription?.unsubscribe();
    this.detailLoading.set(true);
    this.error.set('');
    this.detailSubscription = this.api
      .getIllustrationReviewItem(itemId)
      .pipe(
        finalize(() => {
          if (generation === this.detailGeneration) this.detailLoading.set(false);
        }),
      )
      .subscribe({
        next: (detail) => {
          if (generation !== this.detailGeneration) return;
          this.detail.set(detail);
          this.loadCohort(detail);
        },
        error: (error) => {
          if (generation === this.detailGeneration) this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private loadCohort(item: CatalogueIllustrationReviewItem): void {
    this.cohortSubscription?.unsubscribe();
    const scope = this.cohortScope(item);
    if (!scope) {
      this.cohort.set(null);
      return;
    }
    this.cohortSubscription = this.api.getIllustrationCohort(scope.kind, scope.key).subscribe({
      next: (cohort) => this.cohort.set(cohort),
      error: (error) => this.error.set(this.api.errorMessage(error)),
    });
  }

  private cohortScope(
    item: CatalogueIllustrationReviewItem,
  ): { kind: CatalogueIllustrationCohort['scope_kind']; key: string } | null {
    if (item.presentation_group) {
      return { kind: 'presentation_group', key: item.presentation_group };
    }
    return item.series_id
      ? { kind: 'series', key: item.series_id }
      : { kind: 'manufacturer', key: item.manufacturer_id };
  }

  private loadManufacturers(): void {
    this.referenceSubscription?.unsubscribe();
    this.referenceSubscription = forkJoin({
      manufacturers: this.catalogueApi.listManufacturers(),
      manufacturerGroups: this.catalogueApi.listManufacturerGroups(),
    }).subscribe({
      next: ({ manufacturers, manufacturerGroups }) => {
        this.manufacturers.set(manufacturers.items);
        this.manufacturerGroups.set(manufacturerGroups.items);
      },
      error: (error) => this.error.set(this.catalogueApi.errorMessage(error)),
    });
  }

  private loadSeries(): void {
    this.filtersLoading.set(true);
    const manufacturerId = this.maker.startsWith('group:')
      ? undefined
      : this.maker.startsWith('manufacturer:')
        ? this.maker.slice(13)
        : this.maker || undefined;
    const group = this.maker.startsWith('group:') ? this.maker.slice(6) : undefined;
    this.catalogueApi
      .listSeries(manufacturerId, group)
      .pipe(finalize(() => this.filtersLoading.set(false)))
      .subscribe({
        next: (page) => this.series.set(page.items),
        error: (error) => this.error.set(this.catalogueApi.errorMessage(error)),
      });
  }

  protected groupLabel(group: CatalogueManufacturerGroup): string {
    const labels: Record<string, string> = {
      deagostini: 'DeAgostini',
      'nash-avtoprom': $localize`:@@cataloguePublicMakerNap:Our Autoprom`,
      'saratov-lineage': $localize`:@@cataloguePublicMakerSaratov:Saratov line`,
    };
    return group.display_name || group.name || labels[group.key] || group.key;
  }

  private makerFilterLabel(value: string): string {
    if (value === SARATOV_MAKER_VALUE) {
      return $localize`:@@cataloguePublicMakerSaratov:Saratov line`;
    }
    if (value.startsWith('group:')) {
      const key = value.slice(6);
      const group = this.manufacturerGroups().find((entry) => entry.key === key);
      return group ? this.groupLabel(group) : key;
    }
    const manufacturerId = value.startsWith('manufacturer:') ? value.slice(13) : value;
    return (
      this.manufacturers().find((entry) => entry.id === manufacturerId)?.name ??
      $localize`:@@catalogueIllustrationSelectedManufacturer:Selected manufacturer`
    );
  }

  private scheduleGridFocusRestore(): void {
    if (!this.focusItemId) return;
    if (this.focusFrame !== null) window.cancelAnimationFrame(this.focusFrame);
    this.focusFrame = window.requestAnimationFrame(() => {
      this.focusFrame = null;
      this.restoreGridFocus();
    });
  }

  private restoreGridFocus(): void {
    if (!this.focusItemId) return;
    const active = document.activeElement;
    if (
      active &&
      active !== document.body &&
      active !== document.documentElement &&
      !active.classList.contains('back-link')
    )
      return;
    const target =
      document.getElementById(`review-item-${this.focusItemId}`) ??
      document.getElementById('review-grid-return');
    target?.focus({ preventScroll: true });
    target?.scrollIntoView?.({ block: 'nearest' });
  }

  protected summaryScopeLabel(): string {
    return {
      catalogue: $localize`:@@catalogueIllustrationSummaryCatalogue:Entire Catalogue`,
      manufacturer: $localize`:@@catalogueIllustrationSummaryManufacturer:Selected manufacturer / publisher`,
      series: $localize`:@@catalogueIllustrationSummarySeries:Selected series`,
      presentation_group: $localize`:@@catalogueIllustrationSummaryGroup:Selected historical group`,
    }[this.readiness().scope_kind];
  }

  private validPage(value: string | null): number {
    const parsed = Number(value);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : 1;
  }

  private validQueueState(value: string | null): '' | CatalogueIllustrationQueueState {
    return value === 'no_image' ||
      value === 'processing' ||
      value === 'needs_review' ||
      value === 'ready' ||
      value === 'published' ||
      value === 'replacement'
      ? value
      : '';
  }

  private validCandidateSource(value: string | null): '' | CatalogueIllustrationCandidateSource {
    return value === 'manual_upload' || value === 'factory' || value === 'migration' ? value : '';
  }

  private validSelectedIds(value: string | null): string[] {
    if (!value) return [];
    const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
    return [...new Set(value.split(',').filter((id) => uuid.test(id)))].slice(0, 20);
  }

  protected previousItemId(): string | null {
    return this.adjacentItemId(-1);
  }

  protected nextItemId(): string | null {
    return this.adjacentItemId(1);
  }

  private adjacentItemId(offset: -1 | 1): string | null {
    const currentId = this.detail()?.id;
    const index = this.rows().findIndex((item) => item.id === currentId);
    return index >= 0 ? (this.rows()[index + offset]?.id ?? null) : null;
  }
}
