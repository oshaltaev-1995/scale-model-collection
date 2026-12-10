import { inject, Injectable } from '@angular/core';
import { defer, map, Observable, of, shareReplay, switchMap, throwError } from 'rxjs';

import type { SearchablePickerOption } from '../ui/searchable-picker';
import { CatalogueBrand, CatalogueService } from './catalogue.service';

const BRAND_PAGE_SIZE = 100;
const MAX_BRAND_PAGES = 100;

@Injectable({ providedIn: 'root' })
export class CatalogueFilterOptionsService {
  private readonly catalogue = inject(CatalogueService);
  // Only public text options are retained; successful completion survives refCount zero.
  // Errors and cancelled unfinished loads are retried by the next subscriber.
  private readonly brandOptions = defer(() => this.brandPage(1)).pipe(
    map((brands): SearchablePickerOption[] => {
      if (new Set(brands.map((brand) => brand.id)).size !== brands.length) {
        throw new Error('CATALOGUE_BRAND_OPTIONS_INCOMPLETE');
      }
      return brands.map((brand) => ({
        value: brand.id,
        label: brand.display_name?.trim() || brand.name,
      }));
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  brands(): Observable<SearchablePickerOption[]> {
    return this.brandOptions;
  }

  private brandPage(page: number, expectedTotal?: number): Observable<CatalogueBrand[]> {
    return this.catalogue.listBrands(page, BRAND_PAGE_SIZE).pipe(
      switchMap((response) => {
        const total = response.total;
        const expectedCount = Math.min(
          BRAND_PAGE_SIZE,
          Math.max(0, total - (page - 1) * BRAND_PAGE_SIZE),
        );
        if (
          !Number.isSafeInteger(total) ||
          total < 0 ||
          total > BRAND_PAGE_SIZE * MAX_BRAND_PAGES ||
          response.page !== page ||
          response.page_size !== BRAND_PAGE_SIZE ||
          (expectedTotal !== undefined && expectedTotal !== total) ||
          response.items.length !== expectedCount
        ) {
          return throwError(() => new Error('CATALOGUE_BRAND_OPTIONS_INCOMPLETE'));
        }
        if (page * BRAND_PAGE_SIZE < total) {
          return this.brandPage(page + 1, total).pipe(map((rest) => [...response.items, ...rest]));
        }
        return of(response.items);
      }),
    );
  }
}
