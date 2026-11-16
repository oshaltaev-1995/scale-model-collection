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
const AUDIT_PAGE_PATH_LIMIT = 12;
const AUDIT_PAGE_PATH_ENCODED_LIMIT = 40_000;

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
  private readonly appliedFilters = signal({
    search: '',
    manufacturerId: '',
    seriesId: '',
    source: '' as '' | CatalogueMediaAuditLineage,
    technicalState: '',
    rights: '',
    selected: '',
    suitability: '',
    publication: '',
    attentionReason: '' as '' | CatalogueMediaAuditAttentionReason,
    orchestration: '',
    itemId: '',
    mediaId: '',
    dateFrom: '',
    dateTo: '',
    eventType: '',
  });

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
  private pagePath: string[] = [];
  private focusIdentity = '';

  protected readonly activeFilterChips = computed(() => {
    const filters = this.appliedFilters();
    const chips: string[] = [];
    if (filters.search)
      chips.push($localize`:@@catalogueMediaAuditChipSearch:Search: ${filters.search}`);
    if (filters.manufacturerId) {
      chips.push(
        this.manufacturers().find((row) => row.id === filters.manufacturerId)?.name ??
          $localize`:@@catalogueMediaAuditSelectedManufacturer:Selected manufacturer`,
      );
    }
    if (filters.seriesId) {
      chips.push(
        this.series().find((row) => row.id === filters.seriesId)?.name ??
          $localize`:@@catalogueMediaAuditSelectedSeries:Selected series`,
      );
    }
    if (filters.source) chips.push(this.lineageLabel(filters.source));
    if (filters.technicalState) chips.push(this.technicalLabel(filters.technicalState));
    if (filters.rights) chips.push(this.rightsLabel(filters.rights));
    if (filters.selected) chips.push(this.selectionLabel(filters.selected));
    if (filters.suitability) chips.push(this.suitabilityLabel(filters.suitability));
    if (filters.publication) chips.push(this.publicationLabel(filters.publication));
    if (filters.attentionReason) chips.push(this.attentionLabel(filters.attentionReason));
    if (filters.orchestration) chips.push(this.orchestrationLabel(filters.orchestration));
    if (filters.itemId) chips.push($localize`:@@catalogueMediaAuditExactModel:Exact model`);
    if (filters.mediaId) chips.push($localize`:@@catalogueMediaAuditExactMedia:Exact image`);
    if (filters.dateFrom || filters.dateTo)
      chips.push($localize`:@@catalogueMediaAuditDateRange:Date range`);
    if (filters.eventType) chips.push(this.eventLabel(filters.eventType));
    return chips;
  });

  ngOnInit(): void {
    this.loadReferences();
    this.routeSubscription = this.route.queryParamMap.subscribe((params) => {
      const routeView = params.get('view');
      const view = routeView === 'attention' || routeView === 'history' ? routeView : 'images';
      const canonicalPatch: Record<string, null> = {};
      this.view.set(view);
      this.search = params.get('q') ?? '';
      this.manufacturerId = this.validUuid(params.get('maker'));
      this.seriesId = this.validUuid(params.get('series'));
      this.source = this.validSource(params.get('source'));
      this.technicalState = view === 'history' ? '' : (params.get('technical') ?? '');
      this.rights = view === 'history' ? '' : (params.get('rights') ?? '');
      this.selected = view === 'history' ? '' : (params.get('selected_state') ?? '');
      this.suitability = view === 'history' ? '' : (params.get('suitability') ?? '');
      this.publication = view === 'history' ? '' : (params.get('publication') ?? '');
      this.attentionReason =
        view === 'attention' ? this.validAttentionReason(params.get('reason')) : '';
      this.orchestration = view === 'history' ? '' : (params.get('orchestration') ?? '');
      this.itemId = this.validUuid(params.get('audit_item'));
      this.mediaId = this.validUuid(params.get('audit_media'));
      this.dateFrom = params.get('from') ?? '';
      this.dateTo = params.get('to') ?? '';
      this.eventType = view === 'history' ? (params.get('event') ?? '') : '';

      if (view === 'history') {
        for (const key of [
          'technical',
          'rights',
          'selected_state',
          'suitability',
          'publication',
          'reason',
          'orchestration',
        ]) {
          if (params.has(key)) canonicalPatch[key] = null;
        }
      } else {
        if (params.has('event')) canonicalPatch['event'] = null;
        if (view === 'images' && params.has('reason')) canonicalPatch['reason'] = null;
      }

      this.appliedFilters.set({
        search: this.search,
        manufacturerId: this.manufacturerId,
        seriesId: this.seriesId,
        source: this.source,
        technicalState: this.technicalState,
        rights: this.rights,
        selected: this.selected,
        suitability: this.suitability,
        publication: this.publication,
        attentionReason: this.attentionReason,
        orchestration: this.orchestration,
        itemId: this.itemId,
        mediaId: this.mediaId,
        dateFrom: this.dateFrom,
        dateTo: this.dateTo,
        eventType: this.eventType,
      });

      const requestedPage = this.validPage(params.get('audit_page'));
      const requestedCursor = params.get('cursor') ?? '';
      const requestedPath = this.decodePagePath(
        params.get('audit_path'),
        this.paginationContext(view),
      );
      if (
        (requestedPage === 1 && (requestedCursor || params.has('audit_path'))) ||
        (requestedPage > 1 && !requestedCursor)
      ) {
        this.cursor = '';
        this.pagePath = [];
        this.pageNumber.set(1);
        canonicalPatch['cursor'] = null;
        canonicalPatch['audit_page'] = null;
        canonicalPatch['audit_path'] = null;
      } else {
        this.cursor = requestedCursor;
        this.pagePath = requestedPath ?? [];
        this.pageNumber.set(requestedPage);
        if (requestedPath === null) canonicalPatch['audit_path'] = null;
      }
      this.focusIdentity = this.validFocusIdentity(params.get('audit_focus'), view);
      if (Object.keys(canonicalPatch).length) {
        void this.router.navigate([], {
          relativeTo: this.route,
          queryParams: canonicalPatch,
          queryParamsHandling: 'merge',
          replaceUrl: true,
        });
      }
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
        audit_path: null,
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
        audit_path: null,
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
    const nextPath = [...this.pagePath, this.cursor].slice(-AUDIT_PAGE_PATH_LIMIT);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        cursor: this.nextCursor(),
        audit_page: this.pageNumber() + 1,
        audit_path: this.encodePagePath(nextPath),
        audit_focus: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected previousPage(): void {
    if (this.pageNumber() <= 1 || this.loading()) return;
    if (!this.pagePath.length) {
      void this.router.navigate([], {
        relativeTo: this.route,
        queryParams: {
          cursor: null,
          audit_page: null,
          audit_path: null,
          audit_focus: null,
        },
        queryParamsHandling: 'merge',
      });
      return;
    }
    const previousPath = this.pagePath.slice(0, -1);
    const previousCursor = this.pagePath.at(-1) ?? '';
    const previousPage = this.pageNumber() - 1;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        cursor: previousCursor || null,
        audit_page: previousPage > 1 ? previousPage : null,
        audit_path: previousPath.length ? this.encodePagePath(previousPath) : null,
        audit_focus: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected previousPageReturnsToStart(): boolean {
    return this.pageNumber() > 1 && this.pagePath.length === 0;
  }

  protected candidateReturnUrl(identity: string, kind: 'media' | 'event' = 'media'): string {
    const tree = this.router.parseUrl(this.router.url);
    tree.queryParams['audit_focus'] = `${kind}:${identity}`;
    return this.router.serializeUrl(tree);
  }

  protected markPreviewUnavailable(identity: string): void {
    this.brokenPreviews.update((current) => new Set([...current, identity]));
  }

  protected previewAvailable(identity: string, state: string, url: string | null): boolean {
    return state === 'available' && Boolean(url) && !this.brokenPreviews().has(identity);
  }

  protected refresh(): void {
    this.brokenPreviews.set(new Set());
    this.load();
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
    const filters = this.appliedFilters();
    return {
      view: this.view() === 'attention' ? 'attention' : 'images',
      cursor: this.cursor || undefined,
      limit: 25,
      q: filters.search.trim() || undefined,
      manufacturerId: filters.manufacturerId || undefined,
      seriesId: filters.seriesId || undefined,
      itemId: filters.itemId || undefined,
      mediaId: filters.mediaId || undefined,
      source: filters.source || undefined,
      technicalState: filters.technicalState || undefined,
      rights: (filters.rights || undefined) as CatalogueMediaAuditFilters['rights'],
      selected: (filters.selected || undefined) as CatalogueMediaAuditFilters['selected'],
      suitability: (filters.suitability || undefined) as CatalogueMediaAuditFilters['suitability'],
      publication: (filters.publication || undefined) as CatalogueMediaAuditFilters['publication'],
      attentionReason: filters.attentionReason || undefined,
      orchestration: filters.orchestration || undefined,
      dateFrom: filters.dateFrom ? `${filters.dateFrom}T00:00:00Z` : undefined,
      dateTo: filters.dateTo ? `${filters.dateTo}T23:59:59.999Z` : undefined,
      eventTypes: filters.eventType ? [filters.eventType] : undefined,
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
    if (!this.focusIdentity) return;
    if (this.focusFrame !== null) window.cancelAnimationFrame(this.focusFrame);
    const expectedIdentity = this.focusIdentity;
    const restore = (attempt: number): void => {
      this.focusFrame = window.requestAnimationFrame(() => {
        this.focusFrame = null;
        if (this.focusIdentity !== expectedIdentity) return;
        const [kind, ...identityParts] = expectedIdentity.split(':');
        const identity = identityParts.join(':');
        const target = document.getElementById(`media-audit-${kind}-${identity}`);
        if (!target && attempt < 2) {
          restore(attempt + 1);
          return;
        }
        target?.focus({ preventScroll: true });
        target?.scrollIntoView({ block: 'center' });
      });
    };
    restore(0);
  }

  private encodePagePath(path: string[]): string {
    const payload = JSON.stringify({
      context: this.paginationContext(this.view()),
      cursors: path,
    });
    const bytes = new TextEncoder().encode(payload);
    let binary = '';
    for (const byte of bytes) binary += String.fromCharCode(byte);
    return window.btoa(binary).replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/u, '');
  }

  private decodePagePath(value: string | null, expectedContext: string): string[] | null {
    if (!value) return [];
    if (value.length > AUDIT_PAGE_PATH_ENCODED_LIMIT) return null;
    try {
      const normalized = value.replaceAll('-', '+').replaceAll('_', '/');
      const padding = '='.repeat((4 - (normalized.length % 4)) % 4);
      const binary = window.atob(`${normalized}${padding}`);
      const bytes = Uint8Array.from(binary, (character) => character.charCodeAt(0));
      const parsed: unknown = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(bytes));
      if (
        !parsed ||
        typeof parsed !== 'object' ||
        !('context' in parsed) ||
        !('cursors' in parsed) ||
        parsed.context !== expectedContext ||
        !Array.isArray(parsed.cursors) ||
        parsed.cursors.length > AUDIT_PAGE_PATH_LIMIT ||
        parsed.cursors.some((entry) => typeof entry !== 'string' || entry.length > 2048)
      ) {
        return null;
      }
      return parsed.cursors as string[];
    } catch {
      return null;
    }
  }

  private paginationContext(view: AuditWorkspaceView): string {
    const filters = this.appliedFilters();
    return JSON.stringify({
      view,
      q: filters.search.trim(),
      maker: filters.manufacturerId,
      series: filters.seriesId,
      source: filters.source,
      technical: filters.technicalState,
      rights: filters.rights,
      selected: filters.selected,
      suitability: filters.suitability,
      publication: filters.publication,
      reason: filters.attentionReason,
      orchestration: filters.orchestration,
      item: filters.itemId,
      media: filters.mediaId,
      from: filters.dateFrom,
      to: filters.dateTo,
      event: filters.eventType,
    });
  }

  private validFocusIdentity(value: string | null, view: AuditWorkspaceView): string {
    if (!value) return '';
    if (view === 'history' && value.startsWith('event:') && value.length > 6) return value;
    if (view !== 'history' && value.startsWith('media:') && value.length > 6) return value;
    if (view !== 'history' && !value.includes(':')) return `media:${value}`;
    return '';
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
