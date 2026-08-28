import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { finalize } from 'rxjs';

import {
  AnalyticsPeriod,
  AnalyticsResponse,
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

@Component({
  imports: [FormsModule],
  selector: 'app-analytics-page',
  templateUrl: './analytics-page.html',
})
export class AnalyticsPage implements OnInit {
  private readonly analyticsApi = inject(AnalyticsService);
  private readonly collectionApi = inject(CollectionService);
  private readonly display = inject(DisplayFormatService);
  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly report = signal<AnalyticsResponse | null>(null);
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected scope = 'all';
  protected collectionId = '';
  protected period: AnalyticsPeriod = 'year';
  protected valuationScope: ValuationScope = 'curated';
  protected readonly maxAcquisitionCount = computed(() =>
    Math.max(1, ...(this.report()?.acquisitions.by_period.map((row) => row.count) ?? [1])),
  );

  ngOnInit(): void {
    this.collectionApi.listCollections().subscribe({
      next: (collections) => {
        this.collections.set(collections);
        this.collectionId = actualDefaultCollection(collections)?.id ?? '';
        if (!this.collectionId) {
          this.error.set(
            $localize`:@@defaultCollectionInvariantError:No valid default collection is configured. Collection targets are unavailable until this is corrected.`,
          );
        }
      },
      error: () => {
        this.error.set($localize`:@@analyticsCollectionsError:Could not load collection choices.`);
      },
    });
    this.load();
  }

  protected load(): void {
    if (this.scope === 'collection' && !this.collectionId) return;
    this.loading.set(true);
    this.error.set('');
    this.analyticsApi
      .summary({
        scope: this.scope === 'collection' ? 'collection' : 'all',
        collectionId: this.collectionId,
        period: this.period,
        valuationScope: this.valuationScope,
      })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (report) => this.report.set(report),
        error: () => {
          this.error.set($localize`:@@analyticsLoadError:Could not load analytics. Try again.`);
        },
      });
  }

  protected scopeChanged(): void {
    this.load();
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

  protected top(distribution: Distribution, limit = 8): NamedCount[] {
    return distribution.values.slice(0, limit);
  }

  protected periodLabel(): string {
    return this.period === 'month'
      ? $localize`:@@analyticsMonthly:Monthly`
      : $localize`:@@analyticsYearly:Yearly`;
  }

  protected scopeLabel(report: AnalyticsResponse): string {
    return report.scope.collection_name ?? $localize`:@@allCollections:All collections`;
  }
}
