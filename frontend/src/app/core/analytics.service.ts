import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type AnalyticsPeriod = 'month' | 'year';
export type AnalyticsScope = 'all' | 'collection' | 'selected';
export type ValuationScope = 'curated' | 'duplicates' | 'owned';

export interface AnalyticsRequest {
  scope: AnalyticsScope;
  collectionId?: string;
  collectionIds?: string[];
  period: AnalyticsPeriod;
  valuationScope: ValuationScope;
}

export interface NamedCount {
  key: string;
  count: number;
}

export interface Distribution {
  values: NamedCount[];
  unknown_count: number;
  other_count: number;
}

export interface MoneyTotal {
  currency: string;
  amount: string;
}

export interface PeriodMoney extends MoneyTotal {
  period: string;
}

export interface RecentAddition {
  id: string;
  collection_id: string;
  collection_name: string;
  name: string;
  holding_role: 'collection' | 'duplicate';
  created_at: string;
}

export interface AnalyticsResponse {
  scope: {
    kind: AnalyticsScope;
    collection_id: string | null;
    collection_name: string | null;
    collections?: { id: string; name: string }[];
  };
  filters: { period: AnalyticsPeriod; valuation_scope: ValuationScope };
  overview: {
    state: {
      curated: number;
      duplicates: number;
      sold: number;
      exchanged: number;
      gifted: number;
      lost: number;
      disposed: number;
      archived: number;
    };
    wishlist: {
      scope: 'user' | 'target_collection' | 'target_collections';
      active: number;
      high_priority: number;
      fulfilled: number;
      dismissed: number;
    };
  };
  recent_additions: RecentAddition[];
  missing_metadata: {
    population_count: number;
    missing_manufacturer: number;
    missing_scale: number;
    no_acquisition: number;
    no_usable_photo: number;
  };
  acquisitions: {
    recorded_count: number;
    by_type: NamedCount[];
    by_period: { period: string; count: number }[];
    insufficient_date_count: number;
    purchase_spending: MoneyTotal[];
    purchase_spending_by_period: PeriodMoney[];
    undated_purchase_spending: MoneyTotal[];
    purchases_without_recorded_price: number;
    sellers: Distribution;
    sources: Distribution;
  };
  dispositions: {
    recorded_count: number;
    by_type: NamedCount[];
    by_period: { period: string; kind: string; count: number }[];
    insufficient_date_count: number;
    sale_proceeds: MoneyTotal[];
    sale_proceeds_by_period: PeriodMoney[];
    undated_sale_proceeds: MoneyTotal[];
    sales_without_recorded_proceeds: number;
  };
  composition: {
    manufacturers: Distribution;
    prototype_brands: Distribution;
    series: Distribution;
    scales: Distribution;
    vehicle_types: Distribution;
    conditions: Distribution;
    holding_roles: Distribution;
    lifecycles: Distribution;
    collections: NamedCount[];
    categories: {
      collection_id: string;
      collection_name: string;
      category_id: string;
      category_name: string;
      count: number;
    }[];
  };
  valuations: {
    scope: ValuationScope;
    current: {
      totals: MoneyTotal[];
      valued_item_count: number;
      valued_items_by_currency: NamedCount[];
      insufficient_date_current: MoneyTotal[];
      insufficient_date_item_count: number;
    };
    trend: PeriodMoney[];
    trend_item_counts: { period: string; currency: string; count: number }[];
  };
  history: { custom_events_by_type: NamedCount[] };
}

@Injectable({ providedIn: 'root' })
export class AnalyticsService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  summary(input: AnalyticsRequest): Observable<AnalyticsResponse> {
    let params = new HttpParams()
      .set('scope', input.scope)
      .set('period', input.period)
      .set('valuation_scope', input.valuationScope);
    if (input.scope === 'collection' && input.collectionId) {
      params = params.set('collection_id', input.collectionId);
    } else if (input.scope === 'selected') {
      for (const collectionId of [...new Set(input.collectionIds ?? [])].sort()) {
        params = params.append('collection_id', collectionId);
      }
    }
    return this.http.get<AnalyticsResponse>(`${this.apiBase}/analytics/summary`, { params });
  }
}
