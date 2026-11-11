import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { combineLatest, finalize, map, Subscription, switchMap, tap } from 'rxjs';

import {
  CatalogueItemQuery,
  CatalogueItemReference,
  CatalogueManufacturerDetail,
  CatalogueService,
} from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { CollectionService } from '../core/collection.service';
import { localizedCountNoun } from '../core/localized-count';
import { CatalogueGalleryImage } from './catalogue-gallery-image';
import { CatalogueSectionActions } from './catalogue-section-actions';
import { CatalogueSectionHeader } from './catalogue-section-header';

@Component({
  imports: [
    CatalogueGalleryImage,
    CatalogueSectionActions,
    CatalogueSectionHeader,
    FormsModule,
    RouterLink,
  ],
  selector: 'app-catalogue-manufacturer-page',
  styleUrl: './taxonomy-page.scss',
  templateUrl: './manufacturer-page.html',
})
export class CatalogueManufacturerPage implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueService);
  protected readonly auth = inject(AuthService);
  private readonly collectionsApi = inject(CollectionService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private request?: Subscription;
  protected readonly manufacturer = signal<CatalogueManufacturerDetail | null>(null);
  protected readonly items = signal<CatalogueItemReference[]>([]);
  protected readonly itemsQuery = signal<CatalogueItemQuery>({});
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly page = signal(1);
  protected readonly total = signal(0);
  protected readonly wishlistBusy = signal(new Set<string>());
  protected readonly wishlistError = signal('');
  protected readonly pageSize = 24;
  protected search = '';
  protected sort: 'catalogue' | 'title' | 'article' = 'catalogue';

  ngOnInit(): void {
    this.auth.ensureInitialized().subscribe(() => this.initializePage());
  }

  private initializePage(): void {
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
            switchMap((manufacturer) => {
              const query: CatalogueItemQuery = {
                manufacturerId: manufacturer.manufacturer.id,
                q: this.search,
                sort: this.sort,
                page: requestedPage,
                pageSize: this.pageSize,
              };
              return this.api
                .listItems(query)
                .pipe(map((items) => ({ items, manufacturer, query })));
            }),
          );
        }),
        finalize(() => this.loading.set(false)),
      )
      .subscribe({
        next: ({ items, manufacturer, query }) => {
          this.manufacturer.set(manufacturer);
          this.itemsQuery.set(query);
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

  protected toggleWishlist(item: CatalogueItemReference): void {
    if (!this.auth.user()) {
      void this.router.navigate(['/login'], {
        queryParams: { returnUrl: this.router.url },
      });
      return;
    }
    if (this.wishlistBusy().has(item.id)) return;
    this.wishlistBusy.update((value) => new Set(value).add(item.id));
    const request =
      item.wishlist_state === 'active' && item.wishlist_item_id
        ? this.collectionsApi.dismissWishlist(item.wishlist_item_id)
        : this.collectionsApi.addCatalogueWishlist(item.id);
    request.pipe(finalize(() => this.finishWishlist(item.id))).subscribe({
      next: (wishlist) =>
        this.items.update((rows) =>
          rows.map((row) =>
            row.id === item.id
              ? { ...row, wishlist_state: wishlist.state, wishlist_item_id: wishlist.id }
              : row,
          ),
        ),
      error: () =>
        this.wishlistError.set(
          $localize`:@@catalogueWishlistError:Could not update this Wishlist item.`,
        ),
    });
  }

  protected wishlistLabel(item: CatalogueItemReference): string {
    return item.wishlist_state === 'active'
      ? $localize`:@@catalogueInWishlist:In Wishlist`
      : $localize`:@@catalogueAddWishlist:Add to Wishlist`;
  }

  protected recordCountLabel(count: number): string {
    return localizedCountNoun(count, 'record');
  }

  private finishWishlist(itemId: string): void {
    this.wishlistBusy.update((value) => {
      const next = new Set(value);
      next.delete(itemId);
      return next;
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
