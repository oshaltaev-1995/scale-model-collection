import { Component, computed, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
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
import {
  CollectionService,
  CollectionSummary,
  actualDefaultCollection,
} from '../core/collection.service';
import { DisplayFormatService } from '../core/display-format.service';
import { InfoDisclosure } from '../ui/info-disclosure';

@Component({
  imports: [FormsModule, InfoDisclosure, RouterLink],
  selector: 'app-analytics-page',
  templateUrl: './analytics-page.html',
})
export class AnalyticsPage implements OnInit, OnDestroy {
  private readonly analyticsApi = inject(AnalyticsService);
  private readonly collectionApi = inject(CollectionService);
  private readonly display = inject(DisplayFormatService);
  private reportRequest?: Subscription;
  private collectionsRequest?: Subscription;
  private reportRequestGeneration = 0;
  private collectionsRequestGeneration = 0;
  private lastReportRequest: AnalyticsRequest | null = null;
  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly report = signal<AnalyticsResponse | null>(null);
  protected readonly reportLoading = signal(false);
  protected readonly reportError = signal('');
  protected readonly collectionsLoading = signal(true);
  protected readonly collectionsError = signal('');
  protected readonly busy = computed(() => this.reportLoading() || this.collectionsLoading());
  protected scope: AnalyticsScope = 'all';
  protected collectionId = '';
  protected period: AnalyticsPeriod = 'year';
  protected valuationScope: ValuationScope = 'curated';
  protected readonly maxAcquisitionCount = computed(() =>
    Math.max(1, ...(this.report()?.acquisitions.by_period.map((row) => row.count) ?? [1])),
  );

  ngOnInit(): void {
    this.loadCollections();
    this.load();
  }

  ngOnDestroy(): void {
    this.reportRequestGeneration += 1;
    this.collectionsRequestGeneration += 1;
    this.reportRequest?.unsubscribe();
    this.collectionsRequest?.unsubscribe();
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
          if (requestGeneration === this.collectionsRequestGeneration) {
            this.collectionsLoading.set(false);
          }
        }),
      )
      .subscribe({
        next: (collections) => {
          if (requestGeneration !== this.collectionsRequestGeneration) return;
          this.collections.set(collections);
          if (!collections.some((collection) => collection.id === this.collectionId)) {
            this.collectionId = actualDefaultCollection(collections)?.id ?? '';
          }
          if (!actualDefaultCollection(collections)) {
            this.collectionsError.set(
              $localize`:@@defaultCollectionInvariantError:No valid default collection is configured. Collection targets are unavailable until this is corrected.`,
            );
          }
        },
        error: () => {
          if (requestGeneration !== this.collectionsRequestGeneration) return;
          this.collectionsError.set(
            $localize`:@@analyticsCollectionsError:Could not load collection choices.`,
          );
        },
      });
  }

  protected load(input: AnalyticsRequest = this.draftRequest()): void {
    if (input.scope === 'collection' && !input.collectionId) {
      this.report.set(null);
      return;
    }
    const requestGeneration = ++this.reportRequestGeneration;
    this.reportRequest?.unsubscribe();
    this.lastReportRequest = { ...input };
    this.report.set(null);
    this.reportLoading.set(true);
    this.reportError.set('');
    this.reportRequest = this.analyticsApi
      .summary(input)
      .pipe(
        finalize(() => {
          if (requestGeneration === this.reportRequestGeneration) {
            this.reportLoading.set(false);
          }
        }),
      )
      .subscribe({
        next: (report) => {
          if (requestGeneration !== this.reportRequestGeneration) return;
          this.report.set(report);
        },
        error: () => {
          if (requestGeneration !== this.reportRequestGeneration) return;
          this.reportError.set(
            $localize`:@@analyticsLoadError:Could not load analytics. Try again.`,
          );
        },
      });
  }

  protected retryReport(): void {
    this.load(this.lastReportRequest ?? this.draftRequest());
  }

  protected scopeChanged(): void {
    this.load();
  }

  protected retryCollections(): void {
    this.loadCollections();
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
    return report.scope.collection_name ?? $localize`:@@allCollections:All collections`;
  }

  protected collectionLabel(collection: CollectionSummary): string {
    if (!collection.archived_at) return collection.name;
    return `${collection.name} — ${$localize`:@@archivedCollectionLabel:Archived`}`;
  }

  private draftRequest(): AnalyticsRequest {
    return {
      scope: this.scope,
      ...(this.scope === 'collection' ? { collectionId: this.collectionId } : {}),
      period: this.period,
      valuationScope: this.valuationScope,
    };
  }
}
