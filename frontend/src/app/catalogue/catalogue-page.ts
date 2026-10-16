import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, forkJoin, Subscription } from 'rxjs';

import {
  CatalogueBrand,
  CatalogueItemReference,
  CatalogueManufacturer,
  CatalogueScale,
  CatalogueSeries,
  CatalogueService,
  SARATOV_HISTORICAL_LINEAGE_GROUP,
} from '../core/catalogue.service';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';

@Component({
  imports: [CatalogueMediaPlaceholder, FormsModule, RouterLink],
  selector: 'app-catalogue-page',
  styleUrl: './catalogue-page.scss',
  templateUrl: './catalogue-page.html',
})
export class CataloguePage implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private routeSubscription?: Subscription;
  private itemsRequest?: Subscription;
  private seriesRequest?: Subscription;
  private requestGeneration = 0;

  protected readonly items = signal<CatalogueItemReference[]>([]);
  protected readonly brands = signal<CatalogueBrand[]>([]);
  protected readonly manufacturers = signal<CatalogueManufacturer[]>([]);
  protected readonly series = signal<CatalogueSeries[]>([]);
  protected readonly scales = signal<CatalogueScale[]>([]);
  protected readonly loading = signal(true);
  protected readonly filtersLoading = signal(true);
  protected readonly error = signal('');
  protected readonly filtersError = signal('');
  protected readonly paginationFailure = signal(false);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly activePresentationGroup = signal('');
  protected readonly pageSize = 24;
  protected readonly saratovHistoricalLineageGroup = SARATOV_HISTORICAL_LINEAGE_GROUP;

  protected search = '';
  protected manufacturerId = '';
  protected brandId = '';
  protected seriesId = '';
  protected scaleId = '';
  protected presentationGroup = '';

  ngOnInit(): void {
    this.loadReferenceData();
    this.routeSubscription = this.route.queryParamMap.subscribe((params) => {
      this.search = params.get('q') ?? '';
      this.manufacturerId = params.get('manufacturer') ?? '';
      this.brandId = params.get('brand') ?? '';
      this.seriesId = params.get('series') ?? '';
      this.scaleId = params.get('scale') ?? '';
      this.presentationGroup =
        params.get('group') === SARATOV_HISTORICAL_LINEAGE_GROUP
          ? SARATOV_HISTORICAL_LINEAGE_GROUP
          : '';
      this.activePresentationGroup.set(this.presentationGroup);
      this.page.set(this.validPage(params.get('page')));
      this.loadSeries(this.manufacturerId || undefined);
      this.loadItems();
    });
  }

  ngOnDestroy(): void {
    this.requestGeneration += 1;
    this.routeSubscription?.unsubscribe();
    this.itemsRequest?.unsubscribe();
    this.seriesRequest?.unsubscribe();
  }

  protected applyFilters(): void {
    void this.router.navigate(['/catalogue'], {
      queryParams: {
        q: this.search.trim() || null,
        manufacturer: this.manufacturerId || null,
        brand: this.brandId || null,
        series: this.seriesId || null,
        scale: this.scaleId || null,
        group: this.presentationGroup || null,
        page: null,
      },
    });
  }

  protected clearFilters(): void {
    this.search = '';
    this.manufacturerId = '';
    this.brandId = '';
    this.seriesId = '';
    this.scaleId = '';
    this.presentationGroup = '';
    this.activePresentationGroup.set('');
    void this.router.navigate(['/catalogue']);
  }

  protected manufacturerChanged(): void {
    this.seriesId = '';
    this.loadSeries(this.manufacturerId || undefined);
  }

  protected goToPage(page: number): void {
    if (page < 1 || page > this.pageCount() || page === this.page()) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page: page === 1 ? null : page },
      queryParamsHandling: 'merge',
    });
  }

  protected retry(): void {
    this.loadItems();
  }

  protected pageCount(): number {
    return Math.max(1, Math.ceil(this.total() / this.pageSize));
  }

  protected resultSummary(): string {
    const count = this.total();
    return $localize`:@@catalogueResultCount:${count}:INTERPOLATION: Catalogue records`;
  }

  protected itemMeta(item: CatalogueItemReference): string {
    return [
      item.series?.name ?? item.manufacturer.name,
      item.scale?.display_name,
      item.issue_number ? `#${item.issue_number}` : item.article_number,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected hasFilters(): boolean {
    return Boolean(
      this.search.trim() ||
      this.manufacturerId ||
      this.brandId ||
      this.seriesId ||
      this.scaleId ||
      this.presentationGroup,
    );
  }

  private loadReferenceData(): void {
    this.filtersLoading.set(true);
    this.filtersError.set('');
    forkJoin({
      brands: this.api.listBrands(),
      manufacturers: this.api.listManufacturers(),
      scales: this.api.listScales(),
    })
      .pipe(finalize(() => this.filtersLoading.set(false)))
      .subscribe({
        next: ({ brands, manufacturers, scales }) => {
          this.brands.set(brands.items);
          this.manufacturers.set(manufacturers.items);
          this.scales.set(scales.items);
        },
        error: (error) => this.filtersError.set(this.api.errorMessage(error)),
      });
  }

  private loadSeries(manufacturerId?: string): void {
    this.seriesRequest?.unsubscribe();
    this.seriesRequest = this.api.listSeries(manufacturerId).subscribe({
      next: (page) => this.series.set(page.items),
      error: () => this.series.set([]),
    });
  }

  private loadItems(): void {
    const generation = ++this.requestGeneration;
    this.itemsRequest?.unsubscribe();
    this.loading.set(true);
    this.error.set('');
    this.paginationFailure.set(false);
    this.itemsRequest = this.api
      .listItems({
        q: this.search,
        manufacturerId: this.manufacturerId,
        brandId: this.brandId,
        seriesId: this.seriesId,
        scaleId: this.scaleId,
        presentationGroup: this.presentationGroup,
        page: this.page(),
        pageSize: this.pageSize,
      })
      .pipe(
        finalize(() => {
          if (generation === this.requestGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (generation !== this.requestGeneration) return;
          this.items.set(result.items);
          this.total.set(result.total);
          this.page.set(result.page);
        },
        error: (error) => {
          if (generation !== this.requestGeneration) return;
          this.items.set([]);
          this.total.set(0);
          this.paginationFailure.set(this.page() > 1);
          this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private validPage(value: string | null): number {
    const parsed = Number(value);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : 1;
  }
}
