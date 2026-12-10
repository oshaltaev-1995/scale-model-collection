import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { defer, finalize, forkJoin, map, Observable, of, shareReplay, switchMap, tap } from 'rxjs';

import { API_BASE_URL } from '../core/api-base-url';
import {
  CatalogueManufacturer,
  CatalogueManufacturerDetail,
  CatalogueManufacturerGroup,
  CatalogueManufacturerGroupPage,
  CatalogueManufacturerPage,
  CatalogueSeries,
  CatalogueSeriesPage,
} from '../core/catalogue.service';

export type NavigationManufacturer = Pick<
  CatalogueManufacturer,
  | 'id'
  | 'name'
  | 'display_name'
  | 'navigation_label'
  | 'public_slug'
  | 'item_count'
  | 'series_count'
  | 'is_catalogue_placeholder'
>;
export type NavigationGroup = Pick<
  CatalogueManufacturerGroup,
  | 'key'
  | 'name'
  | 'display_name'
  | 'item_count'
  | 'landing_manufacturer_id'
  | 'navigation_kind'
  | 'manufacturer_count'
  | 'series_count'
>;
export interface CatalogueNavigationData {
  manufacturers: NavigationManufacturer[];
  groups: NavigationGroup[];
}
export type CatalogueNavigationScope =
  | { kind: 'manufacturer'; id: string }
  | { kind: 'group'; key: string; landingManufacturerId?: string | null };

interface CacheEntry<T> {
  value?: T;
  expires: number;
  pending?: Observable<T>;
}

@Injectable({ providedIn: 'root' })
export class CatalogueNavigationService {
  private readonly http = inject(HttpClient);
  private readonly apiBase = inject(API_BASE_URL);
  // Public text metadata only. Never persist signed media grants or account data.
  private readonly cache = new Map<string, CacheEntry<unknown>>();
  private readonly ttl = 5 * 60_000;

  menu(): Observable<CatalogueNavigationData> {
    return this.cached('menu', () =>
      forkJoin({
        manufacturers: this.manufacturerPage(1),
        groups: this.http.get<CatalogueManufacturerGroupPage>(
          `${this.apiBase}/catalogue/manufacturer-groups`,
        ),
      }).pipe(
        map(({ manufacturers, groups }) => ({
          manufacturers: manufacturers.map((row) => this.manufacturerText(row)),
          groups: groups.items.map((row) => ({
            key: row.key,
            name: row.name,
            display_name: row.display_name,
            item_count: row.item_count,
            landing_manufacturer_id: row.landing_manufacturer_id,
            navigation_kind: row.navigation_kind,
            manufacturer_count: row.manufacturer_count,
            series_count: row.series_count,
          })),
        })),
      ),
    );
  }

  manufacturers(groupKey: string): Observable<NavigationManufacturer[]> {
    return this.cached(`group-manufacturers:${groupKey}`, () =>
      this.manufacturerPage(1, groupKey).pipe(
        map((rows) => rows.map((row) => this.manufacturerText(row))),
      ),
    );
  }

  series(scope: CatalogueNavigationScope): Observable<CatalogueSeries[]> {
    const manufacturerId = scope.kind === 'manufacturer' ? scope.id : scope.landingManufacturerId;
    if (manufacturerId) {
      return this.cached(`manufacturer:${manufacturerId}`, () =>
        this.http
          .get<CatalogueManufacturerDetail>(
            `${this.apiBase}/catalogue/manufacturers/${encodeURIComponent(manufacturerId)}`,
          )
          .pipe(map((detail) => detail.series.map((row) => this.seriesText(row)))),
      );
    }
    if (scope.kind !== 'group') return of([]);
    const key = scope.key;
    return this.cached(`group:${key}`, () => this.seriesPage(key, 1));
  }

  private manufacturerPage(page: number, groupKey?: string): Observable<CatalogueManufacturer[]> {
    const params = new HttpParams().set('page', page).set('page_size', 100);
    const path = groupKey
      ? `/catalogue/manufacturer-groups/${encodeURIComponent(groupKey)}/manufacturers`
      : '/catalogue/manufacturers';
    return this.http.get<CatalogueManufacturerPage>(`${this.apiBase}${path}`, { params }).pipe(
      switchMap((response) => {
        if (response.items.length && page * 100 < response.total) {
          return this.manufacturerPage(page + 1, groupKey).pipe(
            map((rest) => [...response.items, ...rest]),
          );
        }
        return of(response.items);
      }),
    );
  }

  private manufacturerText(row: CatalogueManufacturer): NavigationManufacturer {
    return {
      id: row.id,
      name: row.name,
      display_name: row.display_name,
      navigation_label: row.navigation_label,
      public_slug: row.public_slug,
      item_count: row.item_count,
      series_count: row.series_count,
      is_catalogue_placeholder: row.is_catalogue_placeholder,
    };
  }

  private seriesPage(group: string, page: number): Observable<CatalogueSeries[]> {
    const params = new HttpParams()
      .set('manufacturer_group', group)
      .set('page', page)
      .set('page_size', 100);
    return this.http.get<CatalogueSeriesPage>(`${this.apiBase}/catalogue/series`, { params }).pipe(
      switchMap((response) => {
        const rows = response.items.map((row) => this.seriesText(row));
        if (response.items.length && page * 100 < response.total) {
          return this.seriesPage(group, page + 1).pipe(map((rest) => [...rows, ...rest]));
        }
        return of(rows);
      }),
    );
  }

  private seriesText(row: CatalogueSeries): CatalogueSeries {
    return {
      id: row.id,
      manufacturer_id: row.manufacturer_id,
      name: row.name,
      display_name: row.display_name,
      public_slug: row.public_slug,
      item_count: row.item_count,
      created_at: row.created_at,
      updated_at: row.updated_at,
    };
  }

  private cached<T>(key: string, request: () => Observable<T>): Observable<T> {
    const current = this.cache.get(key) as CacheEntry<T> | undefined;
    if (current?.value !== undefined && current.expires > Date.now()) return of(current.value);
    if (current?.pending) return current.pending;
    const entry: CacheEntry<T> = { expires: 0 };
    this.cache.set(key, entry);
    entry.pending = defer(request).pipe(
      tap((value) => {
        entry.value = value;
        entry.expires = Date.now() + this.ttl;
      }),
      finalize(() => {
        entry.pending = undefined;
        if (entry.value === undefined && this.cache.get(key) === entry) this.cache.delete(key);
      }),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
    return entry.pending;
  }
}
