import { DatePipe } from '@angular/common';
import { Component, computed, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import {
  catchError,
  EMPTY,
  expand,
  finalize,
  Observable,
  of,
  reduce,
  Subscription,
  throwError,
} from 'rxjs';

import {
  CatalogueItemReference,
  CatalogueExecution,
  CatalogueHistoricalPeriod,
  CatalogueService,
  SARATOV_HISTORICAL_LINEAGE_GROUP,
} from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { conditionLabel } from '../core/condition-label';
import {
  ExchangeService,
  PublicExchangeOffer,
  PublicExchangeOfferPage,
} from '../core/exchange.service';
import { PublicProfileService } from '../core/public-profile.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { ExchangeMessageDialog } from '../messages/exchange-message-dialog';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';
import { CatalogueImageActions } from '../ui/catalogue-image-actions';
import { PhotoViewer, PhotoViewerImage } from '../ui/photo-viewer';
import { CatalogueCollectActions } from './catalogue-collect-actions';
import { CatalogueExecutionSelector } from './catalogue-execution-selector';

import { WorkspaceScope } from '../core/workspace-scope';
import { ReleaseFeatures } from '../core/release-features';

@Component({
  imports: [
    CatalogueCollectActions,
    CatalogueExecutionSelector,
    CatalogueImageActions,
    CatalogueMediaPlaceholder,
    DatePipe,
    ExchangeMessageDialog,
    PhotoViewer,
    RouterLink,
  ],
  selector: 'app-catalogue-detail-page',
  styleUrl: './catalogue-detail-page.scss',
  templateUrl: './catalogue-detail-page.html',
})
export class CatalogueDetailPage implements OnInit, OnDestroy {
  protected readonly workspace = inject(WorkspaceScope);
  protected readonly release = inject(ReleaseFeatures);
  protected readonly conditionLabel = conditionLabel;
  // The Progress VAZ-2101 illustration includes a cream border in the source image.
  protected readonly insetIllustrationMediaId = 'd7f64ea4-ec1f-5d5c-a1e0-1891015ca645';
  private readonly api = inject(CatalogueService);
  protected readonly auth = inject(AuthService);
  private readonly exchange = inject(ExchangeService);
  private readonly profiles = inject(PublicProfileService);
  protected readonly capabilities = inject(RuntimeCapabilityService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private routeSubscription?: Subscription;
  private querySubscription?: Subscription;
  private itemRequest?: Subscription;
  private executionRequest?: Subscription;
  private offersRequest?: Subscription;
  private ownProfileRequest?: Subscription;
  private authRequest?: Subscription;
  private requestGeneration = 0;
  private activeItemId = '';
  private selectionQuery?: ParamMap;
  private executionsResolved = false;
  private baseViewRequested = false;
  private automaticColourAllowed = true;
  private imageRequest?: Subscription;
  private imageGeneration = 0;
  private automaticImageRetryUsed = false;

  protected readonly item = signal<CatalogueItemReference | null>(null);
  protected readonly executions = signal<CatalogueExecution[]>([]);
  protected readonly executionsLoading = signal(false);
  protected readonly executionsFailed = signal(false);
  protected readonly selectedExecutionId = signal('');
  protected readonly selectedColourId = signal('');
  protected readonly imageUnavailable = signal(false);
  protected readonly imageRefreshing = signal(false);
  protected readonly selectedExecution = computed(
    () => this.executions().find((row) => row.id === this.selectedExecutionId()) ?? null,
  );
  protected readonly selectedColour = computed(
    () =>
      this.selectedExecution()?.colours.find((row) => row.id === this.selectedColourId()) ?? null,
  );
  protected readonly modelNumbers = computed(
    () => this.selectedExecution()?.model_numbers ?? this.item()?.model_numbers ?? [],
  );
  protected readonly tradeArticles = computed(() =>
    this.selectedExecution()
      ? (this.selectedExecution()?.trade_articles ?? [])
      : (this.item()?.trade_articles ?? []),
  );
  protected readonly executionPeriods = computed(() => this.selectedExecution()?.periods ?? []);
  protected readonly displayedImage = computed(() =>
    this.selectedExecutionId()
      ? (this.selectedColour()?.image ?? null)
      : (this.item()?.primary_image ?? null),
  );
  protected readonly displayedImageAlt = computed(() => {
    const execution = this.selectedExecution();
    const colour = this.selectedColour();
    return execution && colour
      ? [this.item()?.name, execution.name || execution.designation, colour.name]
          .filter(Boolean)
          .join(' · ')
      : (this.displayedImage()?.alt_text ?? '');
  });
  protected readonly imageViewerOpen = signal(false);
  protected readonly viewerImages = computed<PhotoViewerImage[]>(() => {
    const record = this.item();
    const image = this.displayedImage();
    if (!record || !image || this.imageUnavailable() || this.imageRefreshing()) return [];
    const execution = this.selectedExecution();
    const caption = [
      record.name,
      execution?.name || execution?.designation,
      this.selectedColour()?.name,
      image.attribution_required ? image.public_attribution : null,
    ]
      .filter(Boolean)
      .join(' · ');
    return [{ id: image.media_id, src: image.url, alt: this.displayedImageAlt(), caption }];
  });
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');
  protected readonly offers = signal<PublicExchangeOffer[]>([]);
  protected readonly offersTotal = signal(0);
  protected readonly offersCursor = signal<string | null>(null);
  protected readonly offersLoading = signal(false);
  protected readonly offersLoadingMore = signal(false);
  protected readonly offersError = signal('');
  protected readonly offersPageError = signal('');
  protected readonly ownHandle = signal<string | null>(null);
  protected readonly exchangeComposeOffer = signal<PublicExchangeOffer | null>(null);

  ngOnInit(): void {
    if (this.workspace.demo) {
      this.initializePage();
      return;
    }
    this.authRequest = this.auth.ensureInitialized().subscribe(() => this.initializePage());
  }

  private initializePage(): void {
    if (this.release.exchangeEnabled && !this.workspace.demo && this.auth.user()) {
      this.ownProfileRequest = this.profiles
        .getOwn()
        .pipe(catchError(() => of(null)))
        .subscribe((profile) =>
          this.ownHandle.set(profile?.status === 'active' ? profile.handle : null),
        );
    }
    this.querySubscription = this.route.queryParamMap?.subscribe((params) => {
      this.selectionQuery = params;
      if (
        this.executionsResolved &&
        this.activeItemId === this.route.snapshot.paramMap.get('catalogueItemId')
      )
        this.restoreExecutionSelection();
    });
    this.routeSubscription = this.route.paramMap.subscribe((params) => {
      const id = params.get('catalogueItemId');
      if (id && id !== this.activeItemId) {
        this.activeItemId = id;
        this.selectionQuery = this.route.snapshot.queryParamMap;
        this.baseViewRequested = false;
        this.automaticColourAllowed = true;
        this.load(id);
      }
    });
  }

  ngOnDestroy(): void {
    this.requestGeneration += 1;
    this.routeSubscription?.unsubscribe();
    this.querySubscription?.unsubscribe();
    this.cancelImageRead();
    this.authRequest?.unsubscribe();
    this.itemRequest?.unsubscribe();
    this.executionRequest?.unsubscribe();
    this.offersRequest?.unsubscribe();
    this.ownProfileRequest?.unsubscribe();
  }

  protected publicSectionKey(record: CatalogueItemReference): string | null {
    const key = record.catalogue_section?.key;
    return key === SARATOV_HISTORICAL_LINEAGE_GROUP ? 'saratov-lineage' : (key ?? null);
  }

  protected publicSectionName(record: CatalogueItemReference): string {
    return this.publicSectionKey(record) === 'saratov-lineage'
      ? $localize`:@@cataloguePublicMakerSaratov:Saratov line`
      : (record.catalogue_section?.display_name ?? '');
  }

  protected manufacturerLink(record: CatalogueItemReference): (string | number)[] {
    if (this.publicSectionKey(record) === 'saratov-lineage') {
      return this.workspace.link('/catalogue/sections', 'saratov-lineage');
    }
    return this.workspace.link(
      '/catalogue/manufacturers',
      record.manufacturer.public_slug || record.manufacturer.id,
    );
  }

  protected sectionTitle(record: CatalogueItemReference): string {
    if (this.publicSectionKey(record) === 'saratov-lineage') return this.publicSectionName(record);
    return (
      record.series?.display_name ||
      record.series?.name ||
      record.manufacturer.display_name ||
      record.manufacturer.name
    );
  }

  protected periodLabel(period: CatalogueHistoricalPeriod): string {
    if (period.display_text) return period.display_text;
    if (!period.precision || period.precision === 'unknown') return '';
    const length = period.precision === 'exact_day' ? 10 : period.precision === 'month' ? 7 : 4;
    const start = period.start?.slice(0, length);
    const end = period.end?.slice(0, length);
    const range = [...new Set([start, end].filter(Boolean))].join('–');
    return range && period.precision === 'approximate'
      ? $localize`:@@cataloguePeriodApproximate:Approx. ${range}:PERIOD:`
      : range;
  }

  protected retry(): void {
    const id = this.route.snapshot.paramMap.get('catalogueItemId');
    if (id) this.load(id);
  }

  protected openImageViewer(event: Event): void {
    if (!this.displayedImage() || this.imageUnavailable() || this.imageRefreshing()) return;
    if (event.currentTarget instanceof HTMLElement) {
      event.currentTarget.focus({ preventScroll: true });
    }
    if (this.imageExpired()) this.refreshImage(true);
    else this.imageViewerOpen.set(true);
  }

  protected selectExecution(id: string): void {
    if (id && !this.executions().some((row) => row.id === id)) return;
    if (id === this.selectedExecutionId()) return;
    this.resetImageState();
    this.baseViewRequested = !id;
    this.automaticColourAllowed = true;
    this.selectedExecutionId.set(id);
    const execution = this.selectedExecution();
    this.selectedColourId.set(execution?.colours.length === 1 ? execution.colours[0].id : '');
    this.writeSelectionUrl(false);
    this.refreshExpiredImage();
  }

  protected selectColour(id: string): void {
    if (!this.selectedExecution()?.colours.some((row) => row.id === id)) return;
    this.resetImageState();
    this.selectedColourId.set(id);
    this.writeSelectionUrl(false);
    this.refreshExpiredImage();
  }

  protected clearExecutionSelection(): void {
    this.resetImageState();
    this.baseViewRequested = true;
    this.selectedExecutionId.set('');
    this.selectedColourId.set('');
    this.writeSelectionUrl(false);
    this.refreshExpiredImage();
  }

  private restoreExecutionSelection(): void {
    if (!this.executionsResolved) return;
    const query = this.selectionQuery ?? this.route.snapshot.queryParamMap;
    const executionId = query?.get('execution') ?? '';
    const colourId = query?.get('colour') ?? '';
    const duplicate =
      (query?.getAll('execution').length ?? 0) > 1 || (query?.getAll('colour').length ?? 0) > 1;
    let execution = this.executions().find((row) => row.id === executionId);
    const invalid = duplicate || (executionId && !execution) || (colourId && !execution);
    if (invalid) {
      execution = undefined;
      this.baseViewRequested = true;
    } else if (!executionId && !this.baseViewRequested && this.executions().length === 1) {
      execution = this.executions()[0];
    }
    const colour = invalid ? undefined : execution?.colours.find((row) => row.id === colourId);
    if (invalid || (colourId && !colour)) this.automaticColourAllowed = false;
    const selectedColour =
      colour ??
      (!colourId && this.automaticColourAllowed && execution?.colours.length === 1
        ? execution.colours[0]
        : undefined);
    const nextExecution = execution?.id ?? '';
    const nextColour = selectedColour?.id ?? '';
    if (nextExecution !== this.selectedExecutionId() || nextColour !== this.selectedColourId()) {
      this.resetImageState();
      this.selectedExecutionId.set(nextExecution);
      this.selectedColourId.set(nextColour);
    }
    if (duplicate || executionId !== nextExecution || colourId !== nextColour) {
      this.writeSelectionUrl(true);
    }
    this.refreshExpiredImage();
  }

  private writeSelectionUrl(replaceUrl: boolean): void {
    if (
      this.workspace.demo ||
      !this.item() ||
      this.publicSectionKey(this.item()!) !== 'saratov-lineage'
    )
      return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        execution: this.selectedExecutionId() || null,
        colour: this.selectedColourId() || null,
      },
      queryParamsHandling: 'merge',
      preserveFragment: true,
      replaceUrl,
    });
  }

  protected imageLoadFailed(url: string): void {
    if (url !== this.displayedImage()?.url || this.imageRefreshing()) return;
    this.imageUnavailable.set(true);
    this.imageViewerOpen.set(false);
    if (!this.automaticImageRetryUsed) {
      this.automaticImageRetryUsed = true;
      this.refreshImage();
    }
  }

  protected retryImage(): void {
    this.automaticImageRetryUsed = true;
    this.refreshImage();
  }

  private imageExpired(): boolean {
    const expiry = Date.parse(this.displayedImage()?.url_expires_at ?? '');
    return Number.isFinite(expiry) && expiry <= Date.now() + 5000;
  }

  private refreshExpiredImage(): void {
    if (this.displayedImage() && this.imageExpired() && !this.imageRefreshing()) {
      this.refreshImage();
    }
  }

  private cancelImageRead(): void {
    this.imageGeneration += 1;
    this.imageRequest?.unsubscribe();
    this.imageRefreshing.set(false);
  }

  private resetImageState(): void {
    this.cancelImageRead();
    this.imageViewerOpen.set(false);
    this.imageUnavailable.set(false);
    this.automaticImageRetryUsed = false;
  }

  private refreshImage(openViewer = false): void {
    const record = this.item();
    if (!record || this.imageRefreshing()) return;
    const itemGeneration = this.requestGeneration;
    const executionId = this.selectedExecutionId();
    const colourId = this.selectedColourId();
    const generation = ++this.imageGeneration;
    this.imageRefreshing.set(true);
    this.imageUnavailable.set(true);
    this.imageViewerOpen.set(false);
    const current = () =>
      generation === this.imageGeneration &&
      itemGeneration === this.requestGeneration &&
      this.item()?.id === record.id &&
      this.selectedExecutionId() === executionId &&
      this.selectedColourId() === colourId;
    const finish = () => {
      if (!current()) return;
      this.imageRefreshing.set(false);
      this.imageUnavailable.set(!this.displayedImage());
      if (openViewer && this.displayedImage() && !this.imageExpired())
        this.imageViewerOpen.set(true);
    };
    const fail = () => {
      if (!current()) return;
      this.imageRefreshing.set(false);
      this.imageUnavailable.set(true);
    };
    if (executionId) {
      this.imageRequest = this.executionRows(record).subscribe({
        next: (rows) => {
          if (!current()) return;
          // A withdrawn exact binding stays empty; never substitute another colour or base cover.
          this.executions.set(rows);
          finish();
        },
        error: fail,
      });
    } else {
      this.imageRequest = this.api.getItem(record.id).subscribe({
        next: (item) => {
          if (!current() || item.id !== record.id) return;
          this.item.set(item);
          finish();
        },
        error: fail,
      });
    }
  }

  protected retryExecutions(): void {
    const record = this.item();
    if (record && !this.executionsLoading()) this.loadExecutions(record, this.requestGeneration);
  }

  protected retryOffers(): void {
    const current = this.item();
    if (current) this.loadOffers(current.id, this.requestGeneration, false);
  }

  protected loadMoreOffers(): void {
    const current = this.item();
    if (current && this.offersCursor() && !this.offersLoadingMore()) {
      this.loadOffers(current.id, this.requestGeneration, true);
    }
  }

  protected offerIdentity(offer: PublicExchangeOffer): string {
    return [
      offer.item.catalogue.manufacturer,
      offer.item.catalogue.series,
      offer.item.catalogue.scale,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected offerItemLinkLabel(offer: PublicExchangeOffer): string {
    return $localize`:@@exchangeViewPhysicalItemLabel:View physical item: ${offer.item.name}:ITEM_NAME:`;
  }

  protected mayProposeExchange(offer: PublicExchangeOffer): boolean {
    return (
      this.release.exchangeEnabled &&
      offer.proposal_state === 'available' &&
      this.ownHandle() !== null &&
      this.ownHandle() !== offer.collector.handle
    );
  }

  protected openExchangeCompose(offer: PublicExchangeOffer): void {
    if (this.mayProposeExchange(offer)) this.exchangeComposeOffer.set(offer);
  }

  private load(id: string): void {
    this.resetImageState();
    this.executionsResolved = false;
    const generation = ++this.requestGeneration;
    this.itemRequest?.unsubscribe();
    this.executionRequest?.unsubscribe();
    this.offersRequest?.unsubscribe();
    this.item.set(null);
    this.executions.set([]);
    this.executionsLoading.set(false);
    this.executionsFailed.set(false);
    this.selectedExecutionId.set('');
    this.selectedColourId.set('');
    this.error.set('');
    this.resetOffers();
    this.notFound.set(false);
    this.loading.set(true);
    this.itemRequest = this.api
      .getItem(id)
      .pipe(
        finalize(() => {
          if (generation === this.requestGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (item) => {
          if (generation !== this.requestGeneration) return;
          if (item.merged_into_id && item.merged_into_id !== item.id) {
            void this.router.navigate(
              this.workspace.link('/catalogue/items', item.merged_into_id),
              {
                replaceUrl: true,
              },
            );
            return;
          }
          this.item.set(item);
          this.loadExecutions(item, generation);
          this.loadOffers(item.id, generation, false);
        },
        error: (error) => {
          if (generation !== this.requestGeneration) return;
          if (this.api.isNotFound(error)) this.notFound.set(true);
          else this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private loadExecutions(record: CatalogueItemReference, generation: number): void {
    if (this.publicSectionKey(record) !== 'saratov-lineage') return;
    this.executionsResolved = false;
    this.executionRequest?.unsubscribe();
    this.resetImageState();
    // Keep an explicit deep link empty until its exact facts arrive; a base
    // example must not flash as the requested coloured/liveried execution.
    this.selectedExecutionId.set(this.selectionQuery?.get('execution') ?? '');
    this.selectedColourId.set(this.selectionQuery?.get('colour') ?? '');
    this.executions.set([]);
    this.executionsFailed.set(false);
    this.executionsLoading.set(true);
    this.executionRequest = this.executionRows(record)
      .pipe(
        finalize(() => {
          if (generation === this.requestGeneration) this.executionsLoading.set(false);
        }),
      )
      .subscribe({
        next: (rows) => {
          if (generation !== this.requestGeneration || this.item()?.id !== record.id) return;
          this.executions.set(rows);
          this.executionsResolved = true;
          this.restoreExecutionSelection();
        },
        error: (error) => {
          if (generation !== this.requestGeneration || this.item()?.id !== record.id) return;
          const absent = this.api.isNotFound(error);
          this.executionsFailed.set(!absent);
          if (absent) {
            this.executionsResolved = true;
            this.restoreExecutionSelection();
          }
        },
      });
  }

  private executionRows(record: CatalogueItemReference): Observable<CatalogueExecution[]> {
    let expectedPage = 1;
    return this.api.getExecutions(record.id).pipe(
      expand((page) => {
        // Fail as one retryable read rather than present an incomplete or foreign option list.
        if (
          page.catalogue_item_id !== record.id ||
          page.page !== expectedPage++ ||
          page.items.some(
            (row) =>
              row.catalogue_item_id !== record.id ||
              row.colours.some((colour) => colour.execution_id !== row.id),
          )
        )
          return throwError(() => new Error('Invalid execution page'));
        if (!page.has_more) return EMPTY;
        if (page.page >= 100)
          return throwError(() => new Error('Execution pagination limit reached'));
        return this.api.getExecutions(record.id, page.page + 1);
      }),
      reduce((rows, page) => [...rows, ...page.items], [] as CatalogueExecution[]),
    );
  }

  private resetOffers(): void {
    this.offers.set([]);
    this.offersTotal.set(0);
    this.offersCursor.set(null);
    this.offersLoading.set(false);
    this.offersLoadingMore.set(false);
    this.offersError.set('');
    this.offersPageError.set('');
  }

  private loadOffers(id: string, generation: number, append: boolean): void {
    if (!this.release.exchangeEnabled || this.workspace.demo || !this.auth.user()) return;
    this.offersRequest?.unsubscribe();
    const cursor = append ? (this.offersCursor() ?? undefined) : undefined;
    if (append) {
      this.offersLoadingMore.set(true);
      this.offersPageError.set('');
    } else {
      this.offersLoading.set(true);
      this.offersError.set('');
    }
    this.offersRequest = this.exchange
      .listCatalogueOffers(id, cursor)
      .pipe(
        finalize(() => {
          if (generation !== this.requestGeneration) return;
          this.offersLoading.set(false);
          this.offersLoadingMore.set(false);
        }),
      )
      .subscribe({
        next: (page: PublicExchangeOfferPage) => {
          if (generation !== this.requestGeneration || this.item()?.id !== id) return;
          this.offers.set(append ? [...this.offers(), ...page.items] : page.items);
          this.offersTotal.set(page.total);
          this.offersCursor.set(page.next_cursor);
        },
        error: () => {
          if (generation !== this.requestGeneration || this.item()?.id !== id) return;
          const message = this.exchange.publicErrorMessage();
          if (append) this.offersPageError.set(message);
          else this.offersError.set(message);
        },
      });
  }
}
