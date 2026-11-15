import { Location, NgTemplateOutlet } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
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
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import {
  AnalyticsPeriod,
  AnalyticsRequest,
  AnalyticsResponse,
  AnalyticsScope,
  AnalyticsService,
  Distribution,
  MoneyTotal,
  NamedCount,
  ValuationScope,
} from '../core/analytics.service';
import { CollectionService, CollectionSummary } from '../core/collection.service';
import { DisplayFormatService } from '../core/display-format.service';
import { InfoDisclosure } from '../ui/info-disclosure';

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu;
const MAX_SELECTED_COLLECTIONS = 50;
const MAX_RAW_COLLECTION_IDS = 100;

interface ParsedAnalyticsState {
  request: AnalyticsRequest | null;
  error: string;
}

import { WorkspaceScope } from '../core/workspace-scope';

@Component({
  imports: [FormsModule, InfoDisclosure, NgTemplateOutlet, RouterLink],
  selector: 'app-analytics-page',
  templateUrl: './analytics-page.html',
})
export class AnalyticsPage implements OnInit, OnDestroy {
  protected readonly workspace = inject(WorkspaceScope);
  private readonly analyticsApi = inject(AnalyticsService);
  private readonly collectionApi = inject(CollectionService);
  private readonly display = inject(DisplayFormatService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly location = inject(Location);
  private reportRequest?: Subscription;
  private collectionsRequest?: Subscription;
  private routeRequest?: Subscription;
  private reportRequestGeneration = 0;
  private collectionsRequestGeneration = 0;
  private navigationGeneration = 0;
  private destroyed = false;
  private canonicalSignature = '';
  private lastReportRequest: AnalyticsRequest | null = null;
  private readonly appliedRequest = signal<AnalyticsRequest | null>(null);

  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly report = signal<AnalyticsResponse | null>(null);
  protected readonly reportLoading = signal(false);
  protected readonly reportError = signal('');
  protected readonly collectionsLoading = signal(true);
  protected readonly collectionsError = signal('');
  protected readonly scopeRecoveryRequired = signal(false);
  protected readonly scopeChooserOpen = signal(false);
  protected readonly scopeDraftError = signal('');
  protected readonly busy = computed(() => this.reportLoading() || this.collectionsLoading());
  protected scope: AnalyticsScope = 'all';
  protected collectionId = '';
  protected selectedCollectionIds: string[] = [];
  protected period: AnalyticsPeriod = 'year';
  protected valuationScope: ValuationScope = 'curated';
  protected readonly maxAcquisitionCount = computed(() =>
    Math.max(1, ...(this.report()?.acquisitions.by_period.map((row) => row.count) ?? [1])),
  );

  ngOnInit(): void {
    this.loadCollections();
    let firstNavigation = true;
    this.routeRequest = this.route.queryParamMap.subscribe((params) => {
      this.acceptUrlState(params, firstNavigation);
      firstNavigation = false;
    });
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    this.navigationGeneration += 1;
    this.reportRequestGeneration += 1;
    this.collectionsRequestGeneration += 1;
    this.reportRequest?.unsubscribe();
    this.collectionsRequest?.unsubscribe();
    this.routeRequest?.unsubscribe();
  }

  protected loadCollections(): void {
    const requestGeneration = ++this.collectionsRequestGeneration;
    this.collectionsRequest?.unsubscribe();
    this.collectionsLoading.set(true);
    this.collectionsError.set('');
    this.collectionsRequest = this.collectionApi
      .listCollections()
      .pipe(
        finalize(() => {
          if (!this.destroyed && requestGeneration === this.collectionsRequestGeneration) {
            this.collectionsLoading.set(false);
          }
        }),
      )
      .subscribe({
        next: (collections) => {
          if (this.destroyed || requestGeneration !== this.collectionsRequestGeneration) return;
          this.collections.set(collections);
        },
        error: () => {
          if (this.destroyed || requestGeneration !== this.collectionsRequestGeneration) return;
          this.collectionsError.set(
            $localize`:@@analyticsCollectionsError:Could not load collection choices.`,
          );
        },
      });
  }

  protected retryReport(): void {
    if (!this.lastReportRequest || this.scopeRecoveryRequired()) return;
    this.loadReport(this.lastReportRequest, this.navigationGeneration);
  }

  protected retryCollections(): void {
    this.loadCollections();
  }

  protected openScopeChooser(): void {
    if (this.scopeChooserOpen()) return;
    this.restoreScopeDraftFromApplied();
    if (this.scopeRecoveryRequired()) {
      const availableIds = new Set(this.collections().map((collection) => collection.id));
      if (this.scope === 'selected') {
        this.selectedCollectionIds = this.selectedCollectionIds.filter((id) =>
          availableIds.has(id),
        );
      } else if (this.scope === 'collection' && !availableIds.has(this.collectionId)) {
        this.collectionId = '';
      }
    }
    this.scopeDraftError.set('');
    this.scopeChooserOpen.set(true);
  }

  protected cancelScopeChooser(): void {
    this.restoreScopeDraftFromApplied();
    this.scopeDraftError.set('');
    this.scopeChooserOpen.set(false);
  }

  @HostListener('document:keydown.escape')
  protected closeScopeChooserFromKeyboard(): void {
    if (this.scopeChooserOpen()) this.cancelScopeChooser();
  }

  protected scopeChanged(): void {
    this.scopeDraftError.set('');
    if (this.scope === 'collection' && !this.collectionId) {
      this.collectionId = this.collections()[0]?.id ?? '';
    }
  }

  protected settingsDraftChanged(): void {
    this.scopeDraftError.set('');
  }

  protected selectedDraftChecked(collectionId: string): boolean {
    return this.selectedCollectionIds.includes(collectionId);
  }

  protected setSelectedDraftCollection(collectionId: string, checked: boolean): void {
    this.selectedCollectionIds = checked
      ? [...new Set([...this.selectedCollectionIds, collectionId])].sort()
      : this.selectedCollectionIds.filter((id) => id !== collectionId);
    this.scope = 'selected';
    this.scopeDraftError.set('');
  }

  protected selectionLimitExceeded(): boolean {
    return (
      this.scope === 'selected' && this.selectedCollectionIds.length > MAX_SELECTED_COLLECTIONS
    );
  }

  protected applyDraft(): void {
    const request = this.draftRequest();
    const error = this.validateDraft(request);
    if (error) {
      this.scopeDraftError.set(error);
      return;
    }
    this.scopeDraftError.set('');
    this.scopeChooserOpen.set(false);
    const signature = this.requestSignature(request);
    if (signature === this.canonicalSignature && !this.scopeRecoveryRequired()) {
      this.restoreDraftFromApplied();
      return;
    }
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: this.queryParamsFor(request),
    });
  }

  protected amount(row: MoneyTotal): string {
    return this.display.money(row.amount, row.currency);
  }

  protected acquisitionTypeLabel(value: string): string {
    const labels: Record<string, string> = {
      purchase: $localize`:@@acquisitionPurchase:Purchase`,
      exchange: $localize`:@@dispositionExchange:Exchange`,
      gift: $localize`:@@dispositionGift:Gift`,
      inheritance: $localize`:@@acquisitionInheritance:Inheritance`,
      other: $localize`:@@eventOther:Other`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected dispositionTypeLabel(value: string): string {
    const labels: Record<string, string> = {
      sale: $localize`:@@dispositionSale:Sale`,
      exchange: $localize`:@@dispositionExchange:Exchange`,
      gift: $localize`:@@dispositionGift:Gift`,
      lost: $localize`:@@dispositionLost:Loss`,
      disposed: $localize`:@@dispositionDisposed:Disposed`,
      other: $localize`:@@dispositionOther:Other disposition`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected percentage(value: number): number {
    return Math.max(2, Math.round((value / this.maxAcquisitionCount()) * 100));
  }

  protected periodValue(value: string): string {
    return this.display.period(value);
  }

  protected createdAt(value: string): string {
    return this.display.dateTime(value);
  }

  protected top(distribution: Distribution, limit = 8): NamedCount[] {
    return distribution.values.slice(0, limit);
  }

  protected remainingCount(distribution: Distribution, limit = 8): number {
    return (
      distribution.values.slice(limit).reduce((total, row) => total + row.count, 0) +
      distribution.other_count
    );
  }

  protected periodLabel(report: AnalyticsResponse): string {
    return report.filters.period === 'month'
      ? $localize`:@@analyticsMonthly:Monthly`
      : $localize`:@@analyticsYearly:Yearly`;
  }

  protected scopeLabel(report: AnalyticsResponse): string {
    if (report.scope.kind === 'all') return $localize`:@@allCollections:All collections`;
    if (report.scope.kind === 'collection') return report.scope.collection_name ?? '';
    const rows = report.scope.collections ?? [];
    if (rows.length === 1) return rows[0].name;
    return $localize`:@@analyticsSelectedCollectionsCount:${rows.length}:COLLECTION_COUNT: collections selected`;
  }

  protected appliedScopeSummary(): string {
    if (this.scopeRecoveryRequired()) return $localize`:@@chooseCollections:Choose Collections`;
    const request = this.appliedRequest();
    if (!request || request.scope === 'all') return $localize`:@@allCollections:All collections`;
    const ids =
      request.scope === 'collection' ? [request.collectionId ?? ''] : (request.collectionIds ?? []);
    const names = this.confirmedScopeNames(request);
    for (const collection of this.collections()) {
      if (ids.includes(collection.id) && !names.has(collection.id)) {
        names.set(collection.id, collection.name);
      }
    }
    if (request.scope === 'collection' || ids.length === 1) {
      return names.get(ids[0]) ?? $localize`:@@analyticsOneCollection:Selected collection`;
    }
    if (ids.length > 1) {
      return $localize`:@@analyticsSelectedCollectionsCount:${ids.length}:COLLECTION_COUNT: collections selected`;
    }
    return $localize`:@@analyticsSelectedCollections:Selected collections`;
  }

  protected collectionLabel(collection: CollectionSummary): string {
    const archived = collection.archived_at
      ? ` — ${$localize`:@@archivedCollectionLabel:Archived`}`
      : '';
    const sameName = this.collections().filter((row) => row.name === collection.name).length > 1;
    const identity = sameName ? ` · ${collection.id.slice(0, 8)}` : '';
    return `${collection.name}${identity}${archived}`;
  }

  private acceptUrlState(params: ParamMap, firstNavigation: boolean): void {
    const parsed = this.parseUrlState(params);
    const request = parsed.request;
    const signature = request ? this.requestSignature(request) : '';
    const alreadyLoaded =
      Boolean(request) &&
      signature === this.canonicalSignature &&
      !this.scopeRecoveryRequired() &&
      Boolean(this.report());
    const navigationGeneration = alreadyLoaded
      ? this.navigationGeneration
      : ++this.navigationGeneration;
    if (!alreadyLoaded) {
      this.reportRequestGeneration += 1;
      this.reportRequest?.unsubscribe();
      this.report.set(null);
      this.reportLoading.set(false);
      this.reportError.set('');
    }
    if (!request) {
      this.canonicalSignature = '';
      this.lastReportRequest = null;
      this.appliedRequest.set(null);
      this.scopeRecoveryRequired.set(true);
      this.reportError.set(parsed.error);
      return;
    }

    this.canonicalSignature = signature;
    this.scopeRecoveryRequired.set(false);
    this.appliedRequest.set(this.copyRequest(request));
    this.restoreDraftFromApplied();

    const canonicalUrl = this.router.serializeUrl(
      this.router.createUrlTree([], {
        relativeTo: this.route,
        queryParams: this.queryParamsFor(request),
      }),
    );
    if (firstNavigation || this.location.path() !== canonicalUrl) {
      this.location.replaceState(canonicalUrl);
    }
    if (!alreadyLoaded) this.loadReport(request, navigationGeneration);
  }

  private loadReport(input: AnalyticsRequest, navigationGeneration: number): void {
    if (this.destroyed || navigationGeneration !== this.navigationGeneration) return;
    const requestGeneration = ++this.reportRequestGeneration;
    this.reportRequest?.unsubscribe();
    const request = this.copyRequest(input);
    this.lastReportRequest = request;
    this.report.set(null);
    this.reportLoading.set(true);
    this.reportError.set('');
    this.reportRequest = this.analyticsApi
      .summary(request)
      .pipe(
        finalize(() => {
          if (
            !this.destroyed &&
            navigationGeneration === this.navigationGeneration &&
            requestGeneration === this.reportRequestGeneration
          ) {
            this.reportLoading.set(false);
          }
        }),
      )
      .subscribe({
        next: (report) => {
          if (!this.reportIsCurrent(navigationGeneration, requestGeneration)) return;
          this.report.set(report);
        },
        error: (error: unknown) => {
          if (!this.reportIsCurrent(navigationGeneration, requestGeneration)) return;
          if (error instanceof HttpErrorResponse && [404, 422].includes(error.status)) {
            this.scopeRecoveryRequired.set(true);
            this.reportError.set(
              $localize`:@@analyticsScopeUnavailable:The requested Analytics scope is unavailable. Choose valid Collections.`,
            );
            return;
          }
          this.reportError.set(
            $localize`:@@analyticsLoadError:Could not load analytics. Try again.`,
          );
        },
      });
  }

  private reportIsCurrent(navigationGeneration: number, requestGeneration: number): boolean {
    return (
      !this.destroyed &&
      navigationGeneration === this.navigationGeneration &&
      requestGeneration === this.reportRequestGeneration
    );
  }

  private parseUrlState(params: ParamMap): ParsedAnalyticsState {
    const rawScopes = params.getAll('scope');
    const rawCollectionIds = params.getAll('collection');
    const rawPeriod = params.get('period') ?? 'year';
    const rawValuationScope = params.get('valuation_scope') ?? 'curated';
    const scope = (rawScopes[0] ?? 'all') as AnalyticsScope;
    const invalid = $localize`:@@analyticsScopeInvalid:The requested Analytics scope is invalid. Choose valid Collections.`;
    if (
      rawScopes.length > 1 ||
      !['all', 'collection', 'selected'].includes(scope) ||
      !['month', 'year'].includes(rawPeriod) ||
      !['curated', 'duplicates', 'owned'].includes(rawValuationScope) ||
      rawCollectionIds.length > MAX_RAW_COLLECTION_IDS ||
      rawCollectionIds.some((id) => !UUID_PATTERN.test(id))
    ) {
      return { request: null, error: invalid };
    }
    const collectionIds = [...new Set(rawCollectionIds.map((id) => id.toLowerCase()))].sort();
    if (
      (scope === 'all' && rawCollectionIds.length > 0) ||
      (scope === 'collection' && rawCollectionIds.length !== 1) ||
      (scope === 'selected' &&
        (rawCollectionIds.length === 0 || collectionIds.length > MAX_SELECTED_COLLECTIONS))
    ) {
      return { request: null, error: invalid };
    }
    return {
      request: {
        scope,
        ...(scope === 'collection' ? { collectionId: collectionIds[0] } : {}),
        ...(scope === 'selected' ? { collectionIds } : {}),
        period: rawPeriod as AnalyticsPeriod,
        valuationScope: rawValuationScope as ValuationScope,
      },
      error: '',
    };
  }

  private draftRequest(): AnalyticsRequest {
    return {
      scope: this.scope,
      ...(this.scope === 'collection' ? { collectionId: this.collectionId } : {}),
      ...(this.scope === 'selected'
        ? { collectionIds: [...new Set(this.selectedCollectionIds)].sort() }
        : {}),
      period: this.period,
      valuationScope: this.valuationScope,
    };
  }

  private validateDraft(request: AnalyticsRequest): string {
    const invalid = $localize`:@@analyticsScopeInvalid:The requested Analytics scope is invalid. Choose valid Collections.`;
    if (request.scope === 'collection' && !request.collectionId) return invalid;
    if (
      request.scope === 'selected' &&
      (!request.collectionIds?.length || request.collectionIds.length > MAX_SELECTED_COLLECTIONS)
    ) {
      return request.collectionIds && request.collectionIds.length > MAX_SELECTED_COLLECTIONS
        ? $localize`:@@analyticsCollectionLimit:Choose no more than 50 Collections.`
        : invalid;
    }
    const requested =
      request.scope === 'collection'
        ? [request.collectionId ?? '']
        : request.scope === 'selected'
          ? (request.collectionIds ?? [])
          : [];
    if (this.confirmedAppliedScopeMatches(request)) return '';
    if (requested.length && this.collectionsLoading()) {
      return $localize`:@@analyticsCollectionChoicesPending:Collection choices are still loading. Wait before applying this scope.`;
    }
    if (requested.length && this.collectionsError()) {
      return $localize`:@@analyticsCollectionChoicesUnavailable:Collection choices are unavailable. Retry them before changing scope.`;
    }
    const owned = new Set(this.collections().map((row) => row.id));
    return requested.every((id) => owned.has(id)) ? '' : invalid;
  }

  private confirmedAppliedScopeMatches(request: AnalyticsRequest): boolean {
    const applied = this.appliedRequest();
    const report = this.report();
    if (
      !applied ||
      !report ||
      this.scopeSignature(applied) !== this.scopeSignature(request) ||
      report.filters.period !== applied.period ||
      report.filters.valuation_scope !== applied.valuationScope
    ) {
      return false;
    }
    return this.reportScopeMatchesRequest(report, applied);
  }

  private confirmedScopeNames(request: AnalyticsRequest): Map<string, string> {
    const report = this.report();
    if (!report || !this.reportScopeMatchesRequest(report, request)) return new Map();
    if (request.scope === 'collection') {
      return report.scope.collection_id && report.scope.collection_name
        ? new Map([[report.scope.collection_id, report.scope.collection_name]])
        : new Map();
    }
    return new Map((report.scope.collections ?? []).map((row) => [row.id, row.name]));
  }

  private reportScopeMatchesRequest(report: AnalyticsResponse, request: AnalyticsRequest): boolean {
    if (report.scope.kind !== request.scope) return false;
    if (request.scope === 'all') return true;
    if (request.scope === 'collection') {
      return report.scope.collection_id === request.collectionId;
    }
    const expected = [...new Set(request.collectionIds ?? [])].sort();
    const actual = [...new Set((report.scope.collections ?? []).map((row) => row.id))].sort();
    return expected.length === actual.length && expected.every((id, index) => id === actual[index]);
  }

  private scopeSignature(request: AnalyticsRequest): string {
    const ids =
      request.scope === 'collection'
        ? [request.collectionId ?? '']
        : request.scope === 'selected'
          ? [...new Set(request.collectionIds ?? [])].sort()
          : [];
    return `${request.scope}:${ids.join(',')}`;
  }

  private restoreScopeDraftFromApplied(): void {
    const request = this.appliedRequest();
    if (!request) {
      this.scope = 'all';
      this.collectionId = '';
      this.selectedCollectionIds = [];
      return;
    }
    this.scope = request.scope;
    this.collectionId = request.collectionId ?? '';
    this.selectedCollectionIds = [...(request.collectionIds ?? [])];
  }

  private restoreDraftFromApplied(): void {
    const request = this.appliedRequest();
    this.restoreScopeDraftFromApplied();
    if (!request) return;
    this.period = request.period;
    this.valuationScope = request.valuationScope;
  }

  private queryParamsFor(request: AnalyticsRequest): Record<string, string | string[]> {
    return {
      scope: request.scope,
      ...(request.scope === 'collection' ? { collection: request.collectionId ?? '' } : {}),
      ...(request.scope === 'selected' ? { collection: request.collectionIds ?? [] } : {}),
      period: request.period,
      valuation_scope: request.valuationScope,
    };
  }

  private requestSignature(request: AnalyticsRequest): string {
    const ids =
      request.scope === 'collection'
        ? [request.collectionId ?? '']
        : request.scope === 'selected'
          ? [...(request.collectionIds ?? [])].sort()
          : [];
    return `${request.scope}:${ids.join(',')}:${request.period}:${request.valuationScope}`;
  }

  private copyRequest(request: AnalyticsRequest): AnalyticsRequest {
    return {
      ...request,
      ...(request.collectionIds ? { collectionIds: [...request.collectionIds] } : {}),
    };
  }
}
