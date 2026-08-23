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
import { CollectionService, CollectionSummary } from '../core/collection.service';

@Component({
  imports: [FormsModule],
  selector: 'app-analytics-page',
  styleUrl: './analytics-page.scss',
  templateUrl: './analytics-page.html',
})
export class AnalyticsPage implements OnInit {
  private readonly analyticsApi = inject(AnalyticsService);
  private readonly collectionApi = inject(CollectionService);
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
        this.collectionId =
          collections.find((row) => row.is_default)?.id ?? collections[0]?.id ?? '';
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
    const value = Number(row.amount);
    return `${new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(value)} ${row.currency}`;
  }

  protected percentage(value: number): number {
    return Math.max(2, Math.round((value / this.maxAcquisitionCount()) * 100));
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
