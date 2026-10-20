import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { combineLatest, finalize, map, Subscription, switchMap, tap } from 'rxjs';

import {
  CatalogueItemReference,
  CatalogueManufacturerDetail,
  CatalogueService,
} from '../core/catalogue.service';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';

@Component({
  imports: [CatalogueMediaPlaceholder, FormsModule, RouterLink],
  selector: 'app-catalogue-manufacturer-page',
  styleUrl: './taxonomy-page.scss',
  templateUrl: './manufacturer-page.html',
})
export class CatalogueManufacturerPage implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private request?: Subscription;
  protected readonly manufacturer = signal<CatalogueManufacturerDetail | null>(null);
  protected readonly items = signal<CatalogueItemReference[]>([]);
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly page = signal(1);
  protected readonly total = signal(0);
  protected readonly pageSize = 24;
  protected search = '';
  protected sort: 'catalogue' | 'title' | 'article' = 'catalogue';

  ngOnInit(): void {
    this.request = combineLatest([this.route.paramMap, this.route.queryParamMap])
      .pipe(
        tap(() => {
          this.loading.set(true);
          this.error.set('');
        }),
        switchMap(([params, query]) => {
          const requestedPage = this.validPage(query.get('page'));
          this.search = query.get('q') ?? '';
          const requestedSort = query.get('sort');
          this.sort =
            requestedSort === 'title' || requestedSort === 'article' ? requestedSort : 'catalogue';
          return this.api.getManufacturer(params.get('manufacturerId') ?? '').pipe(
            switchMap((manufacturer) =>
              this.api
                .listItems({
                  manufacturerId: manufacturer.manufacturer.id,
                  q: this.search,
                  sort: this.sort,
                  page: requestedPage,
                  pageSize: this.pageSize,
                })
                .pipe(map((items) => ({ items, manufacturer }))),
            ),
          );
        }),
        finalize(() => this.loading.set(false)),
      )
      .subscribe({
        next: ({ items, manufacturer }) => {
          this.manufacturer.set(manufacturer);
          this.items.set(items.items);
          this.page.set(items.page);
          this.total.set(items.total);
          this.loading.set(false);
        },
        error: (error) => {
          this.error.set(this.api.errorMessage(error));
          this.loading.set(false);
        },
      });
  }

  protected pageCount(): number {
    return Math.max(1, Math.ceil(this.total() / this.pageSize));
  }

  protected applyFilters(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        q: this.search.trim() || null,
        sort: this.sort === 'catalogue' ? null : this.sort,
        page: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected goToPage(page: number): void {
    if (page < 1 || page > this.pageCount() || page === this.page()) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page: page === 1 ? null : page },
      queryParamsHandling: 'merge',
    });
  }

  private validPage(value: string | null): number {
    const parsed = Number(value);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : 1;
  }

  ngOnDestroy(): void {
    this.request?.unsubscribe();
  }
}
