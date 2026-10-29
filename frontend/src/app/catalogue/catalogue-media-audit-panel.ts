import { DatePipe } from '@angular/common';
import { Component, computed, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, forkJoin, Subscription } from 'rxjs';

import { AuthService } from '../core/auth.service';
import {
  CatalogueMediaAuditAttentionReason,
  CatalogueMediaAuditFilters,
  CatalogueMediaAuditHistoryItem,
  CatalogueMediaAuditItem,
  CatalogueMediaAuditLineage,
  CatalogueMediaService,
} from '../core/catalogue-media.service';
import {
  CatalogueManufacturer,
  CatalogueSeries,
  CatalogueService,
} from '../core/catalogue.service';

type AuditWorkspaceView = 'images' | 'attention' | 'history';

@Component({
  imports: [DatePipe, FormsModule, RouterLink],
  selector: 'app-catalogue-media-audit-panel',
  styleUrl: './catalogue-media-audit-panel.scss',
  templateUrl: './catalogue-media-audit-panel.html',
})
export class CatalogueMediaAuditPanel implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueMediaService);
  private readonly auth = inject(AuthService);
  private readonly catalogueApi = inject(CatalogueService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private routeSubscription?: Subscription;
  private requestSubscription?: Subscription;
  private referencesSubscription?: Subscription;
  private seriesSubscription?: Subscription;
  private requestGeneration = 0;
  private focusFrame: number | null = null;

  protected readonly view = signal<AuditWorkspaceView>('images');
  protected readonly candidates = signal<CatalogueMediaAuditItem[]>([]);
  protected readonly events = signal<CatalogueMediaAuditHistoryItem[]>([]);
  protected readonly manufacturers = signal<CatalogueManufacturer[]>([]);
  protected readonly series = signal<CatalogueSeries[]>([]);
  protected readonly loading = signal(true);
  protected readonly filtersLoading = signal(true);
  protected readonly advancedOpen = signal(false);
  protected readonly error = signal('');
  protected readonly nextCursor = signal<string | null>(null);
  protected readonly pageNumber = signal(1);
  protected readonly brokenPreviews = signal<ReadonlySet<string>>(new Set());
  protected readonly isOwner = computed(() => Boolean(this.auth.user()?.is_owner_admin));

  protected search = '';
  protected manufacturerId = '';
  protected seriesId = '';
  protected source: '' | CatalogueMediaAuditLineage = '';
  protected technicalState = '';
  protected rights = '';
  protected selected = '';
  protected suitability = '';
  protected publication = '';
  protected attentionReason: '' | CatalogueMediaAuditAttentionReason = '';
  protected orchestration = '';
  protected itemId = '';
  protected mediaId = '';
  protected dateFrom = '';
  protected dateTo = '';
  protected eventType = '';
  private cursor = '';
  private focusMediaId = '';

  protected readonly activeFilterChips = computed(() => {
    const chips: string[] = [];
    if (this.search) chips.push($localize`:@@catalogueMediaAuditChipSearch:Search: ${this.search}`);
    if (this.manufacturerId) {
      chips.push(
        this.manufacturers().find((row) => row.id === this.manufacturerId)?.name ??
          $localize`:@@catalogueMediaAuditSelectedManufacturer:Selected manufacturer`,
      );
    }
    if (this.seriesId) {
      chips.push(
        this.series().find((row) => row.id === this.seriesId)?.name ??
          $localize`:@@catalogueMediaAuditSelectedSeries:Selected series`,
      );
    }
    if (this.source) chips.push(this.lineageLabel(this.source));
    if (this.technicalState) chips.push(this.technicalLabel(this.technicalState));
    if (this.rights) chips.push(this.rightsLabel(this.rights));
    if (this.selected) chips.push(this.selectionLabel(this.selected));
    if (this.suitability) chips.push(this.suitabilityLabel(this.suitability));
    if (this.publication) chips.push(this.publicationLabel(this.publication));
    if (this.attentionReason) chips.push(this.attentionLabel(this.attentionReason));
    if (this.orchestration) chips.push(this.orchestrationLabel(this.orchestration));
    if (this.itemId) chips.push($localize`:@@catalogueMediaAuditExactModel:Exact model`);
    if (this.mediaId) chips.push($localize`:@@catalogueMediaAuditExactMedia:Exact image`);
    if (this.dateFrom || this.dateTo)
      chips.push($localize`:@@catalogueMediaAuditDateRange:Date range`);
    if (this.eventType) chips.push(this.eventLabel(this.eventType));
    return chips;
  });

  ngOnInit(): void {
    this.loadReferences();
    this.routeSubscription = this.route.queryParamMap.subscribe((params) => {
      const routeView = params.get('view');
      this.view.set(routeView === 'attention' || routeView === 'history' ? routeView : 'images');
      this.search = params.get('q') ?? '';
      this.manufacturerId = this.validUuid(params.get('maker'));
      this.seriesId = this.validUuid(params.get('series'));
      this.source = this.validSource(params.get('source'));
      this.technicalState = params.get('technical') ?? '';
      this.rights = params.get('rights') ?? '';
      this.selected = params.get('selected_state') ?? '';
      this.suitability = params.get('suitability') ?? '';
      this.publication = params.get('publication') ?? '';
      this.attentionReason = this.validAttentionReason(params.get('reason'));
      this.orchestration = params.get('orchestration') ?? '';
      this.itemId = this.validUuid(params.get('audit_item'));
      this.mediaId = this.validUuid(params.get('audit_media'));
      this.dateFrom = params.get('from') ?? '';
      this.dateTo = params.get('to') ?? '';
      this.eventType = params.get('event') ?? '';
      this.cursor = params.get('cursor') ?? '';
      this.pageNumber.set(this.validPage(params.get('audit_page')));
      this.focusMediaId = params.get('audit_focus') ?? '';
      this.brokenPreviews.set(new Set());
      this.loadSeries();
      this.load();
    });
  }

  ngOnDestroy(): void {
    this.requestGeneration += 1;
    this.routeSubscription?.unsubscribe();
    this.requestSubscription?.unsubscribe();
    this.referencesSubscription?.unsubscribe();
    this.seriesSubscription?.unsubscribe();
    if (this.focusFrame !== null) window.cancelAnimationFrame(this.focusFrame);
  }

  protected applyFilters(): void {
    const history = this.view() === 'history';
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        q: this.search.trim() || null,
        maker: this.manufacturerId || null,
        series: this.seriesId || null,
        source: this.source || null,
        technical: history ? null : this.technicalState || null,
        rights: history ? null : this.rights || null,
        selected_state: history ? null : this.selected || null,
        suitability: history ? null : this.suitability || null,
        publication: history ? null : this.publication || null,
        reason: this.view() === 'attention' ? this.attentionReason || null : null,
        orchestration: history ? null : this.orchestration || null,
        audit_item: this.itemId || null,
        audit_media: this.mediaId || null,
        from: this.dateFrom || null,
        to: this.dateTo || null,
        event: history ? this.eventType || null : null,
        cursor: null,
        audit_page: null,
        audit_focus: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected clearFilters(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        q: null,
        maker: null,
        series: null,
        source: null,
        technical: null,
        rights: null,
        selected_state: null,
        suitability: null,
        publication: null,
        reason: null,
        orchestration: null,
        audit_item: null,
        audit_media: null,
        from: null,
        to: null,
        event: null,
        cursor: null,
        audit_page: null,
        audit_focus: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected manufacturerChanged(): void {
    this.seriesId = '';
    this.loadSeries();
  }

  protected nextPage(): void {
    if (!this.nextCursor() || this.loading()) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        cursor: this.nextCursor(),
        audit_page: this.pageNumber() + 1,
        audit_focus: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected previousPage(): void {
    if (this.pageNumber() <= 1 || this.loading()) return;
    window.history.back();
  }

  protected candidateReturnUrl(mediaId: string): string {
    const tree = this.router.parseUrl(this.router.url);
    tree.queryParams['audit_focus'] = mediaId;
    return this.router.serializeUrl(tree);
  }

  protected markPreviewUnavailable(identity: string): void {
    this.brokenPreviews.update((current) => new Set([...current, identity]));
  }

  protected previewAvailable(identity: string, state: string, url: string | null): boolean {
    return state === 'available' && Boolean(url) && !this.brokenPreviews().has(identity);
  }

  protected toggleAdvancedFilters(): void {
    this.advancedOpen.update((open) => !open);
  }

  protected attentionLabel(reason: string): string {
    return (
      {
        processing_failed: $localize`:@@catalogueMediaAuditAttentionProcessingFailed:Processing failed`,
        rights_incomplete: $localize`:@@catalogueMediaAuditAttentionRights:Rights information is incomplete`,
        review_needed: $localize`:@@catalogueMediaAuditAttentionReview:Review is required`,
        missing_active_selection: $localize`:@@catalogueMediaAuditAttentionSelection:No active image is selected`,
        stale_suitability: $localize`:@@catalogueMediaAuditAttentionSuitability:Suitability must be checked again`,
        rejected_replacement: $localize`:@@catalogueMediaAuditAttentionReplacement:The prepared replacement was rejected`,
        stale_publication: $localize`:@@catalogueMediaAuditAttentionPublication:Publication is out of date`,
        quick_publish_pending: $localize`:@@catalogueMediaAuditAttentionQuickPending:Quick Publish is still running`,
        quick_publish_failed: $localize`:@@catalogueMediaAuditAttentionQuickFailed:Quick Publish needs review`,
        batch_pending: $localize`:@@catalogueMediaAuditAttentionBatchPending:Batch publication is still running`,
        batch_failed: $localize`:@@catalogueMediaAuditAttentionBatchFailed:Batch publication needs review`,
      }[reason] ?? reason.replaceAll('_', ' ')
    );
  }

  protected technicalLabel(state: string): string {
    const labels: Record<string, string> = {
      awaiting_upload: $localize`:@@catalogueMediaAuditAwaitingUpload:Awaiting upload`,
      quarantined: $localize`:@@catalogueMediaAuditQuarantined:Queued for processing`,
      processing: $localize`:@@catalogueMediaAuditProcessing:Processing`,
      pending_review: $localize`:@@catalogueMediaAuditPendingReview:Awaiting review`,
      approved: $localize`:@@catalogueMediaAuditApproved:Technically approved`,
      rejected: $localize`:@@catalogueMediaAuditRejected:Rejected`,
      withdrawn: $localize`:@@catalogueMediaAuditWithdrawn:Withdrawn`,
      hidden: $localize`:@@catalogueMediaAuditHidden:Hidden`,
      duplicate: $localize`:@@catalogueMediaAuditDuplicate:Duplicate candidate`,
      failed: $localize`:@@catalogueMediaAuditFailed:Processing failed`,
    };
    return labels[state] ?? state.replaceAll('_', ' ');
  }

  protected lineageLabel(source: string): string {
    return (
      {
        manual_upload: $localize`:@@catalogueIllustrationSourceManual:Manual upload`,
        factory: $localize`:@@catalogueIllustrationSourceFactory:Factory candidate`,
        migration: $localize`:@@catalogueIllustrationSourceMigration:Historical image`,
        unknown: $localize`:@@catalogueMediaAuditSourceUnknown:Source not evidenced`,
      }[source] ?? source
    );
  }

  protected rightsLabel(state: string): string {
    return state === 'complete'
      ? $localize`:@@catalogueMediaAuditRightsComplete:Rights recorded`
      : $localize`:@@catalogueMediaAuditRightsIncomplete:Rights incomplete`;
  }

  protected selectionLabel(state: string): string {
    return (
      {
        active: $localize`:@@catalogueMediaAuditSelectionActive:Selected now`,
        historical: $localize`:@@catalogueMediaAuditSelectionHistorical:Selected previously`,
        unselected: $localize`:@@catalogueMediaAuditSelectionNone:Never selected`,
      }[state] ?? state
    );
  }

  protected suitabilityLabel(state: string): string {
    return (
      {
        suitable: $localize`:@@catalogueIllustrationSuitable:Suitable`,
        replacement_required: $localize`:@@catalogueIllustrationReplacementRequired:Replacement required`,
        stale: $localize`:@@catalogueMediaAuditSuitabilityStale:Suitability is out of date`,
        none: $localize`:@@catalogueMediaAuditSuitabilityNone:Not assessed`,
      }[state] ?? state
    );
  }

  protected publicationLabel(state: string): string {
    return (
      {
        current: $localize`:@@catalogueMediaAuditPublicationCurrent:Visible in the Catalogue`,
        historical: $localize`:@@catalogueMediaAuditPublicationHistorical:Published previously`,
        stale: $localize`:@@catalogueMediaAuditPublicationStale:Publication needs update`,
        revoked: $localize`:@@catalogueMediaAuditPublicationRevoked:Publication revoked`,
        never: $localize`:@@catalogueMediaAuditPublicationNever:Never published`,
      }[state] ?? state
    );
  }

  protected orchestrationLabel(state: string): string {
    return (
      {
        quick_publish_pending: $localize`:@@catalogueMediaAuditQuickPending:Quick Publish pending`,
        quick_publish_failed: $localize`:@@catalogueMediaAuditQuickFailed:Quick Publish failed`,
        batch_pending: $localize`:@@catalogueMediaAuditBatchPending:Batch pending`,
        batch_failed: $localize`:@@catalogueMediaAuditBatchFailed:Batch failed`,
      }[state] ?? state
    );
  }

  protected eventLabel(type: string): string {
    const labels: Record<string, string> = {
      'media.submitted': $localize`:@@catalogueMediaAuditEventSubmitted:Image submitted`,
      'media.approved': $localize`:@@catalogueMediaAuditEventApproved:Image approved`,
      'media.rejected': $localize`:@@catalogueMediaAuditEventRejected:Image rejected`,
      'media.hidden': $localize`:@@catalogueMediaAuditEventHidden:Image hidden`,
      'media.unhidden': $localize`:@@catalogueMediaAuditEventUnhidden:Image restored`,
      'media.withdrawn': $localize`:@@catalogueMediaAuditEventWithdrawn:Image withdrawn`,
      'media.selected': $localize`:@@catalogueMediaAuditEventSelection:Active image changed`,
      'media.suitability_recorded': $localize`:@@catalogueMediaAuditEventSuitability:Suitability decided`,
      'publication.item_published': $localize`:@@catalogueMediaAuditEventPublished:Image published`,
      'publication.item_revoked': $localize`:@@catalogueMediaAuditEventRevoked:Publication revoked`,
      'publication.cohort_published': $localize`:@@catalogueMediaAuditEventCohortPublished:Historical cohort published`,
      'publication.cohort_revoked': $localize`:@@catalogueMediaAuditEventCohortRevoked:Historical cohort revoked`,
      'automation.quick_step': $localize`:@@catalogueMediaAuditEventQuick:Quick Publish step`,
      'automation.batch_result': $localize`:@@catalogueMediaAuditEventBatch:Batch publication result`,
    };
    return labels[type] ?? type.replaceAll('_', ' ').replaceAll('.', ' · ');
  }

  protected outcomeLabel(outcome: string | null): string {
    if (!outcome) return '';
    return (
      {
        suitable: $localize`:@@catalogueIllustrationSuitable:Suitable`,
        replacement_required: $localize`:@@catalogueIllustrationReplacementRequired:Replacement required`,
        submitted: $localize`:@@catalogueMediaAuditOutcomeSubmitted:Submitted`,
        selected: $localize`:@@catalogueMediaAuditOutcomeSelected:Selected`,
        approved: $localize`:@@catalogueMediaAuditApproved:Technically approved`,
        rejected: $localize`:@@catalogueMediaAuditRejected:Rejected`,
        'media.approved': $localize`:@@catalogueMediaAuditApproved:Technically approved`,
        'media.rejected': $localize`:@@catalogueMediaAuditRejected:Rejected`,
        'media.hidden': $localize`:@@catalogueMediaAuditHidden:Hidden`,
        'media.unhidden': $localize`:@@catalogueMediaAuditOutcomeRestored:Restored`,
        'media.withdrawn': $localize`:@@catalogueMediaAuditWithdrawn:Withdrawn`,
        published: $localize`:@@catalogueIllustrationPublished:Published`,
        revoked: $localize`:@@catalogueMediaAuditPublicationRevoked:Publication revoked`,
        succeeded: $localize`:@@catalogueMediaAuditOutcomeSucceeded:Succeeded`,
        skipped: $localize`:@@catalogueMediaAuditOutcomeSkipped:Skipped`,
        failed: $localize`:@@catalogueMediaAuditOutcomeFailed:Failed`,
        retryable: $localize`:@@catalogueMediaAuditOutcomeRetryable:Will retry safely`,
        stale: $localize`:@@catalogueMediaAuditOutcomeStale:Stopped because data changed`,
        blocked: $localize`:@@catalogueMediaAuditOutcomeBlocked:Blocked`,
      }[outcome] ?? outcome.replaceAll('_', ' ')
    );
  }

  private load(): void {
    const generation = ++this.requestGeneration;
    this.requestSubscription?.unsubscribe();
    this.loading.set(true);
    this.error.set('');
    const filters = this.filters();
    const settle = (): void => {
      if (generation === this.requestGeneration) this.loading.set(false);
    };
    if (this.view() === 'history') {
      this.requestSubscription = this.api
        .listMediaAuditHistory(filters)
        .pipe(finalize(settle))
        .subscribe({
          next: (response) => {
            if (generation !== this.requestGeneration) return;
            this.events.set(response.items);
            this.candidates.set([]);
            this.nextCursor.set(response.next_cursor);
            this.scheduleFocusRestore();
          },
          error: (error) => {
            if (generation === this.requestGeneration) this.error.set(this.api.errorMessage(error));
          },
        });
      return;
    }
    this.requestSubscription = this.api
      .listMediaAudit(filters)
      .pipe(finalize(settle))
      .subscribe({
        next: (response) => {
          if (generation !== this.requestGeneration) return;
          this.candidates.set(response.items);
          this.events.set([]);
          this.nextCursor.set(response.next_cursor);
          this.scheduleFocusRestore();
        },
        error: (error) => {
          if (generation === this.requestGeneration) this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private filters(): CatalogueMediaAuditFilters {
    return {
      view: this.view() === 'attention' ? 'attention' : 'images',
      cursor: this.cursor || undefined,
      limit: 25,
      q: this.search.trim() || undefined,
      manufacturerId: this.manufacturerId || undefined,
      seriesId: this.seriesId || undefined,
      itemId: this.itemId || undefined,
      mediaId: this.mediaId || undefined,
      source: this.source || undefined,
      technicalState: this.technicalState || undefined,
      rights: (this.rights || undefined) as CatalogueMediaAuditFilters['rights'],
      selected: (this.selected || undefined) as CatalogueMediaAuditFilters['selected'],
      suitability: (this.suitability || undefined) as CatalogueMediaAuditFilters['suitability'],
      publication: (this.publication || undefined) as CatalogueMediaAuditFilters['publication'],
      attentionReason: this.attentionReason || undefined,
      orchestration: this.orchestration || undefined,
      dateFrom: this.dateFrom ? `${this.dateFrom}T00:00:00Z` : undefined,
      dateTo: this.dateTo ? `${this.dateTo}T23:59:59.999Z` : undefined,
      eventTypes: this.eventType ? [this.eventType] : undefined,
    };
  }

  private loadReferences(): void {
    this.referencesSubscription = forkJoin({
      manufacturers: this.catalogueApi.listManufacturers(),
    }).subscribe({
      next: ({ manufacturers }) => this.manufacturers.set(manufacturers.items),
      error: (error) => this.error.set(this.catalogueApi.errorMessage(error)),
    });
  }

  private loadSeries(): void {
    this.seriesSubscription?.unsubscribe();
    this.filtersLoading.set(true);
    this.seriesSubscription = this.catalogueApi
      .listSeries(this.manufacturerId || undefined)
      .pipe(finalize(() => this.filtersLoading.set(false)))
      .subscribe({
        next: (page) => this.series.set(page.items),
        error: (error) => this.error.set(this.catalogueApi.errorMessage(error)),
      });
  }

  private scheduleFocusRestore(): void {
    if (!this.focusMediaId) return;
    if (this.focusFrame !== null) window.cancelAnimationFrame(this.focusFrame);
    this.focusFrame = window.requestAnimationFrame(() => {
      this.focusFrame = null;
      const target = document.getElementById(`media-audit-${this.focusMediaId}`);
      target?.focus({ preventScroll: true });
      target?.scrollIntoView({ block: 'center' });
    });
  }

  private validUuid(value: string | null): string {
    return value && /^[0-9a-f-]{36}$/i.test(value) ? value : '';
  }

  private validPage(value: string | null): number {
    const page = Number(value);
    return Number.isInteger(page) && page > 0 ? page : 1;
  }

  private validSource(value: string | null): '' | CatalogueMediaAuditLineage {
    return value === 'manual_upload' ||
      value === 'factory' ||
      value === 'migration' ||
      value === 'unknown'
      ? value
      : '';
  }

  private validAttentionReason(value: string | null): '' | CatalogueMediaAuditAttentionReason {
    const allowed: CatalogueMediaAuditAttentionReason[] = [
      'processing_failed',
      'rights_incomplete',
      'review_needed',
      'missing_active_selection',
      'stale_suitability',
      'rejected_replacement',
      'stale_publication',
      'quick_publish_pending',
      'quick_publish_failed',
      'batch_pending',
      'batch_failed',
    ];
    return value && allowed.includes(value as CatalogueMediaAuditAttentionReason)
      ? (value as CatalogueMediaAuditAttentionReason)
      : '';
  }
}
