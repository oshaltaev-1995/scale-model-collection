import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export const CATALOGUE_SECTION_KEYS = [
  'saratov-lineage',
  'nash-avtoprom',
  'soviet-factory-models',
] as const;
export type CatalogueSectionKey = (typeof CATALOGUE_SECTION_KEYS)[number];

export function catalogueSectionKey(value: string | null): CatalogueSectionKey | undefined {
  return CATALOGUE_SECTION_KEYS.find((key) => key === value);
}

export interface CatalogueManufacturer {
  id: string;
  name: string;
  display_name?: string | null;
  navigation_label?: string | null;
  description?: string | null;
  logo_url?: string | null;
  logo_source_url?: string | null;
  logo_attribution?: string | null;
  item_count?: number;
  series_count?: number;
  is_catalogue_placeholder?: boolean;
  public_slug?: string | null;
  created_at: string;
  updated_at: string;
}

export interface CatalogueManufacturerGroup {
  key: string;
  item_count: number;
  name?: string;
  display_name?: string | null;
  description?: string | null;
  logo_url?: string | null;
  logo_source_url?: string | null;
  logo_attribution?: string | null;
  public_slug?: string | null;
  landing_manufacturer_id?: string | null;
  navigation_kind?: 'item_cohort' | 'manufacturer_children';
  manufacturer_count?: number;
  series_count?: number;
  is_catalogue_placeholder?: boolean;
}

export interface CatalogueBrand {
  id: string;
  name: string;
  display_name?: string | null;
}

export interface CatalogueSeries {
  id: string;
  manufacturer_id: string;
  name: string;
  display_name?: string | null;
  description?: string | null;
  logo_url?: string | null;
  logo_source_url?: string | null;
  logo_attribution?: string | null;
  item_count?: number;
  public_slug?: string | null;
  release_state?: 'ongoing' | 'completed' | 'unknown';
  catalogue_completeness?: 'complete' | 'incomplete' | 'unknown';
  expected_item_count?: number | null;
  release_start?: string | null;
  release_end?: string | null;
  release_date_precision?: 'exact_day' | 'year' | 'unknown';
  created_at: string;
  updated_at: string;
}

export interface CatalogueScale {
  id: string;
  denominator: number;
  display_name: string;
  created_at: string;
  updated_at: string;
}

export interface CataloguePrimaryImage {
  media_id: string;
  url: string;
  zoom_url?: string | null;
  url_expires_at: string;
  media_type: string;
  width: number;
  height: number;
  view_type: string | null;
  content_kind: 'photograph' | 'prototype_illustration';
  prototype_granularity: 'exact_modification' | 'base_vehicle' | 'vehicle_family' | null;
  alt_text: string;
  attribution_required: boolean;
  public_attribution: string | null;
}

export type CatalogueExecutionImage = Omit<CataloguePrimaryImage, 'view_type'>;

export interface CatalogueGeneration {
  detail_photos?: { url: string; alt_text: string }[];
  factory?: string | null;
  production_note?: string | null;
  example_colour_id?: string | null;
  example_caption?: string | null;
  key: string;
  period: string;
  label: string;
  clue: string;
  text: string;
}

export interface CatalogueGuide {
  related_kits?: { id: string; label: string; period: string; text: string; title: string }[];
  civilian_execution_id: string | null;
  options?: {
    id: string;
    previous_id?: string;
    name: string | null;
    generations: string[];
    note?: string | null;
    shades: { key: string; name: string; hex: string; generations: string[] }[];
  }[];
  number: string;
  description: string;
  generations: CatalogueGeneration[];
}

export interface CatalogueExecutionColour {
  generations?: string[];
  id: string;
  execution_id: string;
  colour_key: string;
  name: string;
  name_ru: string;
  name_en: string | null;
  colour_hex: string | null;
  image: CatalogueExecutionImage | null;
}

export interface CatalogueHistoricalPeriod {
  start: string | null;
  end: string | null;
  precision: string | null;
  display_text: string | null;
}

export interface CatalogueModelNumber {
  code: string;
  scope: 'model_family' | 'execution';
}

export interface CatalogueTradeArticle extends CatalogueModelNumber {
  period: CatalogueHistoricalPeriod | null;
}

export interface CatalogueExecution {
  id: string;
  catalogue_item_id: string;
  designation: string | null;
  execution_type: string;
  name: string | null;
  name_ru: string | null;
  name_en: string | null;
  livery: string | null;
  modification: string | null;
  equipment: string | null;
  model_numbers?: CatalogueModelNumber[];
  trade_articles?: CatalogueTradeArticle[];
  periods?: CatalogueHistoricalPeriod[];
  colours: CatalogueExecutionColour[];
}

export interface CatalogueExecutionPage {
  catalogue_item_id: string;
  page: number;
  page_size: number;
  has_more: boolean;
  items: CatalogueExecution[];
}

export interface CatalogueItemReference {
  guide?: CatalogueGuide;
  id: string;
  manufacturer: CatalogueManufacturer;
  brand: CatalogueBrand | null;
  model_numbers?: CatalogueModelNumber[];
  trade_articles?: CatalogueTradeArticle[];
  periods?: CatalogueHistoricalPeriod[];
  matched_executions?: { id: string; name: string }[];
  series: CatalogueSeries | null;
  scale: CatalogueScale | null;
  name: string;
  article_number: string | null;
  issue_number: string | null;
  prototype_model: string | null;
  prototype_production_years?: string | null;
  colour_name: string | null;
  release_date: string | null;
  created_at: string;
  updated_at: string;
  aliases: string[];
  merged_into_id?: string | null;
  merged_at?: string | null;
  primary_image?: CataloguePrimaryImage | null;
  owned?: boolean;
  wishlist_state?: 'active' | 'fulfilled' | 'dismissed' | null;
  wishlist_item_id?: string | null;
  catalogue_section?: { key: string; display_name: string } | null;
}

export interface OwnedCatalogueCopy {
  id: string;
  name: string;
  collection_name: string;
  created_at: string;
}

export interface OwnedCatalogueCopies {
  items: OwnedCatalogueCopy[];
  has_more: boolean;
}

export interface CataloguePage<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

export type CatalogueItemPage = CataloguePage<CatalogueItemReference>;
export type CatalogueBrandPage = CataloguePage<CatalogueBrand>;
export type CatalogueManufacturerPage = CataloguePage<CatalogueManufacturer>;
export interface CatalogueManufacturerGroupPage {
  items: CatalogueManufacturerGroup[];
  total: number;
}
export type CatalogueSeriesPage = CataloguePage<CatalogueSeries>;
export type CatalogueScalePage = CataloguePage<CatalogueScale>;

export interface CatalogueOverview {
  manufacturer_count: number;
  series_count: number;
  item_count: number;
  presentation_groups: CatalogueManufacturerGroup[];
}

export interface CatalogueManufacturerDetail {
  manufacturer: CatalogueManufacturer;
  series: CatalogueSeries[];
  item_count: number;
  public_section_key?: string | null;
}

export interface CatalogueSeriesDetail {
  series: CatalogueSeries;
  manufacturer: CatalogueManufacturer;
  item_count: number;
}

export interface CatalogueItemQuery {
  q?: string;
  manufacturerId?: string;
  manufacturerGroup?: string;
  brandId?: string;
  seriesId?: string;
  scaleId?: string;
  presentationGroup?: string;
  sort?: 'catalogue' | 'title' | 'article' | 'newest';
  ownership?: 'all' | 'owned' | 'missing' | 'missing_from_collection';
  page?: number;
  pageSize?: number;
}

export interface CatalogueCollectionCounts {
  groups: Record<string, number>;
  manufacturers: Record<string, number>;
  series: Record<string, number>;
}

export interface CatalogueProgress {
  scope_kind: 'series' | 'presentation_group';
  scope_key: string;
  label: string;
  route: string;
  revision_id: string;
  revision_number: number;
  revision_published_at: string;
  catalogue_completeness: 'complete' | 'incomplete' | 'unknown';
  release_state: 'ongoing' | 'completed' | 'unknown';
  total_positions: number;
  owned_positions: number;
  missing_positions: number;
  missing_catalogue_item_ids: string[];
}

export const SARATOV_HISTORICAL_LINEAGE_GROUP = 'saratov-historical-lineage-v1';

export function saratovLabel(): string {
  return $localize`:@@cataloguePublicMakerSaratov:Saratov line`;
}

// Only the published item membership identifies the line. A factory name alone
// cannot distinguish a Saratov family from a separate factory release.
export function catalogueMakerLabel(item: CatalogueItemReference): string {
  const section = item.catalogue_section?.key;
  return section === 'saratov-lineage' || section === SARATOV_HISTORICAL_LINEAGE_GROUP
    ? saratovLabel()
    : item.manufacturer.display_name || item.manufacturer.name;
}

export type CatalogueEvidenceStatus =
  'verified' | 'strong' | 'supported' | 'uncertain' | 'conflicting' | 'unsupported';

export interface CatalogueProvenanceEvidence {
  id: string;
  value: unknown;
  supports_current_value: boolean;
  origin: string;
  status: Exclude<CatalogueEvidenceStatus, 'unsupported'>;
  source_title: string | null;
  source_reference: string | null;
  source_url: string | null;
  source_record_id: string | null;
  contribution_id: string | null;
  created_at: string;
}

export interface CatalogueFactProvenance {
  fact_key: string;
  current_value: unknown;
  status: CatalogueEvidenceStatus;
  supporting_source_count: number;
  evidence: CatalogueProvenanceEvidence[];
}

export interface CatalogueItemProvenance {
  requested_catalogue_item_id: string;
  catalogue_item_id: string;
  summary: {
    fact_count: number;
    supported_fact_count: number;
    unsupported_fact_count: number;
    conflicting_fact_count: number;
    multiple_source_fact_count: number;
    assertion_count: number;
    truncated: boolean;
  };
  facts: CatalogueFactProvenance[];
  specialized_evidence: {
    variants: number;
    article_assignments: number;
    price_evidence: number;
    production_assignments: number;
  };
  media_provenance_separate: boolean;
}

@Injectable({ providedIn: 'root' })
export class CatalogueService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  listItems(query: CatalogueItemQuery = {}): Observable<CatalogueItemPage> {
    let params = new HttpParams()
      .set('page', query.page ?? 1)
      .set('page_size', query.pageSize ?? 24);
    for (const [key, value] of [
      ['q', query.q?.trim()],
      ['manufacturer_id', query.manufacturerId],
      ['manufacturer_group', query.manufacturerGroup],
      ['brand_id', query.brandId],
      ['series_id', query.seriesId],
      ['scale_id', query.scaleId],
      ['presentation_group', query.presentationGroup],
      ['sort', query.sort],
      ['ownership', query.ownership],
    ] as const) {
      if (value) params = params.set(key, value);
    }
    return this.http.get<CatalogueItemPage>(`${this.apiBase}/catalogue/items`, { params });
  }

  getOverview(): Observable<CatalogueOverview> {
    return this.http.get<CatalogueOverview>(`${this.apiBase}/catalogue/overview`);
  }

  getManufacturer(id: string, locale?: 'ru' | 'en'): Observable<CatalogueManufacturerDetail> {
    return this.http.get<CatalogueManufacturerDetail>(
      `${this.apiBase}/catalogue/manufacturers/${encodeURIComponent(id)}`,
      { headers: locale ? { 'X-OMA-Locale': locale } : undefined },
    );
  }

  getSeries(id: string, locale?: 'ru' | 'en'): Observable<CatalogueSeriesDetail> {
    return this.http.get<CatalogueSeriesDetail>(
      `${this.apiBase}/catalogue/series/${encodeURIComponent(id)}`,
      { headers: locale ? { 'X-OMA-Locale': locale } : undefined },
    );
  }

  collectionCounts(): Observable<CatalogueCollectionCounts> {
    return this.http.get<CatalogueCollectionCounts>(`${this.apiBase}/catalogue/collection-counts`);
  }

  getSeriesProgress(id: string): Observable<CatalogueProgress> {
    return this.http.get<CatalogueProgress>(
      `${this.apiBase}/catalogue/series/${encodeURIComponent(id)}/progress`,
    );
  }

  listProgress(): Observable<{ items: CatalogueProgress[] }> {
    return this.http.get<{ items: CatalogueProgress[] }>(`${this.apiBase}/catalogue/progress`);
  }

  getItem(id: string): Observable<CatalogueItemReference> {
    return this.http.get<CatalogueItemReference>(`${this.apiBase}/catalogue/items/${id}`);
  }

  getExecutions(id: string, page = 1, pageSize = 100): Observable<CatalogueExecutionPage> {
    return this.http.get<CatalogueExecutionPage>(
      `${this.apiBase}/catalogue/items/${encodeURIComponent(id)}/executions`,
      {
        params: {
          page: Math.max(1, Math.floor(page)),
          page_size: Math.max(1, Math.min(100, Math.floor(pageSize))),
          image_size: 'detail',
        },
      },
    );
  }

  listOwnedCopies(id: string, page: number, activeOnly = false): Observable<OwnedCatalogueCopies> {
    return this.http.get<OwnedCatalogueCopies>(
      `${this.apiBase}/catalogue/items/${encodeURIComponent(id)}/owned-copies`,
      { params: { page, ...(activeOnly ? { active_only: true } : {}) } },
    );
  }

  getProvenance(id: string): Observable<CatalogueItemProvenance> {
    return this.http.get<CatalogueItemProvenance>(
      `${this.apiBase}/catalogue/items/${id}/provenance`,
    );
  }

  listBrands(page = 1, pageSize = 100): Observable<CatalogueBrandPage> {
    const requestedPage = Number.isSafeInteger(page) && page > 0 ? page : 1;
    const requestedSize = Number.isSafeInteger(pageSize)
      ? Math.min(100, Math.max(1, pageSize))
      : 100;
    return this.http.get<CatalogueBrandPage>(`${this.apiBase}/catalogue/brands`, {
      params: new HttpParams().set('page', requestedPage).set('page_size', requestedSize),
    });
  }

  listManufacturers(): Observable<CatalogueManufacturerPage> {
    return this.http.get<CatalogueManufacturerPage>(`${this.apiBase}/catalogue/manufacturers`, {
      params: new HttpParams().set('page_size', 100),
    });
  }

  listManufacturerGroups(locale?: 'ru' | 'en'): Observable<CatalogueManufacturerGroupPage> {
    return this.http.get<CatalogueManufacturerGroupPage>(
      `${this.apiBase}/catalogue/manufacturer-groups`,
      { headers: locale ? { 'X-OMA-Locale': locale } : undefined },
    );
  }

  listGroupManufacturers(
    key: string,
    page = 1,
    pageSize = 12,
  ): Observable<CatalogueManufacturerPage> {
    const requestedPage = Number.isSafeInteger(page) && page > 0 ? page : 1;
    const requestedSize = Number.isSafeInteger(pageSize)
      ? Math.min(100, Math.max(1, pageSize))
      : 12;
    return this.http.get<CatalogueManufacturerPage>(
      `${this.apiBase}/catalogue/manufacturer-groups/${encodeURIComponent(key)}/manufacturers`,
      {
        params: new HttpParams().set('page', requestedPage).set('page_size', requestedSize),
      },
    );
  }

  listSeries(manufacturerId?: string, manufacturerGroup?: string): Observable<CatalogueSeriesPage> {
    let params = new HttpParams().set('page_size', 100);
    if (manufacturerId) params = params.set('manufacturer_id', manufacturerId);
    if (manufacturerGroup) params = params.set('manufacturer_group', manufacturerGroup);
    return this.http.get<CatalogueSeriesPage>(`${this.apiBase}/catalogue/series`, { params });
  }

  listScales(): Observable<CatalogueScalePage> {
    return this.http.get<CatalogueScalePage>(`${this.apiBase}/catalogue/scales`, {
      params: new HttpParams().set('page_size', 100),
    });
  }

  isNotFound(error: unknown): boolean {
    return error instanceof HttpErrorResponse && error.status === 404;
  }

  errorMessage(error: unknown): string {
    if (this.isNotFound(error)) {
      return $localize`:@@catalogueErrorNotFound:This Catalogue record is unavailable.`;
    }
    return $localize`:@@catalogueErrorUnavailable:We could not load the Catalogue. Try again.`;
  }
}
