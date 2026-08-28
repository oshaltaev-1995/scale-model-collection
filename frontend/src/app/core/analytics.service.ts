import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export type AnalyticsPeriod = 'month' | 'year';
export type AnalyticsScope = 'all' | 'collection';
export type ValuationScope = 'curated' | 'duplicates' | 'owned';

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

export interface AnalyticsResponse {
  scope: {
    kind: AnalyticsScope;
    collection_id: string | null;
    collection_name: string | null;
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
      scope: 'user' | 'target_collection';
      active: number;
      high_priority: number;
      fulfilled: number;
      dismissed: number;
    };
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

  summary(input: {
    scope: AnalyticsScope;
    collectionId?: string;
    period: AnalyticsPeriod;
    valuationScope: ValuationScope;
  }): Observable<AnalyticsResponse> {
    let params = new HttpParams()
      .set('scope', input.scope)
      .set('period', input.period)
      .set('valuation_scope', input.valuationScope);
    if (input.scope === 'collection' && input.collectionId) {
      params = params.set('collection_id', input.collectionId);
    }
    return this.http.get<AnalyticsResponse>(`${this.apiBase}/analytics/summary`, { params });
  }
}
