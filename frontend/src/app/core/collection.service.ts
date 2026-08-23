import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';

export interface CollectionSummary {
  id: string;
  name: string;
  description: string | null;
  is_default: boolean;
  item_count: number;
  duplicate_count: number;
}

export interface HistoricalDate {
  start: string | null;
  end: string | null;
  precision: 'exact_day' | 'month' | 'year' | 'range' | 'approximate' | 'unknown';
  display_text: string | null;
}

export interface CollectionItem {
  id: string;
  collection_id: string;
  name: string;
  lifecycle_status: string;
  holding_role: 'collection' | 'duplicate';
  vehicle_type: string | null;
  prototype_brand: string | null;
  prototype_model: string | null;
  model_manufacturer: string | null;
  model_number: string | null;
  article_number: string | null;
  series: string | null;
  scale: string | null;
  colour: string | null;
  production_date: HistoricalDate | null;
  condition: string | null;
  category_id: string | null;
  description: string | null;
  private_notes: string | null;
}

export interface ItemPage {
  items: CollectionItem[];
  page: number;
  page_size: number;
  total: number;
}

export interface Category {
  id: string;
  collection_id: string;
  name: string;
  sort_order: number;
  is_active: boolean;
}

export interface CharacteristicDefinition {
  id: string;
  collection_id: string;
  name: string;
  value_type: 'text' | 'number' | 'boolean' | 'date' | 'select' | 'multi_select';
  options: string[] | null;
  sort_order: number;
  is_active: boolean;
}

export interface CharacteristicValue {
  definition_id: string;
  value: unknown;
}

@Injectable({ providedIn: 'root' })
export class CollectionService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  listCollections(): Observable<CollectionSummary[]> {
    return this.http.get<CollectionSummary[]>(`${this.apiBase}/collections`);
  }

  createCollection(name: string, description?: string): Observable<CollectionSummary> {
    return this.http.post<CollectionSummary>(`${this.apiBase}/collections`, {
      name,
      description: description || null,
    });
  }

  updateCollection(
    id: string,
    input: { name?: string; description?: string | null },
  ): Observable<CollectionSummary> {
    return this.http.patch<CollectionSummary>(`${this.apiBase}/collections/${id}`, input);
  }

  setDefault(id: string): Observable<CollectionSummary> {
    return this.http.post<CollectionSummary>(`${this.apiBase}/collections/${id}/default`, {});
  }

  listItems(
    collectionId: string,
    input: {
      role: 'collection' | 'duplicate';
      q?: string;
      sort_by?: string;
      sort_direction?: string;
      condition?: string;
      manufacturer?: string;
      scale?: string;
      vehicle_type?: string;
      category_id?: string;
      page?: number;
      page_size?: number;
    },
  ): Observable<ItemPage> {
    let params = new HttpParams().set('role', input.role);
    for (const [key, value] of Object.entries(input)) {
      if (key !== 'role' && value !== undefined && value !== '') {
        params = params.set(key, String(value));
      }
    }
    return this.http.get<ItemPage>(`${this.apiBase}/collections/${collectionId}/items`, {
      params,
    });
  }

  createItem(collectionId: string, name: string): Observable<CollectionItem> {
    return this.http.post<CollectionItem>(`${this.apiBase}/collections/${collectionId}/items`, {
      name,
    });
  }

  getItem(id: string): Observable<CollectionItem> {
    return this.http.get<CollectionItem>(`${this.apiBase}/items/${id}`);
  }

  updateItem(id: string, input: Partial<CollectionItem>): Observable<CollectionItem> {
    const safe: Record<string, unknown> = { ...input };
    delete safe['id'];
    delete safe['collection_id'];
    delete safe['lifecycle_status'];
    delete safe['holding_role'];
    return this.http.patch<CollectionItem>(`${this.apiBase}/items/${id}`, safe);
  }

  setHoldingRole(id: string, role: 'collection' | 'duplicate'): Observable<CollectionItem> {
    return this.http.post<CollectionItem>(`${this.apiBase}/items/${id}/holding-role`, {
      holding_role: role,
    });
  }

  listCategories(collectionId: string): Observable<Category[]> {
    return this.http.get<Category[]>(`${this.apiBase}/collections/${collectionId}/categories`);
  }

  createCategory(collectionId: string, name: string): Observable<Category> {
    return this.http.post<Category>(`${this.apiBase}/collections/${collectionId}/categories`, {
      name,
      sort_order: 0,
    });
  }

  updateCategory(
    collectionId: string,
    categoryId: string,
    input: Partial<Pick<Category, 'name' | 'sort_order' | 'is_active'>>,
  ): Observable<Category> {
    return this.http.patch<Category>(
      `${this.apiBase}/collections/${collectionId}/categories/${categoryId}`,
      input,
    );
  }

  listDefinitions(collectionId: string): Observable<CharacteristicDefinition[]> {
    return this.http.get<CharacteristicDefinition[]>(
      `${this.apiBase}/collections/${collectionId}/characteristics`,
    );
  }

  createDefinition(
    collectionId: string,
    input: {
      name: string;
      value_type: CharacteristicDefinition['value_type'];
      options: string[] | null;
    },
  ): Observable<CharacteristicDefinition> {
    return this.http.post<CharacteristicDefinition>(
      `${this.apiBase}/collections/${collectionId}/characteristics`,
      { ...input, sort_order: 0 },
    );
  }

  updateDefinition(
    collectionId: string,
    definitionId: string,
    input: Partial<Pick<CharacteristicDefinition, 'name' | 'options' | 'sort_order' | 'is_active'>>,
  ): Observable<CharacteristicDefinition> {
    return this.http.patch<CharacteristicDefinition>(
      `${this.apiBase}/collections/${collectionId}/characteristics/${definitionId}`,
      input,
    );
  }

  getValues(itemId: string): Observable<CharacteristicValue[]> {
    return this.http.get<CharacteristicValue[]>(`${this.apiBase}/items/${itemId}/characteristics`);
  }

  putValues(itemId: string, values: CharacteristicValue[]): Observable<CharacteristicValue[]> {
    return this.http.put<CharacteristicValue[]>(`${this.apiBase}/items/${itemId}/characteristics`, {
      values,
    });
  }

  putAcquisition(itemId: string, input: Record<string, unknown>): Observable<unknown> {
    return this.http.put(`${this.apiBase}/items/${itemId}/acquisition`, input);
  }

  putPackaging(itemId: string, input: Record<string, unknown>): Observable<unknown> {
    return this.http.put(`${this.apiBase}/items/${itemId}/packaging`, input);
  }
}
